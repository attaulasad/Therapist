import secrets
import string
from datetime import datetime, timedelta
from flask import current_app
import jwt
import hashlib
import base64


def generate_verification_token():
    """Generate a secure verification token."""
    return secrets.token_urlsafe(32)


def generate_secure_password(length=12):
    """Generate a secure random password."""
    characters = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(characters) for _ in range(length))


def create_jwt_token(payload, expires_in=None):
    """Create a custom JWT token."""
    if expires_in is None:
        expires_in = timedelta(hours=1)
    
    payload['exp'] = datetime.utcnow() + expires_in
    payload['iat'] = datetime.utcnow()
    
    return jwt.encode(
        payload,
        current_app.config['SECRET_KEY'],
        algorithm='HS256'
    )


def verify_jwt_token(token):
    """Verify a custom JWT token."""
    try:
        payload = jwt.decode(
            token,
            current_app.config['SECRET_KEY'],
            algorithms=['HS256']
        )
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def hash_token(token):
    """Create a hash of a token for secure storage."""
    return hashlib.sha256(token.encode()).hexdigest()


def generate_session_id():
    """Generate a unique session ID."""
    return secrets.token_hex(32)


def format_datetime(dt):
    """Format datetime for API responses."""
    if not dt:
        return None
    return dt.isoformat()


def parse_datetime(dt_string):
    """Parse datetime string from API requests."""
    if not dt_string:
        return None
    try:
        return datetime.fromisoformat(dt_string.replace('Z', '+00:00'))
    except ValueError:
        return None


def mask_email(email):
    """Mask email for privacy (e.g., for logging)."""
    if not email or '@' not in email:
        return email
    
    local, domain = email.split('@', 1)
    if len(local) <= 2:
        masked_local = '*' * len(local)
    else:
        masked_local = local[0] + '*' * (len(local) - 2) + local[-1]
    
    return f"{masked_local}@{domain}"


def mask_phone(phone):
    """Mask phone number for privacy."""
    if not phone:
        return phone
    
    # Remove all non-digit characters
    digits = ''.join(filter(str.isdigit, phone))
    
    if len(digits) < 4:
        return '*' * len(digits)
    
    return '*' * (len(digits) - 4) + digits[-4:]


def generate_backup_code():
    """Generate a backup code for 2FA."""
    return secrets.token_hex(4).upper()


def is_safe_url(target):
    """Check if a URL is safe for redirects."""
    from urllib.parse import urlparse, urljoin
    from flask import request
    
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    
    return test_url.scheme in ('http', 'https') and \
           ref_url.netloc == test_url.netloc


def get_client_ip():
    """Get client IP address considering proxies."""
    from flask import request
    
    # Check for forwarded IP first
    forwarded_ips = request.headers.get('X-Forwarded-For')
    if forwarded_ips:
        return forwarded_ips.split(',')[0].strip()
    
    # Check for real IP
    real_ip = request.headers.get('X-Real-IP')
    if real_ip:
        return real_ip
    
    # Fall back to remote address
    return request.remote_addr


def calculate_password_strength(password):
    """Calculate password strength score (0-100)."""
    if not password:
        return 0
    
    score = 0
    
    # Length scoring
    if len(password) >= 8:
        score += 25
    if len(password) >= 12:
        score += 10
    if len(password) >= 16:
        score += 10
    
    # Character variety scoring
    if any(c.islower() for c in password):
        score += 10
    if any(c.isupper() for c in password):
        score += 10
    if any(c.isdigit() for c in password):
        score += 10
    if any(c in '!@#$%^&*(),.?":{}|<>' for c in password):
        score += 15
    
    # Complexity bonus
    char_types = sum([
        any(c.islower() for c in password),
        any(c.isupper() for c in password),
        any(c.isdigit() for c in password),
        any(not c.isalnum() for c in password)
    ])
    
    if char_types >= 3:
        score += 10
    
    return min(score, 100)


def get_password_strength_text(score):
    """Get text description of password strength."""
    if score < 30:
        return "Weak"
    elif score < 60:
        return "Fair"
    elif score < 80:
        return "Good"
    else:
        return "Strong"


def generate_csrf_token():
    """Generate CSRF token."""
    return secrets.token_hex(16)


def time_ago(dt):
    """Get human-readable time difference."""
    if not dt:
        return "Never"
    
    now = datetime.utcnow()
    diff = now - dt
    
    if diff.days > 0:
        return f"{diff.days} day{'s' if diff.days != 1 else ''} ago"
    elif diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    elif diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    else:
        return "Just now"


def slugify(text):
    """Convert text to URL-friendly slug."""
    import re
    
    # Convert to lowercase and replace spaces with hyphens
    text = re.sub(r'[^\w\s-]', '', text.lower())
    text = re.sub(r'[-\s]+', '-', text)
    
    return text.strip('-')


def validate_file_upload(file, allowed_extensions, max_size_mb=5):
    """Validate file upload."""
    if not file or not file.filename:
        return False, "No file provided"
    
    # Check file extension
    if '.' not in file.filename:
        return False, "File must have an extension"
    
    ext = file.filename.rsplit('.', 1)[1].lower()
    if ext not in allowed_extensions:
        return False, f"File type not allowed. Allowed types: {', '.join(allowed_extensions)}"
    
    # Check file size (if we can)
    try:
        file.seek(0, 2)  # Seek to end
        size = file.tell()
        file.seek(0)  # Reset position
        
        max_size_bytes = max_size_mb * 1024 * 1024
        if size > max_size_bytes:
            return False, f"File too large. Maximum size: {max_size_mb}MB"
    except:
        pass  # If we can't check size, continue
    
    return True, "File is valid"


def sanitize_filename(filename):
    """Sanitize filename for safe storage."""
    import re
    
    # Keep only alphanumeric characters, dots, hyphens, and underscores
    filename = re.sub(r'[^a-zA-Z0-9.-_]', '', filename)
    
    # Limit length
    if len(filename) > 255:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:250] + ('.' + ext if ext else '')
    
    return filename


def generate_api_key():
    """Generate API key."""
    return f"ak_{secrets.token_urlsafe(32)}"


def format_file_size(size_bytes):
    """Format file size in human readable format."""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    import math
    i = int(math.floor(math.log(size_bytes, 1024)))
    p = math.pow(1024, i)
    s = round(size_bytes / p, 2)
    
    return f"{s} {size_names[i]}"