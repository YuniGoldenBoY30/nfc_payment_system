from flask import Blueprint, request, jsonify
from src.models.user import db, Transaction, NFCCard, Deposit, Referral
from src.routes.auth import token_required, log_activity
from datetime import datetime
from decimal import Decimal

transactions_bp = Blueprint('transactions', __name__)

@transactions_bp.route('/transactions', methods=['GET'])
@token_required
def get_transactions(current_user):
    try:
        # Parámetros de consulta
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        transaction_type = request.args.get('type')
        status = request.args.get('status')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        # Construir consulta
        query = Transaction.query.filter_by(user_id=current_user.id)
        
        if transaction_type:
            query = query.filter_by(transaction_type=transaction_type)
        if status:
            query = query.filter_by(status=status)
        if start_date:
            query = query.filter(Transaction.created_at >= datetime.fromisoformat(start_date))
        if end_date:
            query = query.filter(Transaction.created_at <= datetime.fromisoformat(end_date))
        
        # Paginación
        transactions = query.order_by(Transaction.created_at.desc()).paginate(
            page=page, per_page=limit, error_out=False
        )
        
        return jsonify({
            'success': True,
            'data': {
                'transactions': [t.to_dict() for t in transactions.items],
                'pagination': {
                    'page': page,
                    'pages': transactions.pages,
                    'per_page': limit,
                    'total': transactions.total
                }
            },
            'message': 'Transacciones obtenidas exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@transactions_bp.route('/transactions/<int:transaction_id>', methods=['GET'])
@token_required
def get_transaction(current_user, transaction_id):
    try:
        transaction = Transaction.query.filter_by(
            id=transaction_id, 
            user_id=current_user.id
        ).first()
        
        if not transaction:
            return jsonify({
                'success': False,
                'error': {'message': 'Transacción no encontrada'}
            }), 404
        
        return jsonify({
            'success': True,
            'data': {
                'transaction': transaction.to_dict()
            },
            'message': 'Transacción obtenida exitosamente'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@transactions_bp.route('/transactions/deposit', methods=['POST'])
@token_required
def create_deposit(current_user):
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['card_id', 'amount', 'currency', 'payment_method', 'payment_gateway']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': {'message': f'El campo {field} es requerido'}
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
        amount = Decimal(str(data['amount']))
        if amount <= 0:
            return jsonify({
                'success': False,
                'error': {'message': 'El monto debe ser mayor a 0'}
            }), 400
        
        # Crear transacción
        transaction = Transaction(
            user_id=current_user.id,
            card_id=card.id,
            transaction_type='deposit',
            amount=amount,
            currency=data['currency'],
            payment_method=data['payment_method'],
            payment_gateway=data['payment_gateway'],
            description=data.get('description', f'Depósito a tarjeta {card.card_name}')
        )
        
        db.session.add(transaction)
        db.session.flush()  # Para obtener el ID de la transacción
        
        # Crear registro de depósito
        deposit = Deposit(
            transaction_id=transaction.id,
            user_id=current_user.id,
            card_id=card.id,
            amount=amount,
            currency=data['currency'],
            payment_method=data['payment_method'],
            payment_gateway=data['payment_gateway']
        )
        
        db.session.add(deposit)
        db.session.commit()
        
        # Registrar actividad
        log_activity(
            current_user.id, 
            'deposit_initiated', 
            f'Depósito iniciado: {amount} {data["currency"]} a tarjeta {card.card_name}'
        )
        
        return jsonify({
            'success': True,
            'data': {
                'transaction': transaction.to_dict(),
                'deposit': deposit.to_dict()
            },
            'message': 'Depósito iniciado exitosamente'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@transactions_bp.route('/transactions/transfer', methods=['POST'])
@token_required
def create_transfer(current_user):
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['from_card_id', 'to_card_id', 'amount']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': {'message': f'El campo {field} es requerido'}
                }), 400
        
        # Verificar que ambas tarjetas pertenecen al usuario
        from_card = NFCCard.query.filter_by(
            id=data['from_card_id'], 
            user_id=current_user.id,
            is_active=True
        ).first()
        
        to_card = NFCCard.query.filter_by(
            id=data['to_card_id'], 
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not from_card or not to_card:
            return jsonify({
                'success': False,
                'error': {'message': 'Una o ambas tarjetas no fueron encontradas o están inactivas'}
            }), 404
        
        if from_card.id == to_card.id:
            return jsonify({
                'success': False,
                'error': {'message': 'No se puede transferir a la misma tarjeta'}
            }), 400
        
        # Validar monto y saldo
        amount = Decimal(str(data['amount']))
        if amount <= 0:
            return jsonify({
                'success': False,
                'error': {'message': 'El monto debe ser mayor a 0'}
            }), 400
        
        if from_card.balance < amount:
            return jsonify({
                'success': False,
                'error': {'message': 'Saldo insuficiente en la tarjeta origen'}
            }), 400
        
        # Realizar transferencia
        from_card.balance -= amount
        to_card.balance += amount
        
        # Crear transacciones (débito y crédito)
        debit_transaction = Transaction(
            user_id=current_user.id,
            card_id=from_card.id,
            transaction_type='transfer',
            amount=-amount,  # Negativo para débito
            currency=from_card.currency,
            status='completed',
            description=data.get('description', f'Transferencia a {to_card.card_name}')
        )
        
        credit_transaction = Transaction(
            user_id=current_user.id,
            card_id=to_card.id,
            transaction_type='transfer',
            amount=amount,  # Positivo para crédito
            currency=to_card.currency,
            status='completed',
            description=data.get('description', f'Transferencia desde {from_card.card_name}')
        )
        
        db.session.add(debit_transaction)
        db.session.add(credit_transaction)
        db.session.commit()
        
        # Registrar actividad
        log_activity(
            current_user.id, 
            'transfer_completed', 
            f'Transferencia: {amount} {from_card.currency} de {from_card.card_name} a {to_card.card_name}'
        )
        
        return jsonify({
            'success': True,
            'data': {
                'debit_transaction': debit_transaction.to_dict(),
                'credit_transaction': credit_transaction.to_dict(),
                'from_card': from_card.to_dict(),
                'to_card': to_card.to_dict()
            },
            'message': 'Transferencia completada exitosamente'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

@transactions_bp.route('/transactions/cash-deposit', methods=['POST'])
@token_required
def create_cash_deposit(current_user):
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['referred_user_id', 'card_id', 'amount', 'currency']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': {'message': f'El campo {field} es requerido'}
                }), 400
        
        # Verificar que el usuario referido existe y está bajo el usuario actual
        referral = Referral.query.filter_by(
            referrer_id=current_user.id,
            referred_id=data['referred_user_id'],
            status='active'
        ).first()
        
        if not referral:
            return jsonify({
                'success': False,
                'error': {'message': 'Usuario referido no encontrado o relación inactiva'}
            }), 404
        
        # Verificar que la tarjeta pertenece al usuario referido
        card = NFCCard.query.filter_by(
            id=data['card_id'], 
            user_id=data['referred_user_id'],
            is_active=True
        ).first()
        
        if not card:
            return jsonify({
                'success': False,
                'error': {'message': 'Tarjeta no encontrada o inactiva'}
            }), 404
        
        # Validar monto
        amount = Decimal(str(data['amount']))
        if amount <= 0:
            return jsonify({
                'success': False,
                'error': {'message': 'El monto debe ser mayor a 0'}
            }), 400
        
        # Actualizar saldo de la tarjeta
        card.balance += amount
        
        # Crear transacción
        transaction = Transaction(
            user_id=data['referred_user_id'],
            card_id=card.id,
            transaction_type='deposit',
            amount=amount,
            currency=data['currency'],
            payment_method='cash',
            status='completed',
            description=data.get('description', f'Depósito en efectivo por referido {current_user.email}')
        )
        
        db.session.add(transaction)
        
        # Actualizar estadísticas de referido
        referral.total_deposits += amount
        
        db.session.commit()
        
        # Registrar actividad para ambos usuarios
        log_activity(
            current_user.id, 
            'cash_deposit_made', 
            f'Depósito en efectivo realizado: {amount} {data["currency"]} para usuario {data["referred_user_id"]}'
        )
        
        log_activity(
            data['referred_user_id'], 
            'cash_deposit_received', 
            f'Depósito en efectivo recibido: {amount} {data["currency"]} de referido {current_user.email}'
        )
        
        return jsonify({
            'success': True,
            'data': {
                'transaction': transaction.to_dict(),
                'card': card.to_dict()
            },
            'message': 'Depósito en efectivo registrado exitosamente'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': {'message': f'Error interno del servidor: {str(e)}'}
        }), 500

