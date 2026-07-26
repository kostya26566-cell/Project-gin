from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import User, Supplier, Category, Product, Address, Order, OrderItem

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    """Показываем информацию о пользователе"""
    class Meta:
        model = User
        fields = ('id', 'email', 'username', 'phone', 'avatar', 'is_supplier', 'created_at')

class RegisterSerializer(serializers.ModelSerializer):
    """Для регистрации нового пользователя"""
    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = ('email', 'username', 'password', 'password2', 'phone', 'is_supplier')
    
    def validate(self, data):
        # Проверяем, что пароли совпадают
        if data['password'] != data['password2']:
            raise serializers.ValidationError("Пароли не совпадают!")
        return data
    
    def create(self, validated_data):
        # Убираем лишнее поле
        validated_data.pop('password2')
        # Создаем пользователя
        user = User.objects.create_user(**validated_data)
        return user

class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = '__all__'
        read_only_fields = ('user', 'created_at')

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'

class ProductSerializer(serializers.ModelSerializer):
    """Полная информация о товаре"""
    category_name = serializers.CharField(source='category.name', read_only=True)
    supplier_name = serializers.CharField(source='supplier.name', read_only=True)
    
    class Meta:
        model = Product
        fields = '__all__'

class ProductListSerializer(serializers.ModelSerializer):
    """Краткая информация (для списка товаров)"""
    category_name = serializers.CharField(source='category.name')
    supplier_name = serializers.CharField(source='supplier.name')
    
    class Meta:
        model = Product
        fields = ('id', 'name', 'price', 'image', 'category_name', 'supplier_name', 'quantity')

class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = '__all__'
        read_only_fields = ('user',)

class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    
    class Meta:
        model = OrderItem
        fields = ('id', 'product', 'product_name', 'quantity', 'price')

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    address_detail = AddressSerializer(source='address', read_only=True)
    
    class Meta:
        model = Order
        fields = '__all__'
        read_only_fields = ('user', 'total_price', 'created_at', 'updated_at')