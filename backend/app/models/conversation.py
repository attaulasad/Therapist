from datetime import datetime
from sqlalchemy.dialects.postgresql import UUID
from app.extensions import db
import uuid
import json


class Conversation(db.Model):
    """Conversation model for storing chat sessions."""
    
    __tablename__ = 'conversations'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    session_id = db.Column(db.String(255), unique=True, nullable=False)
    title = db.Column(db.String(255))
    language = db.Column(db.String(10), default='en')
    
    # Conversation metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_activity = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Analytics
    total_messages = db.Column(db.Integer, default=0)
    crisis_alerts = db.Column(db.Integer, default=0)
    mood_score = db.Column(db.Float)  # Overall mood score for conversation
    
    # Privacy settings
    is_archived = db.Column(db.Boolean, default=False)
    auto_delete_at = db.Column(db.DateTime)
    
    # Relationships
    messages = db.relationship('Message', backref='conversation', lazy=True, cascade='all, delete-orphan')
    user = db.relationship('User', backref=db.backref('conversations', lazy=True))
    
    def __repr__(self):
        return f'<Conversation {self.session_id}>'
    
    def to_dict(self):
        """Convert conversation to dictionary."""
        return {
            'id': str(self.id),
            'session_id': self.session_id,
            'title': self.title,
            'language': self.language,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'last_activity': self.last_activity.isoformat(),
            'is_active': self.is_active,
            'total_messages': self.total_messages,
            'crisis_alerts': self.crisis_alerts,
            'mood_score': self.mood_score,
            'is_archived': self.is_archived
        }
    
    def update_activity(self):
        """Update last activity timestamp."""
        self.last_activity = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        db.session.commit()
    
    def add_message_count(self):
        """Increment message count."""
        self.total_messages += 1
        self.update_activity()
    
    def add_crisis_alert(self):
        """Increment crisis alert count."""
        self.crisis_alerts += 1
        self.update_activity()


class Message(db.Model):
    """Message model for storing individual chat messages."""
    
    __tablename__ = 'messages'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = db.Column(UUID(as_uuid=True), db.ForeignKey('conversations.id'), nullable=False)
    
    # Message content
    content = db.Column(db.Text, nullable=False)
    message_type = db.Column(db.String(20), nullable=False)  # 'user', 'assistant', 'system'
    language = db.Column(db.String(10), default='en')
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Analysis results
    emotion_scores = db.Column(db.Text)  # JSON string of emotion analysis
    sentiment_score = db.Column(db.Float)  # Overall sentiment score
    crisis_score = db.Column(db.Float)  # Crisis detection score
    intent = db.Column(db.String(50))  # Detected intent
    
    # Processing metadata
    processing_time = db.Column(db.Float)  # Time taken to process
    model_version = db.Column(db.String(50))  # AI model version used
    confidence_score = db.Column(db.Float)  # Confidence in response
    
    # Safety flags
    is_crisis = db.Column(db.Boolean, default=False)
    safety_checked = db.Column(db.Boolean, default=True)
    flagged_content = db.Column(db.Boolean, default=False)
    
    def __repr__(self):
        return f'<Message {self.id} - {self.message_type}>'
    
    def to_dict(self):
        """Convert message to dictionary."""
        return {
            'id': str(self.id),
            'conversation_id': str(self.conversation_id),
            'content': self.content,
            'message_type': self.message_type,
            'language': self.language,
            'created_at': self.created_at.isoformat(),
            'emotion_scores': json.loads(self.emotion_scores) if self.emotion_scores else None,
            'sentiment_score': self.sentiment_score,
            'crisis_score': self.crisis_score,
            'intent': self.intent,
            'is_crisis': self.is_crisis,
            'confidence_score': self.confidence_score
        }
    
    def set_emotion_scores(self, scores_dict):
        """Set emotion scores from dictionary."""
        self.emotion_scores = json.dumps(scores_dict)
    
    def get_emotion_scores(self):
        """Get emotion scores as dictionary."""
        return json.loads(self.emotion_scores) if self.emotion_scores else {}
    
    def is_high_crisis(self):
        """Check if message has high crisis score."""
        return self.crisis_score and self.crisis_score > 0.8
    
    def is_medium_crisis(self):
        """Check if message has medium crisis score."""
        return self.crisis_score and self.crisis_score > 0.5


class ConversationContext(db.Model):
    """Model for storing conversation context and memory."""
    
    __tablename__ = 'conversation_contexts'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = db.Column(UUID(as_uuid=True), db.ForeignKey('conversations.id'), nullable=False)
    
    # Context data
    context_type = db.Column(db.String(50), nullable=False)  # 'summary', 'entities', 'topics'
    context_data = db.Column(db.Text, nullable=False)  # JSON string
    relevance_score = db.Column(db.Float, default=1.0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    conversation = db.relationship('Conversation', backref=db.backref('contexts', lazy=True))
    
    def to_dict(self):
        """Convert context to dictionary."""
        return {
            'id': str(self.id),
            'conversation_id': str(self.conversation_id),
            'context_type': self.context_type,
            'context_data': json.loads(self.context_data),
            'relevance_score': self.relevance_score,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
    
    def set_context_data(self, data_dict):
        """Set context data from dictionary."""
        self.context_data = json.dumps(data_dict)
        self.updated_at = datetime.utcnow()
    
    def get_context_data(self):
        """Get context data as dictionary."""
        return json.loads(self.context_data)


class CrisisAlert(db.Model):
    """Model for storing crisis detection alerts."""
    
    __tablename__ = 'crisis_alerts'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    conversation_id = db.Column(UUID(as_uuid=True), db.ForeignKey('conversations.id'), nullable=False)
    message_id = db.Column(UUID(as_uuid=True), db.ForeignKey('messages.id'), nullable=False)
    
    # Alert details
    alert_type = db.Column(db.String(50), nullable=False)  # 'suicide', 'self_harm', 'severe_depression'
    severity_level = db.Column(db.String(20), nullable=False)  # 'low', 'medium', 'high', 'critical'
    confidence_score = db.Column(db.Float, nullable=False)
    
    # Detection details
    triggered_keywords = db.Column(db.Text)  # JSON array of keywords that triggered alert
    detected_patterns = db.Column(db.Text)  # JSON array of patterns detected
    
    # Response tracking
    is_resolved = db.Column(db.Boolean, default=False)
    resolution_notes = db.Column(db.Text)
    emergency_contacted = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    
    # Relationships
    user = db.relationship('User', backref=db.backref('crisis_alerts', lazy=True))
    conversation = db.relationship('Conversation', backref=db.backref('crisis_alerts', lazy=True))
    message = db.relationship('Message', backref=db.backref('crisis_alerts', lazy=True))
    
    def __repr__(self):
        return f'<CrisisAlert {self.alert_type} - {self.severity_level}>'
    
    def to_dict(self):
        """Convert crisis alert to dictionary."""
        return {
            'id': str(self.id),
            'user_id': self.user_id,
            'conversation_id': str(self.conversation_id),
            'message_id': str(self.message_id),
            'alert_type': self.alert_type,
            'severity_level': self.severity_level,
            'confidence_score': self.confidence_score,
            'triggered_keywords': json.loads(self.triggered_keywords) if self.triggered_keywords else [],
            'detected_patterns': json.loads(self.detected_patterns) if self.detected_patterns else [],
            'is_resolved': self.is_resolved,
            'emergency_contacted': self.emergency_contacted,
            'created_at': self.created_at.isoformat(),
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None
        }
    
    def set_triggered_keywords(self, keywords_list):
        """Set triggered keywords from list."""
        self.triggered_keywords = json.dumps(keywords_list)
    
    def get_triggered_keywords(self):
        """Get triggered keywords as list."""
        return json.loads(self.triggered_keywords) if self.triggered_keywords else []
    
    def set_detected_patterns(self, patterns_list):
        """Set detected patterns from list."""
        self.detected_patterns = json.dumps(patterns_list)
    
    def get_detected_patterns(self):
        """Get detected patterns as list."""
        return json.loads(self.detected_patterns) if self.detected_patterns else []
    
    def resolve_alert(self, notes=None):
        """Mark alert as resolved."""
        self.is_resolved = True
        self.resolved_at = datetime.utcnow()
        if notes:
            self.resolution_notes = notes
        db.session.commit()
    
    def is_critical(self):
        """Check if alert is critical severity."""
        return self.severity_level == 'critical'
    
    def is_high_severity(self):
        """Check if alert is high severity."""
        return self.severity_level in ['high', 'critical']


class TherapeuticResponse(db.Model):
    """Model for storing therapeutic response templates and strategies."""
    
    __tablename__ = 'therapeutic_responses'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Response categorization
    response_type = db.Column(db.String(50), nullable=False)  # 'cbt', 'dbt', 'supportive', 'crisis'
    emotion_target = db.Column(db.String(50))  # Target emotion: 'anxiety', 'depression', 'anger'
    severity_level = db.Column(db.String(20))  # 'low', 'medium', 'high'
    language = db.Column(db.String(10), default='en')
    
    # Response content
    template = db.Column(db.Text, nullable=False)
    variables = db.Column(db.Text)  # JSON string of template variables
    example_usage = db.Column(db.Text)
    
    # Effectiveness tracking
    usage_count = db.Column(db.Integer, default=0)
    effectiveness_score = db.Column(db.Float, default=0.0)
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.String(100))  # Therapist or system
    is_active = db.Column(db.Boolean, default=True)
    
    def __repr__(self):
        return f'<TherapeuticResponse {self.response_type} - {self.emotion_target}>'
    
    def to_dict(self):
        """Convert therapeutic response to dictionary."""
        return {
            'id': str(self.id),
            'response_type': self.response_type,
            'emotion_target': self.emotion_target,
            'severity_level': self.severity_level,
            'language': self.language,
            'template': self.template,
            'variables': json.loads(self.variables) if self.variables else {},
            'example_usage': self.example_usage,
            'usage_count': self.usage_count,
            'effectiveness_score': self.effectiveness_score,
            'is_active': self.is_active
        }
    
    def get_variables(self):
        """Get template variables as dictionary."""
        return json.loads(self.variables) if self.variables else {}
    
    def set_variables(self, variables_dict):
        """Set template variables from dictionary."""
        self.variables = json.dumps(variables_dict)
    
    def increment_usage(self):
        """Increment usage count."""
        self.usage_count += 1
        db.session.commit()
    
    def update_effectiveness(self, score):
        """Update effectiveness score."""
        # Simple moving average
        if self.usage_count > 0:
            self.effectiveness_score = ((self.effectiveness_score * (self.usage_count - 1)) + score) / self.usage_count
        else:
            self.effectiveness_score = score
        db.session.commit()