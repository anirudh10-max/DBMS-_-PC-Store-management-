"""
config.py -- configuration for PC Store Management System

NOTE:
 - Change DB password before running in any real environment.
 - DEBUG=True is convenient for development; set to False for production.
"""

# ---------- Database Configuration ----------
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'anirudh10',
    'password': 'MyNewPass',  # ⚠️ CHANGE THIS BEFORE DEPLOYING
    'database': 'pc_store',
    'autocommit': True,
    'raise_on_warnings': True,
    'use_pure': True
}

# ---------- App settings ----------
APP_TITLE = "PC Store Management System"
APP_VERSION = "1.1"
APP_GEOMETRY = "1400x800"

# ---------- UI colors (used by your UI modules) ----------
COLORS = {
    'primary': '#2c3e50',
    'success': '#27ae60',
    'danger': '#e74c3c',
    'warning': '#f39c12',
    'info': '#3498db',
    'light': '#ecf0f1',
    'dark': '#34495e'
}

# ---------- Payment configuration ----------
# Keep payment methods listed (app reads this when rendering UI).
# If you don't want to implement real payment gateways now,
# set SIMULATE_PAYMENTS = True to use the app's simulated payment flows.
SIMULATE_PAYMENTS = True

# Minimal set for simulation (recommended for demos)
SIMULATED_PAYMENT_METHODS = ['UPI', 'CASH']

# Full list (UI can still render them, but backend should reject/route if SIMULATE_PAYMENTS True)
PAYMENT_METHODS = {
    'UPI': {
        'name': 'UPI',
        'description': 'PhonePe, Google Pay, Paytm',
        'fields': ['UPI ID']
    },
    'CARD': {
        'name': 'Credit/Debit Card',
        'description': 'Visa, Mastercard, RuPay',
        'fields': ['Card Number', 'CVV', 'Expiry (MM/YY)', 'Cardholder Name']
    },
    'NET_BANKING': {
        'name': 'Net Banking',
        'description': 'All major banks',
        'fields': ['Bank Name', 'Account Number']
    },
    'WALLET': {
        'name': 'Digital Wallet',
        'description': 'Paytm, PhonePe, Amazon Pay',
        'fields': ['Wallet Type', 'Phone Number']
    },
    'CASH': {
        'name': 'Cash on Delivery',
        'description': 'Pay when you receive',
        'fields': []
    }
}

# Which payment methods the UI should show by default (order matters)
DEFAULT_PAYMENT_METHODS_TO_SHOW = SIMULATED_PAYMENT_METHODS if SIMULATE_PAYMENTS else list(PAYMENT_METHODS.keys())

# ---------- Business rules ----------
ORDER_STATUSES = ['CART', 'PENDING', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED']

# Loyalty tiers
LOYALTY_TIERS = {
    'BRONZE': {'discount': 2.0, 'color': '#CD7F32'},
    'SILVER': {'discount': 5.0, 'color': '#C0C0C0'},
    'GOLD': {'discount': 7.5, 'color': '#FFD700'},
    'PLATINUM': {'discount': 10.0, 'color': '#E5E4E2'}
}

# Tax (GST)
TAX_RATE = 0.18  # 18%

# Debug switch (used by db_connection.py and other modules)
DEBUG = True  # Set to False in production
