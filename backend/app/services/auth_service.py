from datetime import datetime, timedelta
from flask import current_app
from app.models.user import User, TokenBlacklist, UserSession
from app.extensions import db
import secrets
import hashlib


class AuthService:
    """Authentication service for business logic."""
    
    @staticmethod
    def create_anonymous_user():
        """Create anonymous user for temporary sessions."""
        username = f"anon_{secrets.token_hex(8)}"
        email = f"{username}@anonymous.local"
        
        user = User(
            username=username,
            email=email,
            is_anonymous_user=True,
            is_verified=True,  # Anonymous users are pre-verified
            privacy_level='anonymous'
        )
        
        # Set a random password (not used for login)
        user.set_password(secrets.token_hex(32))
        
        db.session.add(user)
        db.session.commit()
        
        return user
    
    @staticmethod
    def cleanup_expired_tokens():
        """Clean up expired blacklisted tokens."""
        expired_tokens = TokenBlacklist.query.filter(
            TokenBlacklist.expires_at < datetime.utcnow()
        ).all()
        
        for token in expired_tokens:
            db.session.delete(token)
        
        db.session.commit()
        return len(expired_tokens)
    
    @staticmethod
    def cleanup_expired_sessions():
        """Clean up expired user sessions."""
        expired_sessions = UserSession.query.filter(
            UserSession.expires_at < datetime.utcnow(),
            UserSession.is_active == True
        ).all()
        
        for session in expired_sessions:
            session.is_active = False
        
        db.session.commit()
        return len(expired_sessions)
    
    @staticmethod
    def cleanup_expired_users():
        """Clean up users scheduled for deletion."""
        users_to_delete = User.query.filter(
            User.data_deletion_requested == True,
            User.data_deletion_scheduled <= datetime.utcnow()
        ).all()
        
        deleted_count = 0
        for user in users_to_delete:
            AuthService.delete_user_data(user.id)
            deleted_count += 1
        
        return deleted_count
    
    @staticmethod
    def delete_user_data(user_id):
        """Completely delete user and associated data (GDPR compliant)."""
        user = User.query.get(user_id)
        if not user:
            return False
        
        try:
            # Delete user sessions
            UserSession.query.filter_by(user_id=user_id).delete()
            
            # Delete blacklisted tokens
            TokenBlacklist.query.filter_by(user_id=user_id).delete()
            
            # Delete user data (add other related models here)
            # Example: UserPreferences.query.filter_by(user_id=user_id).delete()
            # Example: UserMessages.query.filter_by(user_id=user_id).delete()
            
            # Finally delete the user
            db.session.delete(user)
            db.session.commit()
            
            current_app.logger.info(f"User {user_id} data deleted successfully")
            return True
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Failed to delete user {user_id} data: {str(e)}")
            return False
    
    @staticmethod
    def generate_password_reset_token(user):
        """Generate secure password reset token."""
        token = secrets.token_urlsafe(32)
        
        # Store token hash in database
        user.password_reset_token = token
        user.password_reset_sent_at = datetime.utcnow()
        db.session.commit()
        
        return token
    
    @staticmethod
    def verify_password_reset_token(token):
        """Verify password reset token."""
        user = User.query.filter_by(password_reset_token=token).first()
        
        if not user:
            return None
        
        # Check if token is expired (1 hour)
        if user.password_reset_sent_at < datetime.utcnow() - timedelta(hours=1):
            return None
        
        return user
    
    @staticmethod
    def get_user_stats(user_id):
        """Get user statistics."""
        user = User.query.get(user_id)
        if not user:
            return None
        
        stats = {
            'total_sessions': UserSession.query.filter_by(user_id=user_id).count(),
            'active_sessions': UserSession.query.filter_by(user_id=user_id, is_active=True).count(),
            'failed_login_attempts': user.failed_login_attempts,
            'account_age_days': (datetime.utcnow() - user.created_at).days,
            'last_login': user.last_login.isoformat() if user.last_login else None,
            'is_2fa_enabled': user.is_2fa_enabled,
            'privacy_level': user.privacy_level
        }
        
        return stats
    
    @staticmethod
    def cleanup_anonymous_users(hours_old=24):
        """Clean up old anonymous users."""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours_old)
        
        old_anonymous_users = User.query.filter(
            User.is_anonymous_user == True,
            User.created_at < cutoff_time
        ).all()
        
        deleted_count = 0
        for user in old_anonymous_users:
            AuthService.delete_user_data(user.id)
            deleted_count += 1
        
        return deleted_count