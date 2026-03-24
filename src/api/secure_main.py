#!/usr/bin/env python3
"""
Secure FastAPI application with authentication and monitoring.
"""

import os
import sys
import logging
import time
import uuid
from datetime import datetime
from contextlib import asynccontextmanager
from typing import List, Dict, Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Security, status, Depends, Request
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import numpy as np
import joblib
import redis
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from src.models.persistence import load_all_artifacts
from src.api.auth import (
    verify_api_key_auth, 
    verify_jwt_auth, 
    get_current_user,
    user_manager,
    rate_limiter,
    session_manager
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Prometheus metrics
REQUEST_COUNT = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('http_request_duration_seconds', 'HTTP request duration')
ACTIVE_CONNECTIONS = Gauge('active_connections', 'Active connections')
PREDICTION_COUNT = Counter('predictions_total', 'Total predictions made')
FRAUD_PREDICTIONS = Counter('fraud_predictions_total', 'Total fraud predictions')
MODEL_ACCURACY = Gauge('model_accuracy', 'Current model accuracy')

# Global variables
model = None
scaler = None
threshold = None
feature_names = None
redis_client = None

# Pydantic models
class TransactionFeatures(BaseModel):
    features: List[float] = Field(min_length=30, max_length=30)

class PredictionResponse(BaseModel):
    is_fraud: bool
    fraud_probability: float
    threshold_used: float
    prediction_id: str
    timestamp: str

class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    redis_connected: bool
    uptime: float
    version: str

class MetricsResponse(BaseModel):
    total_requests: int
    total_predictions: int
    fraud_predictions: int
    avg_response_time: float
    model_accuracy: float

class UserRegistration(BaseModel):
    username: str
    password: str
    role: str = "user"

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    api_key: str
    expires_in: int

# Security schemes
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer = HTTPBearer()

# Application startup
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application on startup"""
    global model, scaler, threshold, feature_names, redis_client
    
    logger.info("Starting Fraud Detection API...")
    
    try:
        # Load model artifacts
        models_path = os.path.join(os.path.dirname(__file__), '..', '..', 'models')
        model, scaler, threshold = load_all_artifacts(models_path)
        
        # Define feature names
        feature_names = [f'V{i}' for i in range(1, 29)] + ['Amount_Log', 'Hour']
        
        logger.info("Model artifacts loaded successfully")
        
        # Connect to Redis
        redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        redis_client.ping()
        logger.info("Redis connection established")
        
        # Set initial metrics
        MODEL_ACCURACY.set(0.9818)  # From training results
        
        logger.info("Application startup completed")
        
    except Exception as e:
        logger.error(f"Failed to initialize application: {str(e)}")
        raise
    
    yield
    
    logger.info("Shutting down application...")

# Initialize FastAPI
app = FastAPI(
    title="Secure Credit Card Fraud Detection API",
    description="Production-ready API with authentication, monitoring, and rate limiting",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# Metrics middleware
@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start_time = time.time()
    
    # Increment active connections
    ACTIVE_CONNECTIONS.inc()
    
    try:
        response = await call_next(request)
        
        # Record metrics
        duration = time.time() - start_time
        REQUEST_DURATION.observe(duration)
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=request.url.path,
            status=response.status_code
        ).inc()
        
        return response
    
    finally:
        # Decrement active connections
        ACTIVE_CONNECTIONS.dec()

# Authentication dependencies
async def get_current_user_api(api_key: str = Security(api_key_header)) -> Dict[str, Any]:
    """Get current user using API key"""
    return await verify_api_key_auth(api_key)

async def get_current_user_jwt(credentials: HTTPAuthorizationCredentials = Security(bearer)) -> Dict[str, Any]:
    """Get current user using JWT token"""
    return await verify_jwt_auth(credentials)

# Health check endpoint
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        uptime = time.time() - app.state.start_time if hasattr(app.state, 'start_time') else 0
        
        redis_status = False
        if redis_client:
            try:
                redis_client.ping()
                redis_status = True
            except:
                pass
        
        return HealthResponse(
            status="healthy",
            model_loaded=model is not None,
            redis_connected=redis_status,
            uptime=uptime,
            version="2.0.0"
        )
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        raise HTTPException(status_code=503, detail="Service unavailable")

# Metrics endpoint
@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics(current_user: Dict[str, Any] = Depends(get_current_user_api)):
    """Get application metrics"""
    try:
        total_requests = REQUEST_COUNT._value._sum
        total_predictions = PREDICTION_COUNT._value._sum
        fraud_predictions = FRAUD_PREDICTIONS._value._sum
        avg_response_time = REQUEST_DURATION.observe().sum().sum() / total_requests if total_requests > 0 else 0
        model_accuracy = MODEL_ACCURACY._value._value.get()
        
        return MetricsResponse(
            total_requests=total_requests,
            total_predictions=total_predictions,
            fraud_predictions=fraud_predictions,
            avg_response_time=avg_response_time,
            model_accuracy=model_accuracy
        )
    except Exception as e:
        logger.error(f"Failed to get metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve metrics")

# Prometheus metrics endpoint
@app.get("/prometheus")
async def prometheus_metrics():
    """Prometheus metrics endpoint"""
    if not model:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

# Authentication endpoints
@app.post("/auth/register", response_model=LoginResponse)
async def register_user(user_data: UserRegistration):
    """Register new user"""
    try:
        api_key = user_manager.create_user(
            username=user_data.username,
            password=user_data.password,
            role=user_data.role
        )
        
        # Create JWT token
        permissions = user_manager.api_keys[api_key]["permissions"]
        token = user_manager.create_jwt_token(user_data.username, permissions)
        
        return LoginResponse(
            access_token=token,
            token_type="bearer",
            api_key=api_key,
            expires_in=86400  # 24 hours
        )
    except Exception as e:
        logger.error(f"Registration failed: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/auth/login", response_model=LoginResponse)
async def login(login_data: LoginRequest):
    """User login"""
    try:
        user = user_manager.verify_user(login_data.username, login_data.password)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        
        # Get or create API key
        api_key = None
        for key, info in user_manager.api_keys.items():
            if info["username"] == login_data.username:
                api_key = key
                break
        
        if not api_key:
            api_key = user_manager.generate_api_key(login_data.username)
            user_manager.api_keys[api_key] = {
                "username": login_data.username,
                "permissions": user["permissions"],
                "created_at": datetime.now().isoformat()
            }
        
        # Create JWT token
        token = user_manager.create_jwt_token(login_data.username, user["permissions"])
        
        return LoginResponse(
            access_token=token,
            token_type="bearer",
            api_key=api_key,
            expires_in=86400
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Login failed")

# Prediction endpoint
@app.post("/predict", response_model=PredictionResponse)
async def predict_fraud(
    transaction: TransactionFeatures,
    current_user: Dict[str, Any] = Depends(get_current_user_api)
):
    """Predict fraud with authentication and rate limiting"""
    if not model:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    try:
        # Check rate limit for user
        user_key = current_user.get("username", "anonymous")
        if not rate_limiter.is_allowed(f"predict:{user_key}", limit=10, window=60):
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded for predictions"
            )
        
        # Generate prediction ID
        prediction_id = str(uuid.uuid4())
        timestamp = datetime.now().isoformat()
        
        # Convert features to numpy array
        features_array = np.array(transaction.features).reshape(1, -1)
        
        # Scale features
        features_scaled = scaler.transform(features_array)
        
        # Get prediction probability
        fraud_probability = float(model.predict_proba(features_scaled)[0, 1])
        
        # Make prediction using threshold
        is_fraud = fraud_probability >= threshold
        
        # Log prediction
        logger.info(f"Prediction {prediction_id}: {fraud_probability:.4f} -> {'FRAUD' if is_fraud else 'LEGITIMATE'}")
        
        # Update metrics
        PREDICTION_COUNT.inc()
        if is_fraud:
            FRAUD_PREDICTIONS.inc()
        
        # Store prediction in Redis for audit trail
        if redis_client:
            prediction_data = {
                "id": prediction_id,
                "user": current_user.get("username"),
                "timestamp": timestamp,
                "fraud_probability": fraud_probability,
                "is_fraud": is_fraud,
                "threshold": threshold
            }
            redis_client.hset(f"prediction:{prediction_id}", mapping=prediction_data)
            redis_client.expire(f"prediction:{prediction_id}", 86400)  # 24 hours
        
        return PredictionResponse(
            is_fraud=is_fraud,
            fraud_probability=round(fraud_probability, 4),
            threshold_used=threshold,
            prediction_id=prediction_id,
            timestamp=timestamp
        )
        
    except Exception as e:
        logger.error(f"Prediction failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")

# Batch prediction endpoint
@app.post("/predict/batch")
async def predict_batch(
    transactions: List[TransactionFeatures],
    current_user: Dict[str, Any] = Depends(get_current_user_jwt)
):
    """Batch prediction with JWT authentication"""
    if not model:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    if len(transactions) > 100:
        raise HTTPException(status_code=400, detail="Batch size cannot exceed 100")
    
    try:
        # Check rate limit for batch
        user_key = current_user.get("username", "anonymous")
        if not rate_limiter.is_allowed(f"batch:{user_key}", limit=5, window=60):
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded for batch predictions"
            )
        
        results = []
        for i, transaction in enumerate(transactions):
            # Convert features to numpy array
            features_array = np.array(transaction.features).reshape(1, -1)
            
            # Scale features
            features_scaled = scaler.transform(features_array)
            
            # Get prediction probability
            fraud_probability = float(model.predict_proba(features_scaled)[0, 1])
            
            # Make prediction using threshold
            is_fraud = fraud_probability >= threshold
            
            results.append({
                "index": i,
                "is_fraud": is_fraud,
                "fraud_probability": round(fraud_probability, 4),
                "threshold_used": threshold
            })
            
            # Update metrics
            PREDICTION_COUNT.inc()
            if is_fraud:
                FRAUD_PREDICTIONS.inc()
        
        return {"predictions": results, "total": len(results)}
        
    except Exception as e:
        logger.error(f"Batch prediction failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")

# User management endpoints
@app.get("/user/profile")
async def get_user_profile(current_user: Dict[str, Any] = Depends(get_current_user_jwt)):
    """Get current user profile"""
    return {
        "username": current_user.get("username"),
        "permissions": current_user.get("permissions", []),
        "authenticated": True
    }

@app.get("/user/api-keys")
async def get_user_api_keys(current_user: Dict[str, Any] = Depends(get_current_user_jwt)):
    """Get user API keys"""
    username = current_user.get("username")
    user_keys = []
    
    for api_key, info in user_manager.api_keys.items():
        if info["username"] == username:
            user_keys.append({
                "api_key": api_key[:8] + "..." + api_key[-8:],  # Masked
                "created_at": info["created_at"],
                "permissions": info["permissions"]
            })
    
    return {"api_keys": user_keys}

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Secure Credit Card Fraud Detection API",
        "version": "2.0.0",
        "endpoints": {
            "health": "/health",
            "predict": "/predict",
            "predict_batch": "/predict/batch",
            "metrics": "/metrics",
            "auth_login": "/auth/login",
            "auth_register": "/auth/register",
            "docs": "/docs",
            "prometheus": "/prometheus"
        }
    }

# Store start time
app.state.start_time = time.time()

if __name__ == "__main__":
    uvicorn.run(
        "secure_main:app",
        host="0.0.0.0",
        port=8000,
        workers=4,
        log_level="info",
        access_log=True
    )
