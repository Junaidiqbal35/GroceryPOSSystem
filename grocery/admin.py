from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.models import User, Group
from django.utils.html import format_html
from django.db.models import Sum, Count, F
from django.utils import timezone
from django.shortcuts import redirect
from django.contrib import messages
from django.http import HttpResponse
from decimal import Decimal
import csv

# Import only basic Unfold components
try:
    from unfold.admin import ModelAdmin, TabularInline
except ImportError:
    # Fallback to regular Django admin if Unfold not installed
    from django.contrib.admin import ModelAdmin, TabularInline

# Import your models
from .models import (
    Category, Product, Sale, SaleItem,
    Supplier, StockMovement, PurchaseOrder, PurchaseOrderItem,
    QuickSale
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


# Simple Category Admin
@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ['name', 'has_barcode', 'get_product_count', 'created_at']
    list_filter = ['has_barcode', 'created_at']
    search_fields = ['name', 'description']
    ordering = ['name']

    def get_product_count(self, obj):
        count = obj.product_set.count()
        return f"{count} products"

    get_product_count.short_description = "Products"


# Fixed Product Admin
@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = [
        'name_display', 'category', 'barcode_display',
        'stock_display', 'price_display', 'margin_display'
    ]

    list_filter = ['category', 'is_active', 'unit']
    search_fields = ['name', 'local_name', 'barcode', 'sku', 'shortcut_key']
    list_display_links = ['name_display']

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
                'selling_price',
            ),
        }),
        ("Stock Management", {
            "fields": (
                ('unit', 'minimum_unit'),
                ('current_stock', 'low_stock_threshold'),
                'reorder_quantity',
            ),
        }),
    )

    actions = ['export_to_csv']

    def name_display(self, obj):
        if obj.local_name:
            return format_html(
                '{}<br><small style="color:#666">{}</small>',
                obj.name, obj.local_name
            )
        return obj.name

    name_display.short_description = "Product"
    name_display.admin_order_field = 'name'

    def barcode_display(self, obj):
        if obj.barcode:
            return obj.barcode
        elif obj.shortcut_key:
            return f"KEY: {obj.shortcut_key}"
        return f"SKU: {obj.sku}"

    barcode_display.short_description = "Code"

    def stock_display(self, obj):
        # Convert Decimal to float for display
        stock_value = float(obj.current_stock)
        threshold_value = float(obj.low_stock_threshold)
        unit_display = obj.get_unit_display()

        if stock_value == 0:
            return format_html(
                '<span style="color:red;font-weight:bold">OUT OF STOCK</span>'
            )
        elif stock_value <= threshold_value:
            return format_html(
                '<span style="color:orange;font-weight:bold">{} {}</span>',
                f"{stock_value:.1f}", unit_display
            )
        else:
            return format_html(
                '<span style="color:green">{} {}</span>',
                f"{stock_value:.1f}", unit_display
            )

    stock_display.short_description = "Stock"

    def price_display(self, obj):
        # Convert Decimal to string explicitly
        price = float(obj.selling_price)
        return f"₹{price:.2f}"

    price_display.short_description = "Price"
    price_display.admin_order_field = 'selling_price'

    def margin_display(self, obj):
        """Display profit margin with color coding"""
        try:
            # Use the model's profit_margin property which already returns float
            margin_value = obj.profit_margin

            if margin_value == 0:
                return "-"

            # Determine color based on margin
            if margin_value > 20:
                color = "green"
            elif margin_value > 10:
                color = "orange"
            else:
                color = "red"

            # Format the display string
            margin_str = f"{margin_value:.1f}%"

            return format_html(
                '<span style="color:{}">{}</span>',
                color, margin_str
            )
        except Exception as e:
            # Log the error for debugging
            print(f"Error in margin_display: {e}")
            return "-"

    margin_display.short_description = "Margin"

    def export_to_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="products.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'SKU', 'Barcode', 'Name', 'Local Name', 'Category',
            'Unit', 'Cost Price', 'Selling Price', 'Current Stock'
        ])

        for product in queryset:
            writer.writerow([
                product.sku,
                product.barcode or '',
                product.name,
                product.local_name or '',
                product.category.name,
                product.unit,
                str(product.cost_price),
                str(product.selling_price),
                str(product.current_stock),
            ])

        return response

    export_to_csv.short_description = "Export to CSV"


# Simple Sale Admin
class SaleItemInline(TabularInline):
    model = SaleItem
    extra = 0
    fields = ['product', 'quantity', 'unit_price', 'total_price']
    readonly_fields = ['total_price']
    can_delete = False


@admin.register(Sale)
class SaleAdmin(ModelAdmin):
    list_display = [
        'bill_number', 'date_display', 'cashier',
        'customer_display', 'amount_display', 'payment_method'
    ]

    list_filter = ['payment_method', 'is_void', 'created_at']
    search_fields = ['bill_number', 'customer_name', 'customer_phone']
    readonly_fields = ['bill_number', 'created_at']
    date_hierarchy = 'created_at'
    inlines = [SaleItemInline]

    def date_display(self, obj):
        return obj.created_at.strftime("%d %b %Y %I:%M %p")

    date_display.short_description = "Date & Time"
    date_display.admin_order_field = 'created_at'

    def customer_display(self, obj):
        if obj.customer_name:
            return f"{obj.customer_name}"
        return "Walk-in"

    customer_display.short_description = "Customer"

    def amount_display(self, obj):
        if obj.is_void:
            return "VOID"
        amount = float(obj.total_amount)
        return f"₹{amount:.2f}"

    amount_display.short_description = "Amount"
    amount_display.admin_order_field = 'total_amount'


# Simple Stock Movement Admin
@admin.register(StockMovement)
class StockMovementAdmin(ModelAdmin):
    list_display = [
        'date_display', 'product', 'movement_type',
        'quantity_display', 'stock_change', 'created_by'
    ]

    list_filter = ['movement_type', 'created_at']
    search_fields = ['product__name', 'reference_number']
    readonly_fields = ['created_at', 'created_by']
    date_hierarchy = 'created_at'

    def date_display(self, obj):
        return obj.created_at.strftime("%d %b %I:%M %p")

    date_display.short_description = "Date"
    date_display.admin_order_field = 'created_at'

    def quantity_display(self, obj):
        qty = float(obj.quantity)
        if qty > 0:
            return f"+{qty}"
        return str(qty)

    quantity_display.short_description = "Quantity"

    def stock_change(self, obj):
        prev = float(obj.previous_stock)
        new = float(obj.new_stock)
        return f"{prev:.1f} → {new:.1f}"

    stock_change.short_description = "Stock Change"


# Simple Supplier Admin
@admin.register(Supplier)
class SupplierAdmin(ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'email']
    search_fields = ['name', 'contact_person', 'phone']


# Simple Purchase Order Admin
class PurchaseOrderItemInline(TabularInline):
    model = PurchaseOrderItem
    extra = 1
    fields = ['product', 'quantity_ordered', 'quantity_received', 'unit_price']


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(ModelAdmin):
    list_display = [
        'order_number', 'supplier_display', 'order_date',
        'status', 'total_display', 'created_by'
    ]

    list_filter = ['status', 'order_date']
    search_fields = ['order_number']
    readonly_fields = ['order_number', 'created_at', 'created_by']
    date_hierarchy = 'order_date'
    inlines = [PurchaseOrderItemInline]

    def supplier_display(self, obj):
        if obj.supplier:
            return obj.supplier.name
        return "-"

    supplier_display.short_description = "Supplier"

    def total_display(self, obj):
        total = float(obj.total_amount)
        return f"₹{total:.2f}"

    total_display.short_description = "Total"
    total_display.admin_order_field = 'total_amount'

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
            if not obj.order_number:
                today = timezone.now().strftime('%Y%m%d')
                last_order = PurchaseOrder.objects.filter(
                    order_number__startswith=f'PO-{today}'
                ).order_by('-order_number').first()

                if last_order:
                    try:
                        parts = last_order.order_number.split('-')
                        if len(parts) >= 3:
                            last_number = int(parts[-1])
                            new_number = last_number + 1
                        else:
                            new_number = 1
                    except (ValueError, IndexError):
                        new_number = 1
                else:
                    new_number = 1

                obj.order_number = f"PO-{today}-{new_number:04d}"
        super().save_model(request, obj, form, change)


# Hide QuickSale from admin index
@admin.register(QuickSale)
class QuickSaleAdmin(ModelAdmin):
    def has_module_permission(self, request):
        return False


# Customize admin site headers
admin.site.site_header = "🛒 Grocery Store Management"
admin.site.site_title = "Grocery POS Admin"
admin.site.index_title = "Store Dashboard"