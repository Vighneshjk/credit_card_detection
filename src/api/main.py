from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from typing import List
import numpy as np
import os
import sys
import logging
from contextlib import asynccontextmanager

# Add the src directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from src.models.persistence import load_all_artifacts

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Credit Card Fraud Detection API",
    description="API for detecting credit card fraud using machine learning",
    version="1.0.0"
)

# Global variables for model artifacts
model = None
scaler = None
threshold = None
feature_names = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Load model artifacts when the application starts.
    """
    load_model_artifacts()
    yield

app = FastAPI(
    title="Credit Card Fraud Detection API",
    description="API for detecting credit card fraud using machine learning",
    version="1.0.0",
    lifespan=lifespan
)


class TransactionFeatures(BaseModel):
    """
    Pydantic model for transaction features.
    """
    features: List[float] = Field(
        ..., 
        min_length=30, 
        max_length=30,
        description="List of 30 transaction features (V1-V28, Amount_Log, Hour)"
    )


class PredictionResponse(BaseModel):
    """
    Pydantic model for prediction response.
    """
    is_fraud: bool
    fraud_probability: float
    threshold_used: float


class HealthResponse(BaseModel):
    """
    Pydantic model for health check response.
    """
    status: str
    model_loaded: bool


def load_model_artifacts():
    """
    Load model artifacts at startup.
    """
    global model, scaler, threshold, feature_names
    
    try:
        # Load artifacts from models directory (relative to project root)
        models_path = os.path.join(os.path.dirname(__file__), '..', '..', 'models')
        model, scaler, threshold = load_all_artifacts(models_path)
        
        # Define feature names (V1-V28, Amount_Log, Hour)
        feature_names = [f'V{i}' for i in range(1, 29)] + ['Amount_Log', 'Hour']
        
        logger.info("Model artifacts loaded successfully")
        logger.info(f"Using threshold: {threshold:.4f}")
        
    except Exception as e:
        logger.error(f"Failed to load model artifacts: {str(e)}")
        raise


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.
    
    Returns:
        Health status of the API
    """
    return HealthResponse(
        status="healthy",
        model_loaded=model is not None
    )


@app.post("/predict", response_model=PredictionResponse)
async def predict_fraud(transaction: TransactionFeatures):
    """
    Predict if a transaction is fraudulent.
    
    Args:
        transaction: Transaction features
        
    Returns:
        Prediction result with fraud probability and threshold used
    """
    if model is None or scaler is None or threshold is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model not loaded"
        )
    
    try:
        # Convert features to numpy array
        features_array = np.array(transaction.features).reshape(1, -1)
        
        # Validate feature count
        if features_array.shape[1] != 30:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Expected 30 features, got {features_array.shape[1]}"
            )
        
        # Scale features
        features_scaled = scaler.transform(features_array)
        
        # Get prediction probability
        fraud_probability = float(model.predict_proba(features_scaled)[0, 1])
        
        # Make prediction using optimal threshold
        is_fraud = fraud_probability >= threshold
        
        # Round probability to 4 decimal places
        fraud_probability_rounded = round(fraud_probability, 4)
        
        return PredictionResponse(
            is_fraud=is_fraud,
            fraud_probability=fraud_probability_rounded,
            threshold_used=threshold
        )
        
    except Exception as e:
        logger.error(f"Prediction error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction failed: {str(e)}"
        )


@app.get("/")
async def root():
    """
    Root endpoint with API information.
    
    Returns:
        Basic API information
    """
    return {
        "message": "Credit Card Fraud Detection API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "predict": "/predict",
            "docs": "/docs"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    # Load model artifacts before starting the server
    load_model_artifacts()
    
    # Start the server
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=False
    )
