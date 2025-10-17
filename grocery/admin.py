# grocery/admin.py - FIXED VERSION
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.models import User, Group
from django.utils.html import format_html
from django.db.models import Sum, Count, F
from django.utils import timezone
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import HttpResponse
from decimal import Decimal
import csv

# Import Unfold components - only what's available
from unfold.admin import ModelAdmin, TabularInline, StackedInline
from unfold.decorators import display

# Import your models
from .models import (
    Category, Product, Sale, SaleItem, 
    Supplier, StockMovement, PurchaseOrder, PurchaseOrderItem,
    QuickSale
)

# Try to import Customer if it exists
try:
    from .models import Customer
    CUSTOMER_MODEL_EXISTS = True
except ImportError:
    CUSTOMER_MODEL_EXISTS = False

# Try to import ReorderRule if it exists  
try:
    from .models import ReorderRule
    REORDER_MODEL_EXISTS = True
except ImportError:
    REORDER_MODEL_EXISTS = False

# Unregister default User and Group to re-register with Unfold
admin.site.unregister(User)
admin.site.unregister(Group)

# Re-register User and Group with Unfold
@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    pass  # Use default configuration

@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass  # Use default configuration

# Category Admin
@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ['name', 'has_barcode', 'display_product_count', 'created_at']
    list_filter = ['has_barcode', 'created_at']
    search_fields = ['name', 'description']
    ordering = ['name']
    
    @display(description="Products")
    def display_product_count(self, obj):
        count = obj.product_set.count()
        return f"{count} products"

# Product Admin
@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = [
        'display_name', 'category', 'display_barcode',
        'display_stock', 'display_price', 'display_margin'
    ]
    
    list_filter = ['category', 'is_active', 'unit']
    search_fields = ['name', 'local_name', 'barcode', 'sku', 'shortcut_key']
    list_display_links = ['display_name']
    
    fieldsets = (
        ("Product Information", {
            "fields": (
                ('name', 'local_name'),
                ('category', 'brand'),
                'is_active'
            ),
        }),
        ("Identification", {
            "fields": (
                ('barcode', 'sku'),
                'shortcut_key',
            ),
        }),
        ("Pricing", {
            "fields": (
                ('cost_price', 'mrp'),
                ('selling_price', 'discount_percentage'),
            ),
        }),
        ("Stock Management", {
            "fields": (
                ('unit', 'minimum_unit'),
                ('current_stock', 'low_stock_threshold'),
                'reorder_quantity',
            ),
        }),
        ("Additional Info", {
            "fields": (
                'last_restocked',
                'expiry_date',
            ),
            "classes": ["collapse"],
        }),
    )
    
    actions = ['apply_discount', 'remove_discount', 'export_to_csv']
    
    @display(description="Product")
    def display_name(self, obj):
        if obj.local_name:
            return format_html(
                '<strong>{}</strong><br><small style="color:#6b7280">{}</small>',
                obj.name, obj.local_name
            )
        return obj.name
    
    @display(description="Barcode/SKU")
    def display_barcode(self, obj):
        if obj.barcode:
            return format_html(
                '<code style="background:#f3f4f6;padding:2px 6px;border-radius:4px">{}</code>',
                obj.barcode
            )
        elif obj.shortcut_key:
            return format_html(
                '<span style="background:#dbeafe;color:#1e40af;padding:2px 6px;border-radius:4px">⌨️ {}</span>',
                obj.shortcut_key
            )
        return f"SKU: {obj.sku}"
    
    @display(description="Stock")
    def display_stock(self, obj):
        if obj.current_stock == 0:
            return format_html(
                '<span style="color:red;font-weight:bold">OUT OF STOCK</span>'
            )
        elif obj.current_stock <= obj.low_stock_threshold:
            return format_html(
                '<span style="color:orange;font-weight:bold">⚠️ {:.1f} {}</span>',
                obj.current_stock, obj.get_unit_display()
            )
        else:
            return format_html(
                '<span style="color:green;font-weight:bold">✅ {:.1f} {}</span>',
                obj.current_stock, obj.get_unit_display()
            )
    
    @display(description="Price")
    def display_price(self, obj):
        if hasattr(obj, 'discount_percentage') and obj.discount_percentage > 0:
            return format_html(
                '<s style="color:#9ca3af">₹{}</s> <strong style="color:#059669">₹{:.2f}</strong><br>'
                '<small style="color:#ef4444">-{}%</small>',
                obj.selling_price, 
                float(obj.selling_price) * (1 - float(obj.discount_percentage)/100),
                obj.discount_percentage
            )
        return format_html('<strong>₹{}</strong>', obj.selling_price)
    
    @display(description="Margin %")
    def display_margin(self, obj):
        margin = obj.profit_margin
        if margin < 10:
            color = "red"
        elif margin < 20:
            color = "orange"
        else:
            color = "green"
        return format_html(
            '<span style="color:{};font-weight:bold">{:.1f}%</span>',
            color, margin
        )
    
    def apply_discount(self, request, queryset):
        """Apply 10% discount to selected products"""
        if hasattr(Product, 'discount_percentage'):
            updated = queryset.update(discount_percentage=10)
            messages.success(request, f"Applied 10% discount to {updated} products")
        else:
            messages.warning(request, "Discount field not available in Product model")
    apply_discount.short_description = "Apply 10% discount"
    
    def remove_discount(self, request, queryset):
        """Remove discount from selected products"""
        if hasattr(Product, 'discount_percentage'):
            updated = queryset.update(discount_percentage=0)
            messages.success(request, f"Removed discount from {updated} products")
        else:
            messages.warning(request, "Discount field not available in Product model")
    remove_discount.short_description = "Remove discount"
    
    def export_to_csv(self, request, queryset):
        """Export selected products to CSV"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="products.csv"'
        
        writer = csv.writer(response)
        # Write header
        header = ['SKU', 'Barcode', 'Name', 'Local Name', 'Category', 'Brand', 
                  'Unit', 'Cost Price', 'Selling Price', 'Current Stock', 'Low Stock']
        
        # Add discount if field exists
        if hasattr(Product, 'discount_percentage'):
            header.append('Discount %')
        
        writer.writerow(header)
        
        # Write data
        for product in queryset:
            row = [
                product.sku,
                product.barcode or '',
                product.name,
                product.local_name or '',
                product.category.name,
                product.brand or '',
                product.unit,
                product.cost_price,
                product.selling_price,
                product.current_stock,
                product.low_stock_threshold,
            ]
            
            if hasattr(product, 'discount_percentage'):
                row.append(product.discount_percentage)
            
            writer.writerow(row)
        
        return response
    export_to_csv.short_description = "Export to CSV"

# Sale Admin with inline items
class SaleItemInline(TabularInline):
    model = SaleItem
    extra = 0
    fields = ['product', 'quantity', 'unit_price', 'total_price']
    readonly_fields = ['total_price']
    
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Sale)
class SaleAdmin(ModelAdmin):
    list_display = [
        'bill_number', 'display_datetime', 'cashier',
        'customer_info', 'display_amount', 'payment_method'
    ]
    
    list_filter = ['payment_method', 'is_void', 'created_at']
    search_fields = ['bill_number', 'customer_name', 'customer_phone']
    readonly_fields = ['bill_number', 'created_at']
    date_hierarchy = 'created_at'
    inlines = [SaleItemInline]
    
    @display(description="Date & Time")
    def display_datetime(self, obj):
        return format_html(
            '{}<br><small style="color:#6b7280">{}</small>',
            obj.created_at.strftime("%d %b %Y"),
            obj.created_at.strftime("%I:%M %p")
        )
    
    @display(description="Customer")
    def customer_info(self, obj):
        if obj.customer_name:
            return format_html(
                '{}<br><small style="color:#6b7280">{}</small>',
                obj.customer_name,
                obj.customer_phone or "No phone"
            )
        return "Walk-in Customer"
    
    @display(description="Amount")
    def display_amount(self, obj):
        if obj.is_void:
            return format_html(
                '<span style="color:red;font-weight:bold">VOID</span>'
            )
        return format_html(
            '<strong style="color:green">₹{:,.2f}</strong>',
            obj.total_amount
        )

# Stock Movement Admin
@admin.register(StockMovement)
class StockMovementAdmin(ModelAdmin):
    list_display = [
        'display_date', 'product', 'movement_type',
        'display_quantity', 'display_stock_change', 'created_by'
    ]
    
    list_filter = ['movement_type', 'created_at']
    search_fields = ['product__name', 'reference_number', 'notes']
    readonly_fields = ['created_at', 'created_by']
    date_hierarchy = 'created_at'
    
    @display(description="Date")
    def display_date(self, obj):
        return obj.created_at.strftime("%d %b %I:%M %p")
    
    @display(description="Quantity")
    def display_quantity(self, obj):
        if obj.quantity > 0:
            return format_html(
                '<span style="color:green;font-weight:bold">+{}</span>',
                obj.quantity
            )
        return format_html(
            '<span style="color:red;font-weight:bold">{}</span>',
            obj.quantity
        )
    
    @display(description="Stock Change")
    def display_stock_change(self, obj):
        return format_html(
            '{} → <strong>{}</strong>',
            obj.previous_stock, obj.new_stock
        )

# Supplier Admin
@admin.register(Supplier)
class SupplierAdmin(ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'email']
    search_fields = ['name', 'contact_person', 'phone', 'email']

# Purchase Order Admin
class PurchaseOrderItemInline(TabularInline):
    model = PurchaseOrderItem
    extra = 1
    fields = ['product', 'quantity_ordered', 'quantity_received', 'unit_price', 'total_price']
    readonly_fields = ['total_price']

@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(ModelAdmin):
    list_display = [
        'order_number', 'display_supplier', 'order_date',
        'status', 'display_total', 'created_by'
    ]
    
    list_filter = ['status', 'order_date']
    search_fields = ['order_number']
    readonly_fields = ['order_number', 'created_at', 'created_by']
    date_hierarchy = 'order_date'
    inlines = [PurchaseOrderItemInline]
    
    @display(description="Supplier")
    def display_supplier(self, obj):
        if obj.supplier:
            return obj.supplier.name
        return "No supplier"
    
    @display(description="Total")
    def display_total(self, obj):
        return format_html('<strong>₹{:,.2f}</strong>', obj.total_amount)
    
    def save_model(self, request, obj, form, change):
        if not change:  # If creating new object
            obj.created_by = request.user
            if not obj.order_number:
                # Generate order number
                today = timezone.now().strftime('%Y%m%d')
                last_order = PurchaseOrder.objects.filter(
                    order_number__startswith=f'PO-{today}'
                ).order_by('-order_number').first()
                
                if last_order and '-' in last_order.order_number:
                    try:
                        last_number = int(last_order.order_number.split('-')[-1])
                        new_number = last_number + 1
                    except ValueError:
                        new_number = 1
                else:
                    new_number = 1
                
                obj.order_number = f"PO-{today}-{new_number:04d}"
        super().save_model(request, obj, form, change)

# Register QuickSale (hidden from index)
@admin.register(QuickSale)
class QuickSaleAdmin(ModelAdmin):
    def has_module_permission(self, request):
        return False  # Hide from admin index

# Register Customer if it exists
if CUSTOMER_MODEL_EXISTS:
    from .models import Customer
    
    @admin.register(Customer)
    class CustomerAdmin(ModelAdmin):
        list_display = ['name', 'phone', 'display_points', 'last_purchase']
        search_fields = ['name', 'phone', 'email']
        list_filter = ['created_at', 'last_purchase']
        
        @display(description="Loyalty Points")
        def display_points(self, obj):
            return f"{obj.loyalty_points} pts"

# Register ReorderRule if it exists
if REORDER_MODEL_EXISTS:
    from .models import ReorderRule
    
    @admin.register(ReorderRule)
    class ReorderRuleAdmin(ModelAdmin):
        list_display = ['product', 'daily_average_sale', 'display_reorder_point']
        list_filter = ['auto_reorder']
        search_fields = ['product__name']
        
        @display(description="Reorder Point")
        def display_reorder_point(self, obj):
            return f"{obj.calculate_reorder_point():.1f}"

# Customize admin site
admin.site.site_header = "🛒 Grocery Store Management"
admin.site.site_title = "Grocery POS Admin"
admin.site.index_title = "Store Dashboard"