from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.db import transaction
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import get_object_or_404

from .models import (
    User, Supplier, Category, Product, 
    Address, Order, OrderItem
)
from .serializers import (
    UserSerializer, RegisterSerializer, SupplierSerializer,
    CategorySerializer, ProductSerializer, ProductListSerializer,
    AddressSerializer, OrderSerializer
)

class RegisterView(APIView):
    """
    Регистрация нового пользователя.
    POST /api/register/
    """
    permission_classes = [permissions.AllowAny]  # Доступно всем
    
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            
            # Создаем JWT
            refresh = RefreshToken.for_user(user)
            
            return Response({
                'user': UserSerializer(user).data,
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    """
    Вход в систему.
    POST /api/login/
    """
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        
        # Проверяем пользователя
        user = authenticate(request, username=email, password=password)
        
        if user is None:
            return Response(
                {'error': 'Неверный email или пароль'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # Создаем токены
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'user': UserSerializer(user).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        })


class ProfileView(APIView):
    """
    Просмотр и редактирование профиля.
    GET /api/profile/
    PATCH /api/profile/
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)
    
    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CategoryListView(generics.ListAPIView):
    """
    Список всех категорий.
    GET /api/categories/
    """
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]


class ProductListView(generics.ListAPIView):
    """
    Список всех активных товаров.
    GET /api/products/
    """
    queryset = Product.objects.filter(is_active=True, quantity__gt=0)
    serializer_class = ProductListSerializer
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Фильтр по категории
        category_id = self.request.query_params.get('category')
        if category_id:
            queryset = queryset.filter(category_id=category_id)
        
        # Поиск по названию
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(name__icontains=search)
        
        return queryset


class ProductDetailView(generics.RetrieveAPIView):
    """
    Детальная информация о товаре.
    GET /api/products/<id>/
    """
    queryset = Product.objects.filter(is_active=True)
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]


class SupplierListView(generics.ListAPIView):
    """
    Список поставщиков.
    GET /api/suppliers/
    """
    queryset = Supplier.objects.filter(is_active=True)
    serializer_class = SupplierSerializer
    permission_classes = [permissions.AllowAny]


class SupplierDetailView(generics.RetrieveAPIView):
    """
    Информация о поставщике.
    GET /api/suppliers/<id>/
    """
    queryset = Supplier.objects.filter(is_active=True)
    serializer_class = SupplierSerializer
    permission_classes = [permissions.AllowAny]


class SupplierProductsView(generics.ListAPIView):
    """
    Товары конкретного поставщика.
    GET /api/suppliers/<id>/products/
    """
    serializer_class = ProductListSerializer
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        supplier_id = self.kwargs['supplier_id']
        return Product.objects.filter(supplier_id=supplier_id, is_active=True, quantity__gt=0)


class CartView(APIView):
    """
    Работа с корзиной.
    GET /api/cart/ - посмотреть корзину
    POST /api/cart/ - добавить товар
    DELETE /api/cart/ - очистить корзину
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """Показываем содержимое корзины"""
        cart = request.session.get('cart', [])
        items = []
        total = 0
        
        for item in cart:
            try:
                product = Product.objects.get(id=item['product_id'], is_active=True)
                subtotal = product.price * item['quantity']
                total += subtotal
                
                items.append({
                    'product': {
                        'id': product.id,
                        'name': product.name,
                        'price': str(product.price),
                        'image': str(product.image) if product.image else None,
                    },
                    'quantity': item['quantity'],
                    'subtotal': str(subtotal)
                })
            except Product.DoesNotExist:
                # Если товар удален, пропускаем
                pass
        
        return Response({
            'items': items,
            'total': str(total),
            'count': len(items)
        })
    
    def post(self, request):
        """Добавляем товар в корзину"""
        product_id = request.data.get('product_id')
        quantity = request.data.get('quantity', 1)
        
        # Проверяем товар
        try:
            product = Product.objects.get(id=product_id, is_active=True)
            if product.quantity < quantity:
                return Response({
                    'error': f'Не хватает товара. Доступно: {product.quantity}'
                }, status=status.HTTP_400_BAD_REQUEST)
        except Product.DoesNotExist:
            return Response(
                {'error': 'Товар не найден'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Получаем корзину
        cart = request.session.get('cart', [])
        
        # Ищем товар в корзине
        found = False
        for item in cart:
            if item['product_id'] == product_id:
                item['quantity'] += quantity
                found = True
                break
        
        # Если не нашли добавляем новый
        if not found:
            cart.append({'product_id': product_id, 'quantity': quantity})
        
        # Сохраняем в сессию
        request.session['cart'] = cart
        
        return Response({
            'message': 'Товар добавлен в корзину!',
            'cart': cart
        })
    
    def delete(self, request):
        """Очищаем корзину"""
        request.session['cart'] = []
        return Response({'message': 'Корзина очищена'})


class CartItemView(APIView):
    """
    Удаление или обновление конкретного товара в корзине.
    DELETE /api/cart/item/
    PATCH /api/cart/item/
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def delete(self, request):
        """Удаляем товар из корзины"""
        product_id = request.data.get('product_id')
        cart = request.session.get('cart', [])
        
        # Удаляем товар
        cart = [item for item in cart if item['product_id'] != product_id]
        request.session['cart'] = cart
        
        return Response({'message': 'Товар удален из корзины'})
    
    def patch(self, request):
        """Меняем количество товара"""
        product_id = request.data.get('product_id')
        quantity = request.data.get('quantity')
        
        if quantity <= 0:
            return self.delete(request)
        
        cart = request.session.get('cart', [])
        
        for item in cart:
            if item['product_id'] == product_id:
                item['quantity'] = quantity
                break
        
        request.session['cart'] = cart
        return Response({'message': 'Корзина обновлена'})


class AddressListCreateView(generics.ListCreateAPIView):
    """
    Список адресов и создание нового.
    GET /api/addresses/
    POST /api/addresses/
    """
    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Просмотр, редактирование, удаление адреса.
    GET /api/addresses/<id>/
    PUT /api/addresses/<id>/
    DELETE /api/addresses/<id>/
    """
    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)


class OrderCreateView(APIView):
    """
    Создание нового заказа.
    POST /api/orders/create/
    """
    permission_classes = [permissions.IsAuthenticated]
    
    @transaction.atomic  # Если ошибка - все откатывается
    def post(self, request):
        # Проверяем, что есть корзина
        cart = request.session.get('cart', [])
        if not cart:
            return Response(
                {'error': 'Корзина пуста!'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Проверяем адресс
        address_id = request.data.get('address_id')
        try:
            address = Address.objects.get(id=address_id, user=request.user)
        except Address.DoesNotExist:
            return Response(
                {'error': 'Адрес не найден'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Создаем заказ
        order = Order.objects.create(
            user=request.user,
            address=address,
            status=Order.STATUS_CONFIRMED
        )
        
        # Добавляем товары
        total = 0
        for item in cart:
            try:
                product = Product.objects.get(id=item['product_id'], is_active=True)
                
                # Проверяем наличие
                if product.quantity < item['quantity']:
                    raise Exception(f'Не хватает товара: {product.name}')
                
                # Создаем позицию в заказее
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=item['quantity'],
                    price=product.price
                )
                
                # Уменьшаем количество товара
                product.quantity -= item['quantity']
                product.save()
                
                total += product.price * item['quantity']
                
            except Product.DoesNotExist:
                raise Exception(f'Товар с id {item["product_id"]} не найден')
        
        # Обновляем сумму заказа
        order.total_price = total
        order.save()
        
        # Очищаем корзину
        request.session['cart'] = []
        
        # Отправляем письмо (просто выводим в консоль)
        send_mail(
            subject=f'Заказ #{order.id} подтвержден',
            message=f'Ваш заказ на сумму {total} руб. принят!',
            from_email='shop@example.com',
            recipient_list=[request.user.email],
            fail_silently=True,
        )
        
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderListView(generics.ListAPIView):
    """
    Список заказов пользователя.
    GET /api/orders/
    """
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).order_by('-created_at')


class OrderDetailView(generics.RetrieveAPIView):
    """
    Детали заказа.
    GET /api/orders/<id>/
    """
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)


class OrderStatusUpdateView(APIView):
    """
    Обновление статуса заказа (для поставщика).
    PATCH /api/orders/<id>/status/
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def patch(self, request, order_id):
        # Проверяем
        if not request.user.is_supplier:
            return Response(
                {'error': 'Только поставщик может менять статус'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Находим заказ
        try:
            order = Order.objects.get(id=order_id)
        except Order.DoesNotExist:
            return Response(
                {'error': 'Заказ не найден'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Меняем статус
        new_status = request.data.get('status')
        if new_status not in dict(Order.STATUS_CHOICES):
            return Response(
                {'error': 'Неверный статус'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        order.status = new_status
        order.save()
        
        # Отправляем письмо покупателе
        send_mail(
            subject=f'Статус заказа #{order.id} изменен',
            message=f'Новый статус: {order.get_status_display()}',
            from_email='shop@example.com',
            recipient_list=[order.user.email],
            fail_silently=True,
        )
        
        return Response(OrderSerializer(order).data)