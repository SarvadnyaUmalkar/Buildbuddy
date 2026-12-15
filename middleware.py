"""Authentication middleware and role-based token helpers for BuildPath AI"""
import os
from functools import wraps
from flask import request, jsonify
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key')
_serializer = URLSafeTimedSerializer(SECRET_KEY)


def create_token(user_id, role='student'):
    """Generate a signed auth token for the given user ID and role."""
    return _serializer.dumps({'user_id': user_id, 'role': role})


def verify_token(token, max_age=7 * 24 * 3600):
    """Verify and decode a signed auth token."""
    return _serializer.loads(token, max_age=max_age)


def _decode_request_token():
    token = None
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        token = auth_header.split(' ', 1)[1].strip()
    if not token:
        return None, (jsonify({'error': 'Authentication token is missing'}), 401)
    try:
        data = verify_token(token)
        return data, None
    except SignatureExpired:
        return None, (jsonify({'error': 'Token has expired'}), 401)
    except BadSignature:
        return None, (jsonify({'error': 'Invalid token'}), 401)


def token_required(f):
    """Decorator to require Bearer token authentication (Student routes)."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.method == 'OPTIONS':
            return ('', 204)
        data, err = _decode_request_token()
        if err:
            return err
        role = data.get('role', 'student')
        if role != 'student':
            return jsonify({'error': 'Student access required'}), 403
        kwargs['user_id'] = data['user_id']
        return f(*args, **kwargs)
    return decorated


def role_required(*allowed_roles):
    """Decorator to require specific role(s) via Bearer token."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if request.method == 'OPTIONS':
                return ('', 204)
            data, err = _decode_request_token()
            if err:
                return err
            role = data.get('role', 'student')
            if role not in allowed_roles:
                return jsonify({'error': f'Access restricted to {", ".join(allowed_roles)}'}), 403
            kwargs['user_id'] = data['user_id']
            kwargs['user_role'] = role
            return f(*args, **kwargs)
        return decorated
    return decorator
