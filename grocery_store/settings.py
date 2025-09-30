from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = 'django-insecure-change-in-production'
DEBUG = True
ALLOWED_HOSTS = ['*']

# Jazzmin must come before django.contrib.admin
INSTALLED_APPS = [
    'jazzmin',  # Modern admin theme
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'channels',
    'grocery',
]

# Jazzmin Admin Customization
JAZZMIN_SETTINGS = {
    "site_title": "Grocery Store POS",
    "site_header": "Grocery Store",
    "site_brand": "🛒 Grocery POS",
    "site_logo": "grocery/logo.png",
    "welcome_sign": "Welcome to Store Management",
    "copyright": "Your Grocery Store",

    # UI Customizations
    "topmenu_links": [
        {"name": "Quick Sale", "url": "admin:grocery_quicksale_changelist", "permissions": ["auth.view_user"]},
        {"name": "Inventory", "url": "admin:grocery_product_changelist"},
        {"name": "Daily Report", "url": "/admin/daily-report/"},
    ],

    "usermenu_links": [
        {"name": "POS Terminal", "url": "/pos-terminal/", "new_window": True},
    ],

    "show_ui_builder": False,
    "changeform_format": "horizontal_tabs",
    "changeform_format_overrides": {"auth.user": "collapsible"},

    # Icons for models
    "icons": {
        "grocery.Product": "fas fa-barcode",
        "grocery.Sale": "fas fa-cash-register",
        "grocery.Category": "fas fa-tags",
        "grocery.QuickSale": "fas fa-bolt",
        "auth.User": "fas fa-users-cog",
    },

    # Theme colors
    "theme": "cerulean",
    "dark_mode_theme": "darkly",
}

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'grocery_store.urls'
ASGI_APPLICATION = 'grocery_store.asgi.application'

# ✅ Add TEMPLATES (needed for admin and Jazzmin)
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],  # optional, for your custom templates
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'grocery_store.sqlite3',
    }
}

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'