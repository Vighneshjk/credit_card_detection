#!/usr/bin/env python3
"""
API security middleware for fraud detection system.
"""

import os
import sys
import logging
import time
import hashlib
import hmac
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
from functools import wraps
import redis
import jwt
from fastapi import HTTPException, Request, Response
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
import ipaddress
from collections import defaultdict

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.api.auth import user_manager, rate_limiter, session_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SecurityConfig:
    """Security configuration"""
    
    def __init__(self):
        self.config = {
            # Rate limiting
            "rate_limit_enabled": os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true",
            "default_rate_limit": int(os.getenv("DEFAULT_RATE_LIMIT", "100")),  # requests per minute
            "auth_rate_limit": int(os.getenv("AUTH_RATE_LIMIT", "20")),  # requests per minute
            "predict_rate_limit": int(os.getenv("PREDICT_RATE_LIMIT", "10")),  # requests per minute
            
            # IP filtering
            "ip_whitelist_enabled": os.getenv("IP_WHITELIST_ENABLED", "false").lower() == "true",
            "ip_blacklist_enabled": os.getenv("IP_BLACKLIST_ENABLED", "true").lower() == "true",
            "allowed_ips": os.getenv("ALLOWED_IPS", "").split(",") if os.getenv("ALLOWED_IPS") else [],
            "blocked_ips": os.getenv("BLOCKED_IPS", "").split(",") if os.getenv("BLOCKED_IPS") else [],
            
            # Request validation
            "max_request_size": int(os.getenv("MAX_REQUEST_SIZE", "10485760")),  # 10MB
            "allowed_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allowed_content_types": ["application/json", "multipart/form-data", "application/x-www-form-urlencoded"],
            
            # Authentication
            "auth_required": os.getenv("AUTH_REQUIRED", "true").lower() == "true",
            "jwt_secret": os.getenv("JWT_SECRET_KEY", "your-secret-key"),
            "jwt_algorithm": "HS256",
            "jwt_expiration_hours": int(os.getenv("JWT_EXPIRATION_HOURS", "24")),
            
            # Security headers
            "security_headers_enabled": os.getenv("SECURITY_HEADERS_ENABLED", "true").lower() == "true",
            
            # Audit logging
            "audit_logging_enabled": os.getenv("AUDIT_LOGGING_ENABLED", "true").lower() == "true",
        }

class RateLimiter:
    """Advanced rate limiting with multiple strategies"""
    
    def __init__(self, redis_client: redis.Redis, config: SecurityConfig):
        self.redis_client = redis_client
        self.config = config.config
        self.limiters = {
            "default": self.create_limiter("default", self.config["default_rate_limit"]),
            "auth": self.create_limiter("auth", self.config["auth_rate_limit"]),
            "predict": self.create_limiter("predict", self.config["predict_rate_limit"]),
        }
    
    def create_limiter(self, name: str, limit: int) -> Dict[str, Any]:
        """Create a rate limiter configuration"""
        return {
            "name": name,
            "limit": limit,
            "window": 60,  # 1 minute
            "burst": limit // 2,  # Allow burst
        }
    
    def is_allowed(self, key: str, limiter_name: str = "default") -> tuple[bool, Dict[str, Any]]:
        """Check if request is allowed"""
        if not self.config["rate_limit_enabled"]:
            return True, {"allowed": True, "limit": float('inf')}
        
        limiter = self.limiters.get(limiter_name, self.limiters["default"])
        current_time = int(time.time())
        window_start = current_time - limiter["window"]
        
        # Clean old entries
        self.redis_client.zremrangebyscore(key, 0, window_start)
        
        # Check current count
        current_count = self.redis_client.zcard(key)
        
        # Check if over limit
        if current_count >= limiter["limit"]:
            return False, {
                "allowed": False,
                "limit": limiter["limit"],
                "remaining": 0,
                "reset_time": window_start + limiter["window"]
            }
        
        # Add current request
        self.redis_client.zadd(key, {str(current_time): current_time})
        self.redis_client.expire(key, limiter["window"])
        
        remaining = limiter["limit"] - current_count - 1
        
        return True, {
            "allowed": True,
            "limit": limiter["limit"],
            "remaining": remaining,
            "reset_time": current_time + limiter["window"]
        }

class IPFilter:
    """IP filtering for whitelist/blacklist"""
    
    def __init__(self, config: SecurityConfig):
        self.config = config.config
        self.allowed_networks = []
        self.blocked_networks = []
        
        # Parse IP ranges
        if self.config["ip_whitelist_enabled"]:
            for ip in self.config["allowed_ips"]:
                try:
                    self.allowed_networks.append(ipaddress.ip_network(ip.strip()))
                except ValueError:
                    logger.warning(f"Invalid allowed IP range: {ip}")
        
        if self.config["ip_blacklist_enabled"]:
            for ip in self.config["blocked_ips"]:
                try:
                    self.blocked_networks.append(ipaddress.ip_network(ip.strip()))
                except ValueError:
                    logger.warning(f"Invalid blocked IP range: {ip}")
    
    def is_allowed(self, ip_address: str) -> tuple[bool, Optional[str]]:
        """Check if IP is allowed"""
        client_ip = ipaddress.ip_address(ip_address.split(',')[0].strip())
        
        # Check blacklist first
        if self.config["ip_blacklist_enabled"]:
            for network in self.blocked_networks:
                if client_ip in network:
                    return False, f"IP {ip_address} is blocked"
        
        # Check whitelist
        if self.config["ip_whitelist_enabled"] and self.allowed_networks:
            for network in self.allowed_networks:
                if client_ip in network:
                    return True, None
            # If whitelist is enabled and IP not in whitelist, block
            return False, f"IP {ip_address} not in whitelist"
        
        return True, None

class RequestValidator:
    """Request validation and sanitization"""
    
    def __init__(self, config: SecurityConfig):
        self.config = config.config
    
    def validate_request(self, request: Request) -> tuple[bool, Optional[str]]:
        """Validate incoming request"""
        # Check method
        if request.method not in self.config["allowed_methods"]:
            return False, f"Method {request.method} not allowed"
        
        # Check content type for POST/PUT requests
        if request.method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("content-type", "").split(";")[0]
            if content_type not in self.config["allowed_content_types"]:
                return False, f"Content-Type {content_type} not allowed"
        
        # Check content length
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.config["max_request_size"]:
            return False, f"Request too large: {content_length} bytes"
        
        return True, None
    
    def sanitize_input(self, data: Any) -> Any:
        """Sanitize input data"""
        if isinstance(data, dict):
            return {k: self.sanitize_input(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.sanitize_input(item) for item in data]
        elif isinstance(data, str):
            # Basic XSS prevention
            dangerous_chars = ["<", ">", "&", '"', "'", "/"]
            for char in dangerous_chars:
                data = data.replace(char, "")
            return data
        else:
            return data

class AuditLogger:
    """Audit logging for security events"""
    
    def __init__(self, redis_client: redis.Redis, config: SecurityConfig):
        self.redis_client = redis_client
        self.config = config.config
    
    def log_event(self, event_type: str, request: Request, response: Response = None, 
                  user_info: Dict[str, Any] = None, extra_data: Dict[str, Any] = None):
        """Log security event"""
        if not self.config["audit_logging_enabled"]:
            return
        
        try:
            event = {
                "timestamp": datetime.now().isoformat(),
                "event_type": event_type,
                "method": request.method,
                "path": request.url.path,
                "query_params": dict(request.query_params),
                "client_ip": self.get_client_ip(request),
                "user_agent": request.headers.get("user-agent", ""),
                "status_code": response.status_code if response else None,
                "user_info": user_info or {},
                "extra_data": extra_data or {}
            }
            
            # Store in Redis
            event_key = f"audit:{datetime.now().strftime('%Y-%m-%d')}"
            self.redis_client.lpush(event_key, json.dumps(event))
            self.redis_client.expire(event_key, 86400 * 30)  # Keep 30 days
            
            # Also log to file
            logger.info(f"AUDIT: {event_type} - {request.method} {request.url.path} - {self.get_client_ip(request)}")
            
        except Exception as e:
            logger.error(f"Failed to log audit event: {str(e)}")
    
    def get_client_ip(self, request: Request) -> str:
        """Get client IP address"""
        # Check for forwarded headers
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
        
        return request.client.host if request.client else "unknown"

class SecurityMiddleware(BaseHTTPMiddleware):
    """Main security middleware"""
    
    def __init__(self, app, config: SecurityConfig = None):
        super().__init__(app)
        self.config = config or SecurityConfig()
        self.redis_client = redis.Redis(host='redis', port=6379, db=3, decode_responses=True)
        
        # Initialize security components
        self.rate_limiter = RateLimiter(self.redis_client, self.config)
        self.ip_filter = IPFilter(self.config)
        self.request_validator = RequestValidator(self.config)
        self.audit_logger = AuditLogger(self.redis_client, self.config)
        
        # Statistics
        self.stats = defaultdict(int)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request through security pipeline"""
        start_time = time.time()
        client_ip = self.get_client_ip(request)
        
        try:
            # 1. IP Filtering
            ip_allowed, ip_reason = self.ip_filter.is_allowed(client_ip)
            if not ip_allowed:
                self.stats["blocked_ips"] += 1
                self.audit_logger.log_event("ip_blocked", request, extra_data={"reason": ip_reason})
                return self.create_error_response(403, "Access denied from this IP")
            
            # 2. Request Validation
            request_valid, validation_reason = self.request_validator.validate_request(request)
            if not request_valid:
                self.stats["invalid_requests"] += 1
                self.audit_logger.log_event("invalid_request", request, extra_data={"reason": validation_reason})
                return self.create_error_response(400, validation_reason or "Invalid request")
            
            # 3. Rate Limiting
            rate_limit_key = f"rate_limit:{client_ip}:{request.url.path}"
            limiter_type = self.get_limiter_type(request.url.path)
            rate_allowed, rate_info = self.rate_limiter.is_allowed(rate_limit_key, limiter_type)
            
            if not rate_allowed:
                self.stats["rate_limited"] += 1
                self.audit_logger.log_event("rate_limited", request, extra_data=rate_info)
                return self.create_error_response(429, "Rate limit exceeded", {
                    "X-RateLimit-Limit": str(rate_info["limit"]),
                    "X-RateLimit-Remaining": str(rate_info["remaining"]),
                    "X-RateLimit-Reset": str(rate_info["reset_time"])
                })
            
            # 4. Process request
            response = await call_next(request)
            
            # 5. Add security headers
            if self.config["security_headers_enabled"]:
                self.add_security_headers(response)
            
            # 6. Add rate limit headers
            response.headers["X-RateLimit-Limit"] = str(rate_info["limit"])
            response.headers["X-RateLimit-Remaining"] = str(rate_info["remaining"])
            response.headers["X-RateLimit-Reset"] = str(rate_info["reset_time"])
            
            # 7. Log successful request
            self.stats["successful_requests"] += 1
            processing_time = time.time() - start_time
            self.audit_logger.log_event("request_processed", request, response, extra_data={
                "processing_time": processing_time
            })
            
            return response
            
        except Exception as e:
            self.stats["errors"] += 1
            self.audit_logger.log_event("security_error", request, extra_data={"error": str(e)})
            logger.error(f"Security middleware error: {str(e)}")
            return self.create_error_response(500, "Internal server error")
    
    def get_client_ip(self, request: Request) -> str:
        """Get client IP address"""
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
        
        return request.client.host if request.client else "unknown"
    
    def get_limiter_type(self, path: str) -> str:
        """Determine rate limiter type based on path"""
        if path.startswith("/auth/"):
            return "auth"
        elif path.startswith("/predict"):
            return "predict"
        else:
            return "default"
    
    def add_security_headers(self, response: Response):
        """Add security headers to response"""
        headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
        }
        
        for header, value in headers.items():
            response.headers[header] = value
    
    def create_error_response(self, status_code: int, message: str, headers: Dict[str, str] = None) -> Response:
        """Create error response"""
        from fastapi.responses import JSONResponse
        
        content = {
            "error": True,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "path": "",
        }
        
        response = JSONResponse(
            status_code=status_code,
            content=content
        )
        
        if headers:
            for header, value in headers.items():
                response.headers[header] = value
        
        return response
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get security statistics"""
        return dict(self.stats)

# Decorators for authentication
def require_auth(auth_type: str = "api_key"):
    """Decorator to require authentication"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # This would be integrated with FastAPI dependency injection
            return func(*args, **kwargs)
        return wrapper
    return decorator

def require_permission(permission: str):
    """Decorator to require specific permission"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # This would be integrated with FastAPI dependency injection
            return func(*args, **kwargs)
        return wrapper
    return decorator

# Security utilities
def generate_api_key() -> str:
    """Generate secure API key"""
    import secrets
    return f"fd_{secrets.token_urlsafe(32)}"

def hash_api_key(api_key: str) -> str:
    """Hash API key for storage"""
    return hashlib.sha256(api_key.encode()).hexdigest()

def verify_api_key(api_key: str, hashed_key: str) -> bool:
    """Verify API key against hash"""
    return hmac.compare_digest(hash_api_key(api_key), hashed_key)

def create_jwt_token(payload: Dict[str, Any]) -> str:
    """Create JWT token"""
    config = SecurityConfig()
    payload["exp"] = datetime.utcnow() + timedelta(hours=config.config["jwt_expiration_hours"])
    payload["iat"] = datetime.utcnow()
    
    return jwt.encode(payload, config.config["jwt_secret"], algorithm=config.config["jwt_algorithm"])

def verify_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify JWT token"""
    config = SecurityConfig()
    try:
        payload = jwt.decode(token, config.config["jwt_secret"], algorithms=[config.config["jwt_algorithm"]])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

# Export security components
__all__ = [
    "SecurityMiddleware",
    "SecurityConfig",
    "RateLimiter",
    "IPFilter",
    "RequestValidator",
    "AuditLogger",
    "require_auth",
    "require_permission",
    "generate_api_key",
    "hash_api_key",
    "verify_api_key",
    "create_jwt_token",
    "verify_jwt_token"
]
