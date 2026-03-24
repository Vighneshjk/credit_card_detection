import joblib
import os
from typing import Any, Tuple
import logging

logger = logging.getLogger(__name__)


def save_model(model: Any, model_path: str):
    """
    Save a trained model to disk.
    
    Args:
        model: Trained model
        model_path: Path to save the model
    """
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    
    # Save the model
    joblib.dump(model, model_path)
    logger.info(f"Model saved to {model_path}")


def save_scaler(scaler: Any, scaler_path: str):
    """
    Save a fitted scaler to disk.
    
    Args:
        scaler: Fitted scaler
        scaler_path: Path to save the scaler
    """
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(scaler_path), exist_ok=True)
    
    # Save the scaler
    joblib.dump(scaler, scaler_path)
    logger.info(f"Scaler saved to {scaler_path}")


def save_model_and_scaler(model: Any, scaler: Any, model_path: str, scaler_path: str):
    """
    Save both model and scaler to disk.
    
    Args:
        model: Trained model
        scaler: Fitted scaler
        model_path: Path to save the model
        scaler_path: Path to save the scaler
    """
    save_model(model, model_path)
    save_scaler(scaler, scaler_path)


def load_model(model_path: str) -> Any:
    """
    Load a model from disk.
    
    Args:
        model_path: Path to the saved model
        
    Returns:
        Loaded model
    """
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model file not found: {model_path}")
    
    model = joblib.load(model_path)
    logger.info(f"Model loaded from {model_path}")
    return model


def load_scaler(scaler_path: str) -> Any:
    """
    Load a scaler from disk.
    
    Args:
        scaler_path: Path to the saved scaler
        
    Returns:
        Loaded scaler
    """
    if not os.path.exists(scaler_path):
        raise FileNotFoundError(f"Scaler file not found: {scaler_path}")
    
    scaler = joblib.load(scaler_path)
    logger.info(f"Scaler loaded from {scaler_path}")
    return scaler


def load_model_and_scaler(model_path: str, scaler_path: str) -> Tuple[Any, Any]:
    """
    Load both model and scaler from disk.
    
    Args:
        model_path: Path to the saved model
        scaler_path: Path to the saved scaler
        
    Returns:
        Tuple of (model, scaler)
    """
    model = load_model(model_path)
    scaler = load_scaler(scaler_path)
    return model, scaler


def save_threshold(threshold: float, threshold_path: str):
    """
    Save the optimal threshold to disk.
    
    Args:
        threshold: Optimal threshold value
        threshold_path: Path to save the threshold
    """
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(threshold_path), exist_ok=True)
    
    # Save the threshold
    joblib.dump(threshold, threshold_path)
    logger.info(f"Threshold saved to {threshold_path}")


def load_threshold(threshold_path: str) -> float:
    """
    Load the optimal threshold from disk.
    
    Args:
        threshold_path: Path to the saved threshold
        
    Returns:
        Loaded threshold
    """
    if not os.path.exists(threshold_path):
        raise FileNotFoundError(f"Threshold file not found: {threshold_path}")
    
    threshold = joblib.load(threshold_path)
    logger.info(f"Threshold loaded from {threshold_path}")
    return threshold


def save_all_artifacts(model: Any, scaler: Any, threshold: float, 
                      model_dir: str = "models"):
    """
    Save all model artifacts (model, scaler, threshold) to a directory.
    
    Args:
        model: Trained model
        scaler: Fitted scaler
        threshold: Optimal threshold
        model_dir: Directory to save artifacts
    """
    model_path = os.path.join(model_dir, "best_model.joblib")
    scaler_path = os.path.join(model_dir, "scaler.joblib")
    threshold_path = os.path.join(model_dir, "threshold.joblib")
    
    save_model_and_scaler(model, scaler, model_path, scaler_path)
    save_threshold(threshold, threshold_path)
    
    logger.info(f"All artifacts saved to {model_dir}")


def load_all_artifacts(model_dir: str = "models") -> Tuple[Any, Any, float]:
    """
    Load all model artifacts from a directory.
    
    Args:
        model_dir: Directory containing artifacts
        
    Returns:
        Tuple of (model, scaler, threshold)
    """
    model_path = os.path.join(model_dir, "best_model.joblib")
    scaler_path = os.path.join(model_dir, "scaler.joblib")
    threshold_path = os.path.join(model_dir, "threshold.joblib")
    
    model, scaler = load_model_and_scaler(model_path, scaler_path)
    threshold = load_threshold(threshold_path)
    
    return model, scaler, threshold
