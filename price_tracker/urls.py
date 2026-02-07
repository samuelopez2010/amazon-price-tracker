from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('product/<int:pk>/', views.product_detail, name='product_detail'),
    path('add/', views.add_product, name='add_product'),
    path('delete/<int:pk>/', views.delete_product, name='delete_product'),
    path('verify-price/<int:pk>/', views.verify_price, name='verify_price'),
    path('preview-product/', views.preview_product, name='preview_product'),
]
