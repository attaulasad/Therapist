import re
from email_validator import validate_email as email_validate, EmailNotValidError


def validate_email(email):
    """Validate email format and deliverability."""
    try:
        # Basic format validation
        valid = email_validate(email)
        
        # Additional checks
        email = email.lower().strip()
        
        # Check for common disposable email domains (optional)
        disposable_domains = [
            '10minutemail.com', 'tempmail.org', 'guerrillamail.com',
            'mailinator.com', 'throwaway.email'
        ]
        
        domain = email.split('@')[1] if '@' in email else ''
        if domain in disposable_domains:
            return False
        
        return True
    except EmailNotValidError:
        return False


def validate_password(password):
    """
    Validate password strength.
    Requirements:
    - At least 8 characters
    - At least one uppercase letter
    - At least one lowercase letter  
    - At least one digit
    - At least one special character
    - No common passwords
    """
    if not password or len(password) < 8:
        return False
    
    if len(password) > 128:  # Prevent extremely long passwords
        return False
    
    # Check for at least one uppercase letter
    if not re.search(r'[A-Z]', password):
        return False
    
    # Check for at least one lowercase letter
    if not re.search(r'[a-z]', password):
        return False
    
    # Check for at least one digit
    if not re.search(r'\d', password):
        return False
    
    # Check for at least one special character
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False
    
    # Check against common weak passwords
    common_passwords = [
        'password', '12345678', 'qwerty', 'abc123', 'password123',
        'admin', 'letmein', 'welcome', '123456789', 'password1'
    ]
    
    if password.lower() in common_passwords:
        return False
    
    # Check for repeated characters (more than 3 consecutive)
    if re.search(r'(.)\1{3,}', password):
        return False
    
    return True


def validate_username(username):
    """Validate username format and availability."""
    if not username:
        return False
    
    # Length check
    if len(username) < 3 or len(username) > 30:
        return False
    
    # Character check - allow alphanumeric, underscores, and hyphens
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return False
    
    # Must start with a letter or number
    if not re.match(r'^[a-zA-Z0-9]', username):
        return False
    
    # Cannot end with underscore or hyphen
    if username.endswith('_') or username.endswith('-'):
        return False
    
    # No consecutive special characters
    if re.search(r'[_-]{2,}', username):
        return False
    
    # Reserved usernames
    reserved_usernames = [
        'admin', 'administrator', 'root', 'api', 'www', 'mail',
        'support', 'help', 'info', 'contact', 'about', 'privacy',
        'terms', 'login', 'register', 'signup', 'signin', 'logout',
        'anonymous', 'guest', 'user', 'test', 'demo', 'example'
    ]
    
    if username.lower() in reserved_usernames:
        return False
    
    return True


def validate_phone_number(phone):
    """Validate phone number format."""
    if not phone:
        return True  # Phone is optional
    
    # Remove all non-digit characters
    digits_only = re.sub(r'\D', '', phone)
    
    # Check length (10-15 digits is reasonable for international numbers)
    if len(digits_only) < 10 or len(digits_only) > 15:
        return False
    
    # Basic format validation
    phone_pattern = r'^[\+]?[1-9][\d]{9,14}$'
    if not re.match(phone_pattern, digits_only):
        return False
    
    return True


def validate_name(name):
    """Validate first/last name format."""
    if not name:
        return True  # Names are optional
    
    # Length check
    if len(name) > 50:
        return False
    
    # Allow letters, spaces, hyphens, and apostrophes
    if not re.match(r"^[a-zA-Z\s\-']+$", name):
        return False
    
    # No consecutive spaces or special characters
    if re.search(r'[\s\-\']{2,}', name):
        return False
    
    # Must start and end with a letter
    if not re.match(r'^[a-zA-Z].*[a-zA-Z]$', name.strip()):
        return False
    
    return True


def validate_bio(bio):
    """Validate user bio/description."""
    if not bio:
        return True  # Bio is optional
    
    # Length check
    if len(bio) > 500:
        return False
    
    # Check for potentially harmful content (basic)
    harmful_patterns = [
        r'<script.*?</script>',  # Script tags
        r'javascript:',          # JavaScript URLs
        r'on\w+\s*=',           # Event handlers
    ]
    
    for pattern in harmful_patterns:
        if re.search(pattern, bio, re.IGNORECASE):
            return False
    
    return True


def validate_date_of_birth(date_str):
    """Validate date of birth."""
    if not date_str:
        return True  # DOB is optional
    
    try:
        from datetime import datetime
        
        # Try to parse the date
        dob = datetime.strptime(date_str, '%Y-%m-%d')
        
        # Check if date is in the future
        if dob > datetime.now():
            return False
        
        # Check if age is reasonable (13-120 years old)
        age = (datetime.now() - dob).days / 365.25
        if age < 13 or age > 120:
            return False
        
        return True
    
    except ValueError:
        return False


def validate_privacy_level(level):
    """Validate privacy level setting."""
    valid_levels = ['standard', 'high', 'anonymous']
    return level in valid_levels


def sanitize_input(text):
    """Sanitize user input to prevent XSS and other attacks."""
    if not text:
        return text
    
    # Remove potentially dangerous characters/patterns
    text = re.sub(r'<[^>]*>', '', text)  # Remove HTML tags
    text = re.sub(r'javascript:', '', text, flags=re.IGNORECASE)  # Remove javascript:
    text = re.sub(r'on\w+\s*=', '', text, flags=re.IGNORECASE)  # Remove event handlers
    
    # Trim whitespace
    text = text.strip()
    
    return text
