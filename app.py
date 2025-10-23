import os

from flask import Flask
from flask_cors import CORS

from extensions import api, db, jwt


def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///shop.db"
    app.config["JWT_SECRET_KEY"] = "secretkey"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    CORS(app)

    db.init_app(app)
    jwt.init_app(app)
    api.init_app(app)

    from routes.admin_routes import admin_ns
    from routes.auth_routes import auth_ns
    from routes.cart_routes import cart_ns
    from routes.order_routes import order_ns
    from routes.product_routes import product_ns

    api.add_namespace(auth_ns, path="/auth")
    api.add_namespace(product_ns, path="/products")
    api.add_namespace(cart_ns, path="/cart")
    api.add_namespace(order_ns, path="/orders")
    api.add_namespace(admin_ns, path="/admin")

    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
