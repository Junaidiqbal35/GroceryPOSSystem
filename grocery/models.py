# grocery/models.py
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from decimal import Decimal
from django.utils import timezone
import uuid

class Category(models.Model):
    """Categories for organizing products"""
    name = models.CharField(max_length=100, unique=True)
    has_barcode = models.BooleanField(
        default=True, 
        help_text="Uncheck for loose items like sugar, flour"
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']


class Supplier(models.Model):
    """Supplier information"""
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['name']


class Product(models.Model):
    """Product model with support for both barcoded and non-barcoded items"""
    UNIT_CHOICES = [
        ('PIECE', 'Piece'),
        ('KG', 'Kilogram'),
        ('GRAM', 'Gram'),
        ('LITER', 'Liter'),
        ('ML', 'Milliliter'),
        ('DOZEN', 'Dozen'),
        ('PACK', 'Pack'),
    ]
    
    # Basic Info
    name = models.CharField(max_length=200, db_index=True)
    local_name = models.CharField(
        max_length=200, blank=True,
        help_text="Product name in local language"
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    brand = models.CharField(max_length=100, blank=True)
    
    # Barcode - Optional for loose items
    barcode = models.CharField(
        max_length=50, unique=True, null=True, blank=True,
        help_text="Leave empty for loose items"
    )
    sku = models.CharField(
        max_length=50, unique=True,
        help_text="Internal product code"
    )
    
    # Pricing
    cost_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    mrp = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="Maximum Retail Price",
        default=0
    )
    selling_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    
    # Discount Management
    discount_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    bulk_discount_quantity = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        help_text="Quantity for bulk discount (0 = no bulk discount)"
    )
    bulk_discount_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text="Discount % when buying bulk quantity"
    )
    
    # Unit Management
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES, default='PIECE')
    minimum_unit = models.DecimalField(
        max_digits=8, decimal_places=3, default=1,
        help_text="Minimum selling quantity (0.25 for 250g minimum)"
    )
    
    # Stock
    current_stock = models.DecimalField(
        max_digits=10, decimal_places=3, default=0,
        validators=[MinValueValidator(0)]
    )
    low_stock_threshold = models.DecimalField(
        max_digits=10, decimal_places=3, default=10
    )
    reorder_quantity = models.DecimalField(
        max_digits=10, decimal_places=3, default=50,
        help_text="Suggested reorder quantity"
    )
    
    # Shortcuts for quick entry
    shortcut_key = models.CharField(
        max_length=10, unique=True, null=True, blank=True,
        help_text="Quick key for non-barcoded items (e.g., 'SUG' for sugar)"
    )
    
    # Stock Tracking
    last_restocked = models.DateTimeField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True, help_text="For perishable items")
    
    # Metadata
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    @property
    def profit_margin(self):
        if self.cost_price:
            return ((self.selling_price - self.cost_price) / self.cost_price) * 100
        return 0
    
    @property
    def is_low_stock(self):
        return self.current_stock <= self.low_stock_threshold
    
    @property
    def effective_price(self):
        """Price after discount"""
        if self.discount_percentage:
            return self.selling_price * (1 - self.discount_percentage / 100)
        return self.selling_price
    
    def get_bulk_price(self, quantity):
        """Calculate price with bulk discount"""
        if self.bulk_discount_quantity and quantity >= self.bulk_discount_quantity:
            discount = self.selling_price * (self.bulk_discount_percentage / 100)
            return self.selling_price - discount
        return self.effective_price
    
    def __str__(self):
        if self.local_name:
            return f"{self.name} ({self.local_name})"
        return self.name
    
    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['barcode']),
            models.Index(fields=['sku']),
            models.Index(fields=['shortcut_key']),
        ]


class Sale(models.Model):
    """Main sale/bill model"""
    PAYMENT_METHODS = [
        ('CASH', 'Cash'),
        ('CARD', 'Card'),
        ('UPI', 'UPI'),
        ('CREDIT', 'Credit'),
    ]
    
    bill_number = models.CharField(max_length=50, unique=True)
    cashier = models.ForeignKey(User, on_delete=models.PROTECT)
    
    # Customer info (optional)
    customer_name = models.CharField(max_length=100, blank=True)
    customer_phone = models.CharField(max_length=15, blank=True)
    
    # Financial
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Payment
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHODS, default='CASH')
    amount_received = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    change_given = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    is_void = models.BooleanField(default=False)
    void_reason = models.TextField(blank=True)
    
    def save(self, *args, **kwargs):
        if not self.bill_number:
            # Generate bill number: YYYYMMDD-XXXX
            today = timezone.now().strftime('%Y%m%d')
            last_bill = Sale.objects.filter(
                bill_number__startswith=today
            ).order_by('-bill_number').first()
            
            if last_bill:
                last_number = int(last_bill.bill_number.split('-')[1])
                new_number = last_number + 1
            else:
                new_number = 1
            
            self.bill_number = f"{today}-{new_number:04d}"
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Bill #{self.bill_number}"
    
    class Meta:
        ordering = ['-created_at']


class SaleItem(models.Model):
    """Individual items in a sale"""
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=10, decimal_places=3)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_applied = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    
    def save(self, *args, **kwargs):
        self.total_price = Decimal(str(self.quantity)) * self.unit_price
        if self.discount_applied:
            self.total_price = self.total_price * (1 - self.discount_applied / 100)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.product.name} x {self.quantity}"
    
    class Meta:
        ordering = ['id']


class QuickSale(models.Model):
    """Model for POS terminal quick sales interface"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_id = models.CharField(max_length=100, editable=False, default='')
    cashier = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "POS Terminal"
        verbose_name_plural = "POS Terminal"


class StockMovement(models.Model):
    """Track all stock movements for audit"""
    MOVEMENT_TYPES = [
        ('PURCHASE', 'Purchase/Restock'),
        ('SALE', 'Sale'),
        ('RETURN', 'Customer Return'),
        ('DAMAGE', 'Damage/Loss'),
        ('ADJUSTMENT', 'Manual Adjustment'),
        ('EXPIRED', 'Expired'),
    ]
    
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='stock_movements')
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity = models.DecimalField(max_digits=10, decimal_places=3)
    
    # Stock levels
    previous_stock = models.DecimalField(max_digits=10, decimal_places=3)
    new_stock = models.DecimalField(max_digits=10, decimal_places=3)
    
    # Reference
    reference_number = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.product.name} - {self.movement_type} - {self.quantity}"
    
    class Meta:
        ordering = ['-created_at']


class PurchaseOrder(models.Model):
    """Track product purchases from suppliers"""
    order_number = models.CharField(max_length=50, unique=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, null=True, blank=True)
    
    # Financial
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Status
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('ORDERED', 'Ordered'),
        ('RECEIVED', 'Received'),
        ('PARTIAL', 'Partially Received'),
        ('CANCELLED', 'Cancelled'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')
    
    # Dates
    order_date = models.DateTimeField(default=timezone.now)
    expected_date = models.DateTimeField(null=True, blank=True)
    received_date = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"PO #{self.order_number}"
    
    class Meta:
        ordering = ['-order_date']


class PurchaseOrderItem(models.Model):
    """Items in a purchase order"""
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    
    quantity_ordered = models.DecimalField(max_digits=10, decimal_places=3)
    quantity_received = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    
    def save(self, *args, **kwargs):
        self.total_price = self.quantity_ordered * self.unit_price
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.product.name} - {self.quantity_ordered}"
    
    class Meta:
        ordering = ['id']