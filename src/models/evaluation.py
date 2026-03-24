import numpy as np
import pandas as pd
from sklearn.metrics import (
    classification_report, roc_auc_score, average_precision_score,
    confusion_matrix, precision_recall_curve, f1_score
)
from typing import Dict, Tuple, Any
import logging

logger = logging.getLogger(__name__)


def evaluate_model(model: Any, X_test: np.ndarray, y_test: np.ndarray, 
                  model_name: str = "Model") -> Dict[str, float]:
    """
    Evaluate a model using multiple metrics.
    
    Args:
        model: Trained model
        X_test: Test features
        y_test: Test target
        model_name: Name of the model for logging
        
    Returns:
        Dictionary containing evaluation metrics
    """
    logger.info(f"Evaluating {model_name}...")
    
    # Get predictions
    y_pred_proba = model.predict_proba(X_test)[:, 1]
    y_pred = model.predict(X_test)
    
    # Calculate metrics
    metrics = {
        'roc_auc': roc_auc_score(y_test, y_pred_proba),
        'average_precision': average_precision_score(y_test, y_pred_proba),
        'f1': f1_score(y_test, y_pred)
    }
    
    logger.info(f"{model_name} - ROC AUC: {metrics['roc_auc']:.4f}, "
               f"Average Precision: {metrics['average_precision']:.4f}, "
               f"F1 Score: {metrics['f1']:.4f}")
    
    return metrics


def print_classification_report(model: Any, X_test: np.ndarray, y_test: np.ndarray,
                               model_name: str = "Model"):
    """
    Print detailed classification report.
    
    Args:
        model: Trained model
        X_test: Test features
        y_test: Test target
        model_name: Name of the model
    """
    logger.info(f"Classification Report for {model_name}:")
    
    y_pred = model.predict(X_test)
    report = classification_report(y_test, y_pred, target_names=['Not Fraud', 'Fraud'])
    print(f"\n=== {model_name} Classification Report ===")
    print(report)
    print("=" * 50)


def get_confusion_matrix(model: Any, X_test: np.ndarray, y_test: np.ndarray) -> np.ndarray:
    """
    Get confusion matrix for a model.
    
    Args:
        model: Trained model
        X_test: Test features
        y_test: Test target
        
    Returns:
        Confusion matrix
    """
    y_pred = model.predict(X_test)
    return confusion_matrix(y_test, y_pred)


def optimize_threshold(y_true: np.ndarray, y_pred_proba: np.ndarray) -> Tuple[float, float]:
    """
    Find the optimal threshold that maximizes F1 score.
    
    Args:
        y_true: True labels
        y_pred_proba: Predicted probabilities
        
    Returns:
        Tuple of (optimal_threshold, best_f1_score)
    """
    precisions, recalls, thresholds = precision_recall_curve(y_true, y_pred_proba)
    
    # Calculate F1 scores for each threshold
    f1_scores = 2 * (precisions * recalls) / (precisions + recalls)
    
    # Find the threshold that maximizes F1 score
    best_idx = np.argmax(f1_scores)
    best_threshold = thresholds[best_idx]
    best_f1 = f1_scores[best_idx]
    
    logger.info(f"Optimal threshold: {best_threshold:.4f}, Best F1 score: {best_f1:.4f}")
    
    return best_threshold, best_f1


def evaluate_all_models(models: Dict[str, Any], X_test: np.ndarray, y_test: np.ndarray) -> Dict[str, Dict[str, float]]:
    """
    Evaluate all models and return their metrics.
    
    Args:
        models: Dictionary of trained models
        X_test: Test features
        y_test: Test target
        
    Returns:
        Dictionary containing metrics for all models
    """
    all_metrics = {}
    
    for model_name, model in models.items():
        # Print classification report
        print_classification_report(model, X_test, y_test, model_name)
        
        # Get metrics
        metrics = evaluate_model(model, X_test, y_test, model_name)
        all_metrics[model_name] = metrics
    
    return all_metrics


def compare_models(all_metrics: Dict[str, Dict[str, float]]) -> pd.DataFrame:
    """
    Compare all models and return a DataFrame with their metrics.
    
    Args:
        all_metrics: Dictionary containing metrics for all models
        
    Returns:
        DataFrame with model comparison
    """
    comparison_df = pd.DataFrame(all_metrics).T
    
    print("\n=== Model Comparison ===")
    print(comparison_df.round(4))
    print("=" * 30)
    
    return comparison_df


def get_best_model(models: Dict[str, Any], all_metrics: Dict[str, Dict[str, float]], 
                   metric: str = 'roc_auc') -> Tuple[str, Any, float]:
    """
    Get the best model based on a specified metric.
    
    Args:
        models: Dictionary of trained models
        all_metrics: Dictionary containing metrics for all models
        metric: Metric to use for comparison ('roc_auc', 'average_precision', 'f1')
        
    Returns:
        Tuple of (best_model_name, best_model, best_score)
    """
    best_model_name = max(all_metrics.keys(), key=lambda x: all_metrics[x][metric])
    best_model = models[best_model_name]
    best_score = all_metrics[best_model_name][metric]
    
    logger.info(f"Best model: {best_model_name} with {metric}: {best_score:.4f}")
    
    return best_model_name, best_model, best_score
