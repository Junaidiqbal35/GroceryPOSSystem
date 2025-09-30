from django.contrib import admin
from django.urls import path, include
from grocery import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/product-by-barcode/<str:barcode>/', views.product_by_barcode),
    path('api/create-sale/', views.create_sale),
    path('receipt/<str:bill_number>/', views.receipt_view),
]