from datetime import datetime, timedelta
from cryptography.fernet import Fernet
from flask import current_app
from app.extensions import db
import json
import base64


class PrivacyService:
    """Service for handling privacy and data protection."""
    
    @staticmethod
    def get_encryption_key():
        """Get or generate encryption key."""
        key = current_app.config.get('ENCRYPTION_KEY')
        if not key:
            # Generate a new key (in production, this should be stored securely)
            key = Fernet.generate_key()
            current_app.logger.warning("Using generated encryption key. Set ENCRYPTION_KEY in production.")
        
        if isinstance(key, str):
            key = key.encode()
        
        return key
    
    @staticmethod
    def encrypt_data(data):
        """Encrypt sensitive data."""
        if not data:
            return None
        
        try:
            key = PrivacyService.get_encryption_key()
            f = Fernet(key)
            
            if isinstance(data, dict):
                data = json.dumps(data)
            
            if isinstance(data, str):
                data = data.encode()
            
            encrypted = f.encrypt(data)
            return base64.b64encode(encrypted).decode()
        
        except Exception as e:
            current_app.logger.error(f"Encryption failed: {str(e)}")
            return None
    
    @staticmethod
    def decrypt_data(encrypted_data):
        """Decrypt sensitive data."""
        if not encrypted_data:
            return None
        
        try:
            key = PrivacyService.get_encryption_key()
            f = Fernet(key)
            
            encrypted_bytes = base64.b64decode(encrypted_data.encode())
            decrypted = f.decrypt(encrypted_bytes)
            
            return decrypted.decode()
        
        except Exception as e:
            current_app.logger.error(f"Decryption failed: {str(e)}")
            return None
    
    @staticmethod
    def anonymize_user_data(user):
        """Anonymize user data while preserving functionality."""
        # Replace personal information with anonymized versions
        user.first_name = "Anonymous"
        user.last_name = "User"
        user.email = f"anon_{user.id}@anonymous.local"
        user.phone_number = None
        user.date_of_birth = None
        user.bio = None
        user.profile_picture = None
        
        # Clear sensitive authentication data
        user.google_id = None
        user.github_id = None
        
        # Update privacy level
        user.privacy_level = 'anonymous'
        user.data_sharing_consent = False
        user.marketing_emails_consent = False
        user.analytics_consent = False
        
        db.session.commit()
        return user
    
    @staticmethod
    def get_user_data_export(user_id):
        """Generate GDPR-compliant user data export."""
        from app.models.user import User, UserSession
        
        user = User.query.get(user_id)
        if not user:
            return None
        
        # Collect all user data
        user_data = {
            'personal_information': {
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'phone_number': user.phone_number,
                'date_of_birth': user.date_of_birth.isoformat() if user.date_of_birth else None,
                'bio': user.bio,
                'created_at': user.created_at.isoformat(),
                'updated_at': user.updated_at.isoformat(),
                'last_login': user.last_login.isoformat() if user.last_login else None
            },
            'account_settings': {
                'privacy_level': user.privacy_level,
                'is_2fa_enabled': user.is_2fa_enabled,
                'data_sharing_consent': user.data_sharing_consent,
                'marketing_emails_consent': user.marketing_emails_consent,
                'analytics_consent': user.analytics_consent,
                'preferences': user.get_preferences()
            },
            'sessions': [],
            'authentication_logs': {
                'failed_login_attempts': user.failed_login_attempts,
                'account_locked': user.is_account_locked()
            }
        }
        
        # Add session data
        sessions = UserSession.query.filter_by(user_id=user_id).all()
        for session in sessions:
            user_data['sessions'].append({
                'session_id': session.session_id,
                'ip_address': session.ip_address,
                'user_agent': session.user_agent,
                'created_at': session.created_at.isoformat(),
                'last_activity': session.last_activity.isoformat(),
                'is_active': session.is_active
            })
        
        # Add other related data (extend as needed)
        # user_data['conversations'] = []
        # user_data['mood_entries'] = []
        # user_data['therapy_sessions'] = []
        
        return user_data
    
    @staticmethod
    def log_data_access(user_id, access_type, details=None):
        """Log data access for audit purposes."""
        # In a production system, you'd want to store this in a separate audit log
        log_entry = {
            'user_id': user_id,
            'access_type': access_type,  # 'read', 'write', 'delete', 'export'
            'timestamp': datetime.utcnow().isoformat(),
            'details': details or {}
        }
        
        current_app.logger.info(f"Data access logged: {json.dumps(log_entry)}")
    
    @staticmethod
    def check_data_retention_compliance():
        """Check and enforce data retention policies."""
        retention_days = current_app.config.get('DATA_RETENTION_DAYS', 365)
        cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
        
        from app.models.user import User, UserSession
        
        # Find inactive users past retention period
        inactive_users = User.query.filter(
            User.last_login < cutoff_date,
            User.is_active == False,
            User.data_deletion_requested == False
        ).all()
        
        retention_report = {
            'check_date': datetime.utcnow().isoformat(),
            'retention_days': retention_days,
            'cutoff_date': cutoff_date.isoformat(),
            'inactive_users_count': len(inactive_users),
            'users_flagged_for_review': []
        }
        
        for user in inactive_users:
            retention_report['users_flagged_for_review'].append({
                'user_id': user.id,
                'email': user.email,
                'last_login': user.last_login.isoformat() if user.last_login else None,
                'inactive_days': (datetime.utcnow() - (user.last_login or user.created_at)).days
            })
        
        return retention_report
    
    @staticmethod
    def get_privacy_settings_options():
        """Get available privacy settings and their descriptions."""
        return {
            'privacy_levels': {
                'standard': {
                    'name': 'Standard',
                    'description': 'Default privacy settings with basic data protection',
                    'features': [
                        'Account data encrypted at rest',
                        'Session data stored for 30 days',
                        'Analytics data collected for service improvement',
                        'Marketing emails enabled (can opt out)'
                    ]
                },
                'high': {
                    'name': 'High Privacy',
                    'description': 'Enhanced privacy with minimal data collection',
                    'features': [
                        'All data encrypted with additional security',
                        'Session data stored for 7 days only',
                        'Limited analytics data collection',
                        'No marketing emails',
                        'Regular data cleanup'
                    ]
                },
                'anonymous': {
                    'name': 'Anonymous',
                    'description': 'Maximum privacy with anonymous usage',
                    'features': [
                        'No personal information stored',
                        'Session-only data storage',
                        'No analytics or tracking',
                        'Automatic data deletion after 24 hours',
                        'No email communications'
                    ]
                }
            },
            'consent_options': {
                'data_sharing_consent': {
                    'name': 'Data Sharing',
                    'description': 'Allow sharing of anonymized data with research partners',
                    'required': False
                },
                'marketing_emails_consent': {
                    'name': 'Marketing Emails',
                    'description': 'Receive updates and promotional content',
                    'required': False
                },
                'analytics_consent': {
                    'name': 'Analytics',
                    'description': 'Allow collection of usage data for service improvement',
                    'required': False
                }
            }
        }