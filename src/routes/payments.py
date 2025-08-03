"""
Rutas para el manejo de pagos y webhooks de pasarelas
"""

from flask import Blueprint, request, jsonify, redirect, render_template_string
from src.services.payment_gateway import payment_processor
from src.models.user import db, NFCCard, Transaction, User
from src.routes.auth import token_required
import logging

payments_bp = Blueprint('payments', __name__)

@payments_bp.route('/create-payment', methods=['POST'])
@token_required
def create_payment(current_user):
    """
    Crea un nuevo pago en la pasarela seleccionada
    """
    try:
        data = request.get_json()
        
        # Validar datos requeridos
        required_fields = ['card_id', 'amount', 'currency', 'payment_method', 'payment_gateway']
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
        amount = float(data['amount'])
        if amount <= 0:
            return jsonify({
                'success': False,
                'error': {'message': 'El monto debe ser mayor a 0'}
            }), 400
        
        # Procesar el pago
        result = payment_processor.process_deposit(
            user_id=current_user.id,
            card_id=card.id,
            amount=amount,
            currency=data['currency'],
            payment_method=data['payment_method'],
            gateway=data['payment_gateway']
        )
        
        if result['success']:
            # Crear registro de transacción pendiente
            transaction = Transaction(
                user_id=current_user.id,
                card_id=card.id,
                transaction_type='deposit',
                amount=amount,
                currency=data['currency'],
                status='pending',
                payment_method=data['payment_method'],
                payment_gateway=data['payment_gateway'],
                external_payment_id=result['payment_id'],
                description=f'Depósito vía {data["payment_method"]}'
            )
            
            db.session.add(transaction)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'data': {
                    'payment_id': result['payment_id'],
                    'payment_url': result['payment_url'],
                    'expires_at': result['expires_at'],
                    'supported_methods': result.get('supported_methods', []),
                    'transaction_id': transaction.id
                }
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': {'message': result['error']}
            }), 400
            
    except Exception as e:
        logging.error(f"Error creating payment: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500


@payments_bp.route('/verify-payment/<payment_id>', methods=['GET'])
@token_required
def verify_payment(current_user, payment_id):
    """
    Verifica el estado de un pago
    """
    try:
        # Buscar la transacción
        transaction = Transaction.query.filter_by(
            external_payment_id=payment_id,
            user_id=current_user.id
        ).first()
        
        if not transaction:
            return jsonify({
                'success': False,
                'error': {'message': 'Transacción no encontrada'}
            }), 404
        
        # Verificar el pago en la pasarela
        result = payment_processor.confirm_payment(
            payment_id=payment_id,
            gateway=transaction.payment_gateway
        )
        
        if result['success'] and result['status'] == 'completed':
            # Actualizar la transacción
            transaction.status = 'completed'
            transaction.external_transaction_id = result.get('transaction_id')
            
            # Actualizar el saldo de la tarjeta
            card = NFCCard.query.get(transaction.card_id)
            if card:
                card.balance += transaction.amount
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'data': {
                    'status': 'completed',
                    'amount': transaction.amount,
                    'currency': transaction.currency,
                    'new_balance': card.balance if card else 0,
                    'transaction_id': result.get('transaction_id')
                }
            }), 200
        else:
            # Actualizar estado si es necesario
            if transaction.status != result.get('status', 'pending'):
                transaction.status = result.get('status', 'pending')
                db.session.commit()
            
            return jsonify({
                'success': True,
                'data': {
                    'status': result.get('status', 'pending'),
                    'error': result.get('error')
                }
            }), 200
            
    except Exception as e:
        logging.error(f"Error verifying payment: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500


@payments_bp.route('/webhooks/crypto_com', methods=['POST'])
def crypto_com_webhook():
    """
    Webhook para Crypto.com Pay
    """
    try:
        webhook_data = request.get_json()
        
        # Procesar el webhook
        result = payment_processor.gateway_service.handle_webhook('crypto_com', webhook_data)
        
        if result.get('verified'):
            # Buscar la transacción
            transaction = Transaction.query.filter_by(
                external_payment_id=result['payment_id']
            ).first()
            
            if transaction:
                # Actualizar estado
                transaction.status = result['status']
                
                if result['status'] == 'completed':
                    # Actualizar saldo de la tarjeta
                    card = NFCCard.query.get(transaction.card_id)
                    if card:
                        card.balance += transaction.amount
                
                db.session.commit()
        
        return jsonify({'success': True}), 200
        
    except Exception as e:
        logging.error(f"Error processing Crypto.com webhook: {str(e)}")
        return jsonify({'success': False}), 500


@payments_bp.route('/webhooks/cryptomus', methods=['POST'])
def cryptomus_webhook():
    """
    Webhook para Cryptomus
    """
    try:
        webhook_data = request.get_json()
        
        # Procesar el webhook
        result = payment_processor.gateway_service.handle_webhook('cryptomus', webhook_data)
        
        if result.get('verified'):
            # Buscar la transacción
            transaction = Transaction.query.filter_by(
                external_payment_id=result['payment_id']
            ).first()
            
            if transaction:
                # Actualizar estado
                transaction.status = result['status']
                
                if result['status'] == 'completed':
                    # Actualizar saldo de la tarjeta
                    card = NFCCard.query.get(transaction.card_id)
                    if card:
                        card.balance += transaction.amount
                
                db.session.commit()
        
        return jsonify({'success': True}), 200
        
    except Exception as e:
        logging.error(f"Error processing Cryptomus webhook: {str(e)}")
        return jsonify({'success': False}), 500


@payments_bp.route('/success')
def payment_success():
    """
    Página de éxito del pago
    """
    card_id = request.args.get('card_id')
    
    success_page = """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Pago Exitoso - NFC Pay</title>
        <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
        <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    </head>
    <body class="bg-gray-50 min-h-screen flex items-center justify-center">
        <div class="max-w-md w-full bg-white rounded-lg shadow-lg p-8 text-center">
            <div class="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <i class="fas fa-check text-green-600 text-2xl"></i>
            </div>
            <h1 class="text-2xl font-bold text-gray-900 mb-2">¡Pago Exitoso!</h1>
            <p class="text-gray-600 mb-6">Tu depósito ha sido procesado correctamente y se ha agregado a tu tarjeta NFC.</p>
            <button onclick="window.close()" class="bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 transition duration-300">
                <i class="fas fa-times mr-2"></i>Cerrar Ventana
            </button>
            <script>
                // Notificar a la ventana padre si existe
                if (window.opener) {
                    window.opener.postMessage({
                        type: 'payment_success',
                        card_id: '{{ card_id }}'
                    }, '*');
                }
                
                // Auto-cerrar después de 5 segundos
                setTimeout(() => {
                    window.close();
                }, 5000);
            </script>
        </div>
    </body>
    </html>
    """
    
    return render_template_string(success_page, card_id=card_id)


@payments_bp.route('/cancel')
def payment_cancel():
    """
    Página de cancelación del pago
    """
    card_id = request.args.get('card_id')
    
    cancel_page = """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Pago Cancelado - NFC Pay</title>
        <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
        <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    </head>
    <body class="bg-gray-50 min-h-screen flex items-center justify-center">
        <div class="max-w-md w-full bg-white rounded-lg shadow-lg p-8 text-center">
            <div class="w-16 h-16 bg-yellow-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <i class="fas fa-exclamation-triangle text-yellow-600 text-2xl"></i>
            </div>
            <h1 class="text-2xl font-bold text-gray-900 mb-2">Pago Cancelado</h1>
            <p class="text-gray-600 mb-6">El pago ha sido cancelado. Puedes intentar nuevamente cuando desees.</p>
            <button onclick="window.close()" class="bg-gray-600 text-white px-6 py-3 rounded-lg hover:bg-gray-700 transition duration-300">
                <i class="fas fa-times mr-2"></i>Cerrar Ventana
            </button>
            <script>
                // Notificar a la ventana padre si existe
                if (window.opener) {
                    window.opener.postMessage({
                        type: 'payment_cancelled',
                        card_id: '{{ card_id }}'
                    }, '*');
                }
                
                // Auto-cerrar después de 3 segundos
                setTimeout(() => {
                    window.close();
                }, 3000);
            </script>
        </div>
    </body>
    </html>
    """
    
    return render_template_string(cancel_page, card_id=card_id)


@payments_bp.route('/supported-methods/<gateway>', methods=['GET'])
def get_supported_methods(gateway):
    """
    Obtiene los métodos de pago soportados por una pasarela
    """
    try:
        if gateway == 'crypto_com':
            methods = [
                {'id': 'apple_pay', 'name': 'Apple Pay', 'icon': 'fab fa-apple'},
                {'id': 'google_pay', 'name': 'Google Pay', 'icon': 'fab fa-google'},
                {'id': 'visa', 'name': 'Visa', 'icon': 'fab fa-cc-visa'},
                {'id': 'mastercard', 'name': 'MasterCard', 'icon': 'fab fa-cc-mastercard'},
                {'id': 'bitcoin', 'name': 'Bitcoin', 'icon': 'fab fa-bitcoin'},
                {'id': 'ethereum', 'name': 'Ethereum', 'icon': 'fab fa-ethereum'},
                {'id': 'usdc', 'name': 'USD Coin', 'icon': 'fas fa-coins'},
                {'id': 'usdt', 'name': 'Tether', 'icon': 'fas fa-coins'}
            ]
        elif gateway == 'cryptomus':
            methods = [
                {'id': 'apple_pay', 'name': 'Apple Pay', 'icon': 'fab fa-apple'},
                {'id': 'google_pay', 'name': 'Google Pay', 'icon': 'fab fa-google'},
                {'id': 'visa', 'name': 'Visa', 'icon': 'fab fa-cc-visa'},
                {'id': 'mastercard', 'name': 'MasterCard', 'icon': 'fab fa-cc-mastercard'},
                {'id': 'bitcoin', 'name': 'Bitcoin', 'icon': 'fab fa-bitcoin'},
                {'id': 'ethereum', 'name': 'Ethereum', 'icon': 'fab fa-ethereum'},
                {'id': 'litecoin', 'name': 'Litecoin', 'icon': 'fas fa-coins'},
                {'id': 'dogecoin', 'name': 'Dogecoin', 'icon': 'fas fa-coins'},
                {'id': 'usdt', 'name': 'Tether', 'icon': 'fas fa-coins'},
                {'id': 'usdc', 'name': 'USD Coin', 'icon': 'fas fa-coins'}
            ]
        else:
            return jsonify({
                'success': False,
                'error': {'message': 'Pasarela no soportada'}
            }), 400
        
        return jsonify({
            'success': True,
            'data': {
                'gateway': gateway,
                'methods': methods
            }
        }), 200
        
    except Exception as e:
        logging.error(f"Error getting supported methods: {str(e)}")
        return jsonify({
            'success': False,
            'error': {'message': 'Error interno del servidor'}
        }), 500

