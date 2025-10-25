# grocery/admin.py - Enhanced version with CSV import UI
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.models import User, Group
from django.utils.html import format_html
from django.db.models import Sum, Count, F, Q
from django.utils import timezone
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import HttpResponse
from django.urls import path
from decimal import Decimal
import csv
import io

try:
    from unfold.admin import ModelAdmin, TabularInline
    from unfold.decorators import display
except ImportError:
    from django.contrib.admin import ModelAdmin, TabularInline
    def display(func):
        return func

from .models import (
    Category, Product, Sale, SaleItem, Customer,
    Supplier, StockMovement, PurchaseOrder, PurchaseOrderItem,
    QuickSale, ReorderRule
)

# Unregister and re-register User and Group
admin.site.unregister(User)
admin.site.unregister(Group)

@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    pass

@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass


# Enhanced Category Admin
@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ['name', 'has_barcode', 'product_count', 'created_at']
    list_filter = ['has_barcode', 'created_at']
    search_fields = ['name', 'description']
    ordering = ['name']
    
    @display(description="Products", ordering='product_count')
    def product_count(self, obj):
        count = obj.product_set.count()
        return format_html(
            '<span style="color:#2563eb;font-weight:bold">{} products</span>',
            count
        )


# Enhanced Product Admin with CSV Import
@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = [
        'name_display', 'category', 'barcode_display', 
        'stock_status', 'price_display', 'margin_display', 'quick_edit'
    ]
    list_filter = ['category', 'is_active', 'unit']
    search_fields = ['name', 'local_name', 'barcode', 'sku', 'shortcut_key']
    list_editable = []
    list_display_links = ['name_display']
    
    fieldsets = (
        ("📦 Product Information", {
            "fields": (
                ('name', 'local_name'),
                ('category', 'brand'),
                'is_active'
            ),
        }),
        ("🔢 Identification", {
            "fields": (
                ('barcode', 'sku'),
                'shortcut_key',
            ),
        }),
        ("💰 Pricing", {
            "fields": (
                ('cost_price', 'mrp'),
                'selling_price',
                ('discount_percentage',),
                ('bulk_discount_quantity', 'bulk_discount_percentage'),
            ),
        }),
        ("📊 Stock Management", {
            "fields": (
                ('unit', 'minimum_unit'),
                ('current_stock', 'low_stock_threshold'),
                'reorder_quantity',
                ('last_restocked', 'expiry_date'),
            ),
        }),
    )
    
    actions = ['export_to_csv', 'apply_bulk_discount', 'mark_as_low_stock']
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-csv/', self.admin_site.admin_view(self.import_csv_view), name='product_import_csv'),
            path('daily-report/', self.admin_site.admin_view(self.daily_report_view), name='product_daily_report'),
        ]
        return custom_urls + urls
    
    @display(description="Product", ordering='name')
    def name_display(self, obj):
        if obj.local_name:
            return format_html(
                '<div style="line-height:1.4"><strong>{}</strong><br><small style="color:#666">{}</small></div>',
                obj.name, obj.local_name
            )
        return format_html('<strong>{}</strong>', obj.name)
    
    @display(description="Code")
    def barcode_display(self, obj):
        if obj.barcode:
            return format_html('<span style="font-family:monospace;color:#059669">{}</span>', obj.barcode)
        elif obj.shortcut_key:
            return format_html('<span style="background:#fef3c7;padding:2px 6px;border-radius:4px;font-weight:bold">KEY: {}</span>', obj.shortcut_key)
        return format_html('<span style="color:#94a3b8;font-size:0.85em">SKU: {}</span>', obj.sku)
    
    @display(description="Stock Status")
    def stock_status(self, obj):
        stock_value = float(obj.current_stock)
        threshold_value = float(obj.low_stock_threshold)
        unit_display = obj.get_unit_display()
        
        if stock_value == 0:
            return format_html(
                '<div style="background:#fee2e2;color:#991b1b;padding:4px 8px;border-radius:4px;text-align:center;font-weight:bold">OUT OF STOCK</div>'
            )
        elif stock_value <= threshold_value:
            return format_html(
                '<div style="background:#fef3c7;color:#92400e;padding:4px 8px;border-radius:4px;text-align:center;font-weight:bold">{} {}</div>',
                f"{stock_value:.1f}", unit_display
            )
        else:
            return format_html(
                '<div style="background:#dcfce7;color:#166534;padding:4px 8px;border-radius:4px;text-align:center">{} {}</div>',
                f"{stock_value:.1f}", unit_display
            )
    
    @display(description="Price", ordering='selling_price')
    def price_display(self, obj):
        price = float(obj.selling_price)
        if hasattr(obj, 'discount_percentage') and obj.discount_percentage > 0:
            original_price = float(obj.selling_price)
            discounted_price = original_price * (1 - float(obj.discount_percentage) / 100)
            return format_html(
                '<div><span style="text-decoration:line-through;color:#94a3b8;font-size:0.85em">₹{:.2f}</span><br>'
                '<span style="color:#059669;font-weight:bold">₹{:.2f}</span></div>',
                original_price, discounted_price
            )
        return format_html('<span style="font-weight:bold">₹{:.2f}</span>', price)
    
    @display(description="Margin", ordering='cost_price')
    def margin_display(self, obj):
        try:
            margin_value = obj.profit_margin
            if margin_value == 0:
                return format_html('<span style="color:#94a3b8">-</span>')
            
            if margin_value > 20:
                color = "#059669"
                bg = "#dcfce7"
            elif margin_value > 10:
                color = "#d97706"
                bg = "#fef3c7"
            else:
                color = "#dc2626"
                bg = "#fee2e2"
            
            return format_html(
                '<span style="background:{};color:{};padding:2px 8px;border-radius:4px;font-weight:bold">{:.1f}%</span>',
                bg, color, margin_value
            )
        except:
            return format_html('<span style="color:#94a3b8">-</span>')
    
    @display(description="Actions")
    def quick_edit(self, obj):
        return format_html(
            '<a href="{}" class="button" style="padding:4px 12px;background:#2563eb;color:white;border-radius:4px;text-decoration:none;font-size:0.85em">Edit</a>',
            f'/admin/grocery/product/{obj.id}/change/'
        )
    
    def import_csv_view(self, request):
        """Handle CSV import with file upload UI"""
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            update_existing = request.POST.get('update_existing') == 'on'
            
            if not csv_file:
                messages.error(request, 'Please select a CSV file to upload')
                return redirect('.')
            
            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a CSV file')
                return redirect('.')
            
            try:
                # Read and decode CSV file
                data_set = csv_file.read().decode('UTF-8')
                io_string = io.StringIO(data_set)
                reader = csv.DictReader(io_string)
                
                created_count = 0
                updated_count = 0
                error_count = 0
                errors = []
                
                for row_num, row in enumerate(reader, start=2):
                    try:
                        result = self._process_csv_row(row, update_existing)
                        if result == 'created':
                            created_count += 1
                        elif result == 'updated':
                            updated_count += 1
                    except Exception as e:
                        error_count += 1
                        errors.append(f'Row {row_num}: {str(e)}')
                        if error_count <= 10:  # Limit error display
                            messages.warning(request, f'Row {row_num}: {str(e)}')
                
                # Success message
                if created_count > 0 or updated_count > 0:
                    messages.success(
                        request,
                        f'✅ Import completed! Created: {created_count}, Updated: {updated_count}, Errors: {error_count}'
                    )
                else:
                    messages.warning(request, f'No products were imported. Errors: {error_count}')
                
                return redirect('/admin/grocery/product/')
                
            except Exception as e:
                messages.error(request, f'Error processing CSV: {str(e)}')
                return redirect('.')
        
        # GET request - show upload form
        context = {
            'title': 'Import Products from CSV',
            'has_permission': True,
            'site_header': admin.site.site_header,
            'site_title': admin.site.site_title,
        }
        return render(request, 'admin/product_import_csv.html', context)
    
    def _process_csv_row(self, row, update_existing):
        """Process a single CSV row"""
        # Get or create category
        category_name = row.get('category', 'General').strip()
        category, _ = Category.objects.get_or_create(
            name=category_name,
            defaults={'has_barcode': bool(row.get('barcode', '').strip())}
        )
        
        # Prepare product data
        product_data = {
            'name': row['name'].strip(),
            'local_name': row.get('local_name', '').strip(),
            'category': category,
            'brand': row.get('brand', '').strip(),
            'cost_price': Decimal(row.get('cost_price', 0)),
            'mrp': Decimal(row.get('mrp', row.get('selling_price', 0))),
            'selling_price': Decimal(row['selling_price']),
            'unit': row.get('unit', 'PIECE').upper(),
            'minimum_unit': Decimal(row.get('minimum_unit', 1)),
            'current_stock': Decimal(row.get('stock', 0)),
            'low_stock_threshold': Decimal(row.get('low_stock', 10)),
            'reorder_quantity': Decimal(row.get('reorder_qty', 50)),
            'discount_percentage': Decimal(row.get('discount', 0)),
        }
        
        # Handle barcode
        barcode = row.get('barcode', '').strip()
        if barcode:
            product_data['barcode'] = barcode
        
        # Handle SKU
        sku = row.get('sku', '').strip()
        if not sku:
            import hashlib
            sku = f"{category_name[:3]}{row['name'][:3]}{Product.objects.count():04d}".upper()
        product_data['sku'] = sku
        
        # Handle shortcut key
        shortcut = row.get('shortcut', '').strip().upper()
        if shortcut:
            product_data['shortcut_key'] = shortcut
        
        # Check if product exists
        existing_product = None
        if barcode:
            existing_product = Product.objects.filter(barcode=barcode).first()
        if not existing_product and sku:
            existing_product = Product.objects.filter(sku=sku).first()
        
        if existing_product:
            if update_existing:
                for key, value in product_data.items():
                    if key != 'category':
                        setattr(existing_product, key, value)
                existing_product.category = category
                existing_product.save()
                return 'updated'
            else:
                return 'skipped'
        else:
            Product.objects.create(**product_data)
            return 'created'
    
    def daily_report_view(self, request):
        """Generate daily sales report"""
        today = timezone.now().date()
        
        # Get today's sales
        sales = Sale.objects.filter(
            created_at__date=today,
            is_void=False
        )
        
        # Calculate statistics
        stats = sales.aggregate(
            total_sales=Count('id'),
            total_revenue=Sum('total_amount'),
            total_discount=Sum('discount_amount'),
        )
        
        # Get low stock products
        low_stock_products = Product.objects.filter(
            current_stock__lte=F('low_stock_threshold'),
            is_active=True
        ).order_by('current_stock')[:20]
        
        # Get top selling products today
        top_products = SaleItem.objects.filter(
            sale__created_at__date=today,
            sale__is_void=False
        ).values(
            'product__name'
        ).annotate(
            quantity_sold=Sum('quantity'),
            revenue=Sum('total_price')
        ).order_by('-revenue')[:10]
        
        context = {
            'title': f'Daily Report - {today}',
            'date': today,
            'stats': stats,
            'low_stock_products': low_stock_products,
            'top_products': top_products,
            'has_permission': True,
        }
        
        return render(request, 'admin/daily_report.html', context)
    
    def export_to_csv(self, request, queryset):
        """Export products to CSV"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="products.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'SKU', 'Barcode', 'Name', 'Local Name', 'Category', 'Brand',
            'Unit', 'Cost Price', 'MRP', 'Selling Price', 'Discount %',
            'Current Stock', 'Low Stock Threshold', 'Shortcut', 'Is Active'
        ])
        
        for product in queryset:
            writer.writerow([
                product.sku,
                product.barcode or '',
                product.name,
                product.local_name or '',
                product.category.name,
                product.brand or '',
                product.unit,
                str(product.cost_price),
                str(product.mrp),
                str(product.selling_price),
                str(product.discount_percentage),
                str(product.current_stock),
                str(product.low_stock_threshold),
                product.shortcut_key or '',
                'Yes' if product.is_active else 'No',
            ])
        
        return response
    export_to_csv.short_description = "📥 Export selected to CSV"
    
    def apply_bulk_discount(self, request, queryset):
        """Apply bulk discount to selected products"""
        if 'apply' in request.POST:
            discount = Decimal(request.POST.get('discount_percentage', 0))
            count = queryset.update(discount_percentage=discount)
            messages.success(request, f'Applied {discount}% discount to {count} products')
            return redirect('..')
        
        context = {
            'title': 'Apply Bulk Discount',
            'products': queryset,
            'action_name': 'apply_bulk_discount',
        }
        return render(request, 'admin/bulk_discount.html', context)
    apply_bulk_discount.short_description = "💸 Apply bulk discount"
    
    def mark_as_low_stock(self, request, queryset):
        """Mark products that are low on stock"""
        low_stock = queryset.filter(current_stock__lte=F('low_stock_threshold'))
        count = low_stock.count()
        messages.info(request, f'Found {count} products with low stock')
    mark_as_low_stock.short_description = "⚠️ Check low stock items"


# Enhanced Sale Admin
class SaleItemInline(TabularInline):
    model = SaleItem
    extra = 0
    fields = ['product', 'quantity', 'unit_price', 'discount_applied', 'total_price']
    readonly_fields = ['total_price']
    can_delete = False


@admin.register(Sale)
class SaleAdmin(ModelAdmin):
    list_display = [
        'bill_number', 'date_time', 'cashier_name',
        'customer_info', 'amount_display', 'payment_badge', 'actions_display'
    ]
    list_filter = ['payment_method', 'is_void', 'created_at', 'cashier']
    search_fields = ['bill_number', 'customer_name', 'customer_phone']
    readonly_fields = ['bill_number', 'created_at', 'subtotal', 'total_amount']
    date_hierarchy = 'created_at'
    inlines = [SaleItemInline]
    
    fieldsets = (
        ("📋 Bill Information", {
            "fields": (
                'bill_number',
                'created_at',
                'cashier',
            ),
        }),
        ("👤 Customer", {
            "fields": (
                'customer',
                ('customer_name', 'customer_phone'),
            ),
        }),
        ("💰 Financial", {
            "fields": (
                'subtotal',
                ('discount_amount', 'loyalty_discount'),
                'total_amount',
                ('payment_method', 'amount_received', 'change_given'),
            ),
        }),
        ("🎁 Loyalty", {
            "fields": (
                ('points_earned', 'points_redeemed'),
            ),
        }),
        ("❌ Void", {
            "fields": (
                'is_void',
                'void_reason',
            ),
        }),
    )
    
    @display(description="Date & Time", ordering='created_at')
    def date_time(self, obj):
        return format_html(
            '<div style="line-height:1.4"><strong>{}</strong><br><small style="color:#666">{}</small></div>',
            obj.created_at.strftime("%d %b %Y"),
            obj.created_at.strftime("%I:%M %p")
        )
    
    @display(description="Cashier")
    def cashier_name(self, obj):
        return obj.cashier.get_full_name() or obj.cashier.username
    
    @display(description="Customer")
    def customer_info(self, obj):
        if obj.customer:
            return format_html(
                '<div><strong>{}</strong><br><small style="color:#666">{}</small></div>',
                obj.customer.name, obj.customer.phone
            )
        elif obj.customer_name:
            return format_html('<strong>{}</strong>', obj.customer_name)
        return format_html('<span style="color:#94a3b8">Walk-in</span>')
    
    @display(description="Amount", ordering='total_amount')
    def amount_display(self, obj):
        if obj.is_void:
            return format_html('<span style="color:#dc2626;font-weight:bold">VOID</span>')
        amount = float(obj.total_amount)
        return format_html('<span style="font-weight:bold;color:#059669">₹{:,.2f}</span>', amount)
    
    @display(description="Payment")
    def payment_badge(self, obj):
        colors = {
            'CASH': '#10b981',
            'CARD': '#3b82f6',
            'UPI': '#8b5cf6',
            'CREDIT': '#f59e0b',
        }
        color = colors.get(obj.payment_method, '#6b7280')
        return format_html(
            '<span style="background:{};color:white;padding:4px 8px;border-radius:4px;font-size:0.85em">{}</span>',
            color, obj.get_payment_method_display()
        )
    
    @display(description="Actions")
    def actions_display(self, obj):
        if not obj.is_void:
            return format_html(
                '<a href="/receipt/{}/" target="_blank" class="button" style="padding:4px 8px;background:#2563eb;color:white;border-radius:4px;text-decoration:none;font-size:0.85em">Receipt</a>',
                obj.bill_number
            )
        return ''


# Customer Admin
@admin.register(Customer)
class CustomerAdmin(ModelAdmin):
    list_display = ['name', 'phone_display', 'loyalty_badge', 'lifetime_stats', 'last_visit']
    search_fields = ['name', 'phone', 'email']
    list_filter = ['whatsapp_enabled', 'created_at']
    
    @display(description="Phone")
    def phone_display(self, obj):
        return format_html('<span style="font-family:monospace">{}</span>', obj.phone)
    
    @display(description="Loyalty Points")
    def loyalty_badge(self, obj):
        if obj.loyalty_points > 500:
            color = "#059669"
            bg = "#dcfce7"
            tier = "⭐ Gold"
        elif obj.loyalty_points > 200:
            color = "#3b82f6"
            bg = "#dbeafe"
            tier = "🥈 Silver"
        else:
            color = "#f59e0b"
            bg = "#fef3c7"
            tier = "🥉 Bronze"
        
        return format_html(
            '<div style="background:{};color:{};padding:4px 12px;border-radius:4px;text-align:center">'
            '<strong>{}</strong> Points<br><small>{}</small></div>',
            bg, color, obj.loyalty_points, tier
        )
    
    @display(description="Lifetime Value")
    def lifetime_stats(self, obj):
        return format_html(
            '<div style="line-height:1.4">₹{:,.2f}<br><small style="color:#666">{} points earned</small></div>',
            float(obj.lifetime_purchase), obj.lifetime_points
        )
    
    @display(description="Last Visit", ordering='last_purchase')
    def last_visit(self, obj):
        if obj.last_purchase:
            return obj.last_purchase.strftime("%d %b %Y")
        return format_html('<span style="color:#94a3b8">Never</span>')


# Stock Movement Admin
@admin.register(StockMovement)
class StockMovementAdmin(ModelAdmin):
    list_display = ['date_time', 'product', 'movement_badge', 'quantity_change', 'stock_levels', 'reference']
    list_filter = ['movement_type', 'created_at']
    search_fields = ['product__name', 'reference_number']
    date_hierarchy = 'created_at'
    
    @display(description="Date & Time", ordering='created_at')
    def date_time(self, obj):
        return obj.created_at.strftime("%d %b %I:%M %p")
    
    @display(description="Movement Type")
    def movement_badge(self, obj):
        colors = {
            'PURCHASE': '#10b981',
            'SALE': '#3b82f6',
            'RETURN': '#f59e0b',
            'DAMAGE': '#ef4444',
            'ADJUSTMENT': '#8b5cf6',
            'EXPIRED': '#dc2626',
        }
        color = colors.get(obj.movement_type, '#6b7280')
        return format_html(
            '<span style="background:{};color:white;padding:4px 8px;border-radius:4px;font-size:0.85em">{}</span>',
            color, obj.get_movement_type_display()
        )
    
    @display(description="Quantity")
    def quantity_change(self, obj):
        qty = float(obj.quantity)
        if qty > 0:
            return format_html('<span style="color:#059669;font-weight:bold">+{:.1f}</span>', qty)
        return format_html('<span style="color:#dc2626;font-weight:bold">{:.1f}</span>', qty)
    
    @display(description="Stock Levels")
    def stock_levels(self, obj):
        return format_html(
            '<div style="line-height:1.4">{:.1f} → <strong>{:.1f}</strong></div>',
            float(obj.previous_stock), float(obj.new_stock)
        )
    
    @display(description="Reference")
    def reference(self, obj):
        if obj.reference_number:
            return format_html('<code style="background:#f3f4f6;padding:2px 6px;border-radius:4px">{}</code>', obj.reference_number)
        return '-'


# Supplier Admin
@admin.register(Supplier)
class SupplierAdmin(ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'email']
    search_fields = ['name', 'contact_person', 'phone']


# Purchase Order Admin
class PurchaseOrderItemInline(TabularInline):
    model = PurchaseOrderItem
    extra = 1
    fields = ['product', 'quantity_ordered', 'quantity_received', 'unit_price', 'total_price']
    readonly_fields = ['total_price']


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(ModelAdmin):
    list_display = ['order_number', 'supplier', 'order_date', 'status_badge', 'total_display']
    list_filter = ['status', 'order_date']
    search_fields = ['order_number']
    date_hierarchy = 'order_date'
    inlines = [PurchaseOrderItemInline]
    
    @display(description="Status")
    def status_badge(self, obj):
        colors = {
            'DRAFT': '#94a3b8',
            'ORDERED': '#3b82f6',
            'RECEIVED': '#10b981',
            'PARTIAL': '#f59e0b',
            'CANCELLED': '#ef4444',
        }
        color = colors.get(obj.status, '#6b7280')
        return format_html(
            '<span style="background:{};color:white;padding:4px 8px;border-radius:4px;font-size:0.85em">{}</span>',
            color, obj.get_status_display()
        )
    
    @display(description="Total", ordering='total_amount')
    def total_display(self, obj):
        return format_html('<span style="font-weight:bold">₹{:,.2f}</span>', float(obj.total_amount))


# Hide QuickSale from admin index
@admin.register(QuickSale)
class QuickSaleAdmin(ModelAdmin):
    def has_module_permission(self, request):
        return False


# Reorder Rule Admin
@admin.register(ReorderRule)
class ReorderRuleAdmin(ModelAdmin):
    list_display = ['product', 'daily_average', 'reorder_point', 'suggested_quantity', 'auto_reorder']
    list_filter = ['auto_reorder']
    search_fields = ['product__name']
    
    @display(description="Daily Average Sale")
    def daily_average(self, obj):
        return f"{obj.daily_average_sale:.2f} units/day"
    
    @display(description="Reorder Point")
    def reorder_point(self, obj):
        point = obj.calculate_reorder_point()
        return f"{point:.0f} units"
    
    @display(description="Suggested Quantity")
    def suggested_quantity(self, obj):
        qty = obj.calculate_reorder_quantity()
        return f"{qty:.0f} units"


# Customize admin site headers
admin.site.site_header = "🛒 Grocery POS System"
admin.site.site_title = "Grocery Admin"
admin.site.index_title = "Store Management Dashboard"