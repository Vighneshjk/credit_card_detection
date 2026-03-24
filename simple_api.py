#!/usr/bin/env python3
"""
Simple API server for fraud detection testing.
"""

import os
import sys
import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# Initialize FastAPI
app = FastAPI(title="Simple Fraud Detection API")

# Load model artifacts
try:
    model = joblib.load("models/best_model.joblib")
    scaler = joblib.load("models/scaler.joblib")
    threshold = joblib.load("models/threshold.joblib")
    print("✅ Model loaded successfully!")
except Exception as e:
    print(f"❌ Error loading model: {e}")
    model = None
    scaler = None
    threshold = None

class TransactionFeatures(BaseModel):
    features: List[float] = Field(min_length=30, max_length=30)

class PredictionResponse(BaseModel):
    is_fraud: bool
    fraud_probability: float
    threshold_used: float

class HealthResponse(BaseModel):
    status: str
    model_loaded: bool

@app.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(
        status="healthy",
        model_loaded=model is not None
    )

@app.post("/predict", response_model=PredictionResponse)
async def predict_fraud(transaction: TransactionFeatures):
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    try:
        # Convert features to numpy array
        features_array = np.array(transaction.features).reshape(1, -1)
        
        # Scale features
        features_scaled = scaler.transform(features_array)
        
        # Get prediction probability
        fraud_probability = float(model.predict_proba(features_scaled)[0, 1])
        
        # Make prediction using threshold
        is_fraud = fraud_probability >= threshold
        
        return PredictionResponse(
            is_fraud=is_fraud,
            fraud_probability=round(fraud_probability, 4),
            threshold_used=threshold
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")

@app.get("/")
async def root():
    return {
        "message": "Simple Fraud Detection API",
        "endpoints": {
            "health": "/health",
            "predict": "/predict",
            "docs": "/docs"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
