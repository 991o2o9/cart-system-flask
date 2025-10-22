from flask import request
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from flask_restx import Namespace, Resource, fields

from extensions import db
from models import User, Cart

auth_ns = Namespace('auth', description='Аутентификация пользователей')

# Swagger модели
user_model = auth_ns.model('User', {
    'id': fields.Integer(readonly=True, description='ID пользователя'),
    'username': fields.String(required=True, description='Имя пользователя'),
    'role': fields.String(description='Роль пользователя'),
    'created_at': fields.DateTime(readonly=True, description='Дата создания')
})

register_model = auth_ns.model('Register', {
    'username': fields.String(required=True, description='Имя пользователя'),
    'password': fields.String(required=True, description='Пароль')
})

login_model = auth_ns.model('Login', {
    'username': fields.String(required=True, description='Имя пользователя'),
    'password': fields.String(required=True, description='Пароль')
})

token_model = auth_ns.model('Token', {
    'access_token': fields.String(description='JWT токен')
})


@auth_ns.route('/register')
class Register(Resource):
    @auth_ns.expect(register_model)
    @auth_ns.marshal_with(user_model)
    def post(self):
        """Регистрация нового пользователя"""
        data = request.get_json()
        if not data.get("username") or not data.get("password"):
            auth_ns.abort(400, "Missing fields")

        if User.query.filter_by(username=data["username"]).first():
            auth_ns.abort(400, "User already exists")

        user = User(username=data["username"])
        user.set_password(data["password"])
        
        db.session.add(user)
        db.session.flush()  # Получаем ID пользователя
        
        # Создаем корзину для нового пользователя
        cart = Cart(user_id=user.id)
        db.session.add(cart)
        db.session.commit()

        return user, 201


@auth_ns.route('/login')
class Login(Resource):
    @auth_ns.expect(login_model)
    @auth_ns.marshal_with(token_model)
    def post(self):
        """Вход в систему"""
        data = request.get_json()
        user = User.query.filter_by(username=data["username"]).first()

        if not user or not user.check_password(data["password"]):
            auth_ns.abort(401, "Invalid credentials")

        token = create_access_token(identity=user.username)
        return {"access_token": token}, 200


@auth_ns.route('/me')
class Me(Resource):
    @jwt_required()
    @auth_ns.marshal_with(user_model)
    def get(self):
        """Получить информацию о текущем пользователе"""
        username = get_jwt_identity()
        user = User.query.filter_by(username=username).first()
        if not user:
            auth_ns.abort(404, "User not found")
        return user
