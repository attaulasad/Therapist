import openai
import asyncio
import json
import time
from datetime import datetime
from typing import List, Dict, Optional, AsyncGenerator
from flask import current_app, stream_with_context
from dataclasses import dataclass

from app.models.conversation import Conversation, Message, ConversationContext
from app.services.nlp_service import NLPService
from app.services.crisis_service import CrisisDetectionService
from app.services.context_service import ContextService
from app.extensions import db


@dataclass
class ConversationMessage:
    """Data class for conversation messages."""
    role: str
    content: str
    timestamp: datetime = None
    metadata: Dict = None


class AIService:
    """Core AI service for therapeutic conversations."""
    
    def __init__(self):
        self.client = openai.AsyncOpenAI(
            api_key=current_app.config.get('OPENAI_API_KEY')
        )
        self.nlp_service = NLPService()
        self.crisis_service = CrisisDetectionService()
        self.context_service = ContextService()
        
        # Therapeutic system prompts for different scenarios
        self.system_prompts = {
            'default': """You are a compassionate AI therapist trained in cognitive behavioral therapy (CBT) and dialectical behavior therapy (DBT). 
            Your role is to provide empathetic, supportive, and therapeutic responses to users seeking mental health support.
            
            Guidelines:
            - Always respond with empathy and understanding
            - Use therapeutic techniques like active listening, validation, and reframing
            - Encourage users to explore their feelings and thoughts
            - Provide coping strategies when appropriate
            - Never diagnose or provide medical advice
            - If you detect crisis situations, provide immediate support and crisis resources
            - Maintain professional boundaries while being warm and supportive
            
            Remember: You are here to support, not to replace professional therapy.""",
            
            'crisis': """You are responding to someone who may be in crisis. Your immediate priorities are:
            1. Express genuine concern and empathy
            2. Validate their feelings while instilling hope
            3. Provide immediate coping strategies
            4. Encourage them to reach out for professional help
            5. Provide crisis resources and helpline numbers
            
            Be direct but gentle. Focus on safety and immediate support.""",
            
            'anxiety': """Focus on anxiety management techniques including:
            - Grounding exercises (5-4-3-2-1 technique)
            - Breathing techniques
            - Cognitive restructuring for anxious thoughts
            - Progressive muscle relaxation
            - Mindfulness approaches""",
            
            'depression': """Focus on depression support including:
            - Validation of feelings
            - Behavioral activation strategies
            - Cognitive reframing techniques
            - Encouraging small, achievable goals
            - Building hope and meaning"""
        }
    
    async def process_message(
        self, 
        user_message: str, 
        conversation_id: str, 
        user_id: int,
        language: str = 'en'
    ) -> AsyncGenerator[str, None]:
        """Process user message and generate streaming therapeutic response."""
        
        start_time = time.time()
        
        try:
            # Get conversation
            conversation = Conversation.query.filter_by(session_id=conversation_id).first()
            if not conversation:
                conversation = await self._create_conversation(conversation_id, user_id, language)
            
            # Create user message record
            user_msg = Message(
                conversation_id=conversation.id,
                content=user_message,
                message_type='user',
                language=language
            )
            
            # Perform NLP analysis
            analysis_results = await self.nlp_service.analyze_message(user_message, language)
            
            # Update message with analysis results
            user_msg.emotion_scores = json.dumps(analysis_results.get('emotions', {}))
            user_msg.sentiment_score = analysis_results.get('sentiment_score')
            user_msg.intent = analysis_results.get('intent')
            
            # Crisis detection
            crisis_result = await self.crisis_service.detect_crisis(user_message, analysis_results, language)
            user_msg.crisis_score = crisis_result.get('score', 0.0)
            user_msg.is_crisis = crisis_result.get('is_crisis', False)
            
            # Save user message
            db.session.add(user_msg)
            conversation.add_message_count()
            
            # Handle crisis if detected
            if crisis_result.get('is_crisis'):
                conversation.add_crisis_alert()
                await self.crisis_service.handle_crisis_alert(
                    user_id, conversation.id, user_msg.id, crisis_result
                )
            
            # Get conversation context
            context = await self.context_service.get_conversation_context(conversation.id)
            
            # Determine appropriate system prompt
            system_prompt = self._get_system_prompt(analysis_results, crisis_result)
            
            # Build conversation history
            messages = await self._build_conversation_history(conversation.id, context, system_prompt)
            messages.append({"role": "user", "content": user_message})
            
            # Generate response
            response_content = ""
            async for chunk in self._generate_streaming_response(messages, language):
                response_content += chunk
                yield chunk
            
            # Create assistant message record
            assistant_msg = Message(
                conversation_id=conversation.id,
                content=response_content,
                message_type='assistant',
                language=language,
                processing_time=time.time() - start_time,
                model_version='gpt-4',
                confidence_score=0.9  # Would be calculated based on model output
            )
            
            db.session.add(assistant_msg)
            
            # Update conversation context
            await self.context_service.update_conversation_context(
                conversation.id, user_message, response_content, analysis_results
            )
            
            db.session.commit()
            
        except Exception as e:
            current_app.logger.error(f"Error processing message: {str(e)}")
            db.session.rollback()
            yield f"I apologize, but I'm experiencing some technical difficulties. Please try again in a moment."
    
    async def _generate_streaming_response(
        self, 
        messages: List[Dict], 
        language: str = 'en'
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response from GPT-4."""
        
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4",
                messages=messages,
                max_tokens=1000,
                temperature=0.7,
                stream=True,
                presence_penalty=0.1,
                frequency_penalty=0.1
            )
            
            async for chunk in response:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    
                    # Apply language-specific post-processing if needed
                    if language != 'en':
                        content = await self._post_process_for_language(content, language)
                    
                    yield content
                    
        except Exception as e:
            current_app.logger.error(f"Error generating streaming response: {str(e)}")
            yield "I'm having trouble generating a response right now. Please try again."
    
    async def _create_conversation(self, session_id: str, user_id: int, language: str) -> Conversation:
        """Create a new conversation."""
        conversation = Conversation(
            user_id=user_id,
            session_id=session_id,
            language=language,
            title=f"Conversation {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}"
        )
        db.session.add(conversation)
        db.session.flush()  # Get the ID
        return conversation
    
    async def _build_conversation_history(
        self, 
        conversation_id: str, 
        context: Dict, 
        system_prompt: str
    ) -> List[Dict]:
        """Build conversation history for GPT-4."""
        
        messages = [{"role": "system", "content": system_prompt}]
        
        # Add context summary if available
        if context.get('summary'):
            messages.append({
                "role": "system", 
                "content": f"Previous conversation context: {context['summary']}"
            })
        
        # Get recent messages (last 10 exchanges)
        recent_messages = Message.query.filter_by(
            conversation_id=conversation_id
        ).order_by(Message.created_at.desc()).limit(20).all()
        
        # Add messages in chronological order
        for msg in reversed(recent_messages):
            messages.append({
                "role": "assistant" if msg.message_type == "assistant" else "user",
                "content": msg.content
            })
        
        return messages
    
    def _get_system_prompt(self, analysis_results: Dict, crisis_result: Dict) -> str:
        """Get appropriate system prompt based on analysis."""
        
        if crisis_result.get('is_crisis'):
            return self.system_prompts['crisis']
        
        # Check dominant emotion
        emotions = analysis_results.get('emotions', {})
        if emotions:
            dominant_emotion = max(emotions, key=emotions.get)
            
            if dominant_emotion in ['anxiety', 'fear', 'nervousness']:
                return self.system_prompts['anxiety']
            elif dominant_emotion in ['sadness', 'depression', 'hopelessness']:
                return self.system_prompts['depression']
        
        return self.system_prompts['default']
    
    async def _post_process_for_language(self, content: str, language: str) -> str:
        """Post-process content for specific languages."""
        
        # For Arabic and Urdu, ensure proper text direction and formatting
        if language in ['ar', 'ur']:
            # Add any language-specific formatting
            # This could include RTL markers, cultural adaptations, etc.
            pass
        
        return content
    
    def get_conversation_history(self, conversation_id: str, limit: int = 50) -> List[Dict]:
        """Get conversation history."""
        
        conversation = Conversation.query.filter_by(session_id=conversation_id).first()
        if not conversation:
            return []
        
        messages = Message.query.filter_by(
            conversation_id=conversation.id
        ).order_by(Message.created_at.asc()).limit(limit).all()
        
        return [msg.to_dict() for msg in messages]
    
    def get_user_conversations(self, user_id: int, limit: int = 20) -> List[Dict]:
        """Get user's conversations."""
        
        conversations = Conversation.query.filter_by(
            user_id=user_id,
            is_active=True
        ).order_by(Conversation.updated_at.desc()).limit(limit).all()
        
        return [conv.to_dict() for conv in conversations]
    
    async def delete_conversation(self, conversation_id: str, user_id: int) -> bool:
        """Delete a conversation and all its messages."""
        
        conversation = Conversation.query.filter_by(
            session_id=conversation_id,
            user_id=user_id
        ).first()
        
        if not conversation:
            return False
        
        # Soft delete
        conversation.is_active = False
        conversation.is_archived = True
        db.session.commit()
        
        return True
    
    async def update_conversation_title(self, conversation_id: str, user_id: int, title: str) -> bool:
        """Update conversation title."""
        
        conversation = Conversation.query.filter_by(
            session_id=conversation_id,
            user_id=user_id
        ).first()
        
        if not conversation:
            return False
        
        conversation.title = title
        conversation.updated_at = datetime.utcnow()
        db.session.commit()
        
        return True
    
    async def generate_conversation_summary(self, conversation_id: str) -> str:
        """Generate a summary of the conversation using GPT-4."""
        
        conversation = Conversation.query.filter_by(session_id=conversation_id).first()
        if not conversation:
            return ""
        
        messages = Message.query.filter_by(
            conversation_id=conversation.id
        ).order_by(Message.created_at.asc()).all()
        
        if not messages:
            return ""
        
        # Build conversation text
        conversation_text = ""
        for msg in messages:
            role = "User" if msg.message_type == "user" else "Therapist"
            conversation_text += f"{role}: {msg.content}\n"
        
        # Generate summary
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {
                        "role": "system",
                        "content": "Summarize this therapy conversation, highlighting key topics, emotions, and therapeutic progress. Keep it concise but comprehensive."
                    },
                    {
                        "role": "user",
                        "content": conversation_text
                    }
                ],
                max_tokens=300,
                temperature=0.3
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            current_app.logger.error(f"Error generating conversation summary: {str(e)}")
            return "Unable to generate summary at this time."
