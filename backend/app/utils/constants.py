"""
Authentication constants for AI-Therapist application.
"""

# Privacy levels
PRIVACY_LEVELS = {
    'STANDARD': 'standard',
    'HIGH': 'high',
    'ANONYMOUS': 'anonymous'
}

# Account status
ACCOUNT_STATUS = {
    'ACTIVE': 'active',
    'INACTIVE': 'inactive',
    'SUSPENDED': 'suspended',
    'DELETED': 'deleted'
}

# Token types
TOKEN_TYPES = {
    'ACCESS': 'access',
    'REFRESH': 'refresh',
    'EMAIL_VERIFICATION': 'email_verification',
    'PASSWORD_RESET': 'password_reset'
}

# Rate limiting
RATE_LIMITS = {
    'LOGIN_ATTEMPTS': 5,
    'REGISTRATION_ATTEMPTS': 3,
    'PASSWORD_RESET_ATTEMPTS': 3,
    'EMAIL_VERIFICATION_ATTEMPTS': 5,
    'GENERAL_API_REQUESTS': 100
}

# Rate limiting windows (in seconds)
RATE_LIMIT_WINDOWS = {
    'LOGIN_ATTEMPTS': 300,  # 5 minutes
    'REGISTRATION_ATTEMPTS': 600,  # 10 minutes
    'PASSWORD_RESET_ATTEMPTS': 300,  # 5 minutes
    'EMAIL_VERIFICATION_ATTEMPTS': 300,  # 5 minutes
    'GENERAL_API_REQUESTS': 3600  # 1 hour
}

# Security settings
SECURITY_SETTINGS = {
    'PASSWORD_MIN_LENGTH': 8,
    'PASSWORD_MAX_LENGTH': 128,
    'USERNAME_MIN_LENGTH': 3,
    'USERNAME_MAX_LENGTH': 30,
    'ACCOUNT_LOCK_DURATION': 30,  # minutes
    'MAX_FAILED_ATTEMPTS': 5,
    'TOKEN_EXPIRY_HOURS': 24,
    'REFRESH_TOKEN_EXPIRY_DAYS': 30,
    'SESSION_TIMEOUT_HOURS': 24,
    'ANONYMOUS_SESSION_TIMEOUT_HOURS': 24
}

# Email templates
EMAIL_SUBJECTS = {
    'EMAIL_VERIFICATION': 'Verify your AI-Therapist account',
    'PASSWORD_RESET': 'Reset your AI-Therapist password',
    'ACCOUNT_LOCKED': 'Your AI-Therapist account has been locked',
    'ACCOUNT_DELETION': 'Your AI-Therapist account deletion request',
    'WELCOME': 'Welcome to AI-Therapist',
    '2FA_ENABLED': 'Two-factor authentication enabled',
    'LOGIN_ALERT': 'New login to your AI-Therapist account'
}

# OAuth providers
OAUTH_PROVIDERS = {
    'GOOGLE': 'google',
    'GITHUB': 'github',
    'FACEBOOK': 'facebook',
    'TWITTER': 'twitter',
    'MICROSOFT': 'microsoft'
}

# 2FA settings
TWO_FA_SETTINGS = {
    'TOTP_VALIDITY_WINDOW': 1,  # 30-second windows
    'BACKUP_CODES_COUNT': 10,
    'QR_CODE_SIZE': 10,
    'ISSUER_NAME': 'AI-Therapist'
}

# Data retention
DATA_RETENTION = {
    'USER_DATA_DAYS': 365,
    'LOG_DATA_DAYS': 90,
    'SESSION_DATA_DAYS': 30,
    'TEMP_FILES_HOURS': 24,
    'ANONYMOUS_USER_HOURS': 24,
    'DELETION_GRACE_PERIOD_DAYS': 30
}

# API response messages
RESPONSE_MESSAGES = {
    'SUCCESS': {
        'REGISTRATION': 'User registered successfully',
        'LOGIN': 'Login successful',
        'LOGOUT': 'Successfully logged out',
        'EMAIL_VERIFIED': 'Email verified successfully',
        'PASSWORD_RESET': 'Password reset successfully',
        'PASSWORD_CHANGED': 'Password changed successfully',
        '2FA_ENABLED': '2FA enabled successfully',
        '2FA_DISABLED': '2FA disabled successfully',
        'PROFILE_UPDATED': 'Profile updated successfully',
        'PREFERENCES_UPDATED': 'Preferences updated successfully',
        'ACCOUNT_DELETED': 'Account deletion scheduled',
        'DELETION_CANCELLED': 'Account deletion cancelled',
        'EMAIL_RESENT': 'Verification email sent',
        'SESSION_REVOKED': 'Session revoked successfully'
    },
    'ERROR': {
        'INVALID_CREDENTIALS': 'Invalid email or password',
        'ACCOUNT_LOCKED': 'Account is temporarily locked due to multiple failed attempts',
        'EMAIL_NOT_VERIFIED': 'Email not verified. Please check your email.',
        'INVALID_TOKEN': 'Invalid or expired token',
        'USER_NOT_FOUND': 'User not found',
        'RATE_LIMIT': 'Rate limit exceeded. Please try again later.',
        'INVALID_2FA': 'Invalid 2FA token or backup code',
        'WEAK_PASSWORD': 'Password does not meet security requirements',
        'EMAIL_EXISTS': 'Email already registered',
        'USERNAME_EXISTS': 'Username already taken',
        'INVALID_EMAIL': 'Invalid email format',
        'INVALID_USERNAME': 'Invalid username format',
        'MISSING_FIELDS': 'Missing required fields',
        'INVALID_JSON': 'Invalid JSON data',
        'UNAUTHORIZED': 'Authorization required',
        'FORBIDDEN': 'Access denied',
        'ACCOUNT_INACTIVE': 'Account is deactivated',
        'SESSION_EXPIRED': 'Session has expired',
        'INVALID_FILE': 'Invalid file format or size',
        'SERVER_ERROR': 'An internal error occurred'
    }
}

# File upload settings
UPLOAD_SETTINGS = {
    'MAX_FILE_SIZE_MB': 5,
    'ALLOWED_IMAGE_EXTENSIONS': {'png', 'jpg', 'jpeg', 'gif', 'webp'},
    'ALLOWED_DOCUMENT_EXTENSIONS': {'pdf', 'doc', 'docx', 'txt'},
    'UPLOAD_FOLDER': 'uploads',
    'PROFILE_PICTURE_FOLDER': 'uploads/profile_pictures',
    'TEMP_FOLDER': 'uploads/temp'
}

# Validation patterns
VALIDATION_PATTERNS = {
    'EMAIL': r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
    'USERNAME': r'^[a-zA-Z0-9_-]{3,30}$',
    'PHONE': r'^\+?1?\d{9,15}$',
    'NAME': r'^[a-zA-Z\s\-\']{1,50}$'
}

# HTTP status codes
HTTP_STATUS = {
    'OK': 200,
    'CREATED': 201,
    'NO_CONTENT': 204,
    'BAD_REQUEST': 400,
    'UNAUTHORIZED': 401,
    'FORBIDDEN': 403,
    'NOT_FOUND': 404,
    'METHOD_NOT_ALLOWED': 405,
    'CONFLICT': 409,
    'UNPROCESSABLE_ENTITY': 422,
    'TOO_MANY_REQUESTS': 429,
    'INTERNAL_SERVER_ERROR': 500,
    'SERVICE_UNAVAILABLE': 503
}

# Session types
SESSION_TYPES = {
    'WEB': 'web',
    'MOBILE': 'mobile',
    'API': 'api',
    'ANONYMOUS': 'anonymous'
}

# Notification types
NOTIFICATION_TYPES = {
    'EMAIL_VERIFICATION': 'email_verification',
    'PASSWORD_RESET': 'password_reset',
    'LOGIN_ALERT': 'login_alert',
    'SECURITY_ALERT': 'security_alert',
    'ACCOUNT_UPDATE': 'account_update',
    'WELCOME': 'welcome'
}

# User activity types for logging
ACTIVITY_TYPES = {
    'LOGIN': 'login',
    'LOGOUT': 'logout',
    'REGISTER': 'register',
    'PASSWORD_CHANGE': 'password_change',
    'PROFILE_UPDATE': 'profile_update',
    'EMAIL_VERIFICATION': 'email_verification',
    '2FA_ENABLE': '2fa_enable',
    '2FA_DISABLE': '2fa_disable',
    'ACCOUNT_DELETION': 'account_deletion',
    'DATA_EXPORT': 'data_export',
    'PRIVACY_CHANGE': 'privacy_change'
}

# Error codes for API responses
ERROR_CODES = {
    'VALIDATION_ERROR': 'VALIDATION_ERROR',
    'AUTHENTICATION_ERROR': 'AUTHENTICATION_ERROR',
    'AUTHORIZATION_ERROR': 'AUTHORIZATION_ERROR',
    'RATE_LIMIT_ERROR': 'RATE_LIMIT_ERROR',
    'SERVER_ERROR': 'SERVER_ERROR',
    'NOT_FOUND_ERROR': 'NOT_FOUND_ERROR',
    'CONFLICT_ERROR': 'CONFLICT_ERROR'
}

# Default user preferences
DEFAULT_USER_PREFERENCES = {
    'theme': 'light',
    'language': 'en',
    'timezone': 'UTC',
    'notifications': {
        'email': True,
        'push': True,
        'sms': False
    },
    'privacy': {
        'profile_visibility': 'private',
        'data_sharing': False,
        'analytics': True
    },
    'security': {
        'login_alerts': True,
        'session_timeout': 3600,
        'require_2fa': False
    }
}

# Content Security Policy
CSP_SETTINGS = {
    'default-src': "'self'",
    'script-src': "'self' 'unsafe-inline'",
    'style-src': "'self' 'unsafe-inline'",
    'img-src': "'self' data: https:",
    'font-src': "'self'",
    'connect-src': "'self'",
    'frame-src': "'none'",
    'object-src': "'none'"
}