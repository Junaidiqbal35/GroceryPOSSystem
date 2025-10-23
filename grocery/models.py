# grocery/models.py
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from decimal import Decimal
from django.utils import timezone
import uuid

class Customer(models.Model):
    """Customer model with loyalty points"""
    phone = models.CharField(max_length=15, unique=True, db_index=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True)
    
    # Loyalty Points
    loyalty_points = models.IntegerField(default=0)
    lifetime_points = models.IntegerField(default=0)
    lifetime_purchase = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Customer preferences
    whatsapp_enabled = models.BooleanField(default=True)
    birthday = models.DateField(null=True, blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    last_purchase = models.DateTimeField(null=True, blank=True)
    
    def add_points(self, amount):
        """Add loyalty points - 1 point per ₹100"""
        points_earned = int(amount / 100)
        self.loyalty_points += points_earned
        self.lifetime_points += points_earned
        self.lifetime_purchase += amount
        self.last_purchase = timezone.now()
        self.save()
        return points_earned
    
    def redeem_points(self, points):
        """Redeem points - 100 points = ₹50"""
        if self.loyalty_points >= points:
            self.loyalty_points -= points
            self.save()
            return True
        return False
    
    def get_discount_value(self):
        """Calculate discount value from points"""
        # 100 points = ₹50 discount
        return (self.loyalty_points // 100) * 50
    
    def __str__(self):
        return f"{self.name} - {self.phone}"
    
    class Meta:
        ordering = ['-last_purchase']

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
        """Calculate profit margin percentage safely"""
        try:
            if self.cost_price and self.cost_price > 0:
                margin = ((self.selling_price - self.cost_price) / self.cost_price) * 100
                return float(margin)  # Ensure it returns a float, not Decimal
            return 0.0
        except Exception:
            return 0.0

    @property
    def effective_price(self):
        """Calculate effective price after discount"""
        try:
            if hasattr(self, 'discount_percentage') and self.discount_percentage > 0:
                discount_amount = self.selling_price * (Decimal(str(self.discount_percentage)) / 100)
                return self.selling_price - discount_amount
            return self.selling_price
        except Exception:
            return self.selling_price

    @property
    def is_low_stock(self):
        """Check if product is low on stock"""
        try:
            return self.current_stock <= self.low_stock_threshold
        except Exception:
            return False

    # Make sure these methods return strings, not formatted objects
    def __str__(self):
        if self.local_name:
            return f"{self.name} ({self.local_name})"
        return self.name

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['barcode']),
            models.Index(fields=['sku']),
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

        # Add customer relationship
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    
    # Loyalty points used
    points_earned = models.IntegerField(default=0)
    points_redeemed = models.IntegerField(default=0)
    loyalty_discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # WhatsApp receipt
    whatsapp_sent = models.BooleanField(default=False)
    whatsapp_sent_at = models.DateTimeField(null=True, blank=True)
    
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

# Smart Reordering Model
class ReorderRule(models.Model):
    """Smart reorder rules for products"""
    product = models.OneToOneField('Product', on_delete=models.CASCADE, related_name='reorder_rule')
    
    # Reorder parameters
    daily_average_sale = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    lead_time_days = models.IntegerField(default=2, help_text="Days supplier takes to deliver")
    safety_stock_days = models.IntegerField(default=3, help_text="Extra days of stock to keep")
    
    # Auto reorder settings
    auto_reorder = models.BooleanField(default=True)
    last_reorder_date = models.DateTimeField(null=True, blank=True)
    
    # Seasonal adjustments
    summer_multiplier = models.DecimalField(max_digits=3, decimal_places=2, default=1.0)
    winter_multiplier = models.DecimalField(max_digits=3, decimal_places=2, default=1.0)
    monsoon_multiplier = models.DecimalField(max_digits=3, decimal_places=2, default=1.0)
    
    def calculate_reorder_point(self):
        """Calculate when to reorder"""
        # Reorder Point = (Daily Average Sale × Lead Time) + Safety Stock
        reorder_point = (self.daily_average_sale * self.lead_time_days) + \
                       (self.daily_average_sale * self.safety_stock_days)
        
        # Apply seasonal adjustment
        month = timezone.now().month
        if month in [3, 4, 5, 6]:  # Summer
            reorder_point *= float(self.summer_multiplier)
        elif month in [11, 12, 1, 2]:  # Winter
            reorder_point *= float(self.winter_multiplier)
        elif month in [7, 8, 9, 10]:  # Monsoon
            reorder_point *= float(self.monsoon_multiplier)
        
        return reorder_point
    
    def calculate_reorder_quantity(self):
        """Calculate how much to order"""
        # Order for 15 days of stock
        return self.daily_average_sale * 15
    
    def should_reorder(self):
        """Check if product needs reordering"""
        return self.product.current_stock <= self.calculate_reorder_point()
    
    def __str__(self):
        return f"Reorder rule for {self.product.name}"