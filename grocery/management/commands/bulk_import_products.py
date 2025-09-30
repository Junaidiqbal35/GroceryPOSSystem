import csv
import openpyxl
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from grocery.models import Product, Category, Supplier

class Command(BaseCommand):
    help = 'Bulk import products from CSV or Excel file'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            type=str,
            required=True,
            help='Path to CSV or Excel file'
        )
        parser.add_argument(
            '--update',
            action='store_true',
            help='Update existing products instead of skipping'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Test import without saving to database'
        )
    
    def handle(self, *args, **options):
        file_path = options['file']
        update_existing = options['update']
        dry_run = options['dry_run']
        
        if file_path.endswith('.csv'):
            self.import_from_csv(file_path, update_existing, dry_run)
        elif file_path.endswith(('.xlsx', '.xls')):
            self.import_from_excel(file_path, update_existing, dry_run)
        else:
            self.stdout.write(self.style.ERROR('File must be CSV or Excel'))
    
    def import_from_csv(self, file_path, update_existing, dry_run):
        """Import products from CSV file"""
        created_count = 0
        updated_count = 0
        skipped_count = 0
        error_count = 0
        
        with open(file_path, 'r', encoding='utf-8-sig') as file:
            reader = csv.DictReader(file)
            
            with transaction.atomic():
                for row_num, row in enumerate(reader, start=2):
                    try:
                        result = self.process_product_row(row, update_existing, dry_run)
                        if result == 'created':
                            created_count += 1
                        elif result == 'updated':
                            updated_count += 1
                        elif result == 'skipped':
                            skipped_count += 1
                    except Exception as e:
                        error_count += 1
                        self.stdout.write(
                            self.style.ERROR(f'Row {row_num}: {str(e)}')
                        )
                
                if dry_run:
                    transaction.set_rollback(True)
                    self.stdout.write(self.style.WARNING('DRY RUN - No data saved'))
        
        # Print summary
        self.stdout.write(self.style.SUCCESS(f"""
Import Summary:
- Created: {created_count}
- Updated: {updated_count}
- Skipped: {skipped_count}
- Errors: {error_count}
        """))
    
    def process_product_row(self, row, update_existing, dry_run):
        """Process a single product row"""
        # Get or create category
        category_name = row.get('category', 'General').strip()
        category, _ = Category.objects.get_or_create(
            name=category_name,
            defaults={'has_barcode': row.get('barcode', '').strip() != ''}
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
            # Generate SKU from category and name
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
                    if key != 'category':  # Don't update category object directly
                        setattr(existing_product, key, value)
                existing_product.category = category
                if not dry_run:
                    existing_product.save()
                return 'updated'
            else:
                return 'skipped'
        else:
            if not dry_run:
                Product.objects.create(**product_data)
            return 'created'
