from flask import Blueprint, request, jsonify, Response, stream_with_context
from flask_jwt_extended import jwt_required, get_jwt_identity
import asyncio
import json
import time
from datetime import datetime

chat_bp = Blueprint('chat', __name__)
from app.services.ai_service import AIService
from app.services.nlp_service import NLPService
from app.services.crisis_service import CrisisDetectionService
from app.services.context_service import ContextService
from app.models.conversation import Conversation, Message
from app.utils.decorators import validate_json, rate_limit, log_user_activity
from app.utils.helpers import generate_session_id
from app.extensions import db


ai_service = AIService()
nlp_service = NLPService()
crisis_service = CrisisDetectionService()
context_service = ContextService()


@chat_bp.route('/start', methods=['POST'])
@jwt_required()
@validate_json(['language'])
@rate_limit(max_attempts=10, window=300)
@log_user_activity('chat_start')
def start_conversation():
    """Start a new conversation session."""
    
    data = request.get_json()
    user_id = get_jwt_identity()
    language = data.get('language', 'en')
    
    # Validate language
    supported_languages = ['en', 'ar', 'ur']
    if language not in supported_languages:
        return jsonify({
            'error': 'Unsupported language',
            'supported_languages': supported_languages
        }), 400
    
    try:
        # Generate unique session ID
        session_id = generate_session_id()
        
        # Create conversation record
        conversation = Conversation(
            user_id=user_id,
            session_id=session_id,
            language=language,
            title=f"New Conversation - {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}"
        )
        
        db.session.add(conversation)
        db.session.commit()
        
        # Get greeting message based on language
        greeting_messages = {
            'en': "Hello! I'm here to provide you with a safe, supportive space to talk about whatever is on your mind. How are you feeling today?",
            'ar': "مرحباً! أنا هنا لأوفر لك مساحة آمنة وداعمة للحديث عن أي شيء يدور في ذهنك. كيف تشعر اليوم؟",
            'ur': "ہیلو! میں یہاں آپ کو ایک محفوظ اور معاون جگہ فراہم کرنے کے لیے ہوں جہاں آپ اپنے دل کی بات کہہ سکیں۔ آج آپ کیسا محسوس کر رہے ہیں؟"
        }
        
        greeting = greeting_messages.get(language, greeting_messages['en'])
        
        # Create initial assistant message
        initial_message = Message(
            conversation_id=conversation.id,
            content=greeting,
            message_type='assistant',
            language=language
        )
        
        db.session.add(initial_message)
        conversation.add_message_count()
        
        return jsonify({
            'session_id': session_id,
            'language': language,
            'greeting': greeting,
            'conversation': conversation.to_dict(),
            'message': 'Conversation started successfully'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Failed to start conversation',
            'details': str(e)
        }), 500


@chat_bp.route('/message', methods=['POST'])
@jwt_required()
@validate_json(['session_id', 'message'])
@rate_limit(max_attempts=30, window=300)
@log_user_activity('chat_message')
def send_message():
    """Send a message and get AI response (non-streaming)."""
    
    data = request.get_json()
    user_id = get_jwt_identity()
    session_id = data.get('session_id')
    user_message = data.get('message', '').strip()
    language = data.get('language', 'en')
    
    if not user_message:
        return jsonify({'error': 'Message cannot be empty'}), 400
    
    if len(user_message) > 5000:
        return jsonify({'error': 'Message too long (max 5000 characters)'}), 400
    
    try:
        # Verify conversation exists and belongs to user
        conversation = Conversation.query.filter_by(
            session_id=session_id,
            user_id=user_id,
            is_active=True
        ).first()
        
        if not conversation:
            return jsonify({'error': 'Conversation not found'}), 404
        
        # Process message using AI service
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Collect streaming response
            response_content = ""
            async def collect_response():
                nonlocal response_content
                async for chunk in ai_service.process_message(
                    user_message, session_id, user_id, language
                ):
                    response_content += chunk
            
            loop.run_until_complete(collect_response())
        finally:
            loop.close()
        
        # Get updated conversation data
        conversation = Conversation.query.filter_by(session_id=session_id).first()
        
        # Get the latest messages
        latest_messages = Message.query.filter_by(
            conversation_id=conversation.id
        ).order_by(Message.created_at.desc()).limit(2).all()
        
        response_data = {
            'session_id': session_id,
            'response': response_content,
            'conversation': conversation.to_dict(),
            'messages': [msg.to_dict() for msg in reversed(latest_messages)]
        }
        
        # Add crisis information if detected
        if latest_messages and latest_messages[0].is_crisis:
            response_data['crisis_detected'] = True
            response_data['crisis_resources'] = crisis_service.get_crisis_resources(language)
        
        return jsonify(response_data), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to process message',
            'details': str(e)
        }), 500


@chat_bp.route('/stream', methods=['POST'])
@jwt_required()
@validate_json(['session_id', 'message'])
@rate_limit(max_attempts=20, window=300)
@log_user_activity('chat_stream')
def stream_message():
    """Send a message and get streaming AI response."""
    
    data = request.get_json()
    user_id = get_jwt_identity()
    session_id = data.get('session_id')
    user_message = data.get('message', '').strip()
    language = data.get('language', 'en')
    
    if not user_message:
        return jsonify({'error': 'Message cannot be empty'}), 400
    
    if len(user_message) > 5000:
        return jsonify({'error': 'Message too long (max 5000 characters)'}), 400
    
    # Verify conversation exists and belongs to user
    conversation = Conversation.query.filter_by(
        session_id=session_id,
        user_id=user_id,
        is_active=True
    ).first()
    
    if not conversation:
        return jsonify({'error': 'Conversation not found'}), 404
    
    def generate_response():
        """Generator function for streaming response."""
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Send initial response metadata
            metadata = {
                'type': 'metadata',
                'session_id': session_id,
                'timestamp': datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(metadata)}\n\n"
            
            # Stream AI response
            async def stream_ai_response():
                async for chunk in ai_service.process_message(
                    user_message, session_id, user_id, language
                ):
                    response_chunk = {
                        'type': 'content',
                        'content': chunk
                    }
                    yield f"data: {json.dumps(response_chunk)}\n\n"
            
            # Run async generator in event loop
            async_gen = stream_ai_response()
            while True:
                try:
                    chunk = loop.run_until_complete(async_gen.__anext__())
                    yield chunk
                except StopAsyncIteration:
                    break
            
            # Send completion signal
            completion = {
                'type': 'complete',
                'timestamp': datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(completion)}\n\n"
            
        except Exception as e:
            error_response = {
                'type': 'error',
                'error': str(e)
            }
            yield f"data: {json.dumps(error_response)}\n\n"
        
        finally:
            loop.close()
    
    return Response(
        stream_with_context(generate_response()),
        content_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Cache-Control'
        }
    )


@chat_bp.route('/history/<session_id>', methods=['GET'])
@jwt_required()
@log_user_activity('chat_history')
def get_conversation_history(session_id):
    """Get conversation history."""
    
    user_id = get_jwt_identity()
    limit = request.args.get('limit', 50, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    # Verify conversation belongs to user
    conversation = Conversation.query.filter_by(
        session_id=session_id,
        user_id=user_id
    ).first()
    
    if not conversation:
        return jsonify({'error': 'Conversation not found'}), 404
    
    try:
        # Get messages with pagination
        messages = Message.query.filter_by(
            conversation_id=conversation.id
        ).order_by(Message.created_at.asc()).offset(offset).limit(limit).all()
        
        return jsonify({
            'session_id': session_id,
            'conversation': conversation.to_dict(),
            'messages': [msg.to_dict() for msg in messages],
            'total_messages': conversation.total_messages,
            'has_more': len(messages) == limit
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to get conversation history',
            'details': str(e)
        }), 500


@chat_bp.route('/conversations', methods=['GET'])
@jwt_required()
@log_user_activity('chat_conversations')
def get_user_conversations():
    """Get user's conversations."""
    
    user_id = get_jwt_identity()
    limit = request.args.get('limit', 20, type=int)
    offset = request.args.get('offset', 0, type=int)
    include_archived = request.args.get('include_archived', False, type=bool)
    
    try:
        query = Conversation.query.filter_by(user_id=user_id)
        
        if not include_archived:
            query = query.filter_by(is_archived=False, is_active=True)
        
        conversations = query.order_by(
            Conversation.updated_at.desc()
        ).offset(offset).limit(limit).all()
        
        conversation_list = []
        for conv in conversations:
            conv_data = conv.to_dict()
            
            # Add latest message preview
            latest_message = Message.query.filter_by(
                conversation_id=conv.id
            ).order_by(Message.created_at.desc()).first()
            
            if latest_message:
                conv_data['latest_message'] = {
                    'content': latest_message.content[:100] + '...' if len(latest_message.content) > 100 else latest_message.content,
                    'timestamp': latest_message.created_at.isoformat(),
                    'type': latest_message.message_type
                }
            
            conversation_list.append(conv_data)
        
        return jsonify({
            'conversations': conversation_list,
            'total_count': len(conversations),
            'has_more': len(conversations) == limit
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to get conversations',
            'details': str(e)
        }), 500


@chat_bp.route('/conversation/<session_id>/title', methods=['PUT'])
@jwt_required()
@validate_json(['title'])
@log_user_activity('chat_update_title')
def update_conversation_title(session_id):
    """Update conversation title."""
    
    data = request.get_json()
    user_id = get_jwt_identity()
    new_title = data.get('title', '').strip()
    
    if not new_title or len(new_title) > 100:
        return jsonify({'error': 'Title must be 1-100 characters'}), 400
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            success = loop.run_until_complete(
                ai_service.update_conversation_title(session_id, user_id, new_title)
            )
        finally:
            loop.close()
        
        if success:
            return jsonify({
                'message': 'Title updated successfully',
                'title': new_title
            }), 200
        else:
            return jsonify({'error': 'Conversation not found'}), 404
            
    except Exception as e:
        return jsonify({
            'error': 'Failed to update title',
            'details': str(e)
        }), 500


@chat_bp.route('/conversation/<session_id>', methods=['DELETE'])
@jwt_required()
@log_user_activity('chat_delete')
def delete_conversation(session_id):
    """Delete (archive) a conversation."""
    
    user_id = get_jwt_identity()
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            success = loop.run_until_complete(
                ai_service.delete_conversation(session_id, user_id)
            )
        finally:
            loop.close()
        
        if success:
            return jsonify({
                'message': 'Conversation deleted successfully'
            }), 200
        else:
            return jsonify({'error': 'Conversation not found'}), 404
            
    except Exception as e:
        return jsonify({
            'error': 'Failed to delete conversation',
            'details': str(e)
        }), 500


@chat_bp.route('/analyze', methods=['POST'])
@jwt_required()
@validate_json(['text'])
@rate_limit(max_attempts=20, window=300)
@log_user_activity('chat_analyze')
def analyze_text():
    """Analyze text for emotions, sentiment, and crisis detection."""
    
    data = request.get_json()
    text = data.get('text', '').strip()
    language = data.get('language', 'en')
    
    if not text:
        return jsonify({'error': 'Text cannot be empty'}), 400
    
    if len(text) > 10000:
        return jsonify({'error': 'Text too long (max 10000 characters)'}), 400
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Perform NLP analysis
            analysis_results = loop.run_until_complete(
                nlp_service.analyze_message(text, language)
            )
            
            # Perform crisis detection
            crisis_results = loop.run_until_complete(
                crisis_service.detect_crisis(text, analysis_results, language)
            )
            
        finally:
            loop.close()
        
        response_data = {
            'analysis': analysis_results,
            'crisis_detection': crisis_results
        }
        
        # Add crisis resources if crisis detected
        if crisis_results.get('is_crisis'):
            response_data['crisis_resources'] = crisis_service.get_crisis_resources(language)
        
        return jsonify(response_data), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to analyze text',
            'details': str(e)
        }), 500


@chat_bp.route('/crisis/resources', methods=['GET'])
@jwt_required()
@log_user_activity('crisis_resources')
def get_crisis_resources():
    """Get crisis resources for a specific language."""
    
    language = request.args.get('language', 'en')
    
    try:
        resources = crisis_service.get_crisis_resources(language)
        
        return jsonify({
            'language': language,
            'resources': resources
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to get crisis resources',
            'details': str(e)
        }), 500


@chat_bp.route('/context/<session_id>', methods=['GET'])
@jwt_required()
@log_user_activity('chat_context')
def get_conversation_context(session_id):
    """Get conversation context and insights."""
    
    user_id = get_jwt_identity()
    
    # Verify conversation belongs to user
    conversation = Conversation.query.filter_by(
        session_id=session_id,
        user_id=user_id
    ).first()
    
    if not conversation:
        return jsonify({'error': 'Conversation not found'}), 404
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Get conversation context
            context = loop.run_until_complete(
                context_service.get_conversation_context(str(conversation.id))
            )
            
            # Generate therapeutic insights
            insights = loop.run_until_complete(
                context_service.generate_therapeutic_insights(str(conversation.id))
            )
            
        finally:
            loop.close()
        
        return jsonify({
            'session_id': session_id,
            'context': context,
            'insights': insights
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to get conversation context',
            'details': str(e)
        }), 500


@chat_bp.route('/models/info', methods=['GET'])
@jwt_required()
def get_models_info():
    """Get information about available AI models and capabilities."""
    
    try:
        models_info = {
            'ai_service': {
                'primary_model': 'gpt-4',
                'capabilities': [
                    'therapeutic_conversations',
                    'context_awareness',
                    'crisis_response',
                    'multilingual_support'
                ],
                'supported_languages': ['en', 'ar', 'ur']
            },
            'nlp_service': nlp_service.get_language_support_info(),
            'crisis_detection': {
                'languages': ['en', 'ar', 'ur'],
                'detection_methods': [
                    'keyword_matching',
                    'pattern_recognition',
                    'emotion_analysis',
                    'context_analysis',
                    'ml_classification'
                ],
                'severity_levels': ['low', 'medium', 'high', 'critical']
            }
        }
        
        return jsonify(models_info), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to get models info',
            'details': str(e)
        }), 500


# Error handlers for the chat blueprint
@chat_bp.errorhandler(400)
def bad_request(error):
    """Handle bad request errors."""
    return jsonify({
        'error': 'Bad request',
        'message': 'The request could not be understood by the server'
    }), 400


@chat_bp.errorhandler(429)
def rate_limit_exceeded(error):
    """Handle rate limit exceeded errors."""
    return jsonify({
        'error': 'Rate limit exceeded',
        'message': 'Too many requests. Please slow down.'
    }), 429


@chat_bp.errorhandler(500)
def internal_error(error):
    """Handle internal server errors."""
    return jsonify({
        'error': 'Internal server error',
        'message': 'An unexpected error occurred'
    }), 500