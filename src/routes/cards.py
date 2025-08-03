from flask import Blueprint, request, jsonify
from src.models.user import db, NFCCard
from src.routes.auth import token_required, log_activity

cards_bp = Blueprint('cards', __name__)

@cards_bp.route('/cards', methods=['GET'])
@token_required
def get_cards(current_user):
    try:
        cards = NFCCard.query.filter_by(user_id=current_user.id).all()
        
        return jsonify({
            'success': True,
            'data': {
                'cards': [card.to_dict() for card in cards]
            },
            'message': 'Tarjetas obtenidas exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@cards_bp.route('/cards', methods=['POST'])
@token_required
def create_card(current_user):
    try:
        data = request.get_json()
        
        if not data.get('card_name'):
            return jsonify({
                'success': False,
                'error': {'message': 'El nombre de la tarjeta es requerido'}
            }), 400
        
        # Crear nueva tarjeta NFC
        card = NFCCard(
            user_id=current_user.id,
            card_name=data['card_name'],
            currency=data.get('currency', 'USD')
        )
        
        db.session.add(card)
        db.session.commit()
        
        # Registrar actividad
        log_activity(current_user.id, 'card_created', f'Tarjeta creada: {card.card_name}')
        
        return jsonify({
            'success': True,
            'data': {
                'card': card.to_dict()
            },
            'message': 'Tarjeta creada exitosamente'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@cards_bp.route('/cards/<int:card_id>', methods=['GET'])
@token_required
def get_card(current_user, card_id):
    try:
        card = NFCCard.query.filter_by(id=card_id, user_id=current_user.id).first()
        
        if not card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta no encontrada'}
            }), 404
        
        return jsonify({
            'success': True,
            'data': {
                'card': card.to_dict()
            },
            'message': 'Tarjeta obtenida exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@cards_bp.route('/cards/<int:card_id>', methods=['PUT'])
@token_required
def update_card(current_user, card_id):
    try:
        card = NFCCard.query.filter_by(id=card_id, user_id=current_user.id).first()
        
        if not card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta no encontrada'}
            }), 404
        
        data = request.get_json()
        
        # Actualizar campos permitidos
        if 'card_name' in data:
            card.card_name = data['card_name']
        if 'is_active' in data:
            card.is_active = data['is_active']
        
        db.session.commit()
        
        # Registrar actividad
        log_activity(current_user.id, 'card_updated', f'Tarjeta actualizada: {card.card_name}')
        
        return jsonify({
            'success': True,
            'data': {
                'card': card.to_dict()
            },
            'message': 'Tarjeta actualizada exitosamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@cards_bp.route('/cards/<int:card_id>', methods=['DELETE'])
@token_required
def delete_card(current_user, card_id):
    try:
        card = NFCCard.query.filter_by(id=card_id, user_id=current_user.id).first()
        
        if not card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta no encontrada'}
            }), 404
        
        # Desactivar en lugar de eliminar
        card.is_active = False
        db.session.commit()
        
        # Registrar actividad
        log_activity(current_user.id, 'card_deactivated', f'Tarjeta desactivada: {card.card_name}')
        
        return jsonify({
            'success': True,
            'message': 'Tarjeta desactivada exitosamente'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

