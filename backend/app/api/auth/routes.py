from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import (
    create_access_token, create_refresh_token, jwt_required,
    get_jwt_identity, get_jwt, verify_jwt_in_request
)
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta
import secrets
import pyotp

from app.extensions import db
from app.models.user import User, TokenBlacklist, UserSession
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.utils.decorators import validate_json, rate_limit
from app.utils.validators import validate_email, validate_password, validate_username
from app.utils.helpers import generate_verification_token

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['POST'])
@validate_json(['email', 'password'])
@rate_limit(max_attempts=5, window=300)
def register():
    """User registration endpoint."""
    try:
        data = request.get_json()
        email = data['email'].lower().strip()
        password = data['password']
        username = data.get('username', email.split('@')[0])
        
        # Validate input
        if not validate_email(email):
            return jsonify({'error': 'Invalid email format'}), 400
        
        if not validate_password(password):
            return jsonify({
                'error': 'Password must be at least 8 characters with uppercase, lowercase, number, and special character'
            }), 400
        
        if not validate_username(username):
            return jsonify({'error': 'Username must be 3-30 characters and contain only letters, numbers, underscores, and hyphens'}), 400
        
        # Check if user already exists
        if User.query.filter_by(email=email).first():
            return jsonify({'error': 'Email already registered'}), 400
        
        if User.query.filter_by(username=username).first():
            return jsonify({'error': 'Username already taken'}), 400
        
        # Create new user
        user = User(
            username=username,
            email=email,
            is_verified=False,
            privacy_level=data.get('privacy_level', 'standard')
        )
        user.set_password(password)
        
        # Generate email verification token
        verification_token = generate_verification_token()
        user.email_verification_token = verification_token
        user.email_verification_sent_at = datetime.utcnow()
        
        db.session.add(user)
        db.session.commit()
        
        # Send verification email
        EmailService.send_verification_email(user.email, verification_token)
        
        return jsonify({
            'message': 'User registered successfully. Please check your email for verification.',
            'user_id': user.id
        }), 201
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Registration error: {str(e)}")
        return jsonify({'error': 'Registration failed'}), 500


@auth_bp.route('/verify-email', methods=['POST'])
@validate_json(['token'])
def verify_email():
    """Email verification endpoint."""
    try:
        data = request.get_json()
        token = data['token']
        
        user = User.query.filter_by(email_verification_token=token).first()
        if not user:
            return jsonify({'error': 'Invalid verification token'}), 400
        
        # Check if token is expired (24 hours)
        if user.email_verification_sent_at < datetime.utcnow() - timedelta(hours=24):
            return jsonify({'error': 'Verification token has expired'}), 400
        
        # Verify user
        user.is_verified = True
        user.email_verification_token = None
        user.email_verification_sent_at = None
        db.session.commit()
        
        return jsonify({'message': 'Email verified successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Email verification error: {str(e)}")
        return jsonify({'error': 'Email verification failed'}), 500


@auth_bp.route('/resend-verification', methods=['POST'])
@validate_json(['email'])
@rate_limit(max_attempts=3, window=300)
def resend_verification():
    """Resend email verification."""
    try:
        data = request.get_json()
        email = data['email'].lower().strip()
        
        user = User.query.filter_by(email=email).first()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        if user.is_verified:
            return jsonify({'error': 'Email already verified'}), 400
        
        # Generate new token
        verification_token = generate_verification_token()
        user.email_verification_token = verification_token
        user.email_verification_sent_at = datetime.utcnow()
        db.session.commit()
        
        # Send verification email
        EmailService.send_verification_email(user.email, verification_token)
        
        return jsonify({'message': 'Verification email sent'}), 200
        
    except Exception as e:
        current_app.logger.error(f"Resend verification error: {str(e)}")
        return jsonify({'error': 'Failed to resend verification'}), 500


@auth_bp.route('/login', methods=['POST'])
@validate_json(['email', 'password'])
@rate_limit(max_attempts=5, window=300)
def login():
    """User login endpoint."""
    try:
        data = request.get_json()
        email = data['email'].lower().strip()
        password = data['password']
        totp_token = data.get('totp_token')
        backup_code = data.get('backup_code')
        
        user = User.query.filter_by(email=email).first()
        
        if not user or not user.check_password(password):
            if user:
                user.increment_failed_login()
            return jsonify({'error': 'Invalid email or password'}), 401
        
        # Check if account is locked
        if user.is_account_locked():
            return jsonify({'error': 'Account is temporarily locked due to multiple failed attempts'}), 401
        
        # Check if account is active
        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 401
        
        # Check if email is verified
        if not user.is_verified:
            return jsonify({'error': 'Email not verified. Please check your email.'}), 401
        
        # Check 2FA if enabled
        if user.is_2fa_enabled:
            if not totp_token and not backup_code:
                return jsonify({'error': '2FA token or backup code required', 'requires_2fa': True}), 401
            
            # Verify TOTP token or backup code
            if totp_token and not user.verify_2fa_token(totp_token):
                if backup_code and not user.verify_backup_code(backup_code):
                    user.increment_failed_login()
                    return jsonify({'error': 'Invalid 2FA token or backup code'}), 401
            elif backup_code and not user.verify_backup_code(backup_code):
                user.increment_failed_login()
                return jsonify({'error': 'Invalid backup code'}), 401
        
        # Successful login
        user.reset_failed_login()
        
        # Create session
        session = UserSession(
            user_id=user.id,
            session_id=secrets.token_hex(32),
            ip_address=request.environ.get('HTTP_X_REAL_IP', request.remote_addr),
            user_agent=request.headers.get('User-Agent'),
            expires_at=datetime.utcnow() + timedelta(days=30)
        )
        db.session.add(session)
        db.session.commit()
        
        # Create tokens
        access_token = create_access_token(identity=user.id)
        refresh_token = create_refresh_token(identity=user.id)
        
        return jsonify({
            'message': 'Login successful',
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': user.to_dict(),
            'session_id': session.session_id
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Login error: {str(e)}")
        return jsonify({'error': 'Login failed'}), 500


@auth_bp.route('/login/anonymous', methods=['POST'])
def login_anonymous():
    """Create anonymous session."""
    try:
        # Create anonymous user
        user = AuthService.create_anonymous_user()
        
        # Create session
        session = UserSession(
            user_id=user.id,
            session_id=secrets.token_hex(32),
            ip_address=request.environ.get('HTTP_X_REAL_IP', request.remote_addr),
            user_agent=request.headers.get('User-Agent'),
            expires_at=datetime.utcnow() + timedelta(hours=24)  # Shorter expiry for anonymous
        )
        db.session.add(session)
        db.session.commit()
        
        # Create tokens
        access_token = create_access_token(identity=user.id)
        refresh_token = create_refresh_token(identity=user.id)
        
        return jsonify({
            'message': 'Anonymous session created',
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': user.to_dict(),
            'session_id': session.session_id,
            'is_anonymous': True
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Anonymous login error: {str(e)}")
        return jsonify({'error': 'Failed to create anonymous session'}), 500


@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """User logout endpoint."""
    try:
        jti = get_jwt()['jti']
        token_type = get_jwt()['type']
        user_id = get_jwt_identity()
        expires_at = datetime.fromtimestamp(get_jwt()['exp'])
        
        # Add token to blacklist
        blacklisted_token = TokenBlacklist(
            jti=jti,
            token_type=token_type,
            user_id=user_id,
            expires_at=expires_at
        )
        db.session.add(blacklisted_token)
        
        # Deactivate user sessions
        sessions = UserSession.query.filter_by(user_id=user_id, is_active=True).all()
        for session in sessions:
            session.is_active = False
        
        db.session.commit()
        
        return jsonify({'message': 'Successfully logged out'}), 200
        
    except Exception as e:
        current_app.logger.error(f"Logout error: {str(e)}")
        return jsonify({'error': 'Logout failed'}), 500


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Token refresh endpoint."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({'error': 'User not found or inactive'}), 404
        
        new_access_token = create_access_token(identity=user_id)
        
        return jsonify({
            'access_token': new_access_token
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Token refresh error: {str(e)}")
        return jsonify({'error': 'Token refresh failed'}), 500


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get user profile."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        return jsonify({'user': user.to_dict()}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get profile error: {str(e)}")
        return jsonify({'error': 'Failed to get profile'}), 500


@auth_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """Update user profile."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        data = request.get_json()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Update allowed fields
        allowed_fields = [
            'first_name', 'last_name', 'phone_number', 'bio',
            'privacy_level', 'data_sharing_consent', 'marketing_emails_consent',
            'analytics_consent'
        ]
        
        for field in allowed_fields:
            if field in data:
                setattr(user, field, data[field])
        
        # Handle date_of_birth separately
        if 'date_of_birth' in data and data['date_of_birth']:
            try:
                user.date_of_birth = datetime.strptime(data['date_of_birth'], '%Y-%m-%d').date()
            except ValueError:
                return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
        
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Update profile error: {str(e)}")
        return jsonify({'error': 'Failed to update profile'}), 500


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
@validate_json(['current_password', 'new_password'])
def change_password():
    """Change user password."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        data = request.get_json()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify current password
        if not user.check_password(data['current_password']):
            return jsonify({'error': 'Current password is incorrect'}), 401
        
        # Validate new password
        if not validate_password(data['new_password']):
            return jsonify({
                'error': 'New password must be at least 8 characters with uppercase, lowercase, number, and special character'
            }), 400
        
        # Update password
        user.set_password(data['new_password'])
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'message': 'Password changed successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Change password error: {str(e)}")
        return jsonify({'error': 'Failed to change password'}), 500


@auth_bp.route('/setup-2fa', methods=['POST'])
@jwt_required()
def setup_2fa():
    """Setup two-factor authentication."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Generate TOTP secret and QR code
        secret = user.generate_2fa_secret()
        qr_code = user.get_2fa_qr_code()
        
        return jsonify({
            'secret': secret,
            'qr_code': qr_code,
            'message': 'Scan the QR code with your authenticator app'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"2FA setup error: {str(e)}")
        return jsonify({'error': '2FA setup failed'}), 500


@auth_bp.route('/enable-2fa', methods=['POST'])
@jwt_required()
@validate_json(['token'])
def enable_2fa():
    """Enable two-factor authentication."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        data = request.get_json()
        token = data['token']
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        if not user.totp_secret:
            return jsonify({'error': 'Please setup 2FA first'}), 400
        
        # Verify the token
        if not user.verify_2fa_token(token):
            return jsonify({'error': 'Invalid 2FA token'}), 400
        
        # Enable 2FA and generate backup codes
        user.enable_2fa()
        backup_codes = user.generate_backup_codes()
        
        return jsonify({
            'message': '2FA enabled successfully',
            'backup_codes': backup_codes
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"2FA enable error: {str(e)}")
        return jsonify({'error': '2FA enable failed'}), 500


@auth_bp.route('/disable-2fa', methods=['POST'])
@jwt_required()
@validate_json(['password'])
def disable_2fa():
    """Disable two-factor authentication."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        data = request.get_json()
        password = data['password']
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify password
        if not user.check_password(password):
            return jsonify({'error': 'Invalid password'}), 401
        
        # Disable 2FA
        user.disable_2fa()
        
        return jsonify({'message': '2FA disabled successfully'}), 200
        
    except Exception as e:
        current_app.logger.error(f"2FA disable error: {str(e)}")
        return jsonify({'error': '2FA disable failed'}), 500


@auth_bp.route('/preferences', methods=['GET'])
@jwt_required()
def get_preferences():
    """Get user preferences."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        return jsonify({'preferences': user.get_preferences()}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get preferences error: {str(e)}")
        return jsonify({'error': 'Failed to get preferences'}), 500


@auth_bp.route('/preferences', methods=['PUT'])
@jwt_required()
def update_preferences():
    """Update user preferences."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        data = request.get_json()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Update preferences
        user.update_preferences(data)
        
        return jsonify({
            'message': 'Preferences updated successfully',
            'preferences': user.get_preferences()
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Update preferences error: {str(e)}")
        return jsonify({'error': 'Failed to update preferences'}), 500


@auth_bp.route('/sessions', methods=['GET'])
@jwt_required()
def get_sessions():
    """Get user active sessions."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        sessions = UserSession.query.filter_by(user_id=user_id, is_active=True).all()
        
        return jsonify({
            'sessions': [session.to_dict() for session in sessions]
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get sessions error: {str(e)}")
        return jsonify({'error': 'Failed to get sessions'}), 500


@auth_bp.route('/sessions/<session_id>', methods=['DELETE'])
@jwt_required()
def revoke_session(session_id):
    """Revoke a specific session."""
    try:
        user_id = get_jwt_identity()
        
        session = UserSession.query.filter_by(
            session_id=session_id,
            user_id=user_id,
            is_active=True
        ).first()
        
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        session.is_active = False
        db.session.commit()
        
        return jsonify({'message': 'Session revoked successfully'}), 200
        
    except Exception as e:
        current_app.logger.error(f"Revoke session error: {str(e)}")
        return jsonify({'error': 'Failed to revoke session'}), 500


@auth_bp.route('/delete-account', methods=['DELETE'])
@jwt_required()
@validate_json(['password'])
def delete_account():
    """Schedule account deletion (GDPR compliant)."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        data = request.get_json()
        password = data['password']
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Anonymous users can be deleted immediately
        if user.is_anonymous_user:
            # Delete immediately for anonymous users
            AuthService.delete_user_data(user_id)
            return jsonify({'message': 'Anonymous account deleted successfully'}), 200
        
        # Verify password for regular users
        if not user.check_password(password):
            return jsonify({'error': 'Invalid password'}), 401
        
        # Schedule data deletion (30 days by default)
        user.schedule_data_deletion()
        
        # Send confirmation email
        EmailService.send_account_deletion_confirmation(user.email)
        
        return jsonify({
            'message': 'Account deletion scheduled. You have 30 days to cancel this request.',
            'deletion_date': user.data_deletion_scheduled.isoformat()
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Account deletion error: {str(e)}")
        return jsonify({'error': 'Account deletion failed'}), 500


@auth_bp.route('/cancel-deletion', methods=['POST'])
@jwt_required()
def cancel_deletion():
    """Cancel scheduled account deletion."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        if not user.data_deletion_requested:
            return jsonify({'error': 'No deletion request found'}), 400
        
        user.cancel_data_deletion()
        
        return jsonify({'message': 'Account deletion cancelled'}), 200
        
    except Exception as e:
        current_app.logger.error(f"Cancel deletion error: {str(e)}")
        return jsonify({'error': 'Cancel deletion failed'}), 500


# OAuth2 Routes (to be implemented later)
# @auth_bp.route('/oauth/<provider>', methods=['GET'])
# def oauth_login(provider):
#     """OAuth login endpoint."""
#     # Implementation depends on OAuth provider
#     pass

# @auth_bp.route('/oauth/<provider>/callback', methods=['GET'])
# def oauth_callback(provider):
#     """OAuth callback endpoint."""
#     # Implementation depends on OAuth provider
#     pass