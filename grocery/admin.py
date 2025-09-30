# grocery/admin.py
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.db.models import Sum, Count, F
from django.utils import timezone
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.admin import SimpleListFilter
from django.http import HttpResponse
import csv
from decimal import Decimal
from .models import Category, Product, Sale, SaleItem, QuickSale, Supplier, StockMovement, PurchaseOrder, PurchaseOrderItem

# Custom Filters
class StockStatusFilter(SimpleListFilter):
    title = 'Stock Status'
    parameter_name = 'stock_status'
    
    def lookups(self, request, model_admin):
        return (
            ('low', '⚠️ Low Stock'),
            ('out', '❌ Out of Stock'),
            ('ok', '✅ In Stock'),
        )
    
    def queryset(self, request, queryset):
        if self.value() == 'low':
            return queryset.filter(
                current_stock__lte=F('low_stock_threshold'),
                current_stock__gt=0
            )
        elif self.value() == 'out':
            return queryset.filter(current_stock=0)
        elif self.value() == 'ok':
            return queryset.filter(current_stock__gt=F('low_stock_threshold'))


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'has_barcode', 'product_count', 'description']
    list_filter = ['has_barcode']
    search_fields = ['name']
    
    def product_count(self, obj):
        count = obj.product_set.count()
        return format_html(
            '<span style="font-weight:bold">{}</span> products',
            count
        )
    product_count.short_description = 'Products'


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'email']
    search_fields = ['name', 'contact_person', 'phone', 'email']


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'local_name', 'category', 'barcode_display',
        'stock_status', 'selling_price_display', 'discount_display',
        'profit_margin_display', 'quick_actions'
    ]
    
    list_filter = [
        StockStatusFilter,
        'category',
        'unit',
        'is_active'
    ]
    
    search_fields = ['name', 'local_name', 'barcode', 'sku', 'shortcut_key']
    readonly_fields = ['profit_margin', 'effective_price', 'created_at', 'updated_at']
    
    fieldsets = (
        ('📦 Product Information', {
            'fields': ('name', 'local_name', 'category', 'brand', 'is_active')
        }),
        ('🏷️ Identification', {
            'fields': ('barcode', 'sku', 'shortcut_key'),
            'description': 'Leave barcode empty for loose items. Use shortcut for quick entry.'
        }),
        ('💰 Pricing', {
            'fields': (
                'cost_price', 'mrp', 'selling_price', 'effective_price',
                'profit_margin', 'discount_percentage',
                ('bulk_discount_quantity', 'bulk_discount_percentage')
            )
        }),
        ('📊 Stock & Units', {
            'fields': (
                'unit', 'minimum_unit', 'current_stock',
                'low_stock_threshold', 'reorder_quantity',
                'last_restocked', 'expiry_date'
            )
        }),
        ('📅 Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def barcode_display(self, obj):
        if obj.barcode:
            return format_html(
                '<span style="font-family:monospace">📊 {}</span>',
                obj.barcode
            )
        elif obj.shortcut_key:
            return format_html(
                '<span style="color:blue">⌨️ {}</span>',
                obj.shortcut_key
            )
        return format_html('<span style="color:gray">No barcode</span>')
    barcode_display.short_description = 'Barcode/Shortcut'
    
    def stock_status(self, obj):
        if obj.current_stock == 0:
            return format_html(
                '<span style="color:red;font-weight:bold">❌ OUT</span>'
            )
        elif obj.is_low_stock:
            return format_html(
                '<span style="color:orange;font-weight:bold">⚠️ {:.1f}</span>',
                obj.current_stock
            )
        return format_html(
            '<span style="color:green;font-weight:bold">✅ {:.1f}</span>',
            obj.current_stock
        )
    stock_status.short_description = 'Stock'
    
    def selling_price_display(self, obj):
        if obj.discount_percentage > 0:
            return format_html(
                '<s style="color:gray">₹{:.2f}</s> <strong>₹{:.2f}</strong>/{}',
                obj.selling_price,
                obj.effective_price,
                obj.get_unit_display()
            )
        return format_html(
            '<strong>₹{:.2f}</strong>/{}',
            obj.selling_price,
            obj.get_unit_display()
        )
    selling_price_display.short_description = 'Price'
    
    def discount_display(self, obj):
        if obj.discount_percentage:
            return format_html(
                '<span style="color:red;font-weight:bold">-{}%</span>',
                obj.discount_percentage
            )
        return '-'
    discount_display.short_description = 'Discount'
    
    def profit_margin_display(self, obj):
        margin = obj.profit_margin
        color = 'green' if margin > 20 else 'orange' if margin > 10 else 'red'
        return format_html(
            '<span style="color:{}">{:.1f}%</span>',
            color, margin
        )
    profit_margin_display.short_description = 'Margin'
    
    def quick_actions(self, obj):
        return format_html(
            '<a class="button" href="/admin/grocery/product/{}/change/" '
            'style="padding:5px 10px;background:#28a745;color:white;'
            'text-decoration:none;border-radius:4px;">Edit</a>',
            obj.id
        )
    quick_actions.short_description = 'Actions'
    
    # Admin actions
    actions = [
        'apply_bulk_discount',
        'remove_discount',
        'update_stock_levels',
        'export_to_csv',
        'generate_reorder_report'
    ]
    
    def apply_bulk_discount(self, request, queryset):
        """Apply discount to selected products"""
        selected = queryset.count()
        # For simplicity, applying a 10% discount
        queryset.update(discount_percentage=10)
        messages.success(request, f'Applied 10% discount to {selected} products')
    apply_bulk_discount.short_description = "💸 Apply 10% discount"
    
    def remove_discount(self, request, queryset):
        """Remove discount from selected products"""
        selected = queryset.count()
        queryset.update(discount_percentage=0)
        messages.success(request, f'Removed discount from {selected} products')
    remove_discount.short_description = "❌ Remove discount"
    
    def export_to_csv(self, request, queryset):
        """Export selected products to CSV"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="products.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'SKU', 'Barcode', 'Name', 'Local Name', 'Category',
            'Brand', 'Unit', 'Cost Price', 'MRP', 'Selling Price',
            'Discount %', 'Current Stock', 'Low Stock', 'Shortcut'
        ])
        
        for product in queryset:
            writer.writerow([
                product.sku,
                product.barcode or '',
                product.name,
                product.local_name,
                product.category.name,
                product.brand,
                product.unit,
                product.cost_price,
                product.mrp,
                product.selling_price,
                product.discount_percentage,
                product.current_stock,
                product.low_stock_threshold,
                product.shortcut_key or ''
            ])
        
        return response
    export_to_csv.short_description = "📥 Export to CSV"
    
    def generate_reorder_report(self, request, queryset):
        """Generate reorder report for low stock items"""
        low_stock = queryset.filter(current_stock__lte=F('low_stock_threshold'))
        messages.info(request, f'Found {low_stock.count()} products with low stock')
    generate_reorder_report.short_description = "📋 Check low stock"


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = [
        'bill_number', 'created_at', 'cashier',
        'customer_name', 'total_amount_display',
        'payment_method', 'status'
    ]
    list_filter = ['payment_method', 'is_void', 'created_at', 'cashier']
    search_fields = ['bill_number', 'customer_name', 'customer_phone']
    readonly_fields = ['bill_number', 'created_at']
    date_hierarchy = 'created_at'
    
    def total_amount_display(self, obj):
        return format_html(
            '<strong style="color:green">₹{:.2f}</strong>',
            obj.total_amount
        )
    total_amount_display.short_description = 'Total'
    
    def status(self, obj):
        if obj.is_void:
            return format_html('<span style="color:red">❌ VOID</span>')
        return format_html('<span style="color:green">✅ Valid</span>')
    status.short_description = 'Status'
    
    # Inline for sale items
    class SaleItemInline(admin.TabularInline):
        model = SaleItem
        extra = 0
        readonly_fields = ['total_price']
        fields = ['product', 'quantity', 'unit_price', 'discount_applied', 'total_price']
    
    inlines = [SaleItemInline]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = [
        'created_at', 'product', 'movement_type',
        'quantity_display', 'stock_change_display',
        'created_by'
    ]
    list_filter = ['movement_type', 'created_at']
    search_fields = ['product__name', 'reference_number', 'notes']
    readonly_fields = ['created_at', 'created_by']
    date_hierarchy = 'created_at'
    
    def quantity_display(self, obj):
        if obj.quantity > 0:
            return format_html(
                '<span style="color:green">+{}</span>',
                obj.quantity
            )
        return format_html(
            '<span style="color:red">{}</span>',
            obj.quantity
        )
    quantity_display.short_description = 'Quantity'
    
    def stock_change_display(self, obj):
        return format_html(
            '{} → <strong>{}</strong>',
            obj.previous_stock,
            obj.new_stock
        )
    stock_change_display.short_description = 'Stock Change'


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = [
        'order_number', 'supplier', 'order_date',
        'status', 'total_amount_display', 'created_by'
    ]
    list_filter = ['status', 'order_date']
    search_fields = ['order_number', 'supplier__name']
    readonly_fields = ['order_number', 'created_at', 'created_by']
    date_hierarchy = 'order_date'
    
    def total_amount_display(self, obj):
        return format_html(
            '<strong>₹{:.2f}</strong>',
            obj.total_amount
        )
    total_amount_display.short_description = 'Total'
    
    class PurchaseOrderItemInline(admin.TabularInline):
        model = PurchaseOrderItem
        extra = 1
        fields = [
            'product', 'quantity_ordered', 'quantity_received',
            'unit_price', 'total_price'
        ]
        readonly_fields = ['total_price']
    
    inlines = [PurchaseOrderItemInline]
    
    def save_model(self, request, obj, form, change):
        if not change:  # If creating new object
            obj.created_by = request.user
            if not obj.order_number:
                # Generate order number
                today = timezone.now().strftime('%Y%m%d')
                last_order = PurchaseOrder.objects.filter(
                    order_number__startswith=f'PO-{today}'
                ).order_by('-order_number').first()
                
                if last_order:
                    last_number = int(last_order.order_number.split('-')[-1])
                    new_number = last_number + 1
                else:
                    new_number = 1
                
                obj.order_number = f"PO-{today}-{new_number:04d}"
        super().save_model(request, obj, form, change)


@admin.register(QuickSale)
class QuickSaleAdmin(admin.ModelAdmin):
    """Special admin for POS terminal interface"""
    list_display = ['created_at', 'cashier']
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False


# Customize admin site header and title
admin.site.site_header = "🛒 Grocery Store Management"
admin.site.site_title = "Grocery POS Admin"
admin.site.index_title = "Store Dashboard"