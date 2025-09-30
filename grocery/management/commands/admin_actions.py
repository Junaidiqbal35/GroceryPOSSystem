from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import HttpResponse
from django.template.response import TemplateResponse
import csv

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'local_name', 'category', 'barcode_display',
        'stock_status', 'selling_price_display', 'discount_display',
        'profit_margin_display', 'quick_actions'
    ]
    
    list_filter = ['category', 'unit', 'is_active', StockStatusFilter]
    search_fields = ['name', 'local_name', 'barcode', 'sku', 'shortcut_key']
    
    actions = [
        'apply_bulk_discount',
        'update_stock_levels',
        'export_to_csv',
        'generate_reorder_report',
        'mark_as_expired'
    ]
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-csv/', self.import_csv, name='grocery_pos_product_import'),
            path('stock-report/', self.stock_report, name='grocery_pos_stock_report'),
        ]
        return custom_urls + urls
    
    def discount_display(self, obj):
        if obj.discount_percentage:
            return format_html(
                '<span style="color:red;font-weight:bold">-{}%</span>',
                obj.discount_percentage
            )
        return '-'
    discount_display.short_description = 'Discount'
    
    # Bulk Actions
    def apply_bulk_discount(self, request, queryset):
        """Apply discount to selected products"""
        if 'apply' in request.POST:
            discount = Decimal(request.POST.get('discount_percentage', 0))
            queryset.update(discount_percentage=discount)
            messages.success(request, f'Applied {discount}% discount to {queryset.count()} products')
            return redirect('.')
        
        return render(request, 'admin/apply_discount.html', {
            'products': queryset,
            'action': 'apply_bulk_discount'
        })
    apply_bulk_discount.short_description = "💸 Apply bulk discount"
    
    def update_stock_levels(self, request, queryset):
        """Bulk update stock levels"""
        if 'update' in request.POST:
            for product in queryset:
                new_stock = request.POST.get(f'stock_{product.id}')
                if new_stock:
                    old_stock = product.current_stock
                    product.current_stock = Decimal(new_stock)
                    product.save()
                    
                    # Create stock movement record
                    StockMovement.objects.create(
                        product=product,
                        movement_type='ADJUSTMENT',
                        quantity=Decimal(new_stock) - old_stock,
                        previous_stock=old_stock,
                        new_stock=Decimal(new_stock),
                        notes='Bulk stock update',
                        created_by=request.user
                    )
            
            messages.success(request, f'Updated stock for {queryset.count()} products')
            return redirect('.')
        
        return render(request, 'admin/update_stock.html', {
            'products': queryset
        })
    update_stock_levels.short_description = "📦 Update stock levels"
    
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
        low_stock_products = queryset.filter(
            current_stock__lte=models.F('low_stock_threshold')
        )
        
        return TemplateResponse(request, 'admin/reorder_report.html', {
            'products': low_stock_products,
            'total_reorder_cost': sum(
                p.cost_price * p.reorder_quantity for p in low_stock_products
            )
        })
    generate_reorder_report.short_description = "📋 Generate reorder report"
    
    def import_csv(self, request):
        """Custom view for CSV import"""
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            if csv_file:
                # Save file temporarily
                import tempfile
                import os
                
                with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as tmp:
                    for chunk in csv_file.chunks():
                        tmp.write(chunk)
                    tmp_path = tmp.name
                
                # Run import command
                from django.core.management import call_command
                try:
                    call_command(
                        'bulk_import_products',
                        file=tmp_path,
                        update=request.POST.get('update_existing') == 'on'
                    )
                    messages.success(request, 'Products imported successfully!')
                except Exception as e:
                    messages.error(request, f'Import failed: {str(e)}')
                finally:
                    os.unlink(tmp_path)
                
                return redirect('..')
        
        return render(request, 'admin/import_csv.html')