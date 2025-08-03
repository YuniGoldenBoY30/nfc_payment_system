from flask import Blueprint, request, jsonify
from src.models.user import db, User, Referral
from src.routes.auth import token_required, log_activity

user_bp = Blueprint('user', __name__)

@user_bp.route('/user/profile', methods=['GET'])
@token_required
def get_profile(current_user):
    try:
        return jsonify({
            'success': True,
            'data': {
                'user': current_user.to_dict()
            },
            'message': 'Perfil obtenido exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@user_bp.route('/user/profile', methods=['PUT'])
@token_required
def update_profile(current_user):
    try:
        data = request.get_json()
        
        # Actualizar campos permitidos
        if 'first_name' in data:
            current_user.first_name = data['first_name']
        if 'last_name' in data:
            current_user.last_name = data['last_name']
        if 'phone' in data:
            current_user.phone = data['phone']
        
        db.session.commit()
        
        # Registrar actividad
        log_activity(current_user.id, 'profile_updated', 'Perfil actualizado')
        
        return jsonify({
            'success': True,
            'data': {
                'user': current_user.to_dict()
            },
            'message': 'Perfil actualizado exitosamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@user_bp.route('/user/referrals', methods=['GET'])
@token_required
def get_referrals(current_user):
    try:
        referrals = Referral.query.filter_by(referrer_id=current_user.id).all()
        
        referrals_data = []
        for referral in referrals:
            referred_user = User.query.get(referral.referred_id)
            referral_data = referral.to_dict()
            referral_data['referred_user'] = {
                'id': referred_user.id,
                'email': referred_user.email,
                'first_name': referred_user.first_name,
                'last_name': referred_user.last_name,
                'created_at': referred_user.created_at.isoformat() if referred_user.created_at else None
            }
            referrals_data.append(referral_data)
        
        return jsonify({
            'success': True,
            'data': {
                'referrals': referrals_data
            },
            'message': 'Referidos obtenidos exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@user_bp.route('/user/referral-stats', methods=['GET'])
@token_required
def get_referral_stats(current_user):
    try:
        referrals = Referral.query.filter_by(referrer_id=current_user.id).all()
        
        total_referrals = len(referrals)
        total_deposits = sum(float(r.total_deposits) for r in referrals)
        total_commission = sum(float(r.commission_earned) for r in referrals)
        active_referrals = len([r for r in referrals if r.status == 'active'])
        
        return jsonify({
            'success': True,
            'data': {
                'referral_code': current_user.referral_code,
                'total_referrals': total_referrals,
                'active_referrals': active_referrals,
                'total_deposits': total_deposits,
                'total_commission': total_commission
            },
            'message': 'Estadísticas de referidos obtenidas exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@user_bp.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify(user.to_dict())

@user_bp.route('/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    user = User.query.get_or_404(user_id)
    data = request.json
    user.username = data.get('username', user.username)
    user.email = data.get('email', user.email)
    db.session.commit()
    return jsonify(user.to_dict())

@user_bp.route('/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return '', 204
