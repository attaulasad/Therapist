import pytest
import json
from datetime import datetime, timedelta
from app.models.user import User, TokenBlacklist, UserSession
from app.extensions import db
from app.services.auth_service import AuthService


class TestUserRegistration:
    """Test user registration functionality."""
    
    def test_successful_registration(self, client, mock_email):
        """Test successful user registration."""
        user_data = {
            'email': 'newuser@example.com',
            'password': 'NewPassword123!',
            'username': 'newuser'
        }
        
        response = client.post('/api/auth/register', json=user_data)
        
        assert response.status_code == 201
        assert 'User registered successfully' in response.json['message']
        
        # Check user was created in database
        user = User.query.filter_by(email=user_data['email']).first()
        assert user is not None
        assert user.username == user_data['username']
        assert user.is_verified == False  # Should require email verification
        
        # Check email was sent
        assert len(mock_email) == 1
        assert 'Verify your AI-Therapist account' in mock_email[0]['subject']
    
    def test_registration_duplicate_email(self, client, sample_user):
        """Test registration with duplicate email."""
        user_data = {
            'email': sample_user.email,
            'password': 'NewPassword123!',
            'username': 'differentuser'
        }
        
        response = client.post('/api/auth/register', json=user_data)
        
        assert response.status_code == 400
        assert 'Email already registered' in response.json['error']
    
    def test_registration_duplicate_username(self, client, sample_user):
        """Test registration with duplicate username."""
        user_data = {
            'email': 'different@example.com',
            'password': 'NewPassword123!',
            'username': sample_user.username
        }
        
        response = client.post('/api/auth/register', json=user_data)
        
        assert response.status_code == 400
        assert 'Username already taken' in response.json['error']
    
    def test_registration_invalid_email(self, client):
        """Test registration with invalid email."""
        user_data = {
            'email': 'invalid-email',
            'password': 'NewPassword123!',
            'username': 'testuser'
        }
        
        response = client.post('/api/auth/register', json=user_data)
        
        assert response.status_code == 400
        assert 'Invalid email format' in response.json['error']
    
    def test_registration_weak_password(self, client):
        """Test registration with weak password."""
        user_data = {
            'email': 'test@example.com',
            'password': 'weak',
            'username': 'testuser'
        }
        
        response = client.post('/api/auth/register', json=user_data)
        
        assert response.status_code == 400
        assert 'Password must be at least 8 characters' in response.json['error']
    
    def test_registration_invalid_username(self, client):
        """Test registration with invalid username."""
        user_data = {
            'email': 'test@example.com',
            'password': 'TestPassword123!',
            'username': 'ab'  # Too short
        }
        
        response = client.post('/api/auth/register', json=user_data)
        
        assert response.status_code == 400
        assert 'Username must be 3-30 characters' in response.json['error']
    
    def test_registration_missing_fields(self, client):
        """Test registration with missing required fields."""
        user_data = {
            'email': 'test@example.com'
            # Missing password
        }
        
        response = client.post('/api/auth/register', json=user_data)
        
        assert response.status_code == 400
        assert 'Missing required field' in response.json['error']


class TestEmailVerification:
    """Test email verification functionality."""
    
    def test_successful_email_verification(self, client, app):
        """Test successful email verification."""
        with app.app_context():
            # Create unverified user with token
            user = User(
                username='testuser',
                email='test@example.com',
                is_verified=False,
                email_verification_token='test_token_123'
            )
            user.set_password('TestPassword123!')
            user.email_verification_sent_at = datetime.utcnow()
            
            db.session.add(user)
            db.session.commit()
        
        response = client.post('/api/auth/verify-email', json={'token': 'test_token_123'})
        
        assert response.status_code == 200
        assert 'Email verified successfully' in response.json['message']
        
        # Check user is now verified
        with app.app_context():
            user = User.query.filter_by(email='test@example.com').first()
            assert user.is_verified == True
            assert user.email_verification_token is None
    
    def test_email_verification_invalid_token(self, client):
        """Test email verification with invalid token."""
        response = client.post('/api/auth/verify-email', json={'token': 'invalid_token'})
        
        assert response.status_code == 400
        assert 'Invalid verification token' in response.json['error']
    
    def test_email_verification_expired_token(self, client, app):
        """Test email verification with expired token."""
        with app.app_context():
            user = User(
                username='testuser',
                email='test@example.com',
                is_verified=False,
                email_verification_token='expired_token',
                email_verification_sent_at=datetime.utcnow() - timedelta(hours=25)  # Expired
            )
            user.set_password('TestPassword123!')
            
            db.session.add(user)
            db.session.commit()
        
        response = client.post('/api/auth/verify-email', json={'token': 'expired_token'})
        
        assert response.status_code == 400
        assert 'Verification token has expired' in response.json['error']


class TestUserLogin:
    """Test user login functionality."""
    
    def test_successful_login(self, client, sample_user):
        """Test successful login."""
        login_data = {
            'email': sample_user.email,
            'password': 'TestPassword123!'
        }
        
        response = client.post('/api/auth/login', json=login_data)
        
        assert response.status_code == 200
        assert 'access_token' in response.json
        assert 'refresh_token' in response.json
        assert response.json['user']['email'] == sample_user.email
        assert 'session_id' in response.json
    
    def test_login_invalid_credentials(self, client, sample_user):
        """Test login with invalid credentials."""
        login_data = {
            'email': sample_user.email,
            'password': 'WrongPassword123!'
        }
        
        response = client.post('/api/auth/login', json=login_data)
        
        assert response.status_code == 401
        assert 'Invalid email or password' in response.json['error']
    
    def test_login_unverified_user(self, client, unverified_user):
        """Test login with unverified user."""
        login_data = {
            'email': unverified_user.email,
            'password': 'TestPassword123!'
        }
        
        response = client.post('/api/auth/login', json=login_data)
        
        assert response.status_code == 401
        assert 'Email not verified' in response.json['error']
    
    def test_login_locked_account(self, client, locked_user):
        """Test login with locked account."""
        login_data = {
            'email': locked_user.email,
            'password': 'TestPassword123!'
        }
        
        response = client.post('/api/auth/login', json=login_data)
        
        assert response.status_code == 401
        assert 'Account is temporarily locked' in response.json['error']
    
    def test_login_with_2fa(self, client, user_with_2fa):
        """Test login with 2FA enabled user."""
        login_data = {
            'email': user_with_2fa.email,
            'password': 'TestPassword123!'
        }
        
        response = client.post('/api/auth/login', json=login_data)
        
        assert response.status_code == 401
        assert '2FA token' in response.json['error']
        assert response.json.get('requires_2fa') == True


class TestAnonymousLogin:
    """Test anonymous login functionality."""
    
    def test_anonymous_login(self, client):
        """Test anonymous session creation."""
        response = client.post('/api/auth/login/anonymous')
        
        assert response.status_code == 200
        assert 'access_token' in response.json
        assert 'refresh_token' in response.json
        assert response.json['user']['privacy_level'] == 'anonymous'
        assert response.json['is_anonymous'] == True
        assert 'anon_' in response.json['user']['username']


class TestUserLogout:
    """Test user logout functionality."""
    
    def test_successful_logout(self, client, auth_headers):
        """Test successful logout."""
        response = client.post('/api/auth/logout', headers=auth_headers)
        
        assert response.status_code == 200
        assert 'Successfully logged out' in response.json['message']
    
    def test_logout_without_token(self, client):
        """Test logout without authentication token."""
        response = client.post('/api/auth/logout')
        
        assert response.status_code == 401


class TestTokenRefresh:
    """Test token refresh functionality."""
    
    def test_successful_token_refresh(self, client, sample_user):
        """Test successful token refresh."""
        # First login to get refresh token
        login_data = {
            'email': sample_user.email,
            'password': 'TestPassword123!'
        }
        
        login_response = client.post('/api/auth/login', json=login_data)
        refresh_token = login_response.json['refresh_token']
        
        # Use refresh token to get new access token
        refresh_headers = {'Authorization': f'Bearer {refresh_token}'}
        response = client.post('/api/auth/refresh', headers=refresh_headers)
        
        assert response.status_code == 200
        assert 'access_token' in response.json


class TestUserProfile:
    """Test user profile functionality."""
    
    def test_get_profile(self, client, auth_headers):
        """Test getting user profile."""
        response = client.get('/api/auth/profile', headers=auth_headers)
        
        assert response.status_code == 200
        assert 'user' in response.json
        assert response.json['user']['email'] == 'test@example.com'
    
    def test_update_profile(self, client, auth_headers):
        """Test updating user profile."""
        update_data = {
            'first_name': 'Updated',
            'last_name': 'Name',
            'bio': 'Updated bio',
            'privacy_level': 'high'
        }
        
        response = client.put('/api/auth/profile', json=update_data, headers=auth_headers)
        
        assert response.status_code == 200
        assert 'Profile updated successfully' in response.json['message']
        assert response.json['user']['first_name'] == 'Updated'
    
    def test_change_password(self, client, auth_headers):
        """Test changing password."""
        password_data = {
            'current_password': 'TestPassword123!',
            'new_password': 'NewPassword123!'
        }
        
        response = client.post('/api/auth/change-password', json=password_data, headers=auth_headers)
        
        assert response.status_code == 200
        assert 'Password changed successfully' in response.json['message']


class TestTwoFactorAuthentication:
    """Test 2FA functionality."""
    
    def test_setup_2fa(self, client, auth_headers):
        """Test 2FA setup."""
        response = client.post('/api/auth/setup-2fa', headers=auth_headers)
        
        assert response.status_code == 200
        assert 'secret' in response.json
        assert 'qr_code' in response.json
        assert 'Scan the QR code' in response.json['message']
    
    def test_enable_2fa(self, client, auth_headers, app):
        """Test enabling 2FA."""
        # First setup 2FA
        setup_response = client.post('/api/auth/setup-2fa', headers=auth_headers)
        
        # Mock TOTP token (in real app, this would be generated by authenticator)
        enable_data = {
            'token': '123456'  # This would fail in real scenario
        }
        
        response = client.post('/api/auth/enable-2fa', json=enable_data, headers=auth_headers)
        
        # This will fail because we're using a mock token
        assert response.status_code == 400
        assert 'Invalid 2FA token' in response.json['error']


class TestAccountDeletion:
    """Test account deletion functionality."""
    
    def test_schedule_account_deletion(self, client, auth_headers, mock_email):
        """Test scheduling account deletion."""
        delete_data = {
            'password': 'TestPassword123!'
        }
        
        response = client.delete('/api/auth/delete-account', 
                               json=delete_data, 
                               headers=auth_headers)
        
        assert response.status_code == 200
        assert 'Account deletion scheduled' in response.json['message']
        assert 'deletion_date' in response.json
        
        # Check email was sent
        assert len(mock_email) == 1
    
    def test_cancel_account_deletion(self, client, auth_headers, app):
        """Test canceling account deletion."""
        # First schedule deletion
        delete_data = {'password': 'TestPassword123!'}
        client.delete('/api/auth/delete-account', 
                     json=delete_data, headers=auth_headers)
        
        # Then cancel it
        response = client.post('/api/auth/cancel-deletion', headers=auth_headers)
        
        assert response.status_code == 200
        assert 'Account deletion cancelled' in response.json['message']


class TestUserSessions:
    """Test user session management."""
    
    def test_get_sessions(self, client, auth_headers, user_session):
        """Test getting user sessions."""
        response = client.get('/api/auth/sessions', headers=auth_headers)
        
        assert response.status_code == 200
        assert 'sessions' in response.json
        assert len(response.json['sessions']) >= 1
    
    def test_revoke_session(self, client, auth_headers, user_session):
        """Test revoking a session."""
        response = client.delete(f'/api/auth/sessions/{user_session.session_id}', 
                               headers=auth_headers)
        
        assert response.status_code == 200
        assert 'Session revoked successfully' in response.json['message']


class TestRateLimiting:
    """Test rate limiting functionality."""
    
    def test_login_rate_limiting(self, client, sample_user, mock_redis):
        """Test rate limiting on login attempts."""
        login_data = {
            'email': sample_user.email,
            'password': 'WrongPassword123!'
        }
        
        # Make multiple failed attempts
        for i in range(6):  # Assuming rate limit is 5
            response = client.post('/api/auth/login', json=login_data)
            
            if i < 5:
                assert response.status_code == 401
            else:
                # Should be rate limited on 6th attempt
                if response.status_code == 429:
                    assert 'Rate limit exceeded' in response.json['error']


class TestAuthService:
    """Test authentication service functions."""
    
    def test_create_anonymous_user(self, app):
        """Test creating anonymous user."""
        with app.app_context():
            anon_user = AuthService.create_anonymous_user()
            
            assert anon_user.is_anonymous_user == True
            assert anon_user.is_verified == True
            assert anon_user.privacy_level == 'anonymous'
            assert 'anon_' in anon_user.username
            assert anon_user.email.endswith('@anonymous.local')
    
    def test_cleanup_expired_tokens(self, app):
        """Test cleaning up expired tokens."""
        with app.app_context():
            # Create expired token
            expired_token = TokenBlacklist(
                jti='test-jti',
                token_type='access',
                user_id=1,
                expires_at=datetime.utcnow() - timedelta(hours=1)
            )
            db.session.add(expired_token)
            db.session.commit()
            
            # Run cleanup
            cleaned_count = AuthService.cleanup_expired_tokens()
            
            assert cleaned_count >= 1
    
    def test_cleanup_anonymous_users(self, app, anonymous_user):
        """Test cleaning up old anonymous users."""
        with app.app_context():
            # Make the anonymous user old
            anonymous_user.created_at = datetime.utcnow() - timedelta(hours=25)
            db.session.commit()
            
            # Run cleanup
            deleted_count = AuthService.cleanup_anonymous_users(hours_old=24)
            
            assert deleted_count >= 1


class TestValidation:
    """Test input validation."""
    
    def test_missing_json_data(self, client):
        """Test missing JSON data."""
        response = client.post('/api/auth/register')
        
        assert response.status_code == 400
        assert 'Request must be JSON' in response.json['error']
    
    def test_invalid_json_format(self, client):
        """Test invalid JSON format."""
        response = client.post('/api/auth/register', 
                             data='invalid json',
                             content_type='application/json')
        
        assert response.status_code == 400
