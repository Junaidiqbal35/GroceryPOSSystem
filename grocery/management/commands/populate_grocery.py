# grocery/management/commands/populate_grocery.py

from django.core.management.base import BaseCommand
from django.utils import timezone
from grocery.models import Category, Product, Supplier
from decimal import Decimal
import random
from datetime import timedelta


class Command(BaseCommand):
    help = 'Populate grocery store with realistic products across all categories'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data before populating',
        )
        parser.add_argument(
            '--categories-only',
            action='store_true',
            help='Create only categories without products',
        )
        parser.add_argument(
            '--minimal',
            action='store_true',
            help='Create minimal dataset (50 products)',
        )

    def handle(self, *args, **options):
        # Check for existing data
        existing_products = Product.objects.count()
        if existing_products > 0 and not options['clear']:
            self.stdout.write(self.style.WARNING(
                f'\n⚠️  Found {existing_products} existing products in database.'
            ))
            self.stdout.write(self.style.WARNING(
                '   This may cause conflicts. Use --clear flag to remove existing data first.'
            ))
            self.stdout.write(self.style.WARNING(
                '   Example: python manage.py populate_grocery --clear\n'
            ))

        if options['clear']:
            self.stdout.write(self.style.WARNING('🧹 Clearing existing data...'))
            Product.objects.all().delete()
            Category.objects.all().delete()
            Supplier.objects.all().delete()
            self.stdout.write(self.style.SUCCESS('✅ Data cleared!'))

        # Create suppliers first
        suppliers = self.create_suppliers()

        # Create categories and products
        categories = self.create_categories()

        if not options['categories_only']:
            if options['minimal']:
                self.create_minimal_products(categories, suppliers)
            else:
                self.create_all_products(categories, suppliers)

        self.stdout.write(self.style.SUCCESS('\n🎉 Grocery store populated successfully!'))
        self.stdout.write(self.style.SUCCESS(f'📊 Categories: {Category.objects.count()}'))
        self.stdout.write(self.style.SUCCESS(f'📦 Products: {Product.objects.count()}'))
        self.stdout.write(self.style.SUCCESS(f'🏢 Suppliers: {Supplier.objects.count()}'))

    def create_suppliers(self):
        self.stdout.write(self.style.MIGRATE_HEADING('\n🏢 Creating suppliers...'))

        suppliers_data = [
            {
                'name': 'FreshFarms Wholesale',
                'contact_person': 'Ahmed Khan',
                'phone': '+92-300-1234567',
                'email': 'contact@freshfarms.pk',
                'address': 'Plot 45, Vegetable Market, Lahore'
            },
            {
                'name': 'Daily Dairy Distributors',
                'contact_person': 'Fatima Ali',
                'phone': '+92-300-2345678',
                'email': 'sales@dailydairy.pk',
                'address': '23-A, Dairy Farm Road, Lahore'
            },
            {
                'name': 'MegaMart Suppliers',
                'contact_person': 'Hassan Raza',
                'phone': '+92-300-3456789',
                'email': 'info@megamart.pk',
                'address': '15, Industrial Area, Lahore'
            },
            {
                'name': 'Global Foods Import',
                'contact_person': 'Sara Malik',
                'phone': '+92-300-4567890',
                'email': 'orders@globalfoods.pk',
                'address': 'Building 7, Import Center, Karachi'
            },
            {
                'name': 'Local Bakery Co.',
                'contact_person': 'Usman Sheikh',
                'phone': '+92-300-5678901',
                'email': 'bakery@localbakery.pk',
                'address': '89, Bakery Street, Lahore'
            },
        ]

        suppliers = []
        for data in suppliers_data:
            supplier, created = Supplier.objects.get_or_create(
                name=data['name'],
                defaults=data
            )
            suppliers.append(supplier)
            if created:
                self.stdout.write(f'  ✓ {supplier.name}')

        return suppliers

    def create_categories(self):
        self.stdout.write(self.style.MIGRATE_HEADING('\n📁 Creating categories...'))

        categories_data = [
            {'name': 'Fresh Produce', 'description': 'Fresh fruits and vegetables', 'has_barcode': False},
            {'name': 'Dairy & Eggs', 'description': 'Milk, yogurt, cheese, and eggs', 'has_barcode': True},
            {'name': 'Bakery', 'description': 'Fresh bread and baked goods', 'has_barcode': True},
            {'name': 'Beverages', 'description': 'Drinks and juices', 'has_barcode': True},
            {'name': 'Snacks & Confectionery', 'description': 'Chips, chocolates, and snacks', 'has_barcode': True},
            {'name': 'Frozen Foods', 'description': 'Frozen vegetables, meat, and ready meals', 'has_barcode': True},
            {'name': 'Meat & Seafood', 'description': 'Fresh and frozen meat and fish', 'has_barcode': False},
            {'name': 'Canned & Jarred', 'description': 'Canned vegetables, fruits, and preserves', 'has_barcode': True},
            {'name': 'Dry Goods & Grains', 'description': 'Flour, rice, sugar, lentils, and pulses',
             'has_barcode': False},
            {'name': 'Cooking Essentials', 'description': 'Oil, spices, and condiments', 'has_barcode': True},
            {'name': 'Personal Care', 'description': 'Toiletries and hygiene products', 'has_barcode': True},
            {'name': 'Household Items', 'description': 'Cleaning supplies and household goods', 'has_barcode': True},
            {'name': 'Baby Products', 'description': 'Baby food, diapers, and care items', 'has_barcode': True},
            {'name': 'Health & Wellness', 'description': 'Vitamins and health supplements', 'has_barcode': True},
        ]

        categories = {}
        for data in categories_data:
            category, created = Category.objects.get_or_create(
                name=data['name'],
                defaults={
                    'description': data['description'],
                    'has_barcode': data['has_barcode']
                }
            )
            categories[data['name']] = category
            if created:
                barcode_status = "❌ No Barcode" if not data['has_barcode'] else "✅ Barcode"
                self.stdout.write(f'  ✓ {category.name} [{barcode_status}]')

        return categories

    def create_minimal_products(self, categories, suppliers):
        self.stdout.write(self.style.MIGRATE_HEADING('\n📦 Creating minimal product set (50 items)...'))

        # Just essential products
        essential_products = {
            'Fresh Produce': [
                ('Tomatoes', 'ٹماٹر', None, 'TOM', 'KG', 1, 120, 150, 50),
                ('Onions', 'پیاز', None, 'ONI', 'KG', 1, 80, 100, 50),
                ('Potatoes', 'آلو', None, 'POT', 'KG', 1, 60, 80, 50),
            ],
            'Dairy & Eggs': [
                ('Milk - Fresh (1 L)', 'دودھ', '8961000123456', 'MLK', 'LITER', 1, 180, 200, 30),
                ('Eggs (12 pcs)', 'انڈے', '8961000234567', 'EGG', 'DOZEN', 1, 280, 320, 20),
            ],
            'Bakery': [
                ('White Bread', 'سفید روٹی', '8961000345678', 'BRD', 'PIECE', 1, 80, 100, 40),
            ],
            'Dry Goods & Grains': [
                ('Rice - Basmati (1 kg)', 'چاول', None, 'RIC', 'KG', 1, 200, 250, 100),
                ('Sugar - White (1 kg)', 'چینی', None, 'SUG', 'KG', 0.5, 120, 150, 80),
                ('Flour - All Purpose (1 kg)', 'آٹا', None, 'FLR', 'KG', 0.5, 80, 100, 100),
            ],
        }

        count = 0
        for cat_name, products in essential_products.items():
            category = categories.get(cat_name)
            if not category:
                continue

            for name, local_name, barcode, shortcut, unit, min_unit, cost, price, stock in products:
                self._create_product(
                    name, local_name, category, barcode, shortcut, unit, min_unit,
                    cost, price, stock, suppliers
                )
                count += 1

        self.stdout.write(self.style.SUCCESS(f'✅ Created {count} essential products'))

    def create_all_products(self, categories, suppliers):
        self.stdout.write(self.style.MIGRATE_HEADING('\n📦 Creating complete product catalog...'))

        # Format: (name, local_name, barcode, shortcut, unit, min_unit, cost, selling_price, stock)
        all_products = {
            'Fresh Produce': [
                ('Tomatoes', 'ٹماٹر', None, 'TOM', 'KG', 0.25, 120, 150, 50),
                ('Onions', 'پیاز', None, 'ONI', 'KG', 0.25, 80, 100, 60),
                ('Potatoes', 'آلو', None, 'POT', 'KG', 0.25, 60, 80, 100),
                ('Carrots', 'گاجر', None, 'CAR', 'KG', 0.25, 100, 130, 40),
                ('Cucumber', 'کھیرا', None, 'CUC', 'PIECE', 1, 40, 60, 30),
                ('Apples - Red', 'سیب', '8961001000001', 'APP', 'KG', 0.25, 250, 320, 50),
                ('Bananas', 'کیلا', '8961001000002', 'BAN', 'DOZEN', 1, 120, 150, 40),
                ('Oranges', 'مالٹا', '8961001000003', 'ORG', 'KG', 0.25, 180, 230, 45),
                ('Mangoes - Seasonal', 'آم', None, 'MAN', 'KG', 0.25, 300, 400, 30),
                ('Grapes - Green', 'انگور', '8961001000004', 'GRP', 'KG', 0.5, 200, 250, 25),
                ('Watermelon', 'تربوز', None, 'WAT', 'KG', 1, 50, 70, 80),
                ('Lettuce', 'سلاد پتہ', None, 'LET', 'PIECE', 1, 80, 110, 20),
                ('Capsicum - Mixed', 'شملہ مرچ', None, 'CAP', 'KG', 0.5, 150, 200, 30),
                ('Ginger', 'ادرک', None, 'GIN', 'GRAM', 250, 100, 130, 20),
                ('Garlic', 'لہسن', None, 'GAR', 'GRAM', 250, 120, 150, 25),
            ],

            'Dairy & Eggs': [
                ('Milk - Fresh (1 L)', 'دودھ', '8961000123456', 'MLK', 'LITER', 1, 180, 200, 50),
                ('Milk - Skimmed (1 L)', 'سکم دودھ', '8961000123457', 'MLKS', 'LITER', 1, 200, 220, 30),
                ('Yogurt - Plain', 'دہی', '8961000234567', 'YOG', 'KG', 0.5, 120, 150, 40),
                ('Yogurt - Flavored', 'ذائقہ دار دہی', '8961000234568', 'YOGF', 'GRAM', 400, 140, 180, 30),
                ('Cheese - Cheddar', 'پنیر', '8961000345678', 'CHE', 'GRAM', 200, 280, 350, 25),
                ('Cheese - Mozzarella', 'موزریلا', '8961000345679', 'CHEM', 'GRAM', 200, 320, 400, 20),
                ('Butter - Salted', 'مکھن', '8961000456789', 'BUT', 'GRAM', 250, 250, 300, 35),
                ('Eggs (6 pcs)', 'انڈے', '8961000234566', 'EGG6', 'PACK', 1, 150, 180, 40),
                ('Eggs (12 pcs)', 'انڈے', '8961000234569', 'EGG', 'DOZEN', 1, 280, 320, 50),
                ('Cream - Fresh', 'ملائی', '8961000567890', 'CRM', 'ML', 200, 150, 200, 20),
                ('Paneer', 'پنیر', '8961000567891', 'PAN', 'GRAM', 250, 200, 250, 25),
            ],

            'Bakery': [
                ('White Bread', 'سفید روٹی', '8961000345678', 'BRD', 'PIECE', 1, 80, 100, 60),
                ('Brown Bread', 'بھوری روٹی', '8961000345677', 'BRDB', 'PIECE', 1, 100, 130, 40),
                ('Burger Buns', 'برگر بن', '8961000678901', 'BUN', 'PACK', 1, 120, 150, 35),
                ('Pita Bread', 'پیٹا', '8961000678902', 'PIT', 'PACK', 1, 100, 130, 30),
                ('Cake Rusk', 'رسک', '8961000789012', 'RSK', 'PACK', 1, 150, 180, 40),
                ('Cookies - Chocolate', 'بسکٹ', '8961000789013', 'COO', 'PACK', 1, 200, 250, 45),
                ('Croissants', 'کروسانٹ', '8961000890123', 'CRO', 'PACK', 1, 180, 230, 25),
            ],

            'Beverages': [
                ('Coca Cola (1.5 L)', 'کوکا کولا', '8961002000001', 'COK', 'LITER', 1.5, 120, 150, 80),
                ('Pepsi (1.5 L)', 'پیپسی', '8961002000002', 'PEP', 'LITER', 1.5, 120, 150, 80),
                ('Sprite (1.5 L)', 'سپرائٹ', '8961002000003', 'SPR', 'LITER', 1.5, 120, 150, 70),
                ('Fanta (1.5 L)', 'فینٹا', '8961002000004', 'FAN', 'LITER', 1.5, 120, 150, 60),
                ('Mountain Dew (1.5 L)', 'ماؤنٹین ڈیو', '8961002000005', 'DEW', 'LITER', 1.5, 120, 150, 60),
                ('Mineral Water (1.5 L)', 'پانی', '8961002100001', 'WAT', 'LITER', 1.5, 80, 100, 150),
                ('Orange Juice (1 L)', 'نارنگی جوس', '8961002200001', 'OJ', 'LITER', 1, 200, 250, 40),
                ('Mango Juice (1 L)', 'آم جوس', '8961002200002', 'MJ', 'LITER', 1, 220, 280, 35),
                ('Apple Juice (1 L)', 'سیب جوس', '8961002200003', 'AJ', 'LITER', 1, 240, 300, 30),
                ('Energy Drink', 'انرجی ڈرنک', '8961002300001', 'RED', 'PIECE', 1, 280, 350, 40),
                ('Tea - Tapal', 'چائے', '8961002400001', 'TEA', 'GRAM', 950, 400, 480, 50),
                ('Coffee - Nescafe', 'کافی', '8961002400002', 'COF', 'GRAM', 200, 550, 650, 30),
                ('Green Tea', 'سبز چائے', '8961002400003', 'GT', 'PACK', 1, 280, 350, 25),
            ],

            'Snacks & Confectionery': [
                ('Lays Chips - Large', 'چپس', '8961003000001', 'LAY', 'PACK', 1, 100, 130, 60),
                ('Kurkure - Large', 'کرکرے', '8961003000002', 'KUR', 'PACK', 1, 90, 120, 55),
                ('Cheetos', 'چیٹوز', '8961003000003', 'CHT', 'PACK', 1, 100, 130, 50),
                ('Doritos', 'ڈوریٹوز', '8961003000004', 'DOR', 'PACK', 1, 150, 190, 40),
                ('Pringles', 'پرنگلز', '8961003000005', 'PRIG', 'PACK', 1, 280, 350, 30),
                ('KitKat', 'کٹ کیٹ', '8961003100001', 'KIT', 'PIECE', 1, 80, 100, 70),
                ('Dairy Milk', 'ڈیری ملک', '8961003100002', 'DM', 'PIECE', 1, 150, 180, 60),
                ('Snickers', 'سنیکرز', '8961003100003', 'SNI', 'PIECE', 1, 90, 110, 50),
                ('Mars', 'مارس', '8961003100004', 'MAR', 'PIECE', 1, 90, 110, 50),
                ('Biscuits - Sooper', 'سوپر', '8961003200001', 'BIS', 'PACK', 1, 70, 90, 80),
                ('Biscuits - Prince', 'پرنس', '8961003200002', 'PRIN', 'PACK', 1, 60, 80, 75),
                ('Oreo', 'اوریو', '8961003200003', 'ORE', 'PACK', 1, 100, 130, 65),
                ('Gum - Trident', 'گم', '8961003300001', 'GUM', 'PACK', 1, 40, 50, 100),
                ('Candies', 'ٹافیاں', '8961003300002', 'CAN', 'PACK', 1, 20, 30, 120),
            ],

            'Frozen Foods': [
                ('Frozen Peas', 'منجمد مٹر', '8961004000001', 'PEA', 'GRAM', 400, 150, 200, 40),
                ('Frozen Mixed Veg', 'منجمد سبزیاں', '8961004000002', 'FVG', 'GRAM', 500, 180, 230, 35),
                ('Chicken Nuggets', 'نگٹس', '8961004100001', 'NUG', 'GRAM', 500, 400, 500, 25),
                ('French Fries', 'فرائز', '8961004000003', 'FRY', 'KG', 1, 280, 350, 30),
                ('Ice Cream - Walls', 'آئس کریم', '8961004200001', 'ICE', 'LITER', 1, 400, 500, 20),
                ('Ice Cream - Olpers', 'آئس کریم', '8961004200002', 'ICEO', 'ML', 500, 250, 320, 25),
            ],

            'Meat & Seafood': [
                ('Chicken - Whole', 'مرغی', None, 'CHK', 'KG', 0.5, 450, 550, 30),
                ('Chicken Breast', 'سینہ', None, 'CHKB', 'KG', 0.5, 600, 750, 20),
                ('Beef - Boneless', 'گوشت', None, 'BEF', 'KG', 0.5, 900, 1100, 25),
                ('Mutton', 'بکرے کا گوشت', None, 'MUT', 'KG', 0.5, 1400, 1700, 15),
                ('Fish - Pomfret', 'پامفریٹ', None, 'FPO', 'KG', 0.5, 800, 1000, 20),
                ('Fish - Rohu', 'روہو', None, 'FRO', 'KG', 0.5, 400, 500, 25),
                ('Prawns - Medium', 'جھینگے', None, 'PRW', 'GRAM', 500, 1200, 1500, 10),
            ],

            'Canned & Jarred': [
                ('Tomato Paste', 'ٹماٹر پیسٹ', '8961005000001', 'TP', 'GRAM', 70, 40, 55, 80),
                ('Ketchup', 'کیچپ', '8961005000002', 'KET', 'GRAM', 500, 180, 230, 60),
                ('Mayonnaise', 'مایونیز', '8961005000003', 'MAY', 'ML', 500, 280, 350, 40),
                ('Jam - Mixed Fruit', 'جام', '8961005100001', 'JAM', 'GRAM', 450, 250, 320, 35),
                ('Peanut Butter', 'مونگ پھلی بٹر', '8961005100002', 'PB', 'GRAM', 350, 320, 400, 25),
                ('Pickle - Mixed', 'اچار', '8961005200001', 'PIC', 'GRAM', 320, 180, 230, 45),
                ('Olives - Green', 'زیتون', '8961005300001', 'OLI', 'GRAM', 450, 350, 450, 20),
                ('Canned Tuna', 'ٹونا', '8961005400001', 'TUN', 'GRAM', 185, 280, 350, 30),
                ('Canned Corn', 'مکئی', '8961005400002', 'COR', 'GRAM', 340, 150, 190, 40),
            ],

            'Dry Goods & Grains': [
                ('Rice - Basmati', 'بسمتی چاول', None, 'RIC', 'KG', 1, 200, 250, 150),
                ('Rice - Sella', 'سیلا', None, 'RSEL', 'KG', 1, 160, 200, 120),
                ('Rice - Brown', 'بھورے چاول', None, 'RBRN', 'KG', 1, 220, 280, 60),
                ('Sugar - White', 'چینی', None, 'SUG', 'KG', 0.5, 120, 150, 200),
                ('Sugar - Brown', 'براؤن شوگر', '8961006100001', 'SUGB', 'GRAM', 500, 100, 130, 50),
                ('Flour - All Purpose', 'آٹا', None, 'FLR', 'KG', 0.5, 80, 100, 180),
                ('Flour - Whole Wheat', 'گندم آٹا', None, 'FLRW', 'KG', 0.5, 90, 120, 150),
                ('Flour - Corn', 'مکئی آٹا', '8961006200001', 'FLRC', 'GRAM', 500, 120, 150, 40),
                ('Lentils - Red', 'مسور دال', None, 'LENR', 'GRAM', 500, 140, 180, 80),
                ('Lentils - Yellow', 'مونگ دال', None, 'LENY', 'GRAM', 500, 130, 170, 85),
                ('Chickpeas', 'چنا', None, 'CHI', 'GRAM', 500, 150, 190, 70),
                ('Kidney Beans', 'راجما', None, 'KID', 'GRAM', 500, 160, 200, 60),
                ('Pasta - Penne', 'پاستا', '8961006300001', 'PASP', 'GRAM', 500, 150, 190, 50),
                ('Pasta - Spaghetti', 'سپیگیٹی', '8961006300002', 'PASS', 'GRAM', 500, 150, 190, 50),
                ('Oats', 'جئی', '8961006400001', 'OAT', 'GRAM', 500, 180, 230, 45),
                ('Cornflakes', 'کارن فلیکس', '8961006400002', 'CF', 'GRAM', 500, 320, 400, 35),
            ],

            'Cooking Essentials': [
                ('Cooking Oil', 'تیل', '8961007000001', 'OIL', 'LITER', 1, 320, 400, 100),
                ('Olive Oil', 'زیتون کا تیل', '8961007000002', 'OILO', 'ML', 500, 650, 800, 20),
                ('Ghee - Pure', 'گھی', '8961007100001', 'GHE', 'KG', 1, 1200, 1500, 30),
                ('Salt - Table', 'نمک', '8961007200001', 'SAL', 'KG', 1, 30, 40, 150),
                ('Salt - Pink', 'گلابی نمک', '8961007200002', 'SALP', 'GRAM', 500, 100, 130, 50),
                ('Black Pepper', 'کالی مرچ', '8961007300001', 'PEP', 'GRAM', 100, 180, 230, 40),
                ('Red Chili Powder', 'لال مرچ', '8961007300002', 'CHI', 'GRAM', 200, 150, 190, 60),
                ('Turmeric Powder', 'ہلدی', '8961007300003', 'TUR', 'GRAM', 200, 140, 180, 55),
                ('Cumin Seeds', 'زیرہ', '8961007300004', 'CUM', 'GRAM', 100, 120, 150, 45),
                ('Coriander Powder', 'دھنیا', '8961007300005', 'COP', 'GRAM', 200, 130, 170, 50),
                ('Garam Masala', 'گرم مصالحہ', '8961007300006', 'GM', 'GRAM', 100, 160, 200, 40),
                ('Vinegar', 'سرکہ', '8961007400001', 'VIN', 'ML', 500, 100, 130, 45),
                ('Soy Sauce', 'سویا ساس', '8961007400002', 'SOY', 'ML', 500, 180, 230, 35),
            ],

            'Personal Care': [
                ('Soap - Lux', 'صابن', '8961008000001', 'LUX', 'PACK', 1, 180, 230, 50),
                ('Soap - Lifebuoy', 'لائف بوائے', '8961008000002', 'LIF', 'PACK', 1, 150, 190, 55),
                ('Shampoo - H&S', 'شیمپو', '8961008100001', 'SHA', 'ML', 400, 550, 680, 30),
                ('Shampoo - Sunsilk', 'سن سلک', '8961008100002', 'SHAS', 'ML', 400, 480, 600, 35),
                ('Toothpaste', 'ٹوتھ پیسٹ', '8961008200001', 'TP', 'GRAM', 150, 200, 250, 60),
                ('Toothbrush', 'ٹوتھ برش', '8961008200002', 'TB', 'PIECE', 1, 80, 100, 80),
                ('Tissue Box', 'ٹشو', '8961008300001', 'TIS', 'PIECE', 1, 120, 150, 40),
                ('Toilet Paper', 'ٹوائلٹ پیپر', '8961008300002', 'TPS', 'PACK', 1, 200, 250, 35),
                ('Shaving Cream', 'شیونگ کریم', '8961008400001', 'SHC', 'ML', 200, 280, 350, 25),
                ('Deodorant - Axe', 'ڈیوڈورنٹ', '8961008400002', 'DEO', 'PIECE', 1, 350, 450, 30),
            ],

            'Household Items': [
                ('Dishwashing Liquid', 'برتن صاف کرنے والا', '8961009000001', 'DIS', 'ML', 500, 180, 230, 50),
                ('Laundry Detergent', 'کپڑے دھونے والا', '8961009000002', 'DET', 'KG', 1, 280, 350, 40),
                ('Fabric Softener', 'فیبرک سافٹنر', '8961009000003', 'SOF', 'LITER', 1, 320, 400, 30),
                ('All-Purpose Cleaner', 'کلینر', '8961009100001', 'CLN', 'ML', 500, 200, 250, 35),
                ('Bleach', 'بلیچ', '8961009100002', 'BLE', 'LITER', 1, 150, 190, 40),
                ('Trash Bags', 'کوڑے کے تھیلے', '8961009200001', 'BAG', 'PACK', 1, 180, 230, 45),
                ('Aluminum Foil', 'فوائل', '8961009200002', 'FOI', 'PIECE', 1, 150, 190, 30),
                ('Plastic Wrap', 'پلاسٹک ریپ', '8961009200003', 'WRP', 'PIECE', 1, 120, 150, 35),
                ('Kitchen Towels', 'کچن ٹاول', '8961009300001', 'KT', 'PACK', 1, 140, 180, 40),
            ],

            'Baby Products': [
                ('Baby Diapers', 'ڈائپر', '8961010000001', 'DIA', 'PACK', 1, 1200, 1500, 20),
                ('Baby Wipes', 'وائپس', '8961010000002', 'WIP', 'PACK', 1, 280, 350, 35),
                ('Baby Powder', 'پاؤڈر', '8961010100001', 'POW', 'GRAM', 400, 280, 350, 25),
                ('Baby Shampoo', 'بچوں کا شیمپو', '8961010100002', 'BSH', 'ML', 200, 320, 400, 20),
                ('Baby Oil', 'بچوں کا تیل', '8961010100003', 'BOI', 'ML', 200, 280, 350, 22),
            ],

            'Health & Wellness': [
                ('Multivitamins', 'ملٹی وٹامن', '8961011000001', 'MVI', 'PACK', 1, 450, 580, 25),
                ('Vitamin C', 'وٹامن سی', '8961011000002', 'VTC', 'PACK', 1, 320, 400, 30),
                ('Omega-3', 'اومیگا', '8961011000003', 'OME', 'PACK', 1, 800, 1000, 15),
                ('Calcium Tablets', 'کیلشیم', '8961011000004', 'CAL', 'PACK', 1, 350, 450, 20),
                ('Pain Relief', 'درد کی دوا', '8961011100001', 'PAN', 'PACK', 1, 80, 100, 60),
                ('Cough Syrup', 'کھانسی کی شربت', '8961011100002', 'COU', 'ML', 100, 150, 190, 40),
                ('Band-Aids', 'پٹی', '8961011200001', 'BAN', 'PACK', 1, 100, 130, 50),
                ('Antiseptic Cream', 'کریم', '8961011200002', 'ANT', 'GRAM', 50, 120, 150, 35),
            ],
        }

        total_count = 0
        for cat_name, products in all_products.items():
            category = categories.get(cat_name)
            if not category:
                continue

            self.stdout.write(f'\n  Creating {cat_name} products...')
            for product_data in products:
                name, local_name, barcode, shortcut, unit, min_unit, cost, price, stock = product_data
                self._create_product(
                    name, local_name, category, barcode, shortcut, unit, min_unit,
                    cost, price, stock, suppliers
                )
                total_count += 1

        self.stdout.write(self.style.SUCCESS(f'\n✅ Created {total_count} products across all categories'))

    def _create_product(self, name, local_name, category, barcode, shortcut, unit,
                        min_unit, cost_price, selling_price, stock, suppliers):
        """Helper method to create a product with all required fields"""

        # Generate SKU from name
        sku = self._generate_sku(name, category)

        # Calculate MRP (usually 10-15% higher than selling price)
        mrp = selling_price * Decimal('1.12')

        # Random expiry date for perishable items
        expiry = None
        if category.name in ['Dairy & Eggs', 'Fresh Produce', 'Meat & Seafood', 'Bakery']:
            days_to_expiry = random.randint(7, 30)
            expiry = timezone.now().date() + timedelta(days=days_to_expiry)

        # Check if product already exists by barcode or SKU
        if barcode:
            existing = Product.objects.filter(barcode=barcode).first()
            if existing:
                self.stdout.write(self.style.WARNING(f'    ⚠ Skipping {name} - barcode already exists'))
                return existing

        # Try to get or create by SKU
        try:
            product, created = Product.objects.get_or_create(
                sku=sku,
                defaults={
                    'name': name,
                    'local_name': local_name,
                    'category': category,
                    'brand': self._get_random_brand(category),
                    'barcode': barcode,
                    'cost_price': Decimal(str(cost_price)),
                    'mrp': Decimal(str(mrp)),
                    'selling_price': Decimal(str(selling_price)),
                    'discount_percentage': Decimal('0'),
                    'unit': unit,
                    'minimum_unit': Decimal(str(min_unit)),
                    'current_stock': Decimal(str(stock)),
                    'low_stock_threshold': Decimal(str(max(5, stock * 0.2))),
                    'reorder_quantity': Decimal(str(stock * 2)),
                    'shortcut_key': shortcut,
                    'last_restocked': timezone.now(),
                    'expiry_date': expiry,
                    'is_active': True,
                }
            )
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'    ✗ Error creating {name}: {str(e)}'))
            return None

        # Add bulk discount for some products randomly
        if product and random.random() > 0.7:
            product.bulk_discount_quantity = Decimal(str(min_unit * 10))
            product.bulk_discount_percentage = Decimal('5.0')
            product.save()

        if product and created:
            shortcut_info = f"[{shortcut}]" if shortcut else ""
            barcode_info = "🔢" if barcode else "⚖️"
            self.stdout.write(self.style.SUCCESS(
                f'    ✓ {name} {shortcut_info} {barcode_info} - {stock} {unit}'
            ))
        return product

    def _generate_sku(self, name, category):
        """Generate a unique SKU from product name and category"""
        import hashlib
        # Use first 3 letters of category + first 3 letters of name + hash
        cat_prefix = category.name[:3].upper().replace(' ', '')
        name_prefix = name[:3].upper().replace(' ', '')
        hash_suffix = hashlib.md5(f"{category.name}{name}".encode()).hexdigest()[:4].upper()
        return f"{cat_prefix}-{name_prefix}-{hash_suffix}"

    def _get_random_brand(self, category):
        """Get a random brand name based on category"""
        brands = {
            'Dairy & Eggs': ['Nestle', 'Nurpur', 'Haleeb', 'Olpers', 'Dairy Omung'],
            'Bakery': ['Bakers', 'English Biscuit', 'United Bakers', 'Local Bakery'],
            'Beverages': ['Coca Cola', 'Pepsi', 'Nestle', 'Shezan', 'Gourmet'],
            'Snacks & Confectionery': ['Lays', 'PepsiCo', 'Nestle', 'Candyland', 'English Biscuit'],
            'Personal Care': ['Unilever', 'P&G', 'Colgate', 'Reckitt', 'L\'Oreal'],
            'Household Items': ['Unilever', 'P&G', 'Reckitt', 'Bonus', 'Express Power'],
        }

        category_brands = brands.get(category.name, ['Generic', 'Local Brand', 'Premium'])
        return random.choice(category_brands)