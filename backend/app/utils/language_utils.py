# Language utilities for crisis detection and NLP processing

# Crisis keywords by language
CRISIS_KEYWORDS = {
    'en': {
        'suicide': [
            'kill myself', 'end my life', 'want to die', 'suicide', 'take my life',
            'better off dead', 'no reason to live', 'end it all', 'self-harm',
            'hurt myself', 'cut myself', 'overdose', 'hang myself', 'jump off'
        ],
        'self_harm': [
            'cut myself', 'hurt myself', 'self-harm', 'self injury', 'bleeding',
            'scars', 'burn myself', 'hit myself', 'punch walls'
        ],
        'severe_depression': [
            'hopeless', 'worthless', 'no future', 'can\'t go on', 'give up',
            'tired of living', 'no point', 'empty inside', 'numb', 'dead inside'
        ],
        'anxiety_crisis': [
            'panic attack', 'can\'t breathe', 'heart attack', 'going crazy',
            'losing control', 'freaking out', 'anxiety attack', 'hyperventilating'
        ]
    },
    'ar': {
        'suicide': [
            'أريد أن أقتل نفسي', 'أريد أن أموت', 'انتحار', 'أفضل أن أموت',
            'لا يوجد سبب للعيش', 'أنهي حياتي', 'أؤذي نفسي'
        ],
        'self_harm': [
            'أجرح نفسي', 'أؤذي نفسي', 'إيذاء ذاتي', 'جروح', 'دماء'
        ],
        'severe_depression': [
            'يائس', 'لا قيمة لي', 'لا مستقبل', 'لا أستطيع الاستمرار',
            'أستسلم', 'لا فائدة', 'فارغ من الداخل'
        ]
    },
    'ur': {
        'suicide': [
            'خودکشی', 'مرنا چاہتا ہوں', 'خودکشی', 'بہتر ہے مر جاؤں',
            'زندہ رہنے کا کوئی مقصد نہیں', 'اپنی زندگی ختم کر دوں'
        ],
        'self_harm': [
            'خود کو نقصان', 'خود کو زخمی', 'خودکشی', 'زخم', 'خون'
        ],
        'severe_depression': [
            'مایوس', 'بے قیمت', 'کوئی مستقبل نہیں', 'جاری نہیں رکھ سکتا',
            'ہار مانتا ہوں', 'کوئی فائدہ نہیں'
        ]
    }
}

# Crisis patterns by language
CRISIS_PATTERNS = {
    'en': {
        'suicide_planning': [
            r'\b(plan|planning|going to|will|gonna)\s+(kill|end|take)\s+(myself|my life)\b',
            r'\b(tonight|tomorrow|this week|soon)\s+(kill|end|take)\s+(myself|my life)\b',
            r'\b(written|left)\s+(note|letter|message)\b',
            r'\b(said goodbye|goodbye)\s+(to|to everyone)\b'
        ],
        'immediate_danger': [
            r'\b(right now|immediately|asap|urgently)\s+(kill|end|hurt)\b',
            r'\b(holding|have|got)\s+(knife|gun|pills|weapon)\b',
            r'\b(standing|sitting)\s+(on|at)\s+(bridge|roof|window|ledge)\b'
        ],
        'hopelessness': [
            r'\b(no one|nobody)\s+(cares|loves|understands)\b',
            r'\b(everyone|everybody)\s+(would be|will be)\s+(better off|happier)\b',
            r'\b(world|life)\s+(would be|will be)\s+(better|easier)\b'
        ]
    },
    'ar': {
        'suicide_planning': [
            r'\b(خطة|مخطط|سأقوم|سأفعل)\s+(قتل|إنهاء|أخذ)\s+(نفسي|حياتي)\b',
            r'\b(الليلة|غداً|هذا الأسبوع|قريباً)\s+(قتل|إنهاء)\b'
        ],
        'immediate_danger': [
            r'\b(الآن|فوراً|عاجلاً)\s+(قتل|إنهاء|إيذاء)\b',
            r'\b(أمسك|لدي|عندي)\s+(سكين|مسدس|أدوية|سلاح)\b'
        ]
    },
    'ur': {
        'suicide_planning': [
            r'\b(منصوبہ|پلان|کرنے والا|کروں گا)\s+(خودکشی|قتل|ختم)\b',
            r'\b(آج رات|کل|اس ہفتے|جلد)\s+(خودکشی|قتل)\b'
        ],
        'immediate_danger': [
            r'\b(ابھی|فوراً|جلدی)\s+(خودکشی|قتل|نقصان)\b',
            r'\b(پکڑا|رکھا|میرے پاس)\s+(چاقو|بندوق|دوا)\b'
        ]
    }
}

# Emotion mappings for multilingual support
EMOTION_MAPPINGS = {
    'en': {
        'joy': ['happy', 'joyful', 'excited', 'elated', 'cheerful', 'pleased'],
        'sadness': ['sad', 'depressed', 'melancholy', 'grief', 'sorrow', 'despair'],
        'anger': ['angry', 'furious', 'irritated', 'mad', 'enraged', 'frustrated'],
        'fear': ['afraid', 'scared', 'terrified', 'anxious', 'worried', 'nervous'],
        'surprise': ['surprised', 'shocked', 'amazed', 'astonished', 'stunned'],
        'disgust': ['disgusted', 'repulsed', 'revolted', 'appalled', 'sickened'],
        'trust': ['trusting', 'confident', 'secure', 'assured', 'reliable'],
        'anticipation': ['excited', 'eager', 'hopeful', 'optimistic', 'enthusiastic']
    },
    'ar': {
        'joy': ['سعيد', 'فرحان', 'متحمس', 'مبتهج', 'مرح'],
        'sadness': ['حزين', 'مكتئب', 'حزين', 'حزن', 'يأس'],
        'anger': ['غاضب', 'غاضب', 'منزعج', 'مجنون', 'غاضب'],
        'fear': ['خائف', 'خائف', 'مرعوب', 'قلق', 'متوتر'],
        'surprise': ['مندهش', 'صدمة', 'مذهول', 'مذهول', 'مذهول'],
        'disgust': ['مشمئز', 'منزعج', 'مشمئز', 'مشمئز', 'مريض'],
        'trust': ['واثق', 'واثق', 'آمن', 'مطمئن', 'موثوق'],
        'anticipation': ['متحمس', 'متلهف', 'متفائل', 'متفائل', 'متحمس']
    },
    'ur': {
        'joy': ['خوش', 'مسرور', 'پرجوش', 'خوشحال', 'مطمئن'],
        'sadness': ['اداس', 'مایوس', 'غمگین', 'غم', 'ناامید'],
        'anger': ['غصہ', 'غضب', 'پریشان', 'پاگل', 'غضبناک'],
        'fear': ['خوف', 'ڈرا', 'خوفزدہ', 'پریشان', 'تناؤ'],
        'surprise': ['حیران', 'صدمہ', 'حیران', 'حیران', 'حیران'],
        'disgust': ['نفرت', 'مکروہ', 'نفرت', 'نفرت', 'بیمار'],
        'trust': ['بھروسہ', 'یقین', 'محفوظ', 'مطمئن', 'قابل اعتماد'],
        'anticipation': ['پرجوش', 'بے چین', 'امیدوار', 'مثبت', 'پرجوش']
    }
}

# Therapeutic phrases and responses
THERAPEUTIC_PHRASES = {
    'en': {
        'validation': [
            'I hear you', 'That sounds really difficult', 'I understand this is hard',
            'Your feelings are valid', 'It makes sense you feel this way'
        ],
        'support': [
            'I\'m here for you', 'You\'re not alone', 'We\'ll get through this together',
            'I care about you', 'You matter'
        ],
        'coping': [
            'Let\'s take this one step at a time', 'What would be most helpful right now?',
            'Can you tell me more about that?', 'How can I support you best?'
        ],
        'crisis': [
            'I\'m concerned about what you\'re saying', 'Your safety is important',
            'There are people who can help', 'Let\'s talk about getting you support'
        ]
    },
    'ar': {
        'validation': [
            'أسمعك', 'يبدو هذا صعباً حقاً', 'أفهم أن هذا صعب',
            'مشاعرك صحيحة', 'من المنطقي أن تشعر بهذه الطريقة'
        ],
        'support': [
            'أنا هنا من أجلك', 'أنت لست وحدك', 'سنمر بهذا معاً',
            'أهتم بك', 'أنت مهم'
        ],
        'coping': [
            'دعنا نأخذ هذا خطوة بخطوة', 'ما الذي سيكون أكثر فائدة الآن؟',
            'هل يمكنك إخباري المزيد عن ذلك؟', 'كيف يمكنني دعمك بشكل أفضل؟'
        ],
        'crisis': [
            'أنا قلق مما تقوله', 'سلامتك مهمة',
            'هناك أشخاص يمكنهم المساعدة', 'دعنا نتحدث عن الحصول على دعم لك'
        ]
    },
    'ur': {
        'validation': [
            'میں آپ کو سن رہا ہوں', 'یہ واقعی مشکل لگتا ہے', 'میں سمجھتا ہوں کہ یہ مشکل ہے',
            'آپ کے جذبات درست ہیں', 'یہ سمجھ میں آتا ہے کہ آپ اس طرح محسوس کر رہے ہیں'
        ],
        'support': [
            'میں آپ کے لیے یہاں ہوں', 'آپ اکیلے نہیں ہیں', 'ہم اس سے گزر جائیں گے',
            'میں آپ کی پرواہ کرتا ہوں', 'آپ اہم ہیں'
        ],
        'coping': [
            'آئیے اسے ایک وقت میں ایک قدم اٹھائیں', 'ابھی سب سے زیادہ کیا مددگار ہوگا؟',
            'کیا آپ مجھے اس کے بارے میں مزید بتا سکتے ہیں؟', 'میں آپ کی بہترین مدد کیسے کر سکتا ہوں؟'
        ],
        'crisis': [
            'میں آپ کی کہی ہوئی باتوں کے بارے میں فکر مند ہوں', 'آپ کی حفاظت اہم ہے',
            'ایسے لوگ ہیں جو مدد کر سکتے ہیں', 'آئیے آپ کو مدد حاصل کرنے کے بارے میں بات کرتے ہیں'
        ]
    }
}

# Language detection patterns
LANGUAGE_PATTERNS = {
    'ar': {
        'script': 'arabic',
        'direction': 'rtl',
        'characters': '[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]'
    },
    'ur': {
        'script': 'arabic',
        'direction': 'rtl', 
        'characters': '[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]'
    },
    'en': {
        'script': 'latin',
        'direction': 'ltr',
        'characters': '[a-zA-Z]'
    }
}

# Text normalization rules
NORMALIZATION_RULES = {
    'ar': {
        'remove_tashkeel': True,
        'normalize_hamza': True,
        'normalize_ya': True
    },
    'ur': {
        'remove_tashkeel': True,
        'normalize_hamza': True,
        'normalize_ya': True
    },
    'en': {
        'remove_punctuation': False,
        'lowercase': True,
        'remove_stopwords': False
    }
} 