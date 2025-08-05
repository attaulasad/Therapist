import pytest
import tempfile
import os
from datetime import datetime, timedelta
from app import create_app
from app.extensions import db
from app.models.user import User, UserSession
from app.config import TestingConfig


@pytest.fixture
def app():
    """Create and configure test app."""
    
    # Create temporary database file
    db_fd, db_path = tempfile.mkstemp()
    
    app = create_app(TestingConfig)
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    app.config['MAIL_SUPPRESS_SEND'] = True
    
    with app.app_context():
        db.create_all()
        yield app
        
        # Cleanup
        db.drop_all()
    
    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """Create test CLI runner."""
    return app.test_cli_runner()


@pytest.fixture
def sample_user(app):
    """Create a sample user for testing."""
    
    with app.app_context():
        user = User(
            username='testuser',
            email='test@example.com',
            first_name='Test',
            last_name='User',
            is_verified=True,
            is_active=True,
            privacy_level='standard'
        )
        user.set_password('TestPassword123!')
        
        db.session.add(user)
        db.session.commit()
        
        yield user
        
        # Cleanup is handled by app fixture


@pytest.fixture
def unverified_user(app):
    """Create an unverified user for testing."""
    
    with app.app_context():
        user = User(
            username='unverified',
            email='unverified@example.com',
            is_verified=False,
            is_active=True
        )
        user.set_password('TestPassword123!')
        
        db.session.add(user)
        db.session.commit()
        
        yield user


@pytest.fixture
def anonymous_user(app):
    """Create an anonymous user for testing."""
    
    with app.app_context():
        user = User(
            username='anon_test123',
            email='anon_test123@anonymous.local',
            is_anonymous_user=True,
            is_verified=True,
            is_active=True,
            privacy_level='anonymous'
        )
        user.set_password('RandomPassword123!')
        
        db.session.add(user)
        db.session.commit()
        
        yield user


@pytest.fixture
def auth_headers(client, sample_user):
    """Create authentication headers for testing."""
    
    # Login user
    login_data = {
        'email': sample_user.email,
        'password': 'TestPassword123!'
    }
    
    response = client.post('/api/auth/login', json=login_data)
    assert response.status_code == 200
    
    token = response.json['access_token']
    
    return {'Authorization': f'Bearer {token}'}


@pytest.fixture
def admin_user(app):
    """Create an admin user for testing."""
    
    with app.app_context():
        admin = User(
            username='admin',
            email='admin@example.com',
            is_verified=True,
            is_active=True,
            privacy_level='standard'
        )
        admin.set_password('AdminPassword123!')
        
        db.session.add(admin)
        db.session.commit()
        
        yield admin


@pytest.fixture
def user_with_2fa(app):
    """Create a user with 2FA enabled for testing."""
    
    with app.app_context():
        user = User(
            username='user2fa',
            email='user2fa@example.com',
            is_verified=True,
            is_active=True,
            is_2fa_enabled=True,
            totp_secret='JBSWY3DPEHPK3PXP'  # Test secret
        )
        user.set_password('TestPassword123!')
        
        db.session.add(user)
        db.session.commit()
        
        yield user


@pytest.fixture
def locked_user(app):
    """Create a locked user for testing."""
    
    with app.app_context():
        user = User(
            username='lockeduser',
            email='locked@example.com',
            is_verified=True,
            is_active=True,
            failed_login_attempts=5,
            locked_until=datetime.utcnow() + timedelta(minutes=30)
        )
        user.set_password('TestPassword123!')
        
        db.session.add(user)
        db.session.commit()
        
        yield user


@pytest.fixture
def user_session(app, sample_user):
    """Create a user session for testing."""
    
    with app.app_context():
        session = UserSession(
            user_id=sample_user.id,
            session_id='test_session_123',
            ip_address='127.0.0.1',
            user_agent='Test Agent',
            is_active=True,
            expires_at=datetime.utcnow() + timedelta(days=1)
        )
        
        db.session.add(session)
        db.session.commit()
        
        yield session


@pytest.fixture
def multiple_users(app):
    """Create multiple users for testing."""
    
    with app.app_context():
        users = []
        
        for i in range(5):
            user = User(
                username=f'user{i}',
                email=f'user{i}@example.com',
                is_verified=True,
                is_active=True
            )
            user.set_password('TestPassword123!')
            users.append(user)
            db.session.add(user)
        
        db.session.commit()
        
        yield users


@pytest.fixture
def mock_email(monkeypatch):
    """Mock email sending for testing."""
    sent_emails = []
    
    def mock_send_email(subject, recipient, html_body, text_body=None):
        sent_emails.append({
            'subject': subject,
            'recipient': recipient,
            'html_body': html_body,
            'text_body': text_body
        })
    
    from app.services import email_service
    monkeypatch.setattr(email_service.EmailService, 'send_email', mock_send_email)
    
    return sent_emails


@pytest.fixture
def mock_redis(monkeypatch):
    """Mock Redis for testing rate limiting."""
    redis_data = {}
    
    class MockRedis:
        def get(self, key):
            return redis_data.get(key)
        
        def setex(self, key, time, value):
            redis_data[key] = str(value)
        
        def incr(self, key):
            current = int(redis_data.get(key, 0))
            redis_data[key] = str(current + 1)
            return current + 1
        
        def ttl(self, key):
            return 300  # Mock TTL
        
        def ping(self):
            return True
    
    from app.utils import decorators
    monkeypatch.setattr(decorators, 'redis_client', MockRedis())
    
    return redis_data
