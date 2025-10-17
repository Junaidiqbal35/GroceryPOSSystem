# grocery/urls.py
from django.urls import path
from . import views

app_name = 'grocery'

urlpatterns = [
    # POS Terminal
    path('pos/', views.pos_terminal, name='pos_terminal'),
    
    # API endpoints
    path('api/product/<str:code>/', views.product_by_barcode, name='product_by_barcode'),
    path('api/create-sale/', views.create_sale, name='create_sale'),
    
    # Receipt
    path('receipt/<str:bill_number>/', views.receipt_view, name='receipt_view'),
    
    # Additional views
    path('quick-sale/', views.quick_sale_view, name='quick_sale'),
    path('void-sale/<int:sale_id>/', views.void_sale, name='void_sale'),
    
    # Reports
    path('admin/reports/financial/', views.financial_report_view, name='financial_report'),
    path('admin/reports/dashboard/', views.financial_dashboard, name='financial_dashboard'),
    path('admin/reorder-dashboard/', views.reorder_dashboard, name='reorder_dashboard'),
]