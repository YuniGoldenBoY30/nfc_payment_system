"""
Servicio para el manejo de tarjetas NFC virtuales
Incluye generación de tokens, validación de transacciones y comunicación NFC simulada
"""

import json
import hashlib
import hmac
import time
import secrets
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from src.models.user import db, NFCCard, Transaction, User

class NFCService:
    """Servicio principal para el manejo de tarjetas NFC virtuales"""
    
    def __init__(self):
        self.secret_key = "nfc_secret_key_2024"  # En producción, usar variable de entorno
        self.token_expiry_minutes = 5  # Tokens expiran en 5 minutos
    
    def generate_nfc_token(self, card_id: int, amount: float, merchant_id: str = None) -> Dict[str, Any]:
        """
        Genera un token NFC para una transacción
        
        Args:
            card_id: ID de la tarjeta NFC
            amount: Monto de la transacción
            merchant_id: ID del comerciante (opcional)
            
        Returns:
            Token NFC con datos de la transacción
        """
        try:
            # Verificar que la tarjeta existe y está activa
            card = NFCCard.query.filter_by(id=card_id, is_active=True).first()
            if not card:
                raise ValueError("Tarjeta no encontrada o inactiva")
            
            # Verificar saldo suficiente
            if card.balance < amount:
                raise ValueError("Saldo insuficiente")
            
            # Generar datos del token
            timestamp = int(time.time())
            expires_at = timestamp + (self.token_expiry_minutes * 60)
            nonce = secrets.token_hex(16)
            
            token_data = {
                'card_id': card_id,
                'card_number': card.card_number,
                'amount': amount,
                'currency': card.currency,
                'merchant_id': merchant_id,
                'timestamp': timestamp,
                'expires_at': expires_at,
                'nonce': nonce
            }
            
            # Generar firma del token
            signature = self._generate_token_signature(token_data)
            token_data['signature'] = signature
            
            # Codificar token en formato NFC
            nfc_token = self._encode_nfc_token(token_data)
            
            return {
                'success': True,
                'nfc_token': nfc_token,
                'token_data': token_data,
                'expires_at': datetime.fromtimestamp(expires_at).isoformat(),
                'qr_code_data': self._generate_qr_code_data(token_data)
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def validate_nfc_transaction(self, nfc_token: str, merchant_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Valida una transacción NFC y procesa el pago
        
        Args:
            nfc_token: Token NFC recibido
            merchant_data: Datos adicionales del comerciante
            
        Returns:
            Resultado de la validación y procesamiento
        """
        try:
            # Decodificar token NFC
            token_data = self._decode_nfc_token(nfc_token)
            
            # Verificar firma del token
            if not self._verify_token_signature(token_data):
                raise ValueError("Token NFC inválido o corrupto")
            
            # Verificar expiración
            if time.time() > token_data['expires_at']:
                raise ValueError("Token NFC expirado")
            
            # Verificar que la tarjeta sigue activa
            card = NFCCard.query.filter_by(id=token_data['card_id'], is_active=True).first()
            if not card:
                raise ValueError("Tarjeta no encontrada o inactiva")
            
            # Verificar saldo suficiente
            if card.balance < token_data['amount']:
                raise ValueError("Saldo insuficiente")
            
            # Procesar la transacción
            transaction = Transaction(
                user_id=card.user_id,
                card_id=card.id,
                transaction_type='payment',
                amount=-token_data['amount'],  # Negativo porque es un pago
                currency=card.currency,
                status='completed',
                payment_method='nfc',
                description=f'Pago NFC - {merchant_data.get("merchant_name", "Comerciante") if merchant_data else "Comerciante"}',
                external_transaction_id=token_data['nonce']
            )
            
            # Actualizar saldo de la tarjeta
            card.balance -= token_data['amount']
            
            # Guardar en base de datos
            db.session.add(transaction)
            db.session.commit()
            
            return {
                'success': True,
                'transaction_id': transaction.id,
                'amount': token_data['amount'],
                'currency': token_data['currency'],
                'new_balance': card.balance,
                'merchant_receipt': self._generate_merchant_receipt(transaction, merchant_data)
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_card_nfc_info(self, card_id: int) -> Dict[str, Any]:
        """
        Obtiene información NFC de una tarjeta
        
        Args:
            card_id: ID de la tarjeta
            
        Returns:
            Información NFC de la tarjeta
        """
        try:
            card = NFCCard.query.filter_by(id=card_id, is_active=True).first()
            if not card:
                raise ValueError("Tarjeta no encontrada o inactiva")
            
            # Generar datos NFC básicos
            nfc_info = {
                'card_id': card.id,
                'card_number': card.card_number,
                'card_name': card.card_name,
                'balance': card.balance,
                'currency': card.currency,
                'nfc_enabled': card.is_active,
                'last_transaction': None
            }
            
            # Obtener última transacción
            last_transaction = Transaction.query.filter_by(
                card_id=card.id
            ).order_by(Transaction.created_at.desc()).first()
            
            if last_transaction:
                nfc_info['last_transaction'] = {
                    'amount': last_transaction.amount,
                    'type': last_transaction.transaction_type,
                    'date': last_transaction.created_at.isoformat(),
                    'status': last_transaction.status
                }
            
            return {
                'success': True,
                'nfc_info': nfc_info
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def simulate_nfc_tap(self, card_id: int, amount: float, merchant_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Simula un tap NFC para demostración
        
        Args:
            card_id: ID de la tarjeta
            amount: Monto de la transacción
            merchant_info: Información del comerciante
            
        Returns:
            Resultado de la simulación
        """
        try:
            # Generar token NFC
            token_result = self.generate_nfc_token(card_id, amount, merchant_info.get('merchant_id'))
            
            if not token_result['success']:
                return token_result
            
            # Simular delay de comunicación NFC
            time.sleep(0.5)
            
            # Validar transacción inmediatamente (simulación)
            validation_result = self.validate_nfc_transaction(
                token_result['nfc_token'],
                merchant_info
            )
            
            if validation_result['success']:
                return {
                    'success': True,
                    'message': 'Pago NFC exitoso',
                    'transaction_id': validation_result['transaction_id'],
                    'amount': validation_result['amount'],
                    'new_balance': validation_result['new_balance'],
                    'receipt': validation_result['merchant_receipt']
                }
            else:
                return validation_result
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def _generate_token_signature(self, token_data: Dict[str, Any]) -> str:
        """Genera firma HMAC para el token"""
        # Crear string de datos para firmar
        data_string = f"{token_data['card_id']}{token_data['amount']}{token_data['timestamp']}{token_data['nonce']}"
        
        # Generar firma HMAC
        signature = hmac.new(
            self.secret_key.encode(),
            data_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return signature
    
    def _verify_token_signature(self, token_data: Dict[str, Any]) -> bool:
        """Verifica la firma del token"""
        expected_signature = self._generate_token_signature(token_data)
        return hmac.compare_digest(expected_signature, token_data.get('signature', ''))
    
    def _encode_nfc_token(self, token_data: Dict[str, Any]) -> str:
        """Codifica el token en formato NFC (simulado)"""
        # En una implementación real, esto seguiría estándares NFC como NDEF
        token_json = json.dumps(token_data, separators=(',', ':'))
        encoded_token = hashlib.sha256(token_json.encode()).hexdigest()[:32]
        return f"NFC:{encoded_token}:{token_json}"
    
    def _decode_nfc_token(self, nfc_token: str) -> Dict[str, Any]:
        """Decodifica el token NFC"""
        if not nfc_token.startswith('NFC:'):
            raise ValueError("Formato de token NFC inválido")
        
        parts = nfc_token.split(':', 2)
        if len(parts) != 3:
            raise ValueError("Formato de token NFC inválido")
        
        try:
            token_data = json.loads(parts[2])
            return token_data
        except json.JSONDecodeError:
            raise ValueError("Token NFC corrupto")
    
    def _generate_qr_code_data(self, token_data: Dict[str, Any]) -> str:
        """Genera datos para código QR como alternativa al NFC"""
        qr_data = {
            'type': 'nfc_payment',
            'card_number': token_data['card_number'][-4:],  # Solo últimos 4 dígitos
            'amount': token_data['amount'],
            'currency': token_data['currency'],
            'expires_at': token_data['expires_at'],
            'token': token_data['signature'][:16]  # Versión corta del token
        }
        return json.dumps(qr_data)
    
    def _generate_merchant_receipt(self, transaction: Transaction, merchant_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Genera recibo para el comerciante"""
        card = NFCCard.query.get(transaction.card_id)
        
        receipt = {
            'transaction_id': transaction.id,
            'timestamp': transaction.created_at.isoformat(),
            'amount': abs(transaction.amount),
            'currency': transaction.currency,
            'card_last_four': card.card_number[-4:] if card else '****',
            'payment_method': 'NFC',
            'status': 'APPROVED',
            'merchant_info': merchant_data or {},
            'reference_number': f"NFC{transaction.id:06d}"
        }
        
        return receipt


class NFCMerchantSimulator:
    """Simulador de terminal de comerciante para pruebas"""
    
    def __init__(self):
        self.nfc_service = NFCService()
        self.merchant_info = {
            'merchant_id': 'DEMO_MERCHANT_001',
            'merchant_name': 'Tienda Demo NFC',
            'location': 'Centro Comercial Demo',
            'terminal_id': 'TERM_001'
        }
    
    def process_payment(self, card_id: int, amount: float, description: str = None) -> Dict[str, Any]:
        """
        Simula el procesamiento de un pago en terminal de comerciante
        
        Args:
            card_id: ID de la tarjeta NFC
            amount: Monto a cobrar
            description: Descripción del producto/servicio
            
        Returns:
            Resultado del procesamiento
        """
        merchant_data = self.merchant_info.copy()
        if description:
            merchant_data['description'] = description
        
        return self.nfc_service.simulate_nfc_tap(card_id, amount, merchant_data)
    
    def get_transaction_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Obtiene historial de transacciones del comerciante (simulado)"""
        # En una implementación real, esto filtaría por merchant_id
        transactions = Transaction.query.filter_by(
            payment_method='nfc'
        ).order_by(Transaction.created_at.desc()).limit(limit).all()
        
        history = []
        for transaction in transactions:
            card = NFCCard.query.get(transaction.card_id)
            history.append({
                'transaction_id': transaction.id,
                'amount': abs(transaction.amount),
                'currency': transaction.currency,
                'card_last_four': card.card_number[-4:] if card else '****',
                'timestamp': transaction.created_at.isoformat(),
                'status': transaction.status,
                'reference': f"NFC{transaction.id:06d}"
            })
        
        return history


# Instancias globales
nfc_service = NFCService()
merchant_simulator = NFCMerchantSimulator()

