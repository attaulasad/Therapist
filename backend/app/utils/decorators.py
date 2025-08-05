from functools import wraps
from flask import request, jsonify, current_app
from datetime import datetime, timedelta
import json

# Redis client for rate limiting (optional)
redis_client = None
try:
    import redis
    redis_client = redis.Redis(
        host=current_app.config.get('REDIS_HOST', 'localhost'),
        port=current_app.config.get('REDIS_PORT', 6379),
        db=0,
        decode_responses=True
    )
    # Test connection
    redis_client.ping()
except ImportError:
    # Redis not installed, rate limiting will be disabled
    redis_client = None
except Exception:
    # Redis connection failed, rate limiting will be disabled
    redis_client = None


def validate_json(required_fields):
    """Decorator to validate JSON request body."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not request.is_json:
                return jsonify({'error': 'Request must be JSON'}), 400
            
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No JSON data provided'}), 400
            
            for field in required_fields:
                if field not in data or (data[field] is None or data[field] == ''):
                    return jsonify({'error': f'Missing required field: {field}'}), 400
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def rate_limit(max_attempts=5, window=300):
    """Rate limiting decorator."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not redis_client:
                # If Redis is not available, skip rate limiting
                current_app.logger.warning("Redis not available, skipping rate limit")
                return f(*args, **kwargs)
            
            # Use IP address and endpoint as identifier
            identifier = f"{request.remote_addr}:{f.__name__}"
            key = f"rate_limit:{identifier}"
            
            try:
                current_attempts = redis_client.get(key)
                if current_attempts is None:
                    # First request
                    redis_client.setex(key, window, 1)
                    return f(*args, **kwargs)
                
                current_attempts = int(current_attempts)
                if current_attempts >= max_attempts:
                    return jsonify({
                        'error': 'Rate limit exceeded. Please try again later.',
                        'retry_after': redis_client.ttl(key)
                    }), 429
                
                # Increment counter
                redis_client.incr(key)
                return f(*args, **kwargs)
                
            except Exception as e:
                current_app.logger.error(f"Rate limiting error: {str(e)}")
                # If rate limiting fails, allow the request
                return f(*args, **kwargs)
        
        return decorated_function
    return decorator


def admin_required(f):
    """Decorator to require admin privileges."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask_jwt_extended import get_jwt_identity, jwt_required
        from app.models.user import User
        
        # First verify JWT
        jwt_required()(lambda: None)()
        
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not getattr(user, 'is_admin', False):
            return jsonify({'error': 'Admin privileges required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function


def log_user_activity(activity_type):
    """Decorator to log user activities."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from flask_jwt_extended import get_jwt_identity, jwt_required
            
            try:
                # Get user if authenticated
                user_id = None
                try:
                    jwt_required()(lambda: None)()
                    user_id = get_jwt_identity()
                except:
                    pass
                
                # Log the activity
                activity_log = {
                    'user_id': user_id,
                    'activity_type': activity_type,
                    'endpoint': f.__name__,
                    'ip_address': request.environ.get('HTTP_X_REAL_IP', request.remote_addr),
                    'user_agent': request.headers.get('User-Agent'),
                    'timestamp': datetime.utcnow().isoformat()
                }
                
                current_app.logger.info(f"User activity: {json.dumps(activity_log)}")
                
            except Exception as e:
                current_app.logger.error(f"Activity logging error: {str(e)}")
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def require_verified_email(f):
    """Decorator to require verified email."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask_jwt_extended import get_jwt_identity, jwt_required
        from app.models.user import User
        
        jwt_required()(lambda: None)()
        
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_verified:
            return jsonify({'error': 'Email verification required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function


def optional_jwt_required(f):
    """Decorator for optional JWT authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
        
        try:
            verify_jwt_in_request(optional=True)
            user_id = get_jwt_identity()
        except:
            user_id = None
        
        return f(user_id=user_id, *args, **kwargs)
    return decorated_function


def validate_content_type(content_type='application/json'):
    """Decorator to validate content type."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if request.content_type != content_type:
                return jsonify({
                    'error': f'Content-Type must be {content_type}'
                }), 400
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def handle_exceptions(f):
    """Decorator to handle and log exceptions."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except Exception as e:
            current_app.logger.error(f"Unhandled exception in {f.__name__}: {str(e)}")
            return jsonify({
                'error': 'An internal error occurred'
            }), 500
    return decorated_function
