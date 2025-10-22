from flask_jwt_extended import JWTManager
from flask_restx import Api
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
jwt = JWTManager()
api = Api(
    title='Shopping Cart API',
    version='1.0',
    description='API для системы корзины покупок',
    doc='/api/docs/',
    prefix='/api'
)
