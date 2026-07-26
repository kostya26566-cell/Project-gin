from django.urls import path
from . import views

urlpatterns = [
    #АВТОРИЗАЦИЯ
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.LoginView.as_view(), name='login'),
    path('profile/', views.ProfileView.as_view(), name='profile'),
    
    #КАТЕГОРИИ
    path('categories/', views.CategoryListView.as_view(), name='categories'),
    
    #ТОВАР
    path('products/', views.ProductListView.as_view(), name='products'),
    path('products/<int:pk>/', views.ProductDetailView.as_view(), name='product-detail'),
    
    #ПОСТАВЩИК
    path('suppliers/', views.SupplierListView.as_view(), name='suppliers'),
    path('suppliers/<int:pk>/', views.SupplierDetailView.as_view(), name='supplier-detail'),
    path('suppliers/<int:supplier_id>/products/', views.SupplierProductsView.as_view(), name='supplier-products'),
    
    #КОРЗИНА
    path('cart/', views.CartView.as_view(), name='cart'),
    path('cart/item/', views.CartItemView.as_view(), name='cart-item'),
    
    #АДРЕСА
    path('addresses/', views.AddressListCreateView.as_view(), name='addresses'),
    path('addresses/<int:pk>/', views.AddressDetailView.as_view(), name='address-detail'),
    
    #ЗАКАЗЫ
    path('orders/', views.OrderListView.as_view(), name='orders'),
    path('orders/create/', views.OrderCreateView.as_view(), name='order-create'),
    path('orders/<int:pk>/', views.OrderDetailView.as_view(), name='order-detail'),
    path('orders/<int:order_id>/status/', views.OrderStatusUpdateView.as_view(), name='order-status'),
]