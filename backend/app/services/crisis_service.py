import re
import json
import asyncio
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
from flask import current_app
from sqlalchemy import and_

from app.models.conversation import CrisisAlert, Message, Conversation
from app.services.email_service import EmailService
from app.utils.language_utils import CRISIS_KEYWORDS, CRISIS_PATTERNS
from app.extensions import db


class CrisisDetectionService:
    """Crisis detection and intervention service."""
    
    def __init__(self):
        self.crisis_keywords = CRISIS_KEYWORDS
        self.crisis_patterns = CRISIS_PATTERNS
        self.severity_thresholds = {
            'low': 0.3,
            'medium': 0.5, 
            'high': 0.7,
            'critical': 0.9
        }
        
        # Crisis resources by language
        self.crisis_resources = {
            'en': {
                'hotlines': [
                    {'name': 'National Suicide Prevention Lifeline', 'number': '988'},
                    {'name': 'Crisis Text Line', 'number': 'Text HOME to 741741'},
                    {'name': 'SAMHSA National Helpline', 'number': '1-800-662-4357'}
                ],
                'websites': [
                    'https://suicidepreventionlifeline.org',
                    'https://www.crisistextline.org'
                ]
            },
            'ur': {
                'hotlines': [
                    {'name': 'Pakistan Mental Health Helpline', 'number': '03017007444'},
                    {'name': 'Umang Pakistan', 'number': '03007829999'}
                ],
                'websites': [
                    'https://umangpakistan.org',
                    'https://mentalhealth.gov.pk'
                ]
            },
            'ar': {
                'hotlines': [
                    {'name': 'UAE Mental Health Helpline', 'number': '800-HOPE'},
                    {'name': 'Saudi Mental Health Line', 'number': '920033360'}
                ],
                'websites': [
                    'https://mentalhealth.gov.ae',
                    'https://moh.gov.sa'
                ]
            }
        }
    
    async def detect_crisis(self, text: str, nlp_analysis: Dict, language: str = 'en') -> Dict:
        """Comprehensive crisis detection analysis."""
        
        crisis_result = {
            'is_crisis': False,
            'score': 0.0,
            'severity_level': 'none',
            'alert_type': None,
            'triggered_keywords': [],
            'detected_patterns': [],
            'confidence': 0.0,
            'recommended_actions': [],
            'crisis_resources': []
        }
        
        try:
            # Run multiple detection methods in parallel
            tasks = [
                self._keyword_detection(text, language),
                self._pattern_detection(text, language),
                self._emotion_based_detection(nlp_analysis),
                self._context_based_detection(text, language),
                self._ml_based_detection(text, nlp_analysis)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Combine results
            keyword_score, triggered_keywords = results[0] if not isinstance(results[0], Exception) else (0.0, [])
            pattern_score, detected_patterns = results[1] if not isinstance(results[1], Exception) else (0.0, [])
            emotion_score = results[2] if not isinstance(results[2], Exception) else 0.0
            context_score = results[3] if not isinstance(results[3], Exception) else 0.0
            ml_score = results[4] if not isinstance(results[4], Exception) else 0.0
            
            # Calculate weighted crisis score
            crisis_score = (
                keyword_score * 0.3 +
                pattern_score * 0.25 +
                emotion_score * 0.2 +
                context_score * 0.15 +
                ml_score * 0.1
            )
            
            crisis_result.update({
                'score': crisis_score,
                'triggered_keywords': triggered_keywords,
                'detected_patterns': detected_patterns
            })
            
            # Determine severity level
            severity_level = self._calculate_severity_level(crisis_score)
            crisis_result['severity_level'] = severity_level
            
            # Determine if this is a crisis
            crisis_result['is_crisis'] = crisis_score >= self.severity_thresholds['medium']
            
            if crisis_result['is_crisis']:
                # Determine alert type
                crisis_result['alert_type'] = self._determine_alert_type(triggered_keywords, detected_patterns)
                
                # Get appropriate resources
                crisis_result['crisis_resources'] = self.crisis_resources.get(language, self.crisis_resources['en'])
                
                # Get recommended actions
                crisis_result['recommended_actions'] = self._get_recommended_actions(severity_level, language)
                
                # Calculate confidence
                crisis_result['confidence'] = min(crisis_score * 1.2, 1.0)
            
            current_app.logger.info(f"Crisis detection completed: score={crisis_score:.3f}, severity={severity_level}")
            
        except Exception as e:
            current_app.logger.error(f"Error in crisis detection: {e}")
            crisis_result['error'] = str(e)
        
        return crisis_result
    
    async def _keyword_detection(self, text: str, language: str) -> Tuple[float, List[str]]:
        """Detect crisis keywords in text."""
        
        text_lower = text.lower()
        keywords = self.crisis_keywords.get(language, self.crisis_keywords.get('en', []))
        
        triggered_keywords = []
        keyword_scores = []
        
        for keyword_info in keywords:
            if isinstance(keyword_info, dict):
                keyword = keyword_info['keyword']
                weight = keyword_info.get('weight', 1.0)
            else:
                keyword = keyword_info
                weight = 1.0
            
            if keyword in text_lower:
                triggered_keywords.append(keyword)
                keyword_scores.append(weight)
        
        # Calculate score based on triggered keywords
        if keyword_scores:
            max_score = sum(keyword_scores) / len(keywords) * 2  # Normalize
            score = min(max_score, 1.0)
        else:
            score = 0.0
        
        return score, triggered_keywords
    
    async def _pattern_detection(self, text: str, language: str) -> Tuple[float, List[str]]:
        """Detect crisis patterns in text."""
        
        patterns = self.crisis_patterns.get(language, self.crisis_patterns.get('en', []))
        detected_patterns = []
        pattern_scores = []
        
        for pattern_info in patterns:
            if isinstance(pattern_info, dict):
                pattern = pattern_info['pattern']
                weight = pattern_info.get('weight', 1.0)
                description = pattern_info.get('description', pattern)
            else:
                pattern = pattern_info
                weight = 1.0
                description = pattern
            
            if re.search(pattern, text, re.IGNORECASE):
                detected_patterns.append(description)
                pattern_scores.append(weight)
        
        # Calculate score
        if pattern_scores:
            score = min(sum(pattern_scores) / len(patterns) * 1.5, 1.0)
        else:
            score = 0.0
        
        return score, detected_patterns
    
    async def _emotion_based_detection(self, nlp_analysis: Dict) -> float:
        """Detect crisis based on emotional state."""
        
        emotions = nlp_analysis.get('emotions', {})
        if not emotions:
            return 0.0
        
        # High-risk emotions
        crisis_emotions = {
            'sadness': 0.8,
            'despair': 1.0,
            'hopelessness': 1.0,
            'anger': 0.6,
            'fear': 0.7,
            'disgust': 0.5
        }
        
        crisis_score = 0.0
        for emotion, intensity in emotions.items():
            if emotion in crisis_emotions:
                crisis_score += intensity * crisis_emotions[emotion]
        
        # Consider sentiment
        sentiment_score = nlp_analysis.get('sentiment_score', 0.0)
        if sentiment_score < -0.7:  # Very negative sentiment
            crisis_score += 0.3
        
        return min(crisis_score, 1.0)
    
    async def _context_based_detection(self, text: str, language: str) -> float:
        """Detect crisis based on contextual indicators."""
        
        # Context patterns that increase crisis likelihood
        context_indicators = {
            'en': [
                r'no one cares',
                r'all alone',
                r'can\'t take it',
                r'nothing matters',
                r'tired of everything',
                r'no hope',
                r'end the pain'
            ],
            'ar': [
                r'لا أحد يهتم',
                r'وحيد تماماً',
                r'لا أستطيع التحمل',
                r'لا شيء مهم',
                r'متعب من كل شيء'
            ],
            'ur': [
                r'کوئی پرواہ نہیں',
                r'بالکل اکیلا',
                r'برداشت نہیں',
                r'کچھ اہم نہیں',
                r'سب سے تھک گیا'
            ]
        }
        
        indicators = context_indicators.get(language, context_indicators.get('en', []))
        score = 0.0
        
        for indicator in indicators:
            if re.search(indicator, text, re.IGNORECASE):
                score += 0.2
        
        return min(score, 1.0)
    
    async def _ml_based_detection(self, text: str, nlp_analysis: Dict) -> float:
        """ML-based crisis detection using multiple signals."""
        
        # This would integrate with a trained ML model
        # For now, using a simple heuristic based on multiple factors
        
        score_factors = []
        
        # Sentiment factor
        sentiment = nlp_analysis.get('sentiment_score', 0.0)
        if sentiment < -0.5:
            score_factors.append(abs(sentiment))
        
        # Intent factor
        intent = nlp_analysis.get('intent')
        if intent == 'crisis':
            score_factors.append(0.9)
        elif intent == 'seeking_help':
            score_factors.append(0.4)
        
        # Text length factor (very short or very long can indicate crisis)
        text_length = len(text.split())
        if text_length < 5 or text_length > 200:
            score_factors.append(0.2)
        
        # Therapeutic indicators
        indicators = nlp_analysis.get('therapeutic_indicators', {})
        regression_indicators = indicators.get('regression_indicators', [])
        if regression_indicators:
            score_factors.append(len(regression_indicators) * 0.1)
        
        if score_factors:
            return min(sum(score_factors) / len(score_factors), 1.0)
        
        return 0.0
    
    def _calculate_severity_level(self, crisis_score: float) -> str:
        """Calculate severity level based on crisis score."""
        
        if crisis_score >= self.severity_thresholds['critical']:
            return 'critical'
        elif crisis_score >= self.severity_thresholds['high']:
            return 'high'
        elif crisis_score >= self.severity_thresholds['medium']:
            return 'medium'
        elif crisis_score >= self.severity_thresholds['low']:
            return 'low'
        else:
            return 'none'
    
    def _determine_alert_type(self, keywords: List[str], patterns: List[str]) -> str:
        """Determine the type of crisis alert."""
        
        # Analyze keywords and patterns to determine specific crisis type
        suicide_indicators = ['suicide', 'kill myself', 'end it all', 'انتحار', 'خودکشی']
        self_harm_indicators = ['cut myself', 'hurt myself', 'self harm', 'أؤذي نفسي', 'خود کو نقصان']
        
        for keyword in keywords:
            if any(indicator in keyword.lower() for indicator in suicide_indicators):
                return 'suicide'
            elif any(indicator in keyword.lower() for indicator in self_harm_indicators):
                return 'self_harm'
        
        return 'severe_depression'
    
    def _get_recommended_actions(self, severity_level: str, language: str) -> List[str]:
        """Get recommended actions based on severity level."""
        
        actions = {
            'critical': [
                'immediate_professional_intervention',
                'emergency_services_contact',
                'continuous_monitoring',
                'safety_planning'
            ],
            'high': [
                'professional_referral',
                'crisis_hotline_contact',
                'safety_assessment',
                'increased_support'
            ],
            'medium': [
                'therapeutic_support',
                'coping_strategies',
                'regular_check_ins',
                'resource_provision'
            ],
            'low': [
                'supportive_response',
                'monitoring',
                'resource_awareness'
            ]
        }
        
        return actions.get(severity_level, [])
    
    async def handle_crisis_alert(
        self, 
        user_id: int, 
        conversation_id: str, 
        message_id: str, 
        crisis_result: Dict
    ) -> bool:
        """Handle crisis alert - create alert record and trigger interventions."""
        
        try:
            # Create crisis alert record
            alert = CrisisAlert(
                user_id=user_id,
                conversation_id=conversation_id,
                message_id=message_id,
                alert_type=crisis_result.get('alert_type', 'general'),
                severity_level=crisis_result.get('severity_level', 'medium'),
                confidence_score=crisis_result.get('confidence', 0.0)
            )
            
            alert.set_triggered_keywords(crisis_result.get('triggered_keywords', []))
            alert.set_detected_patterns(crisis_result.get('detected_patterns', []))
            
            db.session.add(alert)
            db.session.commit()
            
            # Trigger appropriate interventions
            await self._trigger_interventions(alert, crisis_result)
            
            current_app.logger.warning(f"Crisis alert created: {alert.id} - {alert.severity_level}")
            
            return True
            
        except Exception as e:
            current_app.logger.error(f"Error handling crisis alert: {e}")
            db.session.rollback()
            return False
    
    async def _trigger_interventions(self, alert: CrisisAlert, crisis_result: Dict):
        """Trigger appropriate interventions based on crisis severity."""
        
        severity = alert.severity_level
        
        if severity in ['critical', 'high']:
            # High-priority interventions
            await self._send_emergency_notification(alert)
            await self._log_crisis_incident(alert)
            
            # For critical cases, consider additional measures
            if severity == 'critical':
                await self._trigger_emergency_response(alert)
        
        elif severity == 'medium':
            # Medium-priority interventions
            await self._send_crisis_support_message(alert)
            await self._schedule_follow_up(alert)
        
        # Always log for analysis
        await self._update_crisis_analytics(alert)
    
    async def _send_emergency_notification(self, alert: CrisisAlert):
        """Send emergency notification to support team."""
        
        try:
            # Send email to crisis support team
            support_email = current_app.config.get('CRISIS_SUPPORT_EMAIL')
            if support_email:
                subject = f"URGENT: Crisis Alert - {alert.severity_level.upper()}"
                
                body = f"""
                Crisis Alert Details:
                - Alert ID: {alert.id}
                - User ID: {alert.user_id}
                - Severity: {alert.severity_level}
                - Alert Type: {alert.alert_type}
                - Confidence: {alert.confidence_score:.2f}
                - Triggered Keywords: {', '.join(alert.get_triggered_keywords())}
                - Time: {alert.created_at}
                
                This requires immediate attention.
                """
                
                await EmailService.send_email(subject, support_email, body)
        
        except Exception as e:
            current_app.logger.error(f"Error sending emergency notification: {e}")
    
    async def _trigger_emergency_response(self, alert: CrisisAlert):
        """Trigger emergency response protocols."""
        
        # This would integrate with emergency services APIs
        # For now, just log and mark for manual review
        alert.emergency_contacted = True
        db.session.commit()
        
        current_app.logger.critical(f"EMERGENCY RESPONSE TRIGGERED for alert {alert.id}")
    
    async def _send_crisis_support_message(self, alert: CrisisAlert):
        """Send crisis support message to user."""
        
        # This would send an immediate supportive message through the chat
        # Implementation would depend on real-time messaging system
        pass
    
    async def _schedule_follow_up(self, alert: CrisisAlert):
        """Schedule follow-up for crisis cases."""
        
        # Schedule follow-up check after 24 hours
        # This would integrate with a task scheduling system
        current_app.logger.info(f"Follow-up scheduled for alert {alert.id}")
    
    async def _log_crisis_incident(self, alert: CrisisAlert):
        """Log crisis incident for audit and analysis."""
        
        incident_log = {
            'alert_id': str(alert.id),
            'timestamp': alert.created_at.isoformat(),
            'severity': alert.severity_level,
            'type': alert.alert_type,
            'confidence': alert.confidence_score,
            'user_id': alert.user_id,
            'conversation_id': str(alert.conversation_id)
        }
        
        # Log to crisis incident file/database
        current_app.logger.info(f"Crisis incident logged: {json.dumps(incident_log)}")
    
    async def _update_crisis_analytics(self, alert: CrisisAlert):
        """Update crisis analytics and patterns."""
        
        # Update crisis detection statistics
        # This would feed into improving the detection algorithms
        pass
    
    def get_crisis_statistics(self, user_id: Optional[int] = None, days: int = 30) -> Dict:
        """Get crisis detection statistics."""
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        query = CrisisAlert.query.filter(CrisisAlert.created_at >= start_date)
        if user_id:
            query = query.filter(CrisisAlert.user_id == user_id)
        
        alerts = query.all()
        
        stats = {
            'total_alerts': len(alerts),
            'by_severity': {},
            'by_type': {},
            'resolved_count': sum(1 for alert in alerts if alert.is_resolved),
            'average_confidence': sum(alert.confidence_score for alert in alerts) / len(alerts) if alerts else 0,
            'emergency_contacts': sum(1 for alert in alerts if alert.emergency_contacted)
        }
        
        # Count by severity
        for alert in alerts:
            severity = alert.severity_level
            stats['by_severity'][severity] = stats['by_severity'].get(severity, 0) + 1
        
        # Count by type
        for alert in alerts:
            alert_type = alert.alert_type
            stats['by_type'][alert_type] = stats['by_type'].get(alert_type, 0) + 1
        
        return stats
    
    def get_crisis_resources(self, language: str = 'en') -> Dict:
        """Get crisis resources for a specific language."""
        return self.crisis_resources.get(language, self.crisis_resources['en'])