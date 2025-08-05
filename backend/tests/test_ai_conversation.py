import pytest
import asyncio
import json
from unittest.mock import patch, MagicMock

from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.conversation import Conversation, Message
from app.services.ai_service import AIService
from app.services.nlp_service import NLPService
from app.services.crisis_service import CrisisDetectionService


@pytest.fixture
def app():
    """Create test app."""
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def test_user(app):
    """Create test user."""
    with app.app_context():
        user = User(
            email='test@example.com',
            username='testuser',
            password_hash='hashed_password',
            email_verified=True
        )
        db.session.add(user)
        db.session.commit()
        return user


class TestNLPService:
    """Test NLP service functionality."""
    
    def test_nlp_service_initialization(self, app):
        """Test NLP service can be initialized."""
        with app.app_context():
            nlp_service = NLPService()
            assert nlp_service is not None
    
    @pytest.mark.asyncio
    async def test_message_analysis(self, app):
        """Test message analysis."""
        with app.app_context():
            nlp_service = NLPService()
            
            # Mock the emotion classifier to avoid requiring actual models
            with patch.object(nlp_service, 'emotion_classifier') as mock_emotion:
                mock_emotion.return_value = [{'label': 'sadness', 'score': 0.8}]
                
                with patch.object(nlp_service, 'sentiment_classifier') as mock_sentiment:
                    mock_sentiment.return_value = [{'label': 'NEGATIVE', 'score': 0.7}]
                    
                    analysis = await nlp_service.analyze_message("I feel sad", 'en')
                    
                    assert 'emotions' in analysis
                    assert 'sentiment_score' in analysis
                    assert analysis['original_text'] == "I feel sad"


class TestCrisisDetectionService:
    """Test crisis detection functionality."""
    
    def test_crisis_service_initialization(self, app):
        """Test crisis service can be initialized."""
        with app.app_context():
            crisis_service = CrisisDetectionService()
            assert crisis_service is not None
    
    @pytest.mark.asyncio
    async def test_crisis_keyword_detection(self, app):
        """Test crisis keyword detection."""
        with app.app_context():
            crisis_service = CrisisDetectionService()
            
            # Test high-risk message
            crisis_text = "I want to kill myself"
            nlp_analysis = {'emotions': {'sadness': 0.9}, 'sentiment_score': -0.8}
            
            result = await crisis_service.detect_crisis(crisis_text, nlp_analysis, 'en')
            
            assert result['is_crisis'] is True
            assert result['score'] > 0.5
            assert len(result['triggered_keywords']) > 0
    
    @pytest.mark.asyncio
    async def test_non_crisis_detection(self, app):
        """Test non-crisis message detection."""
        with app.app_context():
            crisis_service = CrisisDetectionService()
            
            # Test normal message
            normal_text = "I had a good day today"
            nlp_analysis = {'emotions': {'happiness': 0.7}, 'sentiment_score': 0.6}
            
            result = await crisis_service.detect_crisis(normal_text, nlp_analysis, 'en')
            
            assert result['is_crisis'] is False
            assert result['score'] < 0.5


class TestConversationAPI:
    """Test conversation API endpoints."""
    
    def test_start_conversation(self, client, test_user, app):
        """Test starting a new conversation."""
        with app.app_context():
            # Login to get access token
            login_response = client.post('/api/auth/login', json={
                'email': 'test@example.com',
                'password': 'password123'
            })
            
            # Mock successful login
            with patch('app.services.auth_service.AuthService.login_user') as mock_login:
                mock_login.return_value = {'access_token': 'test_token', 'user': test_user.to_dict()}
                
                login_response = client.post('/api/auth/login', json={
                    'email': 'test@example.com',
                    'password': 'password123'
                })
                
                if login_response.status_code == 200:
                    token = login_response.json['access_token']
                    
                    # Start conversation
                    response = client.post('/api/chat/start', 
                        json={'language': 'en'},
                        headers={'Authorization': f'Bearer {token}'}
                    )
                    
                    assert response.status_code == 201
                    data = response.json
                    assert 'session_id' in data
                    assert data['language'] == 'en'
                    assert 'greeting' in data
    
    def test_send_message_endpoint(self, client, test_user, app):
        """Test sending a message through API."""
        with app.app_context():
            # Create a conversation first
            conversation = Conversation(
                user_id=test_user.id,
                session_id='test-session-123',
                language='en'
            )
            db.session.add(conversation)
            db.session.commit()
            
            # Mock AI service response
            with patch('app.services.ai_service.AIService.process_message') as mock_process:
                async def mock_response(msg, session, user, lang):
                    yield "Hello! "
                    yield "How can I help you today?"
                
                mock_process.return_value = mock_response("test", "test", 1, "en")
                
                # Mock JWT token verification
                with patch('flask_jwt_extended.get_jwt_identity') as mock_jwt:
                    mock_jwt.return_value = test_user.id
                    
                    response = client.post('/api/chat/message',
                        json={
                            'session_id': 'test-session-123',
                            'message': 'Hello, I need help',
                            'language': 'en'
                        },
                        headers={'Authorization': 'Bearer test_token'}
                    )
                    
                    assert response.status_code == 200
                    data = response.json
                    assert 'response' in data
                    assert data['session_id'] == 'test-session-123'


class TestMultilingualSupport:
    """Test multilingual support functionality."""
    
    @pytest.mark.asyncio
    async def test_arabic_text_analysis(self, app):
        """Test Arabic text analysis."""
        with app.app_context():
            nlp_service = NLPService()
            
            arabic_text = "أنا حزين جداً اليوم"  # "I am very sad today"
            
            # Mock analysis for Arabic
            with patch.object(nlp_service, '_analyze_emotions_multilingual') as mock_emotions:
                mock_emotions.return_value = {'sadness': 0.8}
                
                analysis = await nlp_service.analyze_message(arabic_text, 'ar')
                
                assert analysis['language'] == 'ar'
                assert 'emotions' in analysis
    
    @pytest.mark.asyncio
    async def test_urdu_crisis_detection(self, app):
        """Test Urdu crisis detection."""
        with app.app_context():
            crisis_service = CrisisDetectionService()
            
            urdu_crisis_text = "میں خودکشی کرنا چاہتا ہوں"  # "I want to commit suicide"
            nlp_analysis = {'emotions': {'sadness': 0.9}, 'sentiment_score': -0.9}
            
            result = await crisis_service.detect_crisis(urdu_crisis_text, nlp_analysis, 'ur')
            
            assert result['is_crisis'] is True
            assert len(result['triggered_keywords']) > 0


if __name__ == '__main__':
    pytest.main([__file__])
