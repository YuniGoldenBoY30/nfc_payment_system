// API Configuration
const API_BASE_URL = '/api';

// Global state
let currentUser = null;
let userCards = [];
let userTransactions = [];

// Utility functions
function showNotification(message, type = 'success') {
    const notification = document.getElementById('notification');
    const icon = document.getElementById('notification-icon');
    const messageEl = document.getElementById('notification-message');
    
    messageEl.textContent = message;
    
    // Set icon and color based on type
    if (type === 'success') {
        icon.className = 'fas fa-check-circle text-green-500 text-xl';
        notification.querySelector('div').className = 'bg-white rounded-lg shadow-lg border-l-4 border-green-500 p-4 max-w-sm';
    } else if (type === 'error') {
        icon.className = 'fas fa-exclamation-circle text-red-500 text-xl';
        notification.querySelector('div').className = 'bg-white rounded-lg shadow-lg border-l-4 border-red-500 p-4 max-w-sm';
    } else if (type === 'warning') {
        icon.className = 'fas fa-exclamation-triangle text-yellow-500 text-xl';
        notification.querySelector('div').className = 'bg-white rounded-lg shadow-lg border-l-4 border-yellow-500 p-4 max-w-sm';
    }
    
    notification.classList.remove('hidden');
    notification.classList.add('fade-in');
    
    setTimeout(() => {
        notification.classList.add('hidden');
        notification.classList.remove('fade-in');
    }, 5000);
}

function formatCurrency(amount, currency = 'USD') {
    return new Intl.NumberFormat('es-ES', {
        style: 'currency',
        currency: currency
    }).format(amount);
}

function formatDate(dateString) {
    return new Date(dateString).toLocaleDateString('es-ES', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

// API functions
async function apiCall(endpoint, options = {}) {
    const token = localStorage.getItem('token');
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };
    
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }
    
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            ...options,
            headers
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.error?.message || 'Error en la solicitud');
        }
        
        return data;
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

// Authentication functions
async function login(email, password) {
    const data = await apiCall('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password })
    });
    
    localStorage.setItem('token', data.data.token);
    currentUser = data.data.user;
    return data;
}

async function register(userData) {
    const data = await apiCall('/auth/register', {
        method: 'POST',
        body: JSON.stringify(userData)
    });
    
    localStorage.setItem('token', data.data.token);
    currentUser = data.data.user;
    return data;
}

async function logout() {
    try {
        await apiCall('/auth/logout', { method: 'POST' });
    } catch (error) {
        console.error('Logout error:', error);
    }
    
    localStorage.removeItem('token');
    currentUser = null;
    updateUI();
}

async function verifyToken() {
    try {
        const data = await apiCall('/auth/verify-token');
        currentUser = data.data.user;
        return true;
    } catch (error) {
        localStorage.removeItem('token');
        return false;
    }
}

// Data loading functions
async function loadUserCards() {
    try {
        const data = await apiCall('/cards');
        userCards = data.data.cards;
        renderCards();
        updateStats();
    } catch (error) {
        showNotification('Error al cargar las tarjetas', 'error');
    }
}

async function loadUserTransactions() {
    try {
        const data = await apiCall('/transactions?limit=10');
        userTransactions = data.data.transactions;
        renderTransactions();
    } catch (error) {
        showNotification('Error al cargar las transacciones', 'error');
    }
}

async function loadReferralStats() {
    try {
        const data = await apiCall('/user/referral-stats');
        updateReferralStats(data.data);
    } catch (error) {
        console.error('Error loading referral stats:', error);
    }
}

// Card functions
async function createCard(cardName, currency) {
    try {
        const data = await apiCall('/cards', {
            method: 'POST',
            body: JSON.stringify({
                card_name: cardName,
                currency: currency
            })
        });
        
        showNotification('Tarjeta creada exitosamente');
        loadUserCards();
        return data;
    } catch (error) {
        showNotification(error.message, 'error');
        throw error;
    }
}

async function createDeposit(cardId, amount, paymentMethod, gateway) {
    try {
        const data = await apiCall('/payments/create-payment', {
            method: 'POST',
            body: JSON.stringify({
                card_id: cardId,
                amount: parseFloat(amount),
                currency: 'USD',
                payment_method: paymentMethod,
                payment_gateway: gateway
            })
        });
        
        if (data.success) {
            // Abrir ventana de pago
            const paymentWindow = window.open(
                data.data.payment_url,
                'payment',
                'width=600,height=700,scrollbars=yes,resizable=yes'
            );
            
            // Escuchar mensajes de la ventana de pago
            const messageHandler = (event) => {
                if (event.data.type === 'payment_success') {
                    paymentWindow.close();
                    window.removeEventListener('message', messageHandler);
                    
                    showNotification('Depósito completado exitosamente');
                    loadUserCards();
                    loadUserTransactions();
                } else if (event.data.type === 'payment_cancelled') {
                    paymentWindow.close();
                    window.removeEventListener('message', messageHandler);
                    
                    showNotification('Pago cancelado', 'warning');
                }
            };
            
            window.addEventListener('message', messageHandler);
            
            // Verificar el estado del pago periódicamente
            const checkPayment = setInterval(async () => {
                try {
                    const verifyData = await apiCall(`/payments/verify-payment/${data.data.payment_id}`);
                    
                    if (verifyData.success && verifyData.data.status === 'completed') {
                        clearInterval(checkPayment);
                        if (!paymentWindow.closed) {
                            paymentWindow.close();
                        }
                        window.removeEventListener('message', messageHandler);
                        
                        showNotification('Depósito completado exitosamente');
                        loadUserCards();
                        loadUserTransactions();
                    }
                } catch (error) {
                    console.error('Error verificando pago:', error);
                }
            }, 5000);
            
            // Limpiar el intervalo si la ventana se cierra
            const checkClosed = setInterval(() => {
                if (paymentWindow.closed) {
                    clearInterval(checkPayment);
                    clearInterval(checkClosed);
                    window.removeEventListener('message', messageHandler);
                }
            }, 1000);
            
        } else {
            showNotification(data.error.message, 'error');
        }
        
        return data;
    } catch (error) {
        showNotification(error.message, 'error');
        throw error;
    }
}

// Rendering functions
function renderCards() {
    const container = document.getElementById('cards-container');
    
    if (userCards.length === 0) {
        container.innerHTML = `
            <div class="text-center py-8 text-gray-500">
                <i class="fas fa-credit-card text-4xl mb-4"></i>
                <p>No tienes tarjetas NFC aún</p>
                <p class="text-sm">Crea tu primera tarjeta para comenzar</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = userCards.map(card => `
        <div class="nfc-card p-6 text-white relative">
            <div class="flex justify-between items-start mb-4">
                <div>
                    <p class="text-sm opacity-80">Tarjeta NFC</p>
                    <p class="text-lg font-semibold">${card.card_name}</p>
                </div>
                <div class="text-right">
                    <p class="text-sm opacity-80">${card.currency}</p>
                    <p class="text-xl font-bold">${formatCurrency(card.balance, card.currency)}</p>
                </div>
            </div>
            <div class="flex justify-between items-end">
                <div>
                    <p class="text-xs opacity-60">Número de Tarjeta</p>
                    <p class="font-mono text-sm">${card.card_number.replace(/(.{4})/g, '$1 ').trim()}</p>
                </div>
                <div class="flex space-x-2">
                    <button onclick="depositToCard(${card.id})" class="bg-white bg-opacity-20 px-3 py-1 rounded text-xs hover:bg-opacity-30 transition">
                        <i class="fas fa-plus mr-1"></i>Depositar
                    </button>
                    <button onclick="toggleCard(${card.id}, ${!card.is_active})" class="bg-white bg-opacity-20 px-3 py-1 rounded text-xs hover:bg-opacity-30 transition">
                        <i class="fas fa-${card.is_active ? 'pause' : 'play'} mr-1"></i>${card.is_active ? 'Pausar' : 'Activar'}
                    </button>
                </div>
            </div>
            <div class="absolute top-4 right-4">
                <div class="w-8 h-8 bg-white bg-opacity-20 rounded-full flex items-center justify-center">
                    <i class="fas fa-wifi text-sm"></i>
                </div>
            </div>
        </div>
    `).join('');
}

function renderTransactions() {
    const container = document.getElementById('transactions-container');
    
    if (userTransactions.length === 0) {
        container.innerHTML = `
            <div class="text-center py-8 text-gray-500">
                <i class="fas fa-receipt text-4xl mb-4"></i>
                <p>No hay transacciones aún</p>
                <p class="text-sm">Realiza tu primera transacción</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = userTransactions.map(transaction => {
        const isPositive = transaction.amount > 0;
        const icon = getTransactionIcon(transaction.transaction_type);
        const statusColor = getStatusColor(transaction.status);
        
        return `
            <div class="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                <div class="flex items-center">
                    <div class="w-10 h-10 bg-gray-100 rounded-full flex items-center justify-center mr-3">
                        <i class="${icon} text-gray-600"></i>
                    </div>
                    <div>
                        <p class="font-medium text-gray-900">${transaction.description || transaction.transaction_type}</p>
                        <p class="text-sm text-gray-500">${formatDate(transaction.created_at)}</p>
                    </div>
                </div>
                <div class="text-right">
                    <p class="font-semibold ${isPositive ? 'text-green-600' : 'text-red-600'}">
                        ${isPositive ? '+' : ''}${formatCurrency(Math.abs(transaction.amount), transaction.currency)}
                    </p>
                    <p class="text-xs ${statusColor}">${transaction.status}</p>
                </div>
            </div>
        `;
    }).join('');
}

function getTransactionIcon(type) {
    const icons = {
        'deposit': 'fas fa-arrow-down',
        'withdrawal': 'fas fa-arrow-up',
        'transfer': 'fas fa-exchange-alt',
        'payment': 'fas fa-credit-card'
    };
    return icons[type] || 'fas fa-receipt';
}

function getStatusColor(status) {
    const colors = {
        'pending': 'text-yellow-600',
        'completed': 'text-green-600',
        'failed': 'text-red-600',
        'cancelled': 'text-gray-600'
    };
    return colors[status] || 'text-gray-600';
}

function updateStats() {
    const activeCards = userCards.filter(card => card.is_active).length;
    const totalBalance = userCards.reduce((sum, card) => sum + parseFloat(card.balance), 0);
    
    document.getElementById('active-cards-count').textContent = activeCards;
    document.getElementById('total-balance').textContent = formatCurrency(totalBalance);
}

function updateReferralStats(stats) {
    document.getElementById('referrals-count').textContent = stats.total_referrals;
    document.getElementById('commissions-total').textContent = formatCurrency(stats.total_commission);
}

function updateUI() {
    const welcomeSection = document.getElementById('welcome-section');
    const dashboardSection = document.getElementById('dashboard-section');
    const userMenu = document.getElementById('user-menu');
    const authButtons = document.getElementById('auth-buttons');
    const userName = document.getElementById('user-name');
    
    if (currentUser) {
        welcomeSection.classList.add('hidden');
        dashboardSection.classList.remove('hidden');
        userMenu.classList.remove('hidden');
        authButtons.classList.add('hidden');
        userName.textContent = `${currentUser.first_name} ${currentUser.last_name}`;
        
        // Load user data
        loadUserCards();
        loadUserTransactions();
        loadReferralStats();
    } else {
        welcomeSection.classList.remove('hidden');
        dashboardSection.classList.add('hidden');
        userMenu.classList.add('hidden');
        authButtons.classList.remove('hidden');
    }
}

// Modal functions
function showModal(modalId) {
    document.getElementById(modalId).classList.remove('hidden');
    document.getElementById(modalId).classList.add('flex');
}

function hideModal(modalId) {
    document.getElementById(modalId).classList.add('hidden');
    document.getElementById(modalId).classList.remove('flex');
}

function populateCardSelect() {
    const select = document.getElementById('deposit-card');
    select.innerHTML = '<option value="">Selecciona una tarjeta</option>';
    
    userCards.forEach(card => {
        if (card.is_active) {
            const option = document.createElement('option');
            option.value = card.id;
            option.textContent = `${card.card_name} (${card.currency})`;
            select.appendChild(option);
        }
    });
}

// Event handlers
function depositToCard(cardId) {
    populateCardSelect();
    document.getElementById('deposit-card').value = cardId;
    showModal('deposit-modal');
}

async function toggleCard(cardId, isActive) {
    try {
        await apiCall(`/cards/${cardId}`, {
            method: 'PUT',
            body: JSON.stringify({ is_active: isActive })
        });
        
        showNotification(`Tarjeta ${isActive ? 'activada' : 'desactivada'} exitosamente`);
        loadUserCards();
    } catch (error) {
        showNotification(error.message, 'error');
    }
}

function showReferralLink() {
    if (currentUser && currentUser.referral_code) {
        const link = `${window.location.origin}?ref=${currentUser.referral_code}`;
        navigator.clipboard.writeText(link).then(() => {
            showNotification('Enlace de referido copiado al portapapeles');
        }).catch(() => {
            showNotification('No se pudo copiar el enlace', 'error');
        });
    }
}

// Form handlers
document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const email = document.getElementById('login-email').value;
    const password = document.getElementById('login-password').value;
    const submitBtn = document.getElementById('login-btn-text');
    const loading = document.getElementById('login-loading');
    
    submitBtn.classList.add('hidden');
    loading.classList.remove('hidden');
    
    try {
        await login(email, password);
        hideModal('login-modal');
        updateUI();
        showNotification('Inicio de sesión exitoso');
        e.target.reset();
    } catch (error) {
        showNotification(error.message, 'error');
    } finally {
        submitBtn.classList.remove('hidden');
        loading.classList.add('hidden');
    }
});

document.getElementById('register-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const userData = {
        first_name: document.getElementById('register-first-name').value,
        last_name: document.getElementById('register-last-name').value,
        email: document.getElementById('register-email').value,
        phone: document.getElementById('register-phone').value,
        password: document.getElementById('register-password').value,
        referral_code: document.getElementById('register-referral-code').value
    };
    
    const submitBtn = document.getElementById('register-btn-text');
    const loading = document.getElementById('register-loading');
    
    submitBtn.classList.add('hidden');
    loading.classList.remove('hidden');
    
    try {
        await register(userData);
        hideModal('register-modal');
        updateUI();
        showNotification('Registro exitoso');
        e.target.reset();
    } catch (error) {
        showNotification(error.message, 'error');
    } finally {
        submitBtn.classList.remove('hidden');
        loading.classList.add('hidden');
    }
});

document.getElementById('create-card-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const cardName = document.getElementById('card-name').value;
    const currency = document.getElementById('card-currency').value;
    const submitBtn = document.getElementById('create-card-btn-text');
    const loading = document.getElementById('create-card-loading');
    
    submitBtn.classList.add('hidden');
    loading.classList.remove('hidden');
    
    try {
        await createCard(cardName, currency);
        hideModal('create-card-modal');
        e.target.reset();
    } catch (error) {
        // Error already shown in createCard function
    } finally {
        submitBtn.classList.remove('hidden');
        loading.classList.add('hidden');
    }
});

document.getElementById('deposit-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const cardId = document.getElementById('deposit-card').value;
    const amount = document.getElementById('deposit-amount').value;
    const paymentMethod = document.getElementById('deposit-payment-method').value;
    const gateway = document.getElementById('deposit-gateway').value;
    const submitBtn = document.getElementById('deposit-btn-text');
    const loading = document.getElementById('deposit-loading');
    
    submitBtn.classList.add('hidden');
    loading.classList.remove('hidden');
    
    try {
        await createDeposit(cardId, amount, paymentMethod, gateway);
        hideModal('deposit-modal');
        e.target.reset();
    } catch (error) {
        // Error already shown in createDeposit function
    } finally {
        submitBtn.classList.remove('hidden');
        loading.classList.add('hidden');
    }
});

// Event listeners
document.getElementById('login-btn').addEventListener('click', () => showModal('login-modal'));
document.getElementById('register-btn').addEventListener('click', () => showModal('register-modal'));
document.getElementById('logout-btn').addEventListener('click', logout);
document.getElementById('create-card-btn').addEventListener('click', () => showModal('create-card-modal'));
document.getElementById('deposit-btn').addEventListener('click', () => {
    populateCardSelect();
    showModal('deposit-modal');
});
document.getElementById('referral-link-btn').addEventListener('click', showReferralLink);

// Modal close handlers
document.querySelectorAll('.modal-close').forEach(btn => {
    btn.addEventListener('click', (e) => {
        const modal = e.target.closest('.fixed');
        if (modal) {
            hideModal(modal.id);
        }
    });
});

// Close modals when clicking outside
document.querySelectorAll('.fixed').forEach(modal => {
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            hideModal(modal.id);
        }
    });
});

// Check for referral code in URL
function checkReferralCode() {
    const urlParams = new URLSearchParams(window.location.search);
    const refCode = urlParams.get('ref');
    if (refCode) {
        document.getElementById('register-referral-code').value = refCode;
        showModal('register-modal');
    }
}

// Initialize app
async function initApp() {
    const token = localStorage.getItem('token');
    if (token) {
        const isValid = await verifyToken();
        if (isValid) {
            updateUI();
        }
    }
    
    checkReferralCode();
}

// Start the app
initApp();

