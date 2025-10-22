from flask_restx import Namespace, Resource, fields

from models import Product

product_ns = Namespace("products", description="Управление товарами")

# Swagger модели
product_model = product_ns.model(
    "Product",
    {
        "id": fields.Integer(readonly=True, description="ID товара"),
        "name": fields.String(required=True, description="Название товара"),
        "description": fields.String(description="Описание товара"),
        "price": fields.Float(required=True, description="Цена товара"),
        "image_url": fields.String(description="URL изображения"),
        "category": fields.String(description="Категория товара"),
        "stock_quantity": fields.Integer(description="Количество на складе"),
        "is_active": fields.Boolean(description="Активен ли товар"),
        "created_at": fields.DateTime(readonly=True, description="Дата создания"),
        "updated_at": fields.DateTime(readonly=True, description="Дата обновления"),
    },
)

product_create_model = product_ns.model(
    "ProductCreate",
    {
        "name": fields.String(required=True, description="Название товара"),
        "description": fields.String(description="Описание товара"),
        "price": fields.Float(required=True, description="Цена товара"),
        "image_url": fields.String(description="URL изображения"),
        "category": fields.String(description="Категория товара"),
        "stock_quantity": fields.Integer(description="Количество на складе"),
    },
)


@product_ns.route("/")
class ProductList(Resource):
    @product_ns.marshal_list_with(product_model)
    def get(self):
        """Получить список всех активных товаров"""
        products = Product.query.filter_by(is_active=True).all()
        return products


@product_ns.route("/<int:product_id>")
class ProductDetail(Resource):
    @product_ns.marshal_with(product_model)
    def get(self, product_id):
        """Получить информацию о конкретном товаре"""
        product = Product.query.get_or_404(product_id)
        if not product.is_active:
            product_ns.abort(404, "Product not found")
        return product
