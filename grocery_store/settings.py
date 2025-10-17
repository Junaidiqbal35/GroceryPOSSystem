from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = 'django-insecure-your-secret-key-change-in-production'
DEBUG = True
ALLOWED_HOSTS = ['*']

# Unfold must be at the top, before django.contrib.admin
INSTALLED_APPS = [
    "unfold",  # Before django.contrib.admin
    "unfold.contrib.filters",  # Optional filters
    "unfold.contrib.forms",  # Optional forms
    
    "django.contrib.admin",
    "django.contrib.auth", 
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    
    # Third party apps
    "rest_framework",
    "corsheaders",
    
    # Your app
    "grocery",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "grocery_store.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "grocery_store.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "grocery_store.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"] if os.path.exists(BASE_DIR / "static") else []

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Store Configuration
STORE_NAME = "Your Grocery Store"
STORE_PHONE = "+919876543210"  # Owner's WhatsApp number

# WhatsApp Configuration (Twilio) - Leave empty for now if you don't have credentials
TWILIO_ACCOUNT_SID = ''  # Get from twilio.com/console
TWILIO_AUTH_TOKEN = ''   # Get from twilio.com/console
TWILIO_WHATSAPP_FROM = 'whatsapp:+14155238886'  # Twilio Sandbox number

# Loyalty Program Settings
LOYALTY_POINTS_PER_RUPEE = 0.01  # 1 point per ₹100
LOYALTY_REDEMPTION_RATE = 0.5    # 100 points = ₹50

# UNFOLD CONFIGURATION - FIXED VERSION WITHOUT reverse_lazy
UNFOLD = {
    "SITE_TITLE": "Grocery POS System",
    "SITE_HEADER": "🛒 Grocery Store Management",
    "SITE_URL": "/",
    "SITE_SYMBOL": "shopping_cart",  # Material Icons
    
    # Show view on site button
    "SHOW_VIEW_ON_SITE": True,
    
    # Theme and colors
    "COLORS": {
        "primary": {
            "50": "240 249 255",
            "100": "224 242 254",
            "200": "186 230 253",
            "300": "125 211 252",
            "400": "56 189 248",
            "500": "14 165 233",
            "600": "2 132 199",
            "700": "3 105 161",
            "800": "7 89 133",
            "900": "12 74 110",
            "950": "8 47 73",
        },
    },
    
    # Dashboard settings - Using a callback function
    "DASHBOARD_CALLBACK": "grocery.admin_dashboard.dashboard_callback",
    
    # Simplified sidebar configuration using plain URLs
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": "Quick Access",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "📱 POS Terminal",
                        "icon": "point_of_sale",
                        "link": "/pos/",
                        "badge": "NEW",
                    },
                    {
                        "title": "📊 Dashboard",
                        "icon": "dashboard",
                        "link": "/admin/",
                    },
                ],
            },
            {
                "title": "Store Management",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Products",
                        "icon": "inventory_2",
                        "link": "/admin/grocery/product/",
                    },
                    {
                        "title": "Categories",
                        "icon": "category",
                        "link": "/admin/grocery/category/",
                    },
                    {
                        "title": "Suppliers",
                        "icon": "local_shipping",
                        "link": "/admin/grocery/supplier/",
                    },
                    {
                        "title": "Customers",
                        "icon": "people",
                        "link": "/admin/grocery/customer/",
                    },
                ],
            },
            {
                "title": "Sales & Billing",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Sales",
                        "icon": "receipt_long",
                        "link": "/admin/grocery/sale/",
                    },
                    {
                        "title": "Purchase Orders",
                        "icon": "shopping_basket",
                        "link": "/admin/grocery/purchaseorder/",
                    },
                    {
                        "title": "Stock Movements",
                        "icon": "swap_vert",
                        "link": "/admin/grocery/stockmovement/",
                    },
                ],
            },
            {
                "title": "Reports & Analytics",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Low Stock Alert",
                        "icon": "warning",
                        "link": "/admin/grocery/product/?stock_status=low",
                        "badge": "CHECK",
                    },
                    {
                        "title": "Today's Sales",
                        "icon": "today",
                        "link": "/admin/grocery/sale/?created_at__gte=today",
                    },
                    {
                        "title": "Financial Report",
                        "icon": "analytics",
                        "link": "/admin/reports/financial/",
                    },
                    {
                        "title": "Smart Reorder",
                        "icon": "auto_fix_high",
                        "link": "/admin/reorder-dashboard/",
                    },
                ],
            },
        ],
    },
    
    # Extensions
    "EXTENSIONS": {
        "modeltranslation": {
            "flags": {
                "en": "🇬🇧",
                "hi": "🇮🇳",
            },
        },
    },
    
    # Show history
    "SHOW_HISTORY": True,
    
    # Show language switcher
    "SHOW_LANGUAGES": False,
}