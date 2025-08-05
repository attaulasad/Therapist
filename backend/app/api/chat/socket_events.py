from flask_socketio import emit, join_room, leave_room, disconnect
from flask_jwt_extended import decode_token
import asyncio
import json
from datetime import datetime

from app.services.ai_service import AIService
from app.models.conversation import Conversation


ai_service = AIService()


def register_socket_events(socketio):
    """Register all socket.io events."""
    
    @socketio.on('connect')
    def handle_connect(auth):
        """Handle client connection."""
        try:
            # Verify JWT token
            if auth and 'token' in auth:
                token_data = decode_token(auth['token'])
                user_id = token_data['sub']
                
                # Join user to their personal room
                join_room(f"user_{user_id}")
                
                emit('connection_status', {
                    'status': 'connected',
                    'user_id': user_id,
                    'timestamp': datetime.utcnow().isoformat()
                })
                
                print(f"User {user_id} connected via WebSocket")
            else:
                disconnect()
                
        except Exception as e:
            print(f"Connection error: {e}")
            disconnect()
    
    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle client disconnection."""
        print("Client disconnected")
    
    @socketio.on('join_conversation')
    def handle_join_conversation(data):
        """Join a specific conversation room."""
        try:
            session_id = data.get('session_id')
            if session_id:
                join_room(f"conversation_{session_id}")
                emit('conversation_joined', {
                    'session_id': session_id,
                    'timestamp': datetime.utcnow().isoformat()
                })
        except Exception as e:
            emit('error', {'message': str(e)})
    
    @socketio.on('leave_conversation')
    def handle_leave_conversation(data):
        """Leave a specific conversation room."""
        try:
            session_id = data.get('session_id')
            if session_id:
                leave_room(f"conversation_{session_id}")
                emit('conversation_left', {
                    'session_id': session_id,
                    'timestamp': datetime.utcnow().isoformat()
                })
        except Exception as e:
            emit('error', {'message': str(e)})
    
    @socketio.on('send_message')
    def handle_send_message(data):
        """Handle real-time message sending."""
        try:
            # Extract data
            session_id = data.get('session_id')
            message = data.get('message')
            user_id = data.get('user_id')
            language = data.get('language', 'en')
            
            if not all([session_id, message, user_id]):
                emit('error', {'message': 'Missing required fields'})
                return
            
            # Emit user message immediately
            emit('message_received', {
                'type': 'user',
                'content': message,
                'timestamp': datetime.utcnow().isoformat(),
                'session_id': session_id
            }, room=f"conversation_{session_id}")
            
            # Process with AI service in background
            socketio.start_background_task(
                process_ai_response, 
                session_id, message, user_id, language
            )
            
        except Exception as e:
            emit('error', {'message': str(e)})
    
    def process_ai_response(session_id, message, user_id, language):
        """Process AI response in background task."""
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # Stream AI response
            async def stream_response():
                response_content = ""
                async for chunk in ai_service.process_message(
                    message, session_id, user_id, language
                ):
                    response_content += chunk
                    
                    # Emit chunk
                    socketio.emit('message_chunk', {
                        'type': 'assistant',
                        'chunk': chunk,
                        'session_id': session_id,
                        'timestamp': datetime.utcnow().isoformat()
                    }, room=f"conversation_{session_id}")
                
                # Emit completion
                socketio.emit('message_complete', {
                    'type': 'assistant',
                    'content': response_content,
                    'session_id': session_id,
                    'timestamp': datetime.utcnow().isoformat()
                }, room=f"conversation_{session_id}")
            
            loop.run_until_complete(stream_response())
            loop.close()
            
        except Exception as e:
            socketio.emit('error', {
                'message': str(e),
                'session_id': session_id
            }, room=f"conversation_{session_id}")
    
    @socketio.on('typing_start')
    def handle_typing_start(data):
        """Handle typing indicator start."""
        session_id = data.get('session_id')
        if session_id:
            emit('user_typing', {
                'typing': True,
                'timestamp': datetime.utcnow().isoformat()
            }, room=f"conversation_{session_id}", include_self=False)
    
    @socketio.on('typing_stop')
    def handle_typing_stop(data):
        """Handle typing indicator stop."""
        session_id = data.get('session_id')
        if session_id:
            emit('user_typing', {
                'typing': False,
                'timestamp': datetime.utcnow().isoformat()
            }, room=f"conversation_{session_id}", include_self=False)
