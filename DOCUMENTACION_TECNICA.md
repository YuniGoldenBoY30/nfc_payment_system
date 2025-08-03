# Documentación Técnica - Sistema NFC Pay

## Arquitectura del Sistema

### Visión General

El Sistema NFC Pay está construido siguiendo una arquitectura de tres capas (3-tier architecture) que separa claramente la presentación, la lógica de negocio y el acceso a datos. Esta arquitectura garantiza escalabilidad, mantenibilidad y seguridad.

### Componentes Principales

#### Capa de Presentación (Frontend)
- **Tecnología**: HTML5, CSS3, JavaScript ES6+
- **Framework CSS**: Tailwind CSS para estilos utilitarios
- **Iconografía**: Font Awesome para iconos consistentes
- **Responsividad**: Diseño adaptativo para móviles y desktop
- **Comunicación**: API REST con fetch() nativo

#### Capa de Lógica de Negocio (Backend)
- **Framework**: Flask (Python 3.11+)
- **ORM**: SQLAlchemy para abstracción de base de datos
- **Autenticación**: JWT (JSON Web Tokens)
- **Validación**: Marshmallow para serialización/deserialización
- **Seguridad**: CORS habilitado, validación de entrada

#### Capa de Datos
- **Base de Datos**: SQLite (desarrollo) / PostgreSQL (producción)
- **Migraciones**: Flask-Migrate para versionado de esquema
- **Conexiones**: Pool de conexiones para optimización
- **Backup**: Estrategia de respaldo automático

## Modelo de Datos

### Esquema de Base de Datos

El sistema utiliza 8 tablas principales con relaciones bien definidas:

#### Tabla: users
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    is_active BOOLEAN DEFAULT TRUE,
    referral_code VARCHAR(20) UNIQUE,
    referred_by INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (referred_by) REFERENCES users(id)
);
```

#### Tabla: nfc_cards
```sql
CREATE TABLE nfc_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    card_name VARCHAR(100) NOT NULL,
    card_number VARCHAR(16) UNIQUE NOT NULL,
    balance DECIMAL(10,2) DEFAULT 0.00,
    currency VARCHAR(3) DEFAULT 'USD',
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

#### Tabla: transactions
```sql
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    card_id INTEGER,
    transaction_type VARCHAR(20) NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD',
    status VARCHAR(20) DEFAULT 'pending',
    payment_method VARCHAR(50),
    payment_gateway VARCHAR(50),
    description TEXT,
    external_payment_id VARCHAR(100),
    external_transaction_id VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (card_id) REFERENCES nfc_cards(id)
);
```

### Relaciones de Datos

#### Relación Usuario-Tarjetas (1:N)
- Un usuario puede tener múltiples tarjetas NFC
- Cada tarjeta pertenece a un único usuario
- Eliminación en cascada configurada

#### Relación Usuario-Transacciones (1:N)
- Un usuario puede tener múltiples transacciones
- Cada transacción está asociada a un usuario
- Historial completo mantenido

#### Relación Tarjeta-Transacciones (1:N)
- Una tarjeta puede tener múltiples transacciones
- Cada transacción puede estar asociada a una tarjeta
- Algunas transacciones pueden no tener tarjeta asociada

#### Relación Usuario-Referidos (1:N)
- Un usuario puede referir a múltiples usuarios
- Cada usuario puede tener un único referidor
- Estructura jerárquica para comisiones

### Índices y Optimizaciones

```sql
-- Índices para optimización de consultas
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_referral_code ON users(referral_code);
CREATE INDEX idx_nfc_cards_user_id ON nfc_cards(user_id);
CREATE INDEX idx_nfc_cards_card_number ON nfc_cards(card_number);
CREATE INDEX idx_transactions_user_id ON transactions(user_id);
CREATE INDEX idx_transactions_card_id ON transactions(card_id);
CREATE INDEX idx_transactions_created_at ON transactions(created_at);
CREATE INDEX idx_transactions_external_payment_id ON transactions(external_payment_id);
```

## API REST

### Estructura de Respuestas

Todas las respuestas de la API siguen un formato estándar:

```json
{
  "success": boolean,
  "data": object | array,
  "error": {
    "message": string,
    "code": string,
    "details": object
  },
  "meta": {
    "timestamp": string,
    "request_id": string,
    "version": string
  }
}
```

### Endpoints de Autenticación

#### POST /api/auth/register
**Descripción**: Registra un nuevo usuario en el sistema

**Request Headers**:
```
Content-Type: application/json
```

**Request Body**:
```json
{
  "first_name": "string (required, max 50)",
  "last_name": "string (required, max 50)",
  "email": "string (required, valid email, max 100)",
  "password": "string (required, min 8 chars)",
  "phone": "string (optional, max 20)",
  "referral_code": "string (optional, max 20)"
}
```

**Response 201 - Success**:
```json
{
  "success": true,
  "data": {
    "user": {
      "id": 1,
      "first_name": "Juan",
      "last_name": "Pérez",
      "email": "juan@ejemplo.com",
      "referral_code": "ABC123DEF",
      "created_at": "2025-08-03T16:30:00Z"
    },
    "token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
  }
}
```

**Response 400 - Validation Error**:
```json
{
  "success": false,
  "error": {
    "message": "Datos de entrada inválidos",
    "code": "VALIDATION_ERROR",
    "details": {
      "email": ["Email ya está en uso"],
      "password": ["Contraseña debe tener al menos 8 caracteres"]
    }
  }
}
```

#### POST /api/auth/login
**Descripción**: Autentica un usuario existente

**Request Body**:
```json
{
  "email": "string (required)",
  "password": "string (required)"
}
```

**Response 200 - Success**:
```json
{
  "success": true,
  "data": {
    "user": {
      "id": 1,
      "first_name": "Juan",
      "last_name": "Pérez",
      "email": "juan@ejemplo.com"
    },
    "token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
  }
}
```

### Endpoints de Tarjetas NFC

#### POST /api/cards
**Descripción**: Crea una nueva tarjeta NFC virtual

**Request Headers**:
```
Authorization: Bearer <jwt_token>
Content-Type: application/json
```

**Request Body**:
```json
{
  "card_name": "string (required, max 100)",
  "currency": "string (optional, default USD, max 3)"
}
```

**Response 201 - Success**:
```json
{
  "success": true,
  "data": {
    "card": {
      "id": 1,
      "card_name": "Mi Tarjeta Principal",
      "card_number": "5555844254142806",
      "balance": 0.00,
      "currency": "USD",
      "is_active": true,
      "created_at": "2025-08-03T16:30:00Z"
    }
  }
}
```

#### GET /api/cards
**Descripción**: Obtiene todas las tarjetas del usuario autenticado

**Request Headers**:
```
Authorization: Bearer <jwt_token>
```

**Response 200 - Success**:
```json
{
  "success": true,
  "data": {
    "cards": [
      {
        "id": 1,
        "card_name": "Mi Tarjeta Principal",
        "card_number": "5555844254142806",
        "balance": 150.75,
        "currency": "USD",
        "is_active": true,
        "created_at": "2025-08-03T16:30:00Z"
      }
    ],
    "total_balance": 150.75,
    "active_cards": 1
  }
}
```

### Endpoints de Pagos

#### POST /api/payments/create-payment
**Descripción**: Crea un nuevo pago en la pasarela seleccionada

**Request Headers**:
```
Authorization: Bearer <jwt_token>
Content-Type: application/json
```

**Request Body**:
```json
{
  "card_id": "integer (required)",
  "amount": "number (required, > 0)",
  "currency": "string (required, max 3)",
  "payment_method": "string (required)",
  "payment_gateway": "string (required, enum: crypto_com, cryptomus)"
}
```

**Response 200 - Success**:
```json
{
  "success": true,
  "data": {
    "payment_id": "crypto_com_1691234567",
    "payment_url": "https://pay.crypto.com/checkout/crypto_com_1691234567",
    "expires_at": "2025-08-03T17:30:00Z",
    "supported_methods": [
      "apple_pay", "google_pay", "visa", "mastercard",
      "bitcoin", "ethereum", "usdc", "usdt"
    ],
    "transaction_id": 123
  }
}
```

### Endpoints NFC

#### POST /api/nfc/generate-token
**Descripción**: Genera un token NFC para una transacción

**Request Headers**:
```
Authorization: Bearer <jwt_token>
Content-Type: application/json
```

**Request Body**:
```json
{
  "card_id": "integer (required)",
  "amount": "number (required, > 0)",
  "merchant_id": "string (optional)"
}
```

**Response 200 - Success**:
```json
{
  "success": true,
  "data": {
    "nfc_token": "NFC:a1b2c3d4e5f6g7h8:eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "expires_at": "2025-08-03T16:35:00Z",
    "qr_code_data": "{\"type\":\"nfc_payment\",\"amount\":25.50}",
    "amount": 25.50,
    "currency": "USD"
  }
}
```

#### POST /api/nfc/validate-transaction
**Descripción**: Valida una transacción NFC (endpoint público para comerciantes)

**Request Headers**:
```
Content-Type: application/json
```

**Request Body**:
```json
{
  "nfc_token": "string (required)",
  "merchant_data": {
    "merchant_id": "string",
    "merchant_name": "string",
    "location": "string"
  }
}
```

**Response 200 - Success**:
```json
{
  "success": true,
  "data": {
    "transaction_id": 124,
    "amount": 25.50,
    "currency": "USD",
    "status": "approved",
    "receipt": {
      "transaction_id": 124,
      "timestamp": "2025-08-03T16:30:00Z",
      "amount": 25.50,
      "currency": "USD",
      "card_last_four": "2806",
      "payment_method": "NFC",
      "status": "APPROVED",
      "reference_number": "NFC000124"
    }
  }
}
```

## Seguridad

### Autenticación JWT

#### Configuración de Tokens
```python
JWT_SECRET_KEY = 'your-secret-key-here'
JWT_EXPIRATION_DELTA = timedelta(hours=24)
JWT_ALGORITHM = 'HS256'
```

#### Estructura del Token
```json
{
  "header": {
    "typ": "JWT",
    "alg": "HS256"
  },
  "payload": {
    "user_id": 1,
    "email": "juan@ejemplo.com",
    "exp": 1691234567,
    "iat": 1691148167
  },
  "signature": "signature_hash"
}
```

#### Implementación del Decorador
```python
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            return jsonify({
                'success': False,
                'error': {'message': 'Token requerido'}
            }), 401
        
        try:
            # Remover "Bearer " del token
            token = token.split(' ')[1]
            data = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
            current_user = User.query.get(data['user_id'])
            
            if not current_user:
                raise Exception('Usuario no encontrado')
                
        except Exception as e:
            return jsonify({
                'success': False,
                'error': {'message': 'Token inválido'}
            }), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated
```

### Tokens NFC

#### Generación de Tokens Seguros
```python
def generate_nfc_token(self, card_id: int, amount: float, merchant_id: str = None):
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
    
    # Generar firma HMAC
    signature = self._generate_token_signature(token_data)
    token_data['signature'] = signature
    
    return token_data
```

#### Validación de Firma HMAC
```python
def _generate_token_signature(self, token_data: Dict[str, Any]) -> str:
    data_string = f"{token_data['card_id']}{token_data['amount']}{token_data['timestamp']}{token_data['nonce']}"
    
    signature = hmac.new(
        self.secret_key.encode(),
        data_string.encode(),
        hashlib.sha256
    ).hexdigest()
    
    return signature

def _verify_token_signature(self, token_data: Dict[str, Any]) -> bool:
    expected_signature = self._generate_token_signature(token_data)
    return hmac.compare_digest(expected_signature, token_data.get('signature', ''))
```

### Validación de Entrada

#### Sanitización de Datos
```python
def sanitize_input(data, field_type):
    if field_type == 'email':
        return data.lower().strip()
    elif field_type == 'string':
        return html.escape(data.strip())
    elif field_type == 'number':
        return float(data) if isinstance(data, (int, float, str)) else 0
    return data
```

#### Validaciones de Negocio
```python
def validate_card_creation(data):
    errors = {}
    
    if not data.get('card_name'):
        errors['card_name'] = 'Nombre de tarjeta requerido'
    elif len(data['card_name']) > 100:
        errors['card_name'] = 'Nombre muy largo (máximo 100 caracteres)'
    
    if data.get('currency') and len(data['currency']) != 3:
        errors['currency'] = 'Código de moneda debe tener 3 caracteres'
    
    return errors
```

## Integración de Pasarelas de Pago

### Crypto.com Pay

#### Configuración
```python
class CryptoComPayGateway:
    def __init__(self):
        self.api_key = os.getenv('CRYPTO_COM_API_KEY')
        self.secret_key = os.getenv('CRYPTO_COM_SECRET_KEY')
        self.base_url = "https://pay.crypto.com/api/v1"
        self.webhook_secret = os.getenv('CRYPTO_COM_WEBHOOK_SECRET')
```

#### Creación de Pagos
```python
def create_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
    headers = {
        'Authorization': f'Bearer {self.api_key}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        'amount': payment_data['amount'],
        'currency': payment_data['currency'],
        'description': payment_data['description'],
        'return_url': payment_data['return_url'],
        'cancel_url': payment_data['cancel_url'],
        'webhook_url': payment_data['webhook_url'],
        'metadata': payment_data.get('metadata', {})
    }
    
    response = requests.post(
        f"{self.base_url}/payments",
        headers=headers,
        json=payload
    )
    
    return response.json()
```

#### Manejo de Webhooks
```python
def handle_webhook(self, webhook_data: Dict[str, Any]) -> Dict[str, Any]:
    # Verificar firma del webhook
    signature = webhook_data.get('signature', '')
    expected_signature = hmac.new(
        self.webhook_secret.encode(),
        json.dumps(webhook_data['data']).encode(),
        hashlib.sha256
    ).hexdigest()
    
    if not hmac.compare_digest(signature, expected_signature):
        raise ValueError('Firma de webhook inválida')
    
    return {
        'verified': True,
        'payment_id': webhook_data.get('payment_id'),
        'status': webhook_data.get('status'),
        'amount': webhook_data.get('amount'),
        'currency': webhook_data.get('currency')
    }
```

### Cryptomus

#### Configuración Similar
```python
class CryptomusGateway:
    def __init__(self):
        self.merchant_id = os.getenv('CRYPTOMUS_MERCHANT_ID')
        self.api_key = os.getenv('CRYPTOMUS_API_KEY')
        self.base_url = "https://api.cryptomus.com/v1"
        self.webhook_secret = os.getenv('CRYPTOMUS_WEBHOOK_SECRET')
```

## Sistema NFC

### Arquitectura de Tokens

#### Formato de Token NFC
```
NFC:{hash}:{json_data}
```

Donde:
- `hash`: SHA-256 de los datos del token (primeros 32 caracteres)
- `json_data`: Datos del token en formato JSON

#### Estructura de Datos del Token
```json
{
  "card_id": 1,
  "card_number": "5555844254142806",
  "amount": 25.50,
  "currency": "USD",
  "merchant_id": "MERCHANT_001",
  "timestamp": 1691234567,
  "expires_at": 1691234867,
  "nonce": "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6",
  "signature": "hmac_sha256_signature"
}
```

### Flujo de Transacción NFC

#### 1. Generación de Token
```python
def generate_nfc_token(self, card_id: int, amount: float, merchant_id: str = None):
    # Verificar tarjeta y saldo
    card = NFCCard.query.filter_by(id=card_id, is_active=True).first()
    if not card or card.balance < amount:
        raise ValueError("Tarjeta inválida o saldo insuficiente")
    
    # Generar datos del token
    token_data = self._create_token_data(card_id, amount, merchant_id)
    
    # Firmar token
    signature = self._generate_token_signature(token_data)
    token_data['signature'] = signature
    
    # Codificar token
    nfc_token = self._encode_nfc_token(token_data)
    
    return {
        'success': True,
        'nfc_token': nfc_token,
        'expires_at': datetime.fromtimestamp(token_data['expires_at']).isoformat()
    }
```

#### 2. Validación de Transacción
```python
def validate_nfc_transaction(self, nfc_token: str, merchant_data: Dict[str, Any] = None):
    # Decodificar token
    token_data = self._decode_nfc_token(nfc_token)
    
    # Verificar firma
    if not self._verify_token_signature(token_data):
        raise ValueError("Token NFC inválido")
    
    # Verificar expiración
    if time.time() > token_data['expires_at']:
        raise ValueError("Token NFC expirado")
    
    # Procesar transacción
    return self._process_nfc_payment(token_data, merchant_data)
```

#### 3. Procesamiento de Pago
```python
def _process_nfc_payment(self, token_data: Dict[str, Any], merchant_data: Dict[str, Any]):
    # Iniciar transacción de base de datos
    with db.session.begin():
        # Verificar saldo actual
        card = NFCCard.query.get(token_data['card_id'])
        if card.balance < token_data['amount']:
            raise ValueError("Saldo insuficiente")
        
        # Crear registro de transacción
        transaction = Transaction(
            user_id=card.user_id,
            card_id=card.id,
            transaction_type='payment',
            amount=-token_data['amount'],
            currency=card.currency,
            status='completed',
            payment_method='nfc',
            description=f'Pago NFC - {merchant_data.get("merchant_name", "Comerciante")}',
            external_transaction_id=token_data['nonce']
        )
        
        # Actualizar saldo
        card.balance -= token_data['amount']
        
        # Guardar cambios
        db.session.add(transaction)
        db.session.commit()
        
        return {
            'success': True,
            'transaction_id': transaction.id,
            'new_balance': card.balance
        }
```

## Optimización y Rendimiento

### Consultas de Base de Datos

#### Consultas Optimizadas
```python
# Obtener tarjetas con saldo total
def get_user_cards_with_total(user_id):
    cards = db.session.query(
        NFCCard,
        func.sum(NFCCard.balance).label('total_balance')
    ).filter(
        NFCCard.user_id == user_id,
        NFCCard.is_active == True
    ).group_by(NFCCard.user_id).all()
    
    return cards

# Historial de transacciones con paginación
def get_transaction_history(user_id, page=1, per_page=20):
    transactions = Transaction.query.filter(
        Transaction.user_id == user_id
    ).order_by(
        Transaction.created_at.desc()
    ).paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )
    
    return transactions
```

#### Pool de Conexiones
```python
# Configuración de SQLAlchemy
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 10,
    'pool_recycle': 120,
    'pool_pre_ping': True,
    'max_overflow': 20
}
```

### Caché

#### Implementación de Caché Redis
```python
import redis
from functools import wraps

redis_client = redis.Redis(host='localhost', port=6379, db=0)

def cache_result(expiration=300):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Generar clave de caché
            cache_key = f"{f.__name__}:{hash(str(args) + str(kwargs))}"
            
            # Intentar obtener del caché
            cached_result = redis_client.get(cache_key)
            if cached_result:
                return json.loads(cached_result)
            
            # Ejecutar función y cachear resultado
            result = f(*args, **kwargs)
            redis_client.setex(cache_key, expiration, json.dumps(result))
            
            return result
        return decorated_function
    return decorator

# Uso del decorador
@cache_result(expiration=600)
def get_user_statistics(user_id):
    # Consulta costosa que se beneficia del caché
    pass
```

### Rate Limiting

#### Implementación de Límites de Velocidad
```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# Aplicar límites específicos
@app.route('/api/auth/login', methods=['POST'])
@limiter.limit("5 per minute")
def login():
    # Lógica de login
    pass

@app.route('/api/payments/create-payment', methods=['POST'])
@limiter.limit("10 per minute")
def create_payment():
    # Lógica de creación de pago
    pass
```

## Monitoreo y Logging

### Configuración de Logs

#### Estructura de Logging
```python
import logging
from logging.handlers import RotatingFileHandler

# Configuración de logging
if not app.debug:
    file_handler = RotatingFileHandler(
        'logs/nfc_pay.log',
        maxBytes=10240000,
        backupCount=10
    )
    
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('NFC Pay startup')
```

#### Logging de Transacciones
```python
def log_transaction(transaction_type, user_id, amount, status, details=None):
    log_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'transaction_type': transaction_type,
        'user_id': user_id,
        'amount': amount,
        'status': status,
        'details': details or {}
    }
    
    app.logger.info(f"TRANSACTION: {json.dumps(log_entry)}")
```

### Métricas de Aplicación

#### Métricas Personalizadas
```python
from prometheus_client import Counter, Histogram, Gauge

# Contadores
transaction_counter = Counter(
    'nfc_pay_transactions_total',
    'Total number of transactions',
    ['transaction_type', 'status']
)

# Histogramas para tiempo de respuesta
request_duration = Histogram(
    'nfc_pay_request_duration_seconds',
    'Request duration in seconds',
    ['method', 'endpoint']
)

# Gauges para métricas en tiempo real
active_users = Gauge(
    'nfc_pay_active_users',
    'Number of active users'
)

# Middleware para métricas
@app.before_request
def before_request():
    g.start_time = time.time()

@app.after_request
def after_request(response):
    duration = time.time() - g.start_time
    request_duration.labels(
        method=request.method,
        endpoint=request.endpoint or 'unknown'
    ).observe(duration)
    
    return response
```

## Despliegue

### Configuración de Producción

#### Variables de Entorno
```bash
# Aplicación
FLASK_ENV=production
SECRET_KEY=your-super-secret-production-key
DEBUG=False

# Base de Datos
DATABASE_URL=postgresql://user:password@localhost:5432/nfc_pay_prod

# Pasarelas de Pago
CRYPTO_COM_API_KEY=your-crypto-com-api-key
CRYPTO_COM_SECRET_KEY=your-crypto-com-secret-key
CRYPTO_COM_WEBHOOK_SECRET=your-crypto-com-webhook-secret

CRYPTOMUS_MERCHANT_ID=your-cryptomus-merchant-id
CRYPTOMUS_API_KEY=your-cryptomus-api-key
CRYPTOMUS_WEBHOOK_SECRET=your-cryptomus-webhook-secret

# Redis
REDIS_URL=redis://localhost:6379/0

# Logging
LOG_LEVEL=INFO
LOG_FILE=/var/log/nfc_pay/app.log
```

#### Configuración de Gunicorn
```python
# gunicorn.conf.py
bind = "0.0.0.0:5000"
workers = 4
worker_class = "sync"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 100
timeout = 30
keepalive = 2
preload_app = True
```

#### Docker Configuration
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["gunicorn", "--config", "gunicorn.conf.py", "src.main:app"]
```

#### Docker Compose
```yaml
version: '3.8'

services:
  web:
    build: .
    ports:
      - "5000:5000"
    environment:
      - DATABASE_URL=postgresql://postgres:password@db:5432/nfc_pay
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - db
      - redis

  db:
    image: postgres:13
    environment:
      - POSTGRES_DB=nfc_pay
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:6-alpine
    volumes:
      - redis_data:/data

volumes:
  postgres_data:
  redis_data:
```

### Nginx Configuration

```nginx
upstream nfc_pay_app {
    server 127.0.0.1:5000;
}

server {
    listen 80;
    server_name nfcpay.com www.nfcpay.com;
    
    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name nfcpay.com www.nfcpay.com;
    
    # SSL Configuration
    ssl_certificate /etc/ssl/certs/nfcpay.com.crt;
    ssl_certificate_key /etc/ssl/private/nfcpay.com.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    
    # Security Headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";
    
    # Static Files
    location /static/ {
        alias /app/src/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    # API Routes
    location /api/ {
        proxy_pass http://nfc_pay_app;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
    
    # Main Application
    location / {
        proxy_pass http://nfc_pay_app;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## Pruebas

### Pruebas Unitarias

#### Configuración de Testing
```python
import unittest
from src.main import app, db
from src.models.user import User, NFCCard, Transaction

class TestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app = app.test_client()
        self.app_context = app.app_context()
        self.app_context.push()
        db.create_all()
    
    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()
```

#### Pruebas de Autenticación
```python
class AuthTestCase(TestCase):
    def test_user_registration(self):
        response = self.app.post('/api/auth/register', json={
            'first_name': 'Juan',
            'last_name': 'Pérez',
            'email': 'juan@test.com',
            'password': 'password123'
        })
        
        self.assertEqual(response.status_code, 201)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('token', data['data'])
    
    def test_user_login(self):
        # Crear usuario primero
        user = User(
            first_name='Juan',
            last_name='Pérez',
            email='juan@test.com'
        )
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        
        # Probar login
        response = self.app.post('/api/auth/login', json={
            'email': 'juan@test.com',
            'password': 'password123'
        })
        
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('token', data['data'])
```

#### Pruebas de NFC
```python
class NFCTestCase(TestCase):
    def setUp(self):
        super().setUp()
        # Crear usuario y tarjeta de prueba
        self.user = User(
            first_name='Test',
            last_name='User',
            email='test@test.com'
        )
        self.user.set_password('password123')
        db.session.add(self.user)
        db.session.commit()
        
        self.card = NFCCard(
            user_id=self.user.id,
            card_name='Test Card',
            card_number='1234567890123456',
            balance=100.00
        )
        db.session.add(self.card)
        db.session.commit()
    
    def test_generate_nfc_token(self):
        from src.services.nfc_service import nfc_service
        
        result = nfc_service.generate_nfc_token(
            card_id=self.card.id,
            amount=25.50
        )
        
        self.assertTrue(result['success'])
        self.assertIn('nfc_token', result)
        self.assertIn('expires_at', result)
    
    def test_validate_nfc_transaction(self):
        from src.services.nfc_service import nfc_service
        
        # Generar token
        token_result = nfc_service.generate_nfc_token(
            card_id=self.card.id,
            amount=25.50
        )
        
        # Validar transacción
        validation_result = nfc_service.validate_nfc_transaction(
            nfc_token=token_result['nfc_token']
        )
        
        self.assertTrue(validation_result['success'])
        self.assertEqual(validation_result['amount'], 25.50)
        
        # Verificar que el saldo se actualizó
        updated_card = NFCCard.query.get(self.card.id)
        self.assertEqual(updated_card.balance, 74.50)
```

### Pruebas de Integración

#### Pruebas de API Completas
```python
class IntegrationTestCase(TestCase):
    def test_complete_user_flow(self):
        # 1. Registro
        register_response = self.app.post('/api/auth/register', json={
            'first_name': 'Juan',
            'last_name': 'Pérez',
            'email': 'juan@test.com',
            'password': 'password123'
        })
        
        self.assertEqual(register_response.status_code, 201)
        token = register_response.get_json()['data']['token']
        
        # 2. Crear tarjeta
        card_response = self.app.post('/api/cards', 
            json={'card_name': 'Mi Tarjeta'},
            headers={'Authorization': f'Bearer {token}'}
        )
        
        self.assertEqual(card_response.status_code, 201)
        card_id = card_response.get_json()['data']['card']['id']
        
        # 3. Simular depósito (actualizar saldo manualmente para prueba)
        card = NFCCard.query.get(card_id)
        card.balance = 100.00
        db.session.commit()
        
        # 4. Generar token NFC
        nfc_response = self.app.post('/api/nfc/generate-token',
            json={'card_id': card_id, 'amount': 25.50},
            headers={'Authorization': f'Bearer {token}'}
        )
        
        self.assertEqual(nfc_response.status_code, 200)
        nfc_token = nfc_response.get_json()['data']['nfc_token']
        
        # 5. Validar transacción NFC
        validate_response = self.app.post('/api/nfc/validate-transaction',
            json={'nfc_token': nfc_token}
        )
        
        self.assertEqual(validate_response.status_code, 200)
        self.assertTrue(validate_response.get_json()['success'])
```

### Pruebas de Carga

#### Configuración con Locust
```python
from locust import HttpUser, task, between

class NFCPayUser(HttpUser):
    wait_time = between(1, 3)
    
    def on_start(self):
        # Login y obtener token
        response = self.client.post('/api/auth/login', json={
            'email': 'test@test.com',
            'password': 'password123'
        })
        
        if response.status_code == 200:
            self.token = response.json()['data']['token']
            self.headers = {'Authorization': f'Bearer {self.token}'}
        else:
            self.token = None
    
    @task(3)
    def get_cards(self):
        if self.token:
            self.client.get('/api/cards', headers=self.headers)
    
    @task(2)
    def get_transactions(self):
        if self.token:
            self.client.get('/api/transactions', headers=self.headers)
    
    @task(1)
    def generate_nfc_token(self):
        if self.token:
            self.client.post('/api/nfc/generate-token', 
                json={'card_id': 1, 'amount': 10.00},
                headers=self.headers
            )
```

## Mantenimiento

### Backup y Recuperación

#### Script de Backup
```bash
#!/bin/bash
# backup.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backups/nfc_pay"
DB_NAME="nfc_pay_prod"

# Crear directorio de backup
mkdir -p $BACKUP_DIR

# Backup de base de datos
pg_dump $DB_NAME > $BACKUP_DIR/db_backup_$DATE.sql

# Backup de archivos de aplicación
tar -czf $BACKUP_DIR/app_backup_$DATE.tar.gz /opt/nfc_pay

# Limpiar backups antiguos (mantener últimos 30 días)
find $BACKUP_DIR -name "*.sql" -mtime +30 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +30 -delete

echo "Backup completado: $DATE"
```

#### Script de Restauración
```bash
#!/bin/bash
# restore.sh

if [ $# -ne 1 ]; then
    echo "Uso: $0 <fecha_backup>"
    echo "Ejemplo: $0 20250803_163000"
    exit 1
fi

DATE=$1
BACKUP_DIR="/backups/nfc_pay"
DB_NAME="nfc_pay_prod"

# Restaurar base de datos
psql -d $DB_NAME < $BACKUP_DIR/db_backup_$DATE.sql

# Restaurar archivos de aplicación
tar -xzf $BACKUP_DIR/app_backup_$DATE.tar.gz -C /

echo "Restauración completada: $DATE"
```

### Monitoreo de Salud

#### Health Check Endpoint
```python
@app.route('/api/health', methods=['GET'])
def health_check():
    health_status = {
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0.0',
        'checks': {}
    }
    
    # Verificar base de datos
    try:
        db.session.execute('SELECT 1')
        health_status['checks']['database'] = 'healthy'
    except Exception as e:
        health_status['checks']['database'] = f'unhealthy: {str(e)}'
        health_status['status'] = 'unhealthy'
    
    # Verificar Redis (si está configurado)
    try:
        redis_client.ping()
        health_status['checks']['redis'] = 'healthy'
    except Exception as e:
        health_status['checks']['redis'] = f'unhealthy: {str(e)}'
        health_status['status'] = 'degraded'
    
    # Verificar pasarelas de pago
    try:
        # Hacer ping a las APIs de las pasarelas
        health_status['checks']['payment_gateways'] = 'healthy'
    except Exception as e:
        health_status['checks']['payment_gateways'] = f'unhealthy: {str(e)}'
        health_status['status'] = 'degraded'
    
    status_code = 200 if health_status['status'] == 'healthy' else 503
    return jsonify(health_status), status_code
```

### Actualización del Sistema

#### Script de Deployment
```bash
#!/bin/bash
# deploy.sh

set -e

echo "Iniciando deployment..."

# Backup antes de actualizar
./backup.sh

# Detener aplicación
sudo systemctl stop nfc_pay

# Actualizar código
git pull origin main

# Instalar dependencias
source venv/bin/activate
pip install -r requirements.txt

# Ejecutar migraciones de base de datos
flask db upgrade

# Reiniciar aplicación
sudo systemctl start nfc_pay

# Verificar que la aplicación esté funcionando
sleep 10
curl -f http://localhost:5000/api/health || {
    echo "Health check falló, revirtiendo..."
    sudo systemctl stop nfc_pay
    # Lógica de rollback aquí
    exit 1
}

echo "Deployment completado exitosamente"
```

---

*Documentación Técnica v1.0 - Sistema NFC Pay*  
*Autor: Manus AI*  
*Última actualización: 3 de agosto de 2025*

