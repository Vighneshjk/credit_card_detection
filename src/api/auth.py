#!/usr/bin/env python3
"""
Authentication middleware for fraud detection API.
"""

import os
import jwt
import bcrypt
from datetime import datetime, timedelta
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, Dict, Any
import redis
import logging

logger = logging.getLogger(__name__)

# Configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-here")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# Redis connection for session management
redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)

# Security schemes
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer = HTTPBearer()

class AuthenticationError(Exception):
    """Custom authentication error"""
    pass

class RateLimiter:
    """Rate limiting using Redis"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client
    
    def is_allowed(self, key: str, limit: int, window: int) -> bool:
        """Check if request is allowed based on rate limit"""
        current_time = int(datetime.now().timestamp())
        window_start = current_time - window
        
        # Remove old entries
        self.redis_client.zremrangebyscore(key, 0, window_start)
        
        # Check current count
        current_count = self.redis_client.zcard(key)
        
        if current_count >= limit:
            return False
        
        # Add current request
        self.redis_client.zadd(key, {str(current_time): current_time})
        self.redis_client.expire(key, window)
        
        return True

# Rate limiter instance
rate_limiter = RateLimiter(redis_client)

class UserManager:
    """User management for authentication"""
    
    def __init__(self):
        self.users = {}
        self.api_keys = {}
        self._initialize_default_users()
    
    def _initialize_default_users(self):
        """Initialize default admin user"""
        admin_password = bcrypt.hashpw("admin123".encode('utf-8'), bcrypt.gensalt())
        self.users["admin"] = {
            "username": "admin",
            "password": admin_password,
            "role": "admin",
            "permissions": ["read", "write", "delete", "admin"]
        }
        
        # Generate API key for admin
        admin_api_key = self.generate_api_key("admin")
        self.api_keys[admin_api_key] = {
            "username": "admin",
            "permissions": ["read", "write", "delete", "admin"],
            "created_at": datetime.now().isoformat()
        }
    
    def generate_api_key(self, username: str) -> str:
        """Generate API key for user"""
        import secrets
        api_key = f"fd_{secrets.token_urlsafe(32)}"
        return api_key
    
    def verify_user(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """Verify user credentials"""
        user = self.users.get(username)
        if not user:
            return None
        
        if bcrypt.checkpw(password.encode('utf-8'), user["password"]):
            return user
        
        return None
    
    def verify_api_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        """Verify API key"""
        key_info = self.api_keys.get(api_key)
        if not key_info:
            return None
        
        return key_info
    
    def create_user(self, username: str, password: str, role: str = "user") -> str:
        """Create new user and return API key"""
        if username in self.users:
            raise AuthenticationError("User already exists")
        
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
        permissions = ["read"]
        if role == "admin":
            permissions = ["read", "write", "delete", "admin"]
        elif role == "analyst":
            permissions = ["read", "write"]
        
        self.users[username] = {
            "username": username,
            "password": hashed_password,
            "role": role,
            "permissions": permissions
        }
        
        api_key = self.generate_api_key(username)
        self.api_keys[api_key] = {
            "username": username,
            "permissions": permissions,
            "created_at": datetime.now().isoformat()
        }
        
        return api_key

# User manager instance
user_manager = UserManager()

def create_jwt_token(username: str, permissions: list) -> str:
    """Create JWT token for authenticated user"""
    expiration = datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
    
    payload = {
        "username": username,
        "permissions": permissions,
        "exp": expiration,
        "iat": datetime.utcnow()
    }
    
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)

def verify_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify JWT token"""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("JWT token expired")
        return None
    except jwt.InvalidTokenError:
        logger.warning("Invalid JWT token")
        return None

def check_permissions(required_permissions: list):
    """Decorator to check user permissions"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            # This would be integrated with FastAPI dependency injection
            # For now, we'll implement the basic logic
            return func(*args, **kwargs)
        return wrapper
    return decorator

async def verify_api_key_auth(api_key: str = Security(api_key_header)) -> Optional[Dict[str, Any]]:
    """Verify API key authentication"""
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    # Check rate limit
    client_ip = "unknown"  # Would get from request context
    if not rate_limiter.is_allowed(f"api_key:{api_key}", limit=100, window=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded"
        )
    
    # Verify API key
    key_info = user_manager.verify_api_key(api_key)
    if not key_info:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    return key_info

async def verify_jwt_auth(credentials: HTTPAuthorizationCredentials = Security(bearer)) -> Optional[Dict[str, Any]]:
    """Verify JWT authentication"""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check rate limit
    token = credentials.credentials
    if not rate_limiter.is_allowed(f"jwt:{token}", limit=50, window=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded"
        )
    
    # Verify JWT token
    payload = verify_jwt_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return payload

def get_current_user(auth_info: Dict[str, Any]) -> Dict[str, Any]:
    """Get current user information"""
    return {
        "username": auth_info.get("username"),
        "permissions": auth_info.get("permissions", []),
        "authenticated": True
    }

# Middleware for authentication
class AuthenticationMiddleware:
    """Authentication middleware for FastAPI"""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        # This would be integrated with FastAPI middleware
        # For now, we'll provide the basic structure
        if scope["type"] == "http":
            # Add authentication logic here
            pass
        
        await self.app(scope, receive, send)

# Security utilities
def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    """Verify password against hash"""
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def generate_secure_token(length: int = 32) -> str:
    """Generate secure random token"""
    import secrets
    return secrets.token_urlsafe(length)

# Session management
class SessionManager:
    """Session management using Redis"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client
    
    def create_session(self, user_id: str, session_data: Dict[str, Any]) -> str:
        """Create new session"""
        session_id = generate_secure_token()
        session_key = f"session:{session_id}"
        
        session_data.update({
            "user_id": user_id,
            "created_at": datetime.now().isoformat()
        })
        
        # Store session data with expiration
        self.redis_client.hset(session_key, mapping=session_data)
        self.redis_client.expire(session_key, 86400)  # 24 hours
        
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session data"""
        session_key = f"session:{session_id}"
        session_data = self.redis_client.hgetall(session_key)
        
        if not session_data:
            return None
        
        return dict(session_data)
    
    def delete_session(self, session_id: str) -> bool:
        """Delete session"""
        session_key = f"session:{session_id}"
        return bool(self.redis_client.delete(session_key))

# Session manager instance
session_manager = SessionManager(redis_client)

# Export authentication components
__all__ = [
    "verify_api_key_auth",
    "verify_jwt_auth",
    "get_current_user",
    "create_jwt_token",
    "user_manager",
    "rate_limiter",
    "session_manager",
    "AuthenticationMiddleware",
    "hash_password",
    "verify_password",
    "generate_secure_token"
]
