from flask import request
from flask_jwt_extended import jwt_required, get_jwt_identity
from flask_restx import Namespace, Resource, fields

from extensions import db
from models import User, Product, Order, OrderItem

admin_ns = Namespace('admin', description='Административные функции')

# Swagger модели
product_model = admin_ns.model('Product', {
    'id': fields.Integer(readonly=True, description='ID товара'),
    'name': fields.String(required=True, description='Название товара'),
    'description': fields.String(description='Описание товара'),
    'price': fields.Float(required=True, description='Цена товара'),
    'image_url': fields.String(description='URL изображения'),
    'category': fields.String(description='Категория товара'),
    'stock_quantity': fields.Integer(description='Количество на складе'),
    'is_active': fields.Boolean(description='Активен ли товар'),
    'created_at': fields.DateTime(readonly=True, description='Дата создания'),
    'updated_at': fields.DateTime(readonly=True, description='Дата обновления')
})

product_create_model = admin_ns.model('ProductCreate', {
    'name': fields.String(required=True, description='Название товара'),
    'description': fields.String(description='Описание товара'),
    'price': fields.Float(required=True, description='Цена товара'),
    'image_url': fields.String(description='URL изображения'),
    'category': fields.String(description='Категория товара'),
    'stock_quantity': fields.Integer(description='Количество на складе'),
    'is_active': fields.Boolean(description='Активен ли товар', default=True)
})

order_item_model = admin_ns.model('OrderItem', {
    'id': fields.Integer(readonly=True, description='ID элемента заказа'),
    'product_id': fields.Integer(readonly=True, description='ID товара'),
    'product_name': fields.String(readonly=True, description='Название товара'),
    'quantity': fields.Integer(readonly=True, description='Количество'),
    'price_at_time': fields.Float(readonly=True, description='Цена на момент заказа'),
    'subtotal': fields.Float(readonly=True, description='Сумма по позиции')
})

order_model = admin_ns.model('Order', {
    'id': fields.Integer(readonly=True, description='ID заказа'),
    'user_id': fields.Integer(readonly=True, description='ID пользователя'),
    'username': fields.String(readonly=True, description='Имя пользователя'),
    'status': fields.String(readonly=True, description='Статус заказа'),
    'total_amount': fields.Float(readonly=True, description='Общая сумма'),
    'shipping_address': fields.String(readonly=True, description='Адрес доставки'),
    'notes': fields.String(readonly=True, description='Примечания'),
    'items': fields.List(fields.Nested(order_item_model), description='Элементы заказа'),
    'created_at': fields.DateTime(readonly=True, description='Дата создания'),
    'updated_at': fields.DateTime(readonly=True, description='Дата обновления')
})

update_order_status_model = admin_ns.model('UpdateOrderStatus', {
    'status': fields.String(required=True, description='Новый статус заказа')
})

stats_model = admin_ns.model('Stats', {
    'total_users': fields.Integer(description='Общее количество пользователей'),
    'total_products': fields.Integer(description='Общее количество товаров'),
    'total_orders': fields.Integer(description='Общее количество заказов'),
    'total_revenue': fields.Float(description='Общая выручка'),
    'pending_orders': fields.Integer(description='Количество заказов в ожидании')
})


def get_current_user():
    """Получение текущего пользователя"""
    username = get_jwt_identity()
    return User.query.filter_by(username=username).first()


def admin_required(f):
    """Декоратор для проверки прав администратора"""
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        if not user or not user.is_admin():
            admin_ns.abort(403, "Admin access required")
        return f(*args, **kwargs)
    return decorated_function


# Старший брат на связи ! - Управление товарами

@admin_ns.route('/products/')
class AdminProductList(Resource):
    @jwt_required()
    @admin_required
    @admin_ns.marshal_list_with(product_model)
    def get(self):
        """Получить список всех товаров (включая неактивные)"""
        products = Product.query.all()
        return products
    
    @jwt_required()
    @admin_required
    @admin_ns.expect(product_create_model)
    @admin_ns.marshal_with(product_model)
    def post(self):
        """Создать новый товар"""
        data = request.get_json()
        
        product = Product(
            name=data['name'],
            description=data.get('description', ''),
            price=data['price'],
            image_url=data.get('image_url', ''),
            category=data.get('category', ''),
            stock_quantity=data.get('stock_quantity', 0),
            is_active=data.get('is_active', True)
        )
        
        db.session.add(product)
        db.session.commit()
        
        return product, 201


@admin_ns.route('/products/<int:product_id>')
class AdminProductDetail(Resource):
    @jwt_required()
    @admin_required
    @admin_ns.marshal_with(product_model)
    def get(self, product_id):
        """Получить информацию о товаре"""
        product = Product.query.get_or_404(product_id)
        return product
    
    @jwt_required()
    @admin_required
    @admin_ns.expect(product_create_model)
    @admin_ns.marshal_with(product_model)
    def put(self, product_id):
        """Обновить товар"""
        product = Product.query.get_or_404(product_id)
        data = request.get_json()
        
        product.name = data['name']
        product.description = data.get('description', product.description)
        product.price = data['price']
        product.image_url = data.get('image_url', product.image_url)
        product.category = data.get('category', product.category)
        product.stock_quantity = data.get('stock_quantity', product.stock_quantity)
        product.is_active = data.get('is_active', product.is_active)
        
        db.session.commit()
        return product
    
    @jwt_required()
    @admin_required
    def delete(self, product_id):
        """Удалить товар"""
        product = Product.query.get_or_404(product_id)
        db.session.delete(product)
        db.session.commit()
        return {'message': 'Product deleted successfully'}, 200


# Тут управление заказами

@admin_ns.route('/orders/')
class AdminOrderList(Resource):
    @jwt_required()
    @admin_required
    @admin_ns.marshal_list_with(order_model)
    def get(self):
        """Получить список всех заказов"""
        orders = Order.query.order_by(Order.created_at.desc()).all()
        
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
                'user_id': order.user_id,
                'username': order.user.username,
                'status': order.status,
                'total_amount': order.total_amount,
                'shipping_address': order.shipping_address,
                'notes': order.notes,
                'items': items_data,
                'created_at': order.created_at,
                'updated_at': order.updated_at
            })
        
        return orders_data


@admin_ns.route('/orders/<int:order_id>')
class AdminOrderDetail(Resource):
    @jwt_required()
    @admin_required
    @admin_ns.marshal_with(order_model)
    def get(self, order_id):
        """Получить информацию о заказе"""
        order = Order.query.get_or_404(order_id)
        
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
            'user_id': order.user_id,
            'username': order.user.username,
            'status': order.status,
            'total_amount': order.total_amount,
            'shipping_address': order.shipping_address,
            'notes': order.notes,
            'items': items_data,
            'created_at': order.created_at,
            'updated_at': order.updated_at
        }
    
    @jwt_required()
    @admin_required
    @admin_ns.expect(update_order_status_model)
    @admin_ns.marshal_with(order_model)
    def put(self, order_id):
        """Обновить статус заказа"""
        order = Order.query.get_or_404(order_id)
        data = request.get_json()
        
        valid_statuses = ['pending', 'confirmed', 'shipped', 'delivered', 'cancelled']
        if data['status'] not in valid_statuses:
            admin_ns.abort(400, f"Invalid status. Must be one of: {valid_statuses}")
        
        order.status = data['status']
        db.session.commit()
        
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
            'user_id': order.user_id,
            'username': order.user.username,
            'status': order.status,
            'total_amount': order.total_amount,
            'shipping_address': order.shipping_address,
            'notes': order.notes,
            'items': items_data,
            'created_at': order.created_at,
            'updated_at': order.updated_at
        }


# Тут братишка идет статистика

@admin_ns.route('/stats')
class AdminStats(Resource):
    @jwt_required()
    @admin_required
    @admin_ns.marshal_with(stats_model)
    def get(self):
        """Получить статистику системы"""
        total_users = User.query.count()
        total_products = Product.query.count()
        total_orders = Order.query.count()
        
        # Общая выручка (только доставленные заказы)
        delivered_orders = Order.query.filter_by(status='delivered').all()
        total_revenue = sum(order.total_amount for order in delivered_orders)
        
        # Заказы в ожидании
        pending_orders = Order.query.filter_by(status='pending').count()
        
        return {
            'total_users': total_users,
            'total_products': total_products,
            'total_orders': total_orders,
            'total_revenue': total_revenue,
            'pending_orders': pending_orders
        }
