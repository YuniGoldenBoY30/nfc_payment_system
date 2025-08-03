"""
Rutas para el manejo de funcionalidades NFC
"""

import time
from flask import Blueprint, request, jsonify
from src.services.nfc_service import nfc_service, merchant_simulator
from src.models.user import db, NFCCard, Transaction
from src.routes.auth import token_required
import logging

nfc_bp = Blueprint('nfc', __name__)

@nfc_bp.route('/generate-token', methods=['POST'])
@token_required
def generate_nfc_token(current_user):
    """
    Genera un token NFC para una transacción
    """
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        if 'card_id' not in data or 'amount' not in data:
            return jsonify({
                'success': False,
                'error': {'message': 'card_id y amount son requeridos'}
            }), 400
        
        # Verificar que la tarjeta pertenece al usuario
        card = NFCCard.query.filter_by(
            id=data['card_id'],
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta no encontrada o inactiva'}
            }), 404
        
        # Validar monto
        try:
            amount = float(data['amount'])
            if amount <= 0:
                raise ValueError("El monto debe ser mayor a 0")
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'error': {'message': 'Monto inválido'}
            }), 400
        
        # Generar token NFC
        result = nfc_service.generate_nfc_token(
            card_id=card.id,
            amount=amount,
            merchant_id=data.get('merchant_id')
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'data': {
                    'nfc_token': result['nfc_token'],
                    'expires_at': result['expires_at'],
                    'qr_code_data': result['qr_code_data'],
                    'amount': amount,
                    'currency': card.currency
                }
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': {'message': result['error']}
            }), 400
            
    except Exception as e:
        logging.error(f"Error generating NFC token: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500


@nfc_bp.route('/validate-transaction', methods=['POST'])
def validate_nfc_transaction():
    """
    Valida una transacción NFC (endpoint público para comerciantes)
    """
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        if 'nfc_token' not in data:
            return jsonify({
                'success': False,
                'error': {'message': 'nfc_token es requerido'}
            }), 400
        
        # Validar transacción
        result = nfc_service.validate_nfc_transaction(
            nfc_token=data['nfc_token'],
            merchant_data=data.get('merchant_data')
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'data': {
                    'transaction_id': result['transaction_id'],
                    'amount': result['amount'],
                    'currency': result['currency'],
                    'status': 'approved',
                    'receipt': result['merchant_receipt']
                }
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': {'message': result['error']}
            }), 400
            
    except Exception as e:
        logging.error(f"Error validating NFC transaction: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500


@nfc_bp.route('/card-info/<int:card_id>', methods=['GET'])
@token_required
def get_card_nfc_info(current_user, card_id):
    """
    Obtiene información NFC de una tarjeta
    """
    try:
        # Verificar que la tarjeta pertenece al usuario
        card = NFCCard.query.filter_by(
            id=card_id,
            user_id=current_user.id
        ).first()
        
        if not card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta no encontrada'}
            }), 404
        
        # Obtener información NFC
        result = nfc_service.get_card_nfc_info(card_id)
        
        if result['success']:
            return jsonify({
                'success': True,
                'data': result['nfc_info']
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': {'message': result['error']}
            }), 400
            
    except Exception as e:
        logging.error(f"Error getting card NFC info: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500


@nfc_bp.route('/simulate-payment', methods=['POST'])
@token_required
def simulate_nfc_payment(current_user):
    """
    Simula un pago NFC para demostración
    """
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['card_id', 'amount']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'error': {'message': f'Campo requerido: {field}'}
                }), 400
        
        # Verificar que la tarjeta pertenece al usuario
        card = NFCCard.query.filter_by(
            id=data['card_id'],
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta no encontrada o inactiva'}
            }), 404
        
        # Validar monto
        try:
            amount = float(data['amount'])
            if amount <= 0:
                raise ValueError("El monto debe ser mayor a 0")
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'error': {'message': 'Monto inválido'}
            }), 400
        
        # Simular pago NFC
        result = merchant_simulator.process_payment(
            card_id=card.id,
            amount=amount,
            description=data.get('description', 'Compra en tienda demo')
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'data': {
                    'message': result['message'],
                    'transaction_id': result['transaction_id'],
                    'amount': result['amount'],
                    'new_balance': result['new_balance'],
                    'receipt': result['receipt']
                }
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': {'message': result['error']}
            }), 400
            
    except Exception as e:
        logging.error(f"Error simulating NFC payment: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500


@nfc_bp.route('/merchant/history', methods=['GET'])
def get_merchant_history():
    """
    Obtiene historial de transacciones del comerciante (simulado)
    """
    try:
        limit = request.args.get('limit', 10, type=int)
        
        history = merchant_simulator.get_transaction_history(limit)
        
        return jsonify({
            'success': True,
            'data': {
                'transactions': history,
                'merchant_info': merchant_simulator.merchant_info
            }
        }), 200
        
    except Exception as e:
        logging.error(f"Error getting merchant history: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500


@nfc_bp.route('/transfer', methods=['POST'])
@token_required
def transfer_funds(current_user):
    """
    Transfiere fondos entre tarjetas NFC
    """
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['from_card_id', 'to_card_number', 'amount']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'error': {'message': f'Campo requerido: {field}'}
                }), 400
        
        # Verificar tarjeta origen
        from_card = NFCCard.query.filter_by(
            id=data['from_card_id'],
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not from_card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta origen no encontrada o inactiva'}
            }), 404
        
        # Verificar tarjeta destino
        to_card = NFCCard.query.filter_by(
            card_number=data['to_card_number'],
            is_active=True
        ).first()
        
        if not to_card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta destino no encontrada'}
            }), 404
        
        # Validar que no sea la misma tarjeta
        if from_card.id == to_card.id:
            return jsonify({
                'success': False,
                'error': {'message': 'No puedes transferir a la misma tarjeta'}
            }), 400
        
        # Validar monto
        try:
            amount = float(data['amount'])
            if amount <= 0:
                raise ValueError("El monto debe ser mayor a 0")
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'error': {'message': 'Monto inválido'}
            }), 400
        
        # Verificar saldo suficiente
        if from_card.balance < amount:
            return jsonify({
                'success': False,
                'error': {'message': 'Saldo insuficiente'}
            }), 400
        
        # Realizar transferencia
        # Transacción de salida
        outgoing_transaction = Transaction(
            user_id=current_user.id,
            card_id=from_card.id,
            transaction_type='transfer',
            amount=-amount,
            currency=from_card.currency,
            status='completed',
            payment_method='transfer',
            description=f'Transferencia a tarjeta {to_card.card_number[-4:]}',
            external_transaction_id=f'transfer_{int(time.time())}'
        )
        
        # Transacción de entrada
        incoming_transaction = Transaction(
            user_id=to_card.user_id,
            card_id=to_card.id,
            transaction_type='transfer',
            amount=amount,
            currency=to_card.currency,
            status='completed',
            payment_method='transfer',
            description=f'Transferencia desde tarjeta {from_card.card_number[-4:]}',
            external_transaction_id=f'transfer_{int(time.time())}'
        )
        
        # Actualizar saldos
        from_card.balance -= amount
        to_card.balance += amount
        
        # Guardar en base de datos
        db.session.add(outgoing_transaction)
        db.session.add(incoming_transaction)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': {
                'message': 'Transferencia completada exitosamente',
                'transaction_id': outgoing_transaction.id,
                'amount': amount,
                'from_card_new_balance': from_card.balance,
                'to_card_last_four': to_card.card_number[-4:]
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error transferring funds: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500

