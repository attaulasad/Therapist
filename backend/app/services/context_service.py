import json
import asyncio
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from flask import current_app
from sqlalchemy import desc, and_

from app.models.conversation import Conversation, Message, ConversationContext
from app.extensions import db


class ContextService:
    """Service for managing conversation context and memory."""
    
    def __init__(self):
        self.max_context_messages = 20
        self.context_types = {
            'summary': 'Conversation summary',
            'entities': 'Named entities and topics',
            'emotions': 'Emotional progression',
            'patterns': 'Behavioral patterns',
            'goals': 'Therapeutic goals and progress'
        }
    
    async def get_conversation_context(self, conversation_id: str) -> Dict:
        """Get comprehensive conversation context."""
        
        context = {
            'summary': '',
            'entities': [],
            'emotional_progression': [],
            'key_topics': [],
            'therapeutic_progress': {},
            'recent_patterns': [],
            'user_preferences': {}
        }
        
        try:
            conversation = Conversation.query.filter_by(id=conversation_id).first()
            if not conversation:
                return context
            
            # Get existing context records
            existing_contexts = ConversationContext.query.filter_by(
                conversation_id=conversation_id
            ).order_by(desc(ConversationContext.updated_at)).all()
            
            # Process existing contexts
            for ctx in existing_contexts:
                ctx_data = ctx.get_context_data()
                context[ctx.context_type] = ctx_data
            
            # Get recent messages for real-time context
            recent_messages = Message.query.filter_by(
                conversation_id=conversation_id
            ).order_by(desc(Message.created_at)).limit(self.max_context_messages).all()
            
            if recent_messages:
                # Extract real-time context from recent messages
                await self._extract_realtime_context(recent_messages, context)
            
            current_app.logger.debug(f"Context retrieved for conversation {conversation_id}")
            
        except Exception as e:
            current_app.logger.error(f"Error getting conversation context: {e}")
        
        return context
    
    async def update_conversation_context(
        self, 
        conversation_id: str, 
        user_message: str, 
        assistant_response: str, 
        analysis_results: Dict
    ):
        """Update conversation context with new message exchange."""
        
        try:
            # Update different types of context
            await asyncio.gather(
                self._update_summary_context(conversation_id, user_message, assistant_response),
                self._update_entity_context(conversation_id, analysis_results),
                self._update_emotional_context(conversation_id, analysis_results),
                self._update_pattern_context(conversation_id, user_message, analysis_results),
                return_exceptions=True
            )
            
            current_app.logger.debug(f"Context updated for conversation {conversation_id}")
            
        except Exception as e:
            current_app.logger.error(f"Error updating conversation context: {e}")
    
    async def _extract_realtime_context(self, messages: List[Message], context: Dict):
        """Extract real-time context from recent messages."""
        
        # Analyze emotional progression
        emotional_scores = []
        for msg in reversed(messages):  # Chronological order
            if msg.message_type == 'user' and msg.emotion_scores:
                emotions = json.loads(msg.emotion_scores)
                emotional_scores.append({
                    'timestamp': msg.created_at.isoformat(),
                    'emotions': emotions,
                    'dominant_emotion': max(emotions, key=emotions.get) if emotions else None
                })
        
        context['emotional_progression'] = emotional_scores[-10:]  # Last 10 emotional states
        
        # Extract key topics from recent messages
        topics = set()
        for msg in messages:
            if msg.message_type == 'user':
                # Simple topic extraction (would be enhanced with NLP)
                words = msg.content.lower().split()
                # Filter for potential topics (nouns, important keywords)
                for word in words:
                    if len(word) > 4 and word not in ['that', 'this', 'with', 'have', 'been']:
                        topics.add(word)
        
        context['key_topics'] = list(topics)[:20]  # Top 20 topics
        
        # Analyze conversation patterns
        user_messages = [msg for msg in messages if msg.message_type == 'user']
        if len(user_messages) >= 3:
            context['recent_patterns'] = await self._identify_conversation_patterns(user_messages)
    
    async def _update_summary_context(self, conversation_id: str, user_message: str, assistant_response: str):
        """Update conversation summary."""
        
        # Get or create summary context
        summary_context = ConversationContext.query.filter_by(
            conversation_id=conversation_id,
            context_type='summary'
        ).first()
        
        if not summary_context:
            summary_context = ConversationContext(
                conversation_id=conversation_id,
                context_type='summary',
                relevance_score=1.0
            )
            summary_context.set_context_data({
                'summary': '',
                'key_points': [],
                'last_updated': datetime.utcnow().isoformat()
            })
            db.session.add(summary_context)
        
        # Update summary (simplified - would use AI summarization)
        current_data = summary_context.get_context_data()
        
        # Add key points from the exchange
        if len(user_message) > 50:  # Substantial message
            current_data['key_points'].append({
                'timestamp': datetime.utcnow().isoformat(),
                'user_point': user_message[:100] + '...' if len(user_message) > 100 else user_message,
                'assistant_response': assistant_response[:100] + '...' if len(assistant_response) > 100 else assistant_response
            })
        
        # Keep only recent key points
        current_data['key_points'] = current_data['key_points'][-10:]
        current_data['last_updated'] = datetime.utcnow().isoformat()
        
        summary_context.set_context_data(current_data)
        db.session.commit()
    
    async def _update_entity_context(self, conversation_id: str, analysis_results: Dict):
        """Update named entities and topics context."""
        
        entities = analysis_results.get('entities', [])
        if not entities:
            return
        
        # Get or create entity context
        entity_context = ConversationContext.query.filter_by(
            conversation_id=conversation_id,
            context_type='entities'
        ).first()
        
        if not entity_context:
            entity_context = ConversationContext(
                conversation_id=conversation_id,
                context_type='entities',
                relevance_score=0.8
            )
            entity_context.set_context_data({
                'entities': {},
                'topics': {},
                'last_updated': datetime.utcnow().isoformat()
            })
            db.session.add(entity_context)
        
        current_data = entity_context.get_context_data()
        
        # Update entity counts
        for entity in entities:
            entity_text = entity['text']
            entity_label = entity['label']
            
            if entity_label not in current_data['entities']:
                current_data['entities'][entity_label] = {}
            
            if entity_text not in current_data['entities'][entity_label]:
                current_data['entities'][entity_label][entity_text] = 0
            
            current_data['entities'][entity_label][entity_text] += 1
        
        current_data['last_updated'] = datetime.utcnow().isoformat()
        entity_context.set_context_data(current_data)
        db.session.commit()
    
    async def _update_emotional_context(self, conversation_id: str, analysis_results: Dict):
        """Update emotional progression context."""
        
        emotions = analysis_results.get('emotions', {})
        sentiment_score = analysis_results.get('sentiment_score', 0.0)
        
        if not emotions:
            return
        
        # Get or create emotional context
        emotional_context = ConversationContext.query.filter_by(
            conversation_id=conversation_id,
            context_type='emotions'
        ).first()
        
        if not emotional_context:
            emotional_context = ConversationContext(
                conversation_id=conversation_id,
                context_type='emotions',
                relevance_score=0.9
            )
            emotional_context.set_context_data({
                'progression': [],
                'patterns': {},
                'trends': {},
                'last_updated': datetime.utcnow().isoformat()
            })
            db.session.add(emotional_context)
        
        current_data = emotional_context.get_context_data()
        
        # Add new emotional state
        current_data['progression'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'emotions': emotions,
            'sentiment_score': sentiment_score,
            'dominant_emotion': max(emotions, key=emotions.get) if emotions else None
        })
        
        # Keep only recent states
        current_data['progression'] = current_data['progression'][-20:]
        
        # Update emotional patterns
        await self._analyze_emotional_patterns(current_data)
        
        current_data['last_updated'] = datetime.utcnow().isoformat()
        emotional_context.set_context_data(current_data)
        db.session.commit()
    
    async def _update_pattern_context(self, conversation_id: str, user_message: str, analysis_results: Dict):
        """Update behavioral and communication patterns."""
        
        # Get or create pattern context
        pattern_context = ConversationContext.query.filter_by(
            conversation_id=conversation_id,
            context_type='patterns'
        ).first()
        
        if not pattern_context:
            pattern_context = ConversationContext(
                conversation_id=conversation_id,  
                context_type='patterns',
                relevance_score=0.7
            )
            pattern_context.set_context_data({
                'communication_patterns': {},
                'timing_patterns': [],
                'length_patterns': [],
                'topic_patterns': {},
                'last_updated': datetime.utcnow().isoformat()
            })
            db.session.add(pattern_context)
        
        current_data = pattern_context.get_context_data()
        
        # Analyze message patterns
        message_length = len(user_message.split())
        current_time = datetime.utcnow()
        
        # Update timing patterns
        current_data['timing_patterns'].append({
            'timestamp': current_time.isoformat(),
            'hour': current_time.hour,
            'day_of_week': current_time.weekday()
        })
        current_data['timing_patterns'] = current_data['timing_patterns'][-50:]
        
        # Update length patterns
        current_data['length_patterns'].append({
            'timestamp': current_time.isoformat(),
            'word_count': message_length,
            'character_count': len(user_message)
        })
        current_data['length_patterns'] = current_data['length_patterns'][-50:]
        
        # Update intent patterns
        intent = analysis_results.get('intent')
        if intent:
            if intent not in current_data['topic_patterns']:
                current_data['topic_patterns'][intent] = 0
            current_data['topic_patterns'][intent] += 1
        
        current_data['last_updated'] = datetime.utcnow().isoformat()
        pattern_context.set_context_data(current_data)
        db.session.commit()
    
    async def _analyze_emotional_patterns(self, emotional_data: Dict):
        """Analyze emotional patterns and trends."""
        
        progression = emotional_data.get('progression', [])
        if len(progression) < 3:
            return
        
        # Analyze trends
        recent_emotions = progression[-5:]  # Last 5 emotional states
        
        # Calculate emotion stability
        dominant_emotions = [state.get('dominant_emotion') for state in recent_emotions if state.get('dominant_emotion')]
        if dominant_emotions:
            stability = len(set(dominant_emotions)) / len(dominant_emotions)
            emotional_data['trends']['stability'] = stability
        
        # Calculate sentiment trend
        sentiment_scores = [state.get('sentiment_score', 0) for state in recent_emotions]
        if len(sentiment_scores) >= 2:
            trend = sentiment_scores[-1] - sentiment_scores[0]
            emotional_data['trends']['sentiment_direction'] = 'improving' if trend > 0.1 else 'declining' if trend < -0.1 else 'stable'
    
    async def _identify_conversation_patterns(self, messages: List[Message]) -> List[Dict]:
        """Identify patterns in conversation behavior."""
        
        patterns = []
        
        # Analyze message timing
        timestamps = [msg.created_at for msg in messages]
        if len(timestamps) >= 2:
            intervals = [(timestamps[i] - timestamps[i+1]).total_seconds() / 60 for i in range(len(timestamps)-1)]
            avg_interval = sum(intervals) / len(intervals)
            
            if avg_interval < 1:  # Very fast responses
                patterns.append({
                    'type': 'rapid_messaging',
                    'description': 'User is responding very quickly',
                    'confidence': 0.8
                })
            elif avg_interval > 30:  # Long pauses
                patterns.append({
                    'type': 'lengthy_pauses',
                    'description': 'User takes long pauses between messages',
                    'confidence': 0.7
                })
        
        # Analyze message lengths
        lengths = [len(msg.content.split()) for msg in messages]
        avg_length = sum(lengths) / len(lengths)
        
        if avg_length < 5:
            patterns.append({
                'type': 'brief_responses',
                'description': 'User tends to give very brief responses',
                'confidence': 0.8
            })
        elif avg_length > 50:
            patterns.append({
                'type': 'detailed_responses',
                'description': 'User provides detailed, lengthy responses',
                'confidence': 0.8
            })
        
        return patterns
    
    def cleanup_old_context(self, days_old: int = 30):
        """Clean up old conversation contexts."""
        
        cutoff_date = datetime.utcnow() - timedelta(days=days_old)
        
        old_contexts = ConversationContext.query.filter(
            ConversationContext.updated_at < cutoff_date
        ).all()
        
        deleted_count = 0
        for context in old_contexts:
            db.session.delete(context)
            deleted_count += 1
        
        db.session.commit()
        current_app.logger.info(f"Cleaned up {deleted_count} old conversation contexts")
        
        return deleted_count
    
    def get_context_summary(self, conversation_id: str) -> Dict:
        """Get a summary of all context types for a conversation."""
        
        contexts = ConversationContext.query.filter_by(
            conversation_id=conversation_id
        ).all()
        
        summary = {
            'total_contexts': len(contexts),
            'context_types': {},
            'last_updated': None,
            'relevance_scores': {}
        }
        
        for context in contexts:
            context_data = context.get_context_data()
            summary['context_types'][context.context_type] = context_data
            summary['relevance_scores'][context.context_type] = context.relevance_score
            
            if not summary['last_updated'] or context.updated_at > datetime.fromisoformat(summary['last_updated']):
                summary['last_updated'] = context.updated_at.isoformat()
        
        return summary
    
    async def generate_therapeutic_insights(self, conversation_id: str) -> Dict:
        """Generate therapeutic insights from conversation context."""
        
        context = await self.get_conversation_context(conversation_id)
        insights = {
            'emotional_insights': [],
            'behavioral_patterns': [],
            'progress_indicators': [],
            'recommendations': [],
            'risk_factors': []
        }
        
        # Analyze emotional progression
        emotional_progression = context.get('emotional_progression', [])
        if len(emotional_progression) >= 3:
            recent_emotions = emotional_progression[-3:]
            dominant_emotions = [state.get('dominant_emotion') for state in recent_emotions]
            
            if 'sadness' in dominant_emotions or 'depression' in dominant_emotions:
                insights['emotional_insights'].append({
                    'type': 'persistent_sadness',
                    'description': 'Recent messages show persistent sadness',
                    'severity': 'medium',
                    'recommendation': 'Focus on mood-lifting activities and cognitive restructuring'
                })
        
        # Analyze patterns
        patterns = context.get('recent_patterns', [])
        for pattern in patterns:
            if pattern['type'] == 'rapid_messaging':
                insights['behavioral_patterns'].append({
                    'pattern': 'anxiety_indicator',
                    'description': 'Rapid messaging may indicate anxiety or urgency',
                    'recommendation': 'Introduce calming techniques and paced conversation'
                })
        
        return insights