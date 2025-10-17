from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction, models
from django.db.models import Sum, Count, F
from django.utils import timezone
from decimal import Decimal
from datetime import datetime, timedelta
import json
import calendar
import logging

# Import your models
from .models import Product, Sale, SaleItem, Category, StockMovement

logger = logging.getLogger(__name__)

@login_required
def pos_terminal(request):
    """Main POS terminal interface"""
    products = Product.objects.filter(is_active=True).select_related('category')
    categories = Category.objects.all()
    
    # Get today's sales summary
    today = timezone.now().date()
    today_sales = Sale.objects.filter(
        created_at__date=today,
        is_void=False
    ).aggregate(
        total=models.Sum('total_amount'),
        count=models.Count('id')
    )
    
    context = {
        'products': products,
        'categories': categories,
        'today_sales': today_sales,
        'cashier': request.user,
    }
    return render(request, 'grocery/pos_terminal.html', context)

@login_required
def product_by_barcode(request, code):
    """API endpoint to get product by barcode, shortcut, or SKU"""
    try:
        product = None
        
        # Try barcode first
        if Product.objects.filter(barcode=code, is_active=True).exists():
            product = Product.objects.get(barcode=code, is_active=True)
        # Try shortcut key
        elif Product.objects.filter(shortcut_key=code.upper(), is_active=True).exists():
            product = Product.objects.get(shortcut_key=code.upper(), is_active=True)
        # Try SKU
        elif Product.objects.filter(sku=code.upper(), is_active=True).exists():
            product = Product.objects.get(sku=code.upper(), is_active=True)
        else:
            return JsonResponse({'error': 'Product not found'}, status=404)
        
        # Prepare response
        response_data = {
            'id': product.id,
            'name': product.name,
            'local_name': product.local_name or '',
            'selling_price': float(product.selling_price),
            'unit': product.get_unit_display(),
            'minimum_unit': float(product.minimum_unit),
            'current_stock': float(product.current_stock),
            'barcode': product.barcode or '',
            'shortcut': product.shortcut_key or '',
            'sku': product.sku
        }
        
        # Add discount if field exists
        if hasattr(product, 'discount_percentage'):
            response_data['discount'] = float(product.discount_percentage)
            response_data['original_price'] = float(product.selling_price)
            if product.discount_percentage > 0:
                response_data['selling_price'] = float(product.selling_price) * (1 - float(product.discount_percentage)/100)
        
        return JsonResponse(response_data)
        
    except Exception as e:
        logger.error(f"Error in product_by_barcode: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
@login_required
def create_sale(request):
    """Create a new sale/bill"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        
        with transaction.atomic():
            # Calculate totals
            subtotal = Decimal(str(data.get('subtotal', 0)))
            discount = Decimal(str(data.get('discount', 0)))
            total = subtotal - discount
            
            # Create sale
            sale = Sale.objects.create(
                cashier=request.user,
                customer_name=data.get('customer_name', ''),
                customer_phone=data.get('customer_phone', ''),
                subtotal=subtotal,
                discount_amount=discount,
                total_amount=total,
                payment_method=data.get('payment_method', 'CASH'),
                amount_received=Decimal(str(data.get('amount_received', total))),
                change_given=Decimal(str(data.get('change_given', 0)))
            )
            
            # Create sale items and update stock
            for item in data.get('items', []):
                product = Product.objects.get(id=item['id'])
                quantity = Decimal(str(item['quantity']))
                
                # Create sale item
                SaleItem.objects.create(
                    sale=sale,
                    product=product,
                    quantity=quantity,
                    unit_price=Decimal(str(item.get('price', product.selling_price))),
                    total_price=quantity * Decimal(str(item.get('price', product.selling_price)))
                )
                
                # Update stock
                old_stock = product.current_stock
                product.current_stock = max(0, product.current_stock - quantity)
                product.save()
                
                # Create stock movement record
                StockMovement.objects.create(
                    product=product,
                    movement_type='SALE',
                    quantity=-quantity,
                    previous_stock=old_stock,
                    new_stock=product.current_stock,
                    reference_number=sale.bill_number,
                    created_by=request.user
                )
            
            return JsonResponse({
                'success': True,
                'bill_number': sale.bill_number,
                'sale_id': sale.id
            })
            
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)
    except Exception as e:
        logger.error(f"Sale creation error: {str(e)}")
        return JsonResponse({'error': str(e)}, status=400)

@login_required
def receipt_view(request, bill_number):
    """Generate receipt for printing"""
    try:
        sale = get_object_or_404(Sale, bill_number=bill_number)
        items = sale.items.select_related('product').all()
        
        context = {
            'sale': sale,
            'items': items,
            'store_name': getattr(settings, 'STORE_NAME', 'Grocery Store'),
            'store_address': '123 Main Street, City',
            'store_phone': getattr(settings, 'STORE_PHONE', '555-0123'),
            'store_gst': 'GST123456789',
            'cashier': sale.cashier.get_full_name() or sale.cashier.username,
            'print_time': timezone.now(),
        }
        
        # Try to render custom template, fallback to simple HTML
        try:
            return render(request, 'grocery/receipt.html', context)
        except:
            # Simple receipt if template doesn't exist
            html = f"""
            <html>
            <head><title>Receipt - {bill_number}</title></head>
            <body style="font-family: monospace; width: 300px; margin: auto;">
                <h2>{context['store_name']}</h2>
                <p>Bill: {sale.bill_number}<br>
                Date: {sale.created_at}<br>
                Cashier: {context['cashier']}</p>
                <hr>
                <h3>Items:</h3>
                {''.join([f"<p>{item.product.name} x {item.quantity} = ₹{item.total_price}</p>" for item in items])}
                <hr>
                <p><strong>Total: ₹{sale.total_amount}</strong></p>
                <p>Thank you!</p>
                <script>window.print();</script>
            </body>
            </html>
            """
            return HttpResponse(html)
            
    except Exception as e:
        logger.error(f"Receipt error: {str(e)}")
        return HttpResponse(f"Error generating receipt: {str(e)}")

@login_required
def quick_sale_view(request):
    """Quick sale redirect"""
    return redirect('grocery:pos_terminal')

@login_required
def void_sale(request, sale_id):
    """Void a sale"""
    if request.method == 'POST':
        try:
            sale = get_object_or_404(Sale, id=sale_id)
            reason = request.POST.get('reason', 'No reason provided')
            
            with transaction.atomic():
                # Mark sale as void
                sale.is_void = True
                sale.void_reason = reason
                sale.save()
                
                # Restore stock
                for item in sale.items.all():
                    product = item.product
                    old_stock = product.current_stock
                    product.current_stock += item.quantity
                    product.save()
                    
                    # Create stock movement
                    StockMovement.objects.create(
                        product=product,
                        movement_type='RETURN',
                        quantity=item.quantity,
                        previous_stock=old_stock,
                        new_stock=product.current_stock,
                        reference_number=f"VOID-{sale.bill_number}",
                        notes=f"Sale voided: {reason}",
                        created_by=request.user
                    )
                
                messages.success(request, f'Sale {sale.bill_number} has been voided')
                
        except Exception as e:
            logger.error(f"Void sale error: {str(e)}")
            messages.error(request, f'Error voiding sale: {str(e)}')
    
    return redirect('/admin/grocery/sale/')

# Simple placeholder functions for reports
@login_required
def financial_report_view(request):
    """Financial report placeholder"""
    return HttpResponse("""
        <html>
        <head><title>Financial Report</title></head>
        <body style="padding: 40px; font-family: Arial;">
            <h1>Financial Report</h1>
            <p>The financial reporting module will be available soon.</p>
            <p>This will include:</p>
            <ul>
                <li>Monthly revenue reports</li>
                <li>Product performance analytics</li>
                <li>PDF export functionality</li>
                <li>Visual charts and graphs</li>
            </ul>
            <a href="/admin/">← Back to Admin</a>
        </body>
        </html>
    """)

@login_required
def financial_dashboard(request):
    """Financial dashboard placeholder"""
    # Get some basic stats
    today = timezone.now().date()
    today_sales = Sale.objects.filter(
        created_at__date=today,
        is_void=False
    ).aggregate(
        total=models.Sum('total_amount'),
        count=models.Count('id')
    )
    
    return HttpResponse(f"""
        <html>
        <head><title>Financial Dashboard</title></head>
        <body style="padding: 40px; font-family: Arial;">
            <h1>Financial Dashboard</h1>
            <h2>Today's Statistics:</h2>
            <ul>
                <li>Total Sales: {today_sales['count'] or 0}</li>
                <li>Revenue: ₹{today_sales['total'] or 0}</li>
            </ul>
            <p>Full dashboard with charts coming soon!</p>
            <a href="/admin/">← Back to Admin</a>
        </body>
        </html>
    """)

@login_required
def reorder_dashboard(request):
    """Reorder dashboard placeholder"""
    # Get low stock products
    low_stock = Product.objects.filter(
        current_stock__lte=F('low_stock_threshold')
    ).count()
    
    return HttpResponse(f"""
        <html>
        <head><title>Smart Reorder Dashboard</title></head>
        <body style="padding: 40px; font-family: Arial;">
            <h1>Smart Reorder Dashboard</h1>
            <h2>Current Status:</h2>
            <ul>
                <li>Products with low stock: {low_stock}</li>
            </ul>
            <p>Smart reordering features coming soon!</p>
            <ul>
                <li>Automatic reorder suggestions</li>
                <li>WhatsApp integration for suppliers</li>
                <li>Seasonal adjustments</li>
            </ul>
            <a href="/admin/">← Back to Admin</a>
        </body>
        </html>
    """)

# Import settings for store configuration
from django.conf import settings