from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
import json
from decimal import Decimal
from .models import Product, Sale, SaleItem

@login_required
def product_by_barcode(request, barcode):
    """API endpoint to get product by barcode or shortcut"""
    try:
        # Try barcode first
        product = Product.objects.get(barcode=barcode, is_active=True)
    except Product.DoesNotExist:
        # Try shortcut key
        try:
            product = Product.objects.get(shortcut_key=barcode.upper(), is_active=True)
        except Product.DoesNotExist:
            return JsonResponse({'error': 'Product not found'}, status=404)
    
    return JsonResponse({
        'id': product.id,
        'name': product.name,
        'local_name': product.local_name,
        'selling_price': float(product.selling_price),
        'unit': product.get_unit_display(),
        'current_stock': float(product.current_stock)
    })

@csrf_exempt
@login_required
def create_sale(request):
    """API endpoint to create a new sale"""
    if request.method == 'POST':
        data = json.loads(request.body)
        
        # Create sale
        sale = Sale.objects.create(
            cashier=request.user,
            subtotal=Decimal(str(data['total'])),
            total_amount=Decimal(str(data['total'])),
            payment_method=data['payment_method'],
            amount_received=Decimal(str(data['total']))
        )
        
        # Create sale items and update stock
        for item in data['items']:
            product = Product.objects.get(id=item['id'])
            
            # Create sale item
            SaleItem.objects.create(
                sale=sale,
                product=product,
                quantity=Decimal(str(item['quantity'])),
                unit_price=product.selling_price,
                total_price=Decimal(str(item['quantity'])) * product.selling_price
            )
            
            # Update stock
            product.current_stock -= Decimal(str(item['quantity']))
            product.save()
        
        return JsonResponse({
            'success': True,
            'bill_number': sale.bill_number
        })

@login_required
def receipt_view(request, bill_number):
    """Generate receipt for printing"""
    sale = get_object_or_404(Sale, bill_number=bill_number)
    return render(request, 'receipt.html', {
        'sale': sale,
        'items': sale.items.all(),
        'store_name': 'Your Grocery Store',
        'store_address': '123 Main Street',
        'store_phone': '555-0123',
    })