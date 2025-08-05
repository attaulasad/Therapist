import re
import asyncio
import spacy
import nltk
from typing import Dict, List, Tuple, Optional
from datetime import datetime
from flask import current_app
from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
import torch
from langdetect import detect
import logging

from app.utils.language_utils import CRISIS_KEYWORDS, EMOTION_MAPPINGS, THERAPEUTIC_PHRASES


class NLPService:
    """Natural Language Processing service for therapeutic conversations."""
    
    def __init__(self):
        self.models = {}
        self.tokenizers = {}
        self.nlp_models = {}
        self._initialize_models()
    
    def _initialize_models(self):
        """Initialize NLP models for different languages and tasks."""
        try:
            # Initialize emotion detection model (multilingual BERT)
            self.emotion_classifier = pipeline(
                "text-classification",
                model="j-hartmann/emotion-english-distilroberta-base",
                device=0 if torch.cuda.is_available() else -1
            )
            
            # Initialize sentiment analysis model
            self.sentiment_classifier = pipeline(
                "sentiment-analysis",
                model="cardiffnlp/twitter-roberta-base-sentiment-latest",
                device=0 if torch.cuda.is_available() else -1
            )
            
            # Load spaCy models for different languages
            try:
                self.nlp_models['en'] = spacy.load("en_core_web_sm")
            except OSError:
                current_app.logger.warning("English spaCy model not found")
            
            try:
                self.nlp_models['ar'] = spacy.load("ar_core_news_sm")
            except OSError:
                current_app.logger.warning("Arabic spaCy model not found")
            
            # For Urdu, we'll use a custom implementation or fallback to English
            # since Urdu spaCy model availability is limited
            
            # Download required NLTK data
            try:
                nltk.download('punkt', quiet=True)
                nltk.download('stopwords', quiet=True)
                nltk.download('vader_lexicon', quiet=True)
            except Exception as e:
                current_app.logger.warning(f"NLTK download failed: {e}")
            
            current_app.logger.info("NLP models initialized successfully")
            
        except Exception as e:
            current_app.logger.error(f"Failed to initialize NLP models: {e}")
    
    async def analyze_message(self, text: str, language: str = 'en') -> Dict:
        """Comprehensive analysis of user message."""
        
        analysis_results = {
            'original_text': text,
            'language': language,
            'detected_language': None,
            'emotions': {},
            'sentiment_score': 0.0,
            'sentiment_label': 'neutral',
            'intent': None,
            'entities': [],
            'key_phrases': [],
            'therapeutic_indicators': {},
            'processing_time': None
        }
        
        start_time = datetime.now()
        
        try:
            # Detect language if not specified
            if language == 'auto':
                detected_lang = await self._detect_language(text)
                analysis_results['detected_language'] = detected_lang
                language = detected_lang
            
            # Clean and preprocess text
            cleaned_text = self._clean_text(text, language)
            
            # Perform parallel analysis
            tasks = [
                self._analyze_emotions(cleaned_text, language),
                self._analyze_sentiment(cleaned_text, language),
                self._extract_entities(cleaned_text, language),
                self._identify_intent(cleaned_text, language),
                self._extract_key_phrases(cleaned_text, language),
                self._identify_therapeutic_indicators(cleaned_text, language)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            analysis_results['emotions'] = results[0] if not isinstance(results[0], Exception) else {}
            
            sentiment_result = results[1] if not isinstance(results[1], Exception) else {}
            analysis_results['sentiment_score'] = sentiment_result.get('score', 0.0)
            analysis_results['sentiment_label'] = sentiment_result.get('label', 'neutral')
            
            analysis_results['entities'] = results[2] if not isinstance(results[2], Exception) else []
            analysis_results['intent'] = results[3] if not isinstance(results[3], Exception) else None
            analysis_results['key_phrases'] = results[4] if not isinstance(results[4], Exception) else []
            analysis_results['therapeutic_indicators'] = results[5] if not isinstance(results[5], Exception) else {}
            
            processing_time = (datetime.now() - start_time).total_seconds()
            analysis_results['processing_time'] = processing_time
            
            current_app.logger.debug(f"NLP analysis completed in {processing_time:.3f}s")
            
        except Exception as e:
            current_app.logger.error(f"Error in NLP analysis: {e}")
            analysis_results['error'] = str(e)
        
        return analysis_results
    
    async def _detect_language(self, text: str) -> str:
        """Detect language of the text."""
        try:
            detected = detect(text)
            # Map some language codes
            language_mapping = {
                'ur': 'ur',  # Urdu
                'ar': 'ar',  # Arabic
                'en': 'en'   # English
            }
            return language_mapping.get(detected, 'en')
        except Exception:
            return 'en'  # Default to English
    
    def _clean_text(self, text: str, language: str) -> str:
        """Clean and preprocess text."""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Remove special characters but keep emoticons and important punctuation
        if language in ['ar', 'ur']:
            # Keep Arabic/Urdu specific characters
            text = re.sub(r'[^\w\s\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF!?.,;:\'"()-]', ' ', text)
        else:
            text = re.sub(r'[^\w\s!?.,;:\'"()-]', ' ', text)
        
        return text.strip()
    
    async def _analyze_emotions(self, text: str, language: str) -> Dict[str, float]:
        """Analyze emotions in the text."""
        try:
            # Use multilingual emotion detection
            results = self.emotion_classifier(text)
            
            emotions = {}
            if isinstance(results, list):
                # Handle multiple predictions
                for result in results:
                    emotion = result['label'].lower()
                    score = result['score']
                    emotions[emotion] = score
            else:
                # Handle single prediction
                emotion = results['label'].lower()
                score = results['score']
                emotions[emotion] = score
            
            # Add language-specific emotion analysis
            if language in ['ar', 'ur']:
                emotions.update(await self._analyze_emotions_multilingual(text, language))
            
            return emotions
            
        except Exception as e:
            current_app.logger.error(f"Error in emotion analysis: {e}")
            return {}
    
    async def _analyze_emotions_multilingual(self, text: str, language: str) -> Dict[str, float]:
        """Analyze emotions for Arabic/Urdu text using keyword matching."""
        
        emotion_keywords = EMOTION_MAPPINGS.get(language, {})
        text_lower = text.lower()
        emotions = {}
        
        for emotion, keywords in emotion_keywords.items():
            score = 0.0
            for keyword in keywords:
                if keyword in text_lower:
                    score += 0.3  # Base score for keyword match
            
            if score > 0:
                emotions[emotion] = min(score, 1.0)
        
        return emotions
    
    async def _analyze_sentiment(self, text: str, language: str) -> Dict[str, float]:
        """Analyze sentiment of the text."""
        try:
            # Use transformer-based sentiment analysis
            result = self.sentiment_classifier(text)[0]
            
            # Convert to standardized format
            label_mapping = {
                'POSITIVE': 'positive',
                'NEGATIVE': 'negative', 
                'NEUTRAL': 'neutral',
                'LABEL_0': 'negative',
                'LABEL_1': 'neutral',
                'LABEL_2': 'positive'
            }
            
            label = label_mapping.get(result['label'], 'neutral')
            score = result['score']
            
            # Convert to -1 to 1 range
            if label == 'positive':
                score = score
            elif label == 'negative':
                score = -score
            else:
                score = 0.0
            
            return {'label': label, 'score': score}
            
        except Exception as e:
            current_app.logger.error(f"Error in sentiment analysis: {e}")
            return {'label': 'neutral', 'score': 0.0}
    
    async def _extract_entities(self, text: str, language: str) -> List[Dict]:
        """Extract named entities from text."""
        entities = []
        
        try:
            if language in self.nlp_models:
                nlp = self.nlp_models[language]
                doc = nlp(text)
                
                for ent in doc.ents:
                    entities.append({
                        'text': ent.text,
                        'label': ent.label_,
                        'start': ent.start_char,
                        'end': ent.end_char,
                        'confidence': 0.8  # spaCy doesn't provide confidence scores
                    })
            
            # Add manual entity extraction for therapeutic terms
            therapeutic_entities = self._extract_therapeutic_entities(text, language)
            entities.extend(therapeutic_entities)
            
        except Exception as e:
            current_app.logger.error(f"Error in entity extraction: {e}")
        
        return entities
    
    def _extract_therapeutic_entities(self, text: str, language: str) -> List[Dict]:
        """Extract therapy-related entities."""
        entities = []
        text_lower = text.lower()
        
        # Define therapeutic entity patterns
        patterns = {
            'SYMPTOM': [
                'anxiety', 'depression', 'panic', 'worry', 'stress', 'insomnia',
                'قلق', 'اكتئاب', 'خوف',  # Arabic
                'پریشانی', 'ڈپریشن', 'تناؤ'  # Urdu
            ],
            'EMOTION': [
                'sad', 'happy', 'angry', 'scared', 'hopeless', 'confused',
                'حزين', 'سعيد', 'غاضب',  # Arabic
                'اداس', 'خوش', 'غصہ'  # Urdu
            ],
            'COPING': [
                'therapy', 'meditation', 'exercise', 'medication', 'counseling',
                'علاج', 'تأمل', 'رياضة',  # Arabic
                'علاج', 'مراقبہ', 'ورزش'  # Urdu
            ]
        }
        
        for entity_type, keywords in patterns.items():
            for keyword in keywords:
                if keyword in text_lower:
                    start = text_lower.find(keyword)
                    entities.append({
                        'text': text[start:start+len(keyword)],
                        'label': entity_type,
                        'start': start,
                        'end': start + len(keyword),
                        'confidence': 0.9
                    })
        
        return entities
    
    async def _identify_intent(self, text: str, language: str) -> Optional[str]:
        """Identify user intent from the text."""
        
        text_lower = text.lower()
        
        # Define intent patterns for different languages
        intent_patterns = {
            'seeking_help': {
                'en': ['help me', 'i need help', 'can you help', 'what should i do'],
                'ar': ['ساعدني', 'أحتاج مساعدة', 'ماذا أفعل'],
                'ur': ['مدد کریں', 'مجھے مدد چاہیے', 'میں کیا کروں']
            },
            'crisis': {
                'en': ['want to die', 'kill myself', 'suicide', 'end it all'],
                'ar': ['أريد أن أموت', 'انتحار', 'أقتل نفسي'],
                'ur': ['مرنا چاہتا ہوں', 'خودکشی', 'زندگی ختم']
            },
            'venting': {
                'en': ['feeling', 'i feel', 'today was', 'i had a'],
                'ar': ['أشعر', 'اليوم كان', 'كان لدي'],
                'ur': ['محسوس کر رہا', 'آج تھا', 'میں نے']
            },
            'advice_seeking': {
                'en': ['should i', 'what if', 'how do i', 'advice'],
                'ar': ['يجب أن', 'ماذا لو', 'كيف', 'نصيحة'],
                'ur': ['کیا مجھے', 'اگر', 'کیسے', 'مشورہ']
            }
        }
        
        for intent, patterns in intent_patterns.items():
            lang_patterns = patterns.get(language, patterns.get('en', []))
            for pattern in lang_patterns:
                if pattern in text_lower:
                    return intent
        
        return 'general_conversation'
    
    async def _extract_key_phrases(self, text: str, language: str) -> List[str]:
        """Extract key phrases from text."""
        key_phrases = []
        
        try:
            if language in self.nlp_models:
                nlp = self.nlp_models[language]
                doc = nlp(text)
                
                # Extract noun phrases
                for chunk in doc.noun_chunks:
                    if len(chunk.text.split()) >= 2:  # Multi-word phrases
                        key_phrases.append(chunk.text)
                
                # Extract important adjective-noun combinations
                for token in doc:
                    if token.pos_ == 'ADJ' and token.head.pos_ == 'NOUN':
                        phrase = f"{token.text} {token.head.text}"
                        key_phrases.append(phrase)
            
            # Manual extraction for languages without spaCy models
            else:
                # Simple n-gram extraction
                words = text.split()
                for i in range(len(words) - 1):
                    bigram = f"{words[i]} {words[i+1]}"
                    if len(bigram) > 6:  # Filter short phrases
                        key_phrases.append(bigram)
        
        except Exception as e:
            current_app.logger.error(f"Error extracting key phrases: {e}")
        
        return list(set(key_phrases))[:10]  # Return unique phrases, limit to 10
    
    async def _identify_therapeutic_indicators(self, text: str, language: str) -> Dict:
        """Identify therapeutic indicators in the text."""
        
        indicators = {
            'progress_indicators': [],
            'regression_indicators': [],
            'coping_strategies_mentioned': [],
            'support_system_references': [],
            'goal_setting_language': [],
            'insight_markers': []
        }
        
        # Define indicator patterns
        patterns = {
            'progress_indicators': {
                'en': ['feeling better', 'improved', 'making progress', 'getting stronger'],
                'ar': ['أشعر بتحسن', 'تحسن', 'أتقدم', 'أصبح أقوى'],
                'ur': ['بہتر محسوس', 'بہتری', 'ترقی', 'مضبوط']
            },
            'regression_indicators': {
                'en': ['getting worse', 'feel terrible', 'can\'t cope', 'giving up'],
                'ar': ['أسوأ', 'أشعر بالسوء', 'لا أستطيع التأقلم', 'الاستسلام'],
                'ur': ['بدتر', 'خراب محسوس', 'برداشت نہیں', 'ہار مان']
            },
            'coping_strategies_mentioned': {
                'en': ['breathing', 'meditation', 'exercise', 'talking to friends'],
                'ar': ['التنفس', 'التأمل', 'الرياضة', 'التحدث مع الأصدقاء'],
                'ur': ['سانس', 'مراقبہ', 'ورزش', 'دوستوں سے بات']
            }
        }
        
        text_lower = text.lower()
        
        for indicator_type, lang_patterns in patterns.items():
            lang_specific = lang_patterns.get(language, lang_patterns.get('en', []))
            for pattern in lang_specific:
                if pattern in text_lower:
                    indicators[indicator_type].append(pattern)
        
        return indicators
    
    def get_language_support_info(self) -> Dict:
        """Get information about supported languages and models."""
        return {
            'supported_languages': ['en', 'ar', 'ur'],
            'emotion_detection': {
                'model': 'j-hartmann/emotion-english-distilroberta-base',
                'languages': ['en', 'multilingual'],
                'emotions': ['joy', 'sadness', 'anger', 'fear', 'surprise', 'disgust']
            },
            'sentiment_analysis': {
                'model': 'cardiffnlp/twitter-roberta-base-sentiment-latest',
                'languages': ['en'],
                'output': 'positive/negative/neutral with confidence scores'
            },
            'entity_recognition': {
                'spacy_models': list(self.nlp_models.keys()),
                'custom_entities': ['SYMPTOM', 'EMOTION', 'COPING']
            },
            'crisis_detection': {
                'languages': ['en', 'ar', 'ur'],
                'method': 'keyword_matching + ML_classification'
            }
        }


class LanguageProcessor:
    """Specialized processor for multi-language support."""
    
    def __init__(self):
        self.transliteration_maps = self._load_transliteration_maps()
    
    def _load_transliteration_maps(self) -> Dict:
        """Load transliteration mappings for different scripts."""
        return {
            'urdu_to_roman': {
                'آپ': 'aap',
                'میں': 'main',
                'ہے': 'hai',
                'کیا': 'kya',
                'کون': 'kaun',
                'کب': 'kab',
                'کہاں': 'kahan',
                'کیسے': 'kaise',
                'کیوں': 'kyun'
            },
            'arabic_to_roman': {
                'أنت': 'anta',
                'أنا': 'ana', 
                'هو': 'huwa',
                'ماذا': 'matha',
                'من': 'man',
                'متى': 'mata',
                'أين': 'ayna',
                'كيف': 'kayf',
                'لماذا': 'limatha'
            }
        }
    
    def normalize_text(self, text: str, language: str) -> str:
        """Normalize text for different languages."""
        
        if language == 'ar':
            # Arabic text normalization
            text = re.sub(r'[ًٌٍَُِّْ]', '', text)  # Remove diacritics
            text = re.sub(r'آ|أ|إ', 'ا', text)  # Normalize alef
            text = re.sub(r'ة', 'ه', text)  # Normalize teh marbuta
        
        elif language == 'ur':
            # Urdu text normalization
            text = re.sub(r'[ًٌٍَُِّْ]', '', text)  # Remove diacritics
            text = re.sub(r'ی|ے', 'ی', text)  # Normalize yeh
            text = re.sub(r'ک|ك', 'ک', text)  # Normalize kaf
        
        return text
    
    def detect_script(self, text: str) -> str:
        """Detect script type of the text."""
        
        # Arabic/Urdu script detection
        arabic_chars = len(re.findall(r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]', text))
        latin_chars = len(re.findall(r'[a-zA-Z]', text))
        
        if arabic_chars > latin_chars:
            return 'arabic'
        else:
            return 'latin'
    
    def is_right_to_left(self, language: str) -> bool:
        """Check if language uses right-to-left script."""
        return language in ['ar', 'ur', 'fa', 'he']