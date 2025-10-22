from flask import request
from flask_jwt_extended import jwt_required, get_jwt_identity
from flask_restx import Namespace, Resource, fields

from extensions import db
from models import User, Product, Cart, CartItem

cart_ns = Namespace('cart', description='Управление корзиной покупок')

# Swagger модели
cart_item_model = cart_ns.model('CartItem', {
    'id': fields.Integer(readonly=True, description='ID элемента корзины'),
    'product_id': fields.Integer(required=True, description='ID товара'),
    'product_name': fields.String(readonly=True, description='Название товара'),
    'product_price': fields.Float(readonly=True, description='Цена товара'),
    'quantity': fields.Integer(required=True, description='Количество'),
    'subtotal': fields.Float(readonly=True, description='Сумма по позиции')
})

cart_model = cart_ns.model('Cart', {
    'id': fields.Integer(readonly=True, description='ID корзины'),
    'items': fields.List(fields.Nested(cart_item_model), description='Элементы корзины'),
    'total_amount': fields.Float(readonly=True, description='Общая сумма'),
    'items_count': fields.Integer(readonly=True, description='Общее количество товаров')
})

add_to_cart_model = cart_ns.model('AddToCart', {
    'product_id': fields.Integer(required=True, description='ID товара'),
    'quantity': fields.Integer(required=True, description='Количество', default=1)
})

update_cart_item_model = cart_ns.model('UpdateCartItem', {
    'quantity': fields.Integer(required=True, description='Новое количество')
})


def get_current_user():
    """Получить текущего пользователя"""
    username = get_jwt_identity()
    return User.query.filter_by(username=username).first()


def get_or_create_cart(user):
    """Получить или создать корзину для пользователя"""
    cart = Cart.query.filter_by(user_id=user.id).first()
    if not cart:
        cart = Cart(user_id=user.id)
        db.session.add(cart)
        db.session.commit()
    return cart


@cart_ns.route('/')
class CartView(Resource):
    @jwt_required()
    @cart_ns.marshal_with(cart_model)
    def get(self):
        """Получить содержимое корзины"""
        user = get_current_user()
        cart = get_or_create_cart(user)
        
        items_data = []
        for item in cart.items:
            items_data.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'product_price': item.product.price,
                'quantity': item.quantity,
                'subtotal': item.get_subtotal()
            })
        
        return {
            'id': cart.id,
            'items': items_data,
            'total_amount': cart.get_total(),
            'items_count': cart.get_items_count()
        }


@cart_ns.route('/add')
class AddToCart(Resource):
    @jwt_required()
    @cart_ns.expect(add_to_cart_model)
    @cart_ns.marshal_with(cart_model)
    def post(self):
        """Добавить товар в корзину"""
        user = get_current_user()
        data = request.get_json()
        
        product = Product.query.get_or_404(data['product_id'])
        if not product.is_active:
            cart_ns.abort(400, "Product is not available")
        
        if product.stock_quantity < data['quantity']:
            cart_ns.abort(400, "Not enough stock")
        
        cart = get_or_create_cart(user)
        
        # Проверяем, есть ли уже этот товар в корзине
        existing_item = CartItem.query.filter_by(
            cart_id=cart.id, 
            product_id=product.id
        ).first()
        
        if existing_item:
            existing_item.quantity += data['quantity']
        else:
            cart_item = CartItem(
                cart_id=cart.id,
                product_id=product.id,
                quantity=data['quantity']
            )
            db.session.add(cart_item)
        
        db.session.commit()
        
        # Возвращаем обновленную корзину
        items_data = []
        for item in cart.items:
            items_data.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'product_price': item.product.price,
                'quantity': item.quantity,
                'subtotal': item.get_subtotal()
            })
        
        return {
            'id': cart.id,
            'items': items_data,
            'total_amount': cart.get_total(),
            'items_count': cart.get_items_count()
        }


@cart_ns.route('/item/<int:item_id>')
class CartItemView(Resource):
    @jwt_required()
    @cart_ns.expect(update_cart_item_model)
    @cart_ns.marshal_with(cart_model)
    def put(self, item_id):
        """Обновить количество товара в корзине"""
        user = get_current_user()
        data = request.get_json()
        
        cart_item = CartItem.query.get_or_404(item_id)
        cart = cart_item.cart
        
        # Проверяем, что корзина принадлежит текущему пользователю
        if cart.user_id != user.id:
            cart_ns.abort(403, "Access denied")
        
        if data['quantity'] <= 0:
            # Удаляем товар из корзины
            db.session.delete(cart_item)
        else:
            # Проверяем наличие на складе
            if cart_item.product.stock_quantity < data['quantity']:
                cart_ns.abort(400, "Not enough stock")
            cart_item.quantity = data['quantity']
        
        db.session.commit()
        
        # Возвращаем обновленную корзину
        items_data = []
        for item in cart.items:
            items_data.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'product_price': item.product.price,
                'quantity': item.quantity,
                'subtotal': item.get_subtotal()
            })
        
        return {
            'id': cart.id,
            'items': items_data,
            'total_amount': cart.get_total(),
            'items_count': cart.get_items_count()
        }
    
    @jwt_required()
    @cart_ns.marshal_with(cart_model)
    def delete(self, item_id):
        """Удалить товар из корзины"""
        user = get_current_user()
        
        cart_item = CartItem.query.get_or_404(item_id)
        cart = cart_item.cart
        
        # Проверяем, что корзина принадлежит текущему пользователю
        if cart.user_id != user.id:
            cart_ns.abort(403, "Access denied")
        
        db.session.delete(cart_item)
        db.session.commit()
        
        # Возвращаем обновленную корзину
        items_data = []
        for item in cart.items:
            items_data.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'product_price': item.product.price,
                'quantity': item.quantity,
                'subtotal': item.get_subtotal()
            })
        
        return {
            'id': cart.id,
            'items': items_data,
            'total_amount': cart.get_total(),
            'items_count': cart.get_items_count()
        }


@cart_ns.route('/clear')
class ClearCart(Resource):
    @jwt_required()
    @cart_ns.marshal_with(cart_model)
    def delete(self):
        """Очистить корзину"""
        user = get_current_user()
        cart = get_or_create_cart(user)
        
        # Удаляем все элементы корзины
        for item in cart.items:
            db.session.delete(item)
        
        db.session.commit()
        
        return {
            'id': cart.id,
            'items': [],
            'total_amount': 0.0,
            'items_count': 0
        }
