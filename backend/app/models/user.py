from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
import pyotp
import qrcode
import io
import base64
import json
import secrets


class User(db.Model):
    """User model with comprehensive authentication features."""
    
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    
    # Profile information
    first_name = db.Column(db.String(50))
    last_name = db.Column(db.String(50))
    phone_number = db.Column(db.String(20))
    date_of_birth = db.Column(db.Date)
    profile_picture = db.Column(db.String(255))
    bio = db.Column(db.Text)
    
    # Account status
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)
    is_anonymous_user = db.Column(db.Boolean, default=False)
    
    # Authentication tracking
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    failed_login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    
    # Email verification
    email_verification_token = db.Column(db.String(100))
    email_verification_sent_at = db.Column(db.DateTime)
    
    # Password reset
    password_reset_token = db.Column(db.String(100))
    password_reset_sent_at = db.Column(db.DateTime)
    
    # Two-Factor Authentication
    totp_secret = db.Column(db.String(32))
    is_2fa_enabled = db.Column(db.Boolean, default=False)
    backup_codes = db.Column(db.Text)  # JSON array of backup codes
    
    # OAuth providers
    google_id = db.Column(db.String(100))
    github_id = db.Column(db.String(100))
    
    # Privacy settings
    privacy_level = db.Column(db.String(20), default='standard')  # standard, high, anonymous
    data_sharing_consent = db.Column(db.Boolean, default=False)
    marketing_emails_consent = db.Column(db.Boolean, default=True)
    analytics_consent = db.Column(db.Boolean, default=True)
    
    # Data deletion
    data_deletion_requested = db.Column(db.Boolean, default=False)
    data_deletion_scheduled = db.Column(db.DateTime)
    
    # Preferences
    preferences = db.Column(db.Text)  # JSON object for user preferences
    
    def __repr__(self):
        return f'<User {self.username}>'
    
    def set_password(self, password):
        """Hash and set user password."""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check if provided password matches hash."""
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)
    
    def is_account_locked(self):
        """Check if account is temporarily locked."""
        if self.locked_until and self.locked_until > datetime.utcnow():
            return True
        return False
    
    def lock_account(self, duration_minutes=30):
        """Lock account for specified duration."""
        self.locked_until = datetime.utcnow() + timedelta(minutes=duration_minutes)
        db.session.commit()
    
    def unlock_account(self):
        """Unlock account and reset failed attempts."""
        self.locked_until = None
        self.failed_login_attempts = 0
        db.session.commit()
    
    def increment_failed_login(self):
        """Increment failed login attempts and lock if necessary."""
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= 5:
            self.lock_account()
        db.session.commit()
    
    def reset_failed_login(self):
        """Reset failed login attempts after successful login."""
        self.failed_login_attempts = 0
        self.last_login = datetime.utcnow()
        db.session.commit()
    
    def generate_2fa_secret(self):
        """Generate TOTP secret for 2FA."""
        if not self.totp_secret:
            self.totp_secret = pyotp.random_base32()
            db.session.commit()
        return self.totp_secret
    
    def get_2fa_qr_code(self):
        """Generate QR code for 2FA setup."""
        if not self.totp_secret:
            self.generate_2fa_secret()
        
        totp_uri = pyotp.totp.TOTP(self.totp_secret).provisioning_uri(
            name=self.email,
            issuer_name="AI-Therapist"
        )
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(totp_uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        
        return base64.b64encode(buf.getvalue()).decode()
    
    def verify_2fa_token(self, token):
        """Verify TOTP token."""
        if not self.totp_secret:
            return False
        
        totp = pyotp.TOTP(self.totp_secret)
        return totp.verify(token, valid_window=1)
    
    def generate_backup_codes(self):
        """Generate backup codes for 2FA recovery."""
        codes = [secrets.token_hex(4).upper() for _ in range(10)]
        self.backup_codes = json.dumps(codes)
        db.session.commit()
        return codes
    
    def verify_backup_code(self, code):
        """Verify and consume a backup code."""
        if not self.backup_codes:
            return False
        
        codes = json.loads(self.backup_codes)
        if code.upper() in codes:
            codes.remove(code.upper())
            self.backup_codes = json.dumps(codes)
            db.session.commit()
            return True
        return False
    
    def enable_2fa(self):
        """Enable two-factor authentication."""
        self.is_2fa_enabled = True
        if not self.backup_codes:
            self.generate_backup_codes()
        db.session.commit()
    
    def disable_2fa(self):
        """Disable two-factor authentication."""
        self.is_2fa_enabled = False
        self.totp_secret = None
        self.backup_codes = None
        db.session.commit()
    
    def schedule_data_deletion(self, days=30):
        """Schedule user data deletion."""
        self.data_deletion_requested = True
        self.data_deletion_scheduled = datetime.utcnow() + timedelta(days=days)
        db.session.commit()
    
    def cancel_data_deletion(self):
        """Cancel scheduled data deletion."""
        self.data_deletion_requested = False
        self.data_deletion_scheduled = None
        db.session.commit()
    
    def update_preferences(self, preferences_dict):
        """Update user preferences."""
        if self.preferences:
            current_prefs = json.loads(self.preferences)
            current_prefs.update(preferences_dict)
        else:
            current_prefs = preferences_dict
        
        self.preferences = json.dumps(current_prefs)
        db.session.commit()
    
    def get_preferences(self):
        """Get user preferences as dictionary."""
        if self.preferences:
            return json.loads(self.preferences)
        return {}
    
    def to_dict(self, include_sensitive=False):
        """Convert user object to dictionary."""
        data = {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'phone_number': self.phone_number,
            'date_of_birth': self.date_of_birth.isoformat() if self.date_of_birth else None,
            'profile_picture': self.profile_picture,
            'bio': self.bio,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'is_2fa_enabled': self.is_2fa_enabled,
            'privacy_level': self.privacy_level,
            'data_sharing_consent': self.data_sharing_consent,
            'marketing_emails_consent': self.marketing_emails_consent,
            'analytics_consent': self.analytics_consent,
            'preferences': self.get_preferences(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }
        
        if include_sensitive:
            data.update({
                'failed_login_attempts': self.failed_login_attempts,
                'is_account_locked': self.is_account_locked(),
                'data_deletion_requested': self.data_deletion_requested,
                'data_deletion_scheduled': self.data_deletion_scheduled.isoformat() if self.data_deletion_scheduled else None
            })
        
        return data


class TokenBlacklist(db.Model):
    """Blacklisted JWT tokens."""
    
    __tablename__ = 'token_blacklist'
    
    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), nullable=False, index=True)
    token_type = db.Column(db.String(10), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    revoked_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    
    def __repr__(self):
        return f'<TokenBlacklist {self.jti}>'


class UserSession(db.Model):
    """User session tracking."""
    
    __tablename__ = 'user_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    session_id = db.Column(db.String(255), unique=True, nullable=False)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_activity = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime)
    
    user = db.relationship('User', backref=db.backref('sessions', lazy=True))
    
    def is_expired(self):
        """Check if session is expired."""
        return self.expires_at and self.expires_at < datetime.utcnow()
    
    def to_dict(self):
        """Convert session to dictionary."""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
            'last_activity': self.last_activity.isoformat(),
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'is_expired': self.is_expired()
        }