from flask import request
from flask_jwt_extended import jwt_required, get_jwt_identity
from flask_restx import Namespace, Resource, fields

from extensions import db
from models import User, Cart, Order, OrderItem

order_ns = Namespace('orders', description='Управление заказами')

# Swagger модели
order_item_model = order_ns.model('OrderItem', {
    'id': fields.Integer(readonly=True, description='ID элемента заказа'),
    'product_id': fields.Integer(readonly=True, description='ID товара'),
    'product_name': fields.String(readonly=True, description='Название товара'),
    'quantity': fields.Integer(readonly=True, description='Количество'),
    'price_at_time': fields.Float(readonly=True, description='Цена на момент заказа'),
    'subtotal': fields.Float(readonly=True, description='Сумма по позиции')
})

order_model = order_ns.model('Order', {
    'id': fields.Integer(readonly=True, description='ID заказа'),
    'status': fields.String(readonly=True, description='Статус заказа'),
    'total_amount': fields.Float(readonly=True, description='Общая сумма'),
    'shipping_address': fields.String(readonly=True, description='Адрес доставки'),
    'notes': fields.String(readonly=True, description='Примечания'),
    'items': fields.List(fields.Nested(order_item_model), description='Элементы заказа'),
    'created_at': fields.DateTime(readonly=True, description='Дата создания'),
    'updated_at': fields.DateTime(readonly=True, description='Дата обновления')
})

create_order_model = order_ns.model('CreateOrder', {
    'shipping_address': fields.String(required=True, description='Адрес доставки'),
    'notes': fields.String(description='Примечания к заказу')
})

update_order_status_model = order_ns.model('UpdateOrderStatus', {
    'status': fields.String(required=True, description='Новый статус заказа')
})


def get_current_user():
    """Получить текущего пользователя"""
    username = get_jwt_identity()
    return User.query.filter_by(username=username).first()


@order_ns.route('/')
class OrderList(Resource):
    @jwt_required()
    @order_ns.marshal_list_with(order_model)
    def get(self):
        """Получить список заказов пользователя"""
        user = get_current_user()
        orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
        
        orders_data = []
        for order in orders:
            items_data = []
            for item in order.items:
                items_data.append({
                    'id': item.id,
                    'product_id': item.product_id,
                    'product_name': item.product.name,
                    'quantity': item.quantity,
                    'price_at_time': item.price_at_time,
                    'subtotal': item.get_subtotal()
                })
            
            orders_data.append({
                'id': order.id,
                'status': order.status,
                'total_amount': order.total_amount,
                'shipping_address': order.shipping_address,
                'notes': order.notes,
                'items': items_data,
                'created_at': order.created_at,
                'updated_at': order.updated_at
            })
        
        return orders_data


@order_ns.route('/create')
class CreateOrder(Resource):
    @jwt_required()
    @order_ns.expect(create_order_model)
    @order_ns.marshal_with(order_model)
    def post(self):
        """Создать новый заказ из корзины"""
        user = get_current_user()
        data = request.get_json()
        
        # Корзина пользователя
        cart = Cart.query.filter_by(user_id=user.id).first()
        if not cart or not cart.items:
            order_ns.abort(400, "Cart is empty")
        
        # Проверяем есть ли товар в складе
        for item in cart.items:
            if item.product.stock_quantity < item.quantity:
                order_ns.abort(400, f"Not enough stock for product: {item.product.name}")
        
        # Создаем заказ
        order = Order(
            user_id=user.id,
            total_amount=cart.get_total(),
            shipping_address=data['shipping_address'],
            notes=data.get('notes', '')
        )
        db.session.add(order)
        db.session.flush()  
        
        for item in cart.items:
            order_item = OrderItem(
                order_id=order.id,
                product_id=item.product_id,
                quantity=item.quantity,
                price_at_time=item.product.price
            )
            db.session.add(order_item)
            
            # Уменьшаем остаток на складе
            item.product.stock_quantity -= item.quantity
        
        # Тут идет очистка корзины
        for item in cart.items:
            db.session.delete(item)
        
        db.session.commit()
        
        # Отдает созданный заказ
        items_data = []
        for item in order.items:
            items_data.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'quantity': item.quantity,
                'price_at_time': item.price_at_time,
                'subtotal': item.get_subtotal()
            })
        
        return {
            'id': order.id,
            'status': order.status,
            'total_amount': order.total_amount,
            'shipping_address': order.shipping_address,
            'notes': order.notes,
            'items': items_data,
            'created_at': order.created_at,
            'updated_at': order.updated_at
        }


@order_ns.route('/<int:order_id>')
class OrderDetail(Resource):
    @jwt_required()
    @order_ns.marshal_with(order_model)
    def get(self, order_id):
        """Получить информацию о конкретном заказе"""
        user = get_current_user()
        order = Order.query.get_or_404(order_id)
        
        # Равен ли заказ текущему пользователю
        if order.user_id != user.id:
            order_ns.abort(403, "Access denied")
        
        items_data = []
        for item in order.items:
            items_data.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'quantity': item.quantity,
                'price_at_time': item.price_at_time,
                'subtotal': item.get_subtotal()
            })
        
        return {
            'id': order.id,
            'status': order.status,
            'total_amount': order.total_amount,
            'shipping_address': order.shipping_address,
            'notes': order.notes,
            'items': items_data,
            'created_at': order.created_at,
            'updated_at': order.updated_at
        }
    
    @jwt_required()
    @order_ns.expect(update_order_status_model)
    @order_ns.marshal_with(order_model)
    def put(self, order_id):
        """Обновить статус заказа (только для отмены пользователем)"""
        user = get_current_user()
        data = request.get_json()
        order = Order.query.get_or_404(order_id)
        
        # Проверка на принадлежносьь заказа текущему пользователю
        if order.user_id != user.id:
            order_ns.abort(403, "Access denied")
        
        # Пользователь может только отменить заказ
        if data['status'] == 'cancelled' and order.status in ['pending', 'confirmed']:
            order.status = 'cancelled'
            
            # Возвращаем товары на склад
            for item in order.items:
                item.product.stock_quantity += item.quantity
            
            db.session.commit()
        else:
            order_ns.abort(400, "Invalid status update")
        
        # Возвращаем обновленный заказ
        items_data = []
        for item in order.items:
            items_data.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'quantity': item.quantity,
                'price_at_time': item.price_at_time,
                'subtotal': item.get_subtotal()
            })
        
        return {
            'id': order.id,
            'status': order.status,
            'total_amount': order.total_amount,
            'shipping_address': order.shipping_address,
            'notes': order.notes,
            'items': items_data,
            'created_at': order.created_at,
            'updated_at': order.updated_at
        }
