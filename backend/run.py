import os
import asyncio
import sys

# Fix for eventlet SSL compatibility issues
try:
    import eventlet
    # Patch eventlet before importing other modules
    eventlet.monkey_patch()
except Exception as e:
    print(f"Warning: Eventlet patching failed: {e}")
    print("Falling back to standard async support")

from app import create_app, socketio
from app.extensions import db
from app.models.user import User
from app.models.conversation import Conversation, Message, CrisisAlert
from app.services.context_service import ContextService

app = create_app(os.getenv('FLASK_ENV') or 'default')
context_service = ContextService()


@app.shell_context_processor
def make_shell_context():
    """Make database models available in Flask shell."""
    return {
        'db': db,
        'User': User,
        'Conversation': Conversation,
        'Message': Message,
        'CrisisAlert': CrisisAlert
    }


@app.cli.command()
def create_admin():
    """Create admin user."""
    from app.services.auth_service import AuthService
    
    email = input("Admin email: ")
    password = input("Admin password: ")
    username = input("Admin username: ")
    
    auth_service = AuthService()
    try:
        user = auth_service.register_user(email, password, username)
        user.is_admin = True
        user.email_verified = True
        db.session.commit()
        print(f"Admin user created: {email}")
    except Exception as e:
        print(f"Error creating admin user: {e}")


@app.cli.command()
def cleanup():
    """Run cleanup tasks."""
    print("Running cleanup tasks...")
    
    # Clean up old conversation contexts
    deleted_contexts = context_service.cleanup_old_context(days_old=30)
    print(f"Cleaned up {deleted_contexts} old conversation contexts")
    
    # Additional cleanup tasks can be added here
    print("Cleanup completed!")


@app.cli.command()
def test_ai():
    """Test AI service connectivity."""
    from app.services.ai_service import AIService
    from app.services.nlp_service import NLPService
    from app.services.crisis_service import CrisisDetectionService
    
    print("Testing AI services...")
    
    try:
        # Test NLP service
        nlp_service = NLPService()
        test_text = "I'm feeling very sad today"
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        analysis = loop.run_until_complete(
            nlp_service.analyze_message(test_text, 'en')
        )
        
        print(f"✅ NLP Analysis successful: {analysis.get('emotions', {})}")
        
        # Test crisis detection
        crisis_service = CrisisDetectionService()
        crisis_result = loop.run_until_complete(
            crisis_service.detect_crisis(test_text, analysis, 'en')
        )
        
        print(f"✅ Crisis Detection successful: Score {crisis_result.get('score', 0)}")
        
        # Test AI service (requires valid OpenAI API key)
        if os.getenv('OPENAI_API_KEY'):
            ai_service = AIService()
            print("🔄 Testing OpenAI connection...")
            # This would require a valid conversation - just test initialization
            print("✅ AI Service initialized successfully")
        else:
            print("⚠️  OpenAI API key not found - skipping AI service test")
        
        loop.close()
        
    except Exception as e:
        print(f"❌ AI service test failed: {e}")


if __name__ == '__main__':
    # Use appropriate server based on available async mode
    try:
        # Try eventlet first for WebSocket support
        socketio.run(
            app,
            host='0.0.0.0',
            port=5000,
            debug=os.getenv('FLASK_ENV') == 'development',
            use_reloader=False  # Disable reloader when using eventlet
        )
    except Exception as e:
        print(f"Eventlet server failed: {e}")
        print("Falling back to standard Flask development server")
        # Fallback to standard Flask server
        app.run(
            host='0.0.0.0',
            port=5000,
            debug=os.getenv('FLASK_ENV') == 'development'
        )