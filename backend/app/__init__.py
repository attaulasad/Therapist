from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_mail import Mail
from flask_cors import CORS
from flask_socketio import SocketIO
from flask_migrate import Migrate

from app.extensions import db, jwt, mail, socketio
from app.config import config


def create_app(config_name='default'):
    """Application factory pattern."""
    
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    # Initialize extensions
    db.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    CORS(app, origins=["http://localhost:3000", "http://localhost:5173"])
    
    # Initialize SocketIO for real-time communication
    try:
        socketio.init_app(app, cors_allowed_origins="*", async_mode='eventlet')
    except Exception as e:
        print(f"Warning: Eventlet mode failed, falling back to threading: {e}")
        socketio.init_app(app, cors_allowed_origins="*", async_mode='threading')
    
    # Initialize Flask-Migrate
    migrate = Migrate(app, db)
    
    # Register blueprints
    from app.api.auth import auth_bp
    from app.api.chat import chat_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(chat_bp, url_prefix='/api/chat')
    
    # Register SocketIO events
    from app.api.chat.socket_events import register_socket_events
    register_socket_events(socketio)
    
    # Create database tables
    with app.app_context():
        db.create_all()
    
    return app
