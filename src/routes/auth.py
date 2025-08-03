from flask import Blueprint, request, jsonify, current_app
from src.models.user import db, User, ActivityLog, Referral
from functools import wraps
import jwt
from datetime import datetime, timedelta

auth_bp = Blueprint('auth', __name__)

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization')
        
        if auth_header:
            try:
                token = auth_header.split(" ")[1]  # Bearer <token>
            except IndexError:
                return jsonify({'success': False, 'error': {'message': 'Token inválido'}}), 401
        
        if not token:
            return jsonify({'success': False, 'error': {'message': 'Token requerido'}}), 401
        
        try:
            data = jwt.decode(token, current_app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = User.query.get(data['user_id'])
            if not current_user or not current_user.is_active:
                return jsonify({'success': False, 'error': {'message': 'Usuario no válido'}}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({'success': False, 'error': {'message': 'Token expirado'}}), 401
        except jwt.InvalidTokenError:
            return jsonify({'success': False, 'error': {'message': 'Token inválido'}}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated

def log_activity(user_id, action, details=None):
    """Registrar actividad del usuario"""
    try:
        log = ActivityLog(
            user_id=user_id,
            action=action,
            details=details,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        print(f"Error logging activity: {e}")

@auth_bp.route('/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['email', 'password', 'first_name', 'last_name']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': {'message': f'El campo {field} es requerido'}
                }), 400
        
        # Verificar si el usuario ya existe
        if User.query.filter_by(email=data['email']).first():
            return jsonify({
                'success': False,
                'error': {'message': 'El email ya está registrado'}
            }), 400
        
        # Verificar código de referido si se proporciona
        referrer = None
        if data.get('referral_code'):
            referrer = User.query.filter_by(referral_code=data['referral_code']).first()
            if not referrer:
                return jsonify({
                    'success': False,
                    'error': {'message': 'Código de referido inválido'}
                }), 400
        
        # Crear nuevo usuario
        user = User(
            email=data['email'],
            first_name=data['first_name'],
            last_name=data['last_name'],
            phone=data.get('phone'),
            referred_by=referrer.id if referrer else None
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.commit()
        
        # Crear relación de referido si aplica
        if referrer:
            referral = Referral(
                referrer_id=referrer.id,
                referred_id=user.id,
                referral_code=data['referral_code']
            )
            db.session.add(referral)
            db.session.commit()
        
        # Registrar actividad
        log_activity(user.id, 'user_registered', f'Usuario registrado con email: {user.email}')
        
        # Generar token
        token = jwt.encode({
            'user_id': user.id,
            'exp': datetime.utcnow() + timedelta(days=30)
        }, current_app.config['SECRET_KEY'], algorithm='HS256')
        
        return jsonify({
            'success': True,
            'data': {
                'user': user.to_dict(),
                'token': token
            },
            'message': 'Usuario registrado exitosamente'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@auth_bp.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        
        if not data.get('email') or not data.get('password'):
            return jsonify({
                'success': False,
                'error': {'message': 'Email y contraseña son requeridos'}
            }), 400
        
        user = User.query.filter_by(email=data['email']).first()
        
        if not user or not user.check_password(data['password']):
            return jsonify({
                'success': False,
                'error': {'message': 'Credenciales inválidas'}
            }), 401
        
        if not user.is_active:
            return jsonify({
                'success': False,
                'error': {'message': 'Cuenta desactivada'}
            }), 401
        
        # Registrar actividad
        log_activity(user.id, 'user_login', f'Usuario inició sesión: {user.email}')
        
        # Generar token
        token = jwt.encode({
            'user_id': user.id,
            'exp': datetime.utcnow() + timedelta(days=30)
        }, current_app.config['SECRET_KEY'], algorithm='HS256')
        
        return jsonify({
            'success': True,
            'data': {
                'user': user.to_dict(),
                'token': token
            },
            'message': 'Inicio de sesión exitoso'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@auth_bp.route('/logout', methods=['POST'])
@token_required
def logout(current_user):
    try:
        # Registrar actividad
        log_activity(current_user.id, 'user_logout', f'Usuario cerró sesión: {current_user.email}')
        
        return jsonify({
            'success': True,
            'message': 'Sesión cerrada exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@auth_bp.route('/verify-token', methods=['GET'])
@token_required
def verify_token(current_user):
    try:
        return jsonify({
            'success': True,
            'data': {
                'user': current_user.to_dict()
            },
            'message': 'Token válido'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

