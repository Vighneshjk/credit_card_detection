import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix, precision_recall_curve, auc
from typing import Any, Optional
import logging

logger = logging.getLogger(__name__)


def plot_confusion_matrix(model: Any, X_test: np.ndarray, y_test: np.ndarray,
                         model_name: str = "Model", save_path: Optional[str] = None):
    """
    Plot confusion matrix for a model.
    
    Args:
        model: Trained model
        X_test: Test features
        y_test: Test target
        model_name: Name of the model
        save_path: Path to save the plot
    """
    # Get predictions
    y_pred = model.predict(X_test)
    cm = confusion_matrix(y_test, y_pred)
    
    # Create plot
    plt.figure(figsize=(8, 6))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=['Not Fraud', 'Fraud'],
                yticklabels=['Not Fraud', 'Fraud'])
    plt.title(f'Confusion Matrix - {model_name}')
    plt.ylabel('True Label')
    plt.xlabel('Predicted Label')
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        logger.info(f"Confusion matrix saved to {save_path}")
    
    plt.show()


def plot_precision_recall_curve(model: Any, X_test: np.ndarray, y_test: np.ndarray,
                               model_name: str = "Model", save_path: Optional[str] = None):
    """
    Plot Precision-Recall curve for a model.
    
    Args:
        model: Trained model
        X_test: Test features
        y_test: Test target
        model_name: Name of the model
        save_path: Path to save the plot
    """
    # Get predicted probabilities
    y_pred_proba = model.predict_proba(X_test)[:, 1]
    
    # Calculate precision-recall curve
    precision, recall, thresholds = precision_recall_curve(y_test, y_pred_proba)
    pr_auc = auc(recall, precision)
    
    # Create plot
    plt.figure(figsize=(10, 6))
    plt.plot(recall, precision, label=f'{model_name} (AUC = {pr_auc:.3f})', linewidth=2)
    plt.xlabel('Recall')
    plt.ylabel('Precision')
    plt.title(f'Precision-Recall Curve - {model_name}')
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    # Add baseline (random classifier)
    baseline_precision = np.sum(y_test) / len(y_test)
    plt.axhline(y=baseline_precision, color='red', linestyle='--', 
                label=f'Baseline ({baseline_precision:.3f})')
    plt.legend()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        logger.info(f"Precision-Recall curve saved to {save_path}")
    
    plt.show()


def plot_precision_recall_curve_with_threshold(model: Any, X_test: np.ndarray, y_test: np.ndarray,
                                             optimal_threshold: float,
                                             model_name: str = "Model", 
                                             save_path: Optional[str] = None):
    """
    Plot Precision-Recall curve with optimal threshold marked.
    
    Args:
        model: Trained model
        X_test: Test features
        y_test: Test target
        optimal_threshold: Optimal threshold value
        model_name: Name of the model
        save_path: Path to save the plot
    """
    # Get predicted probabilities
    y_pred_proba = model.predict_proba(X_test)[:, 1]
    
    # Calculate precision-recall curve
    precision, recall, thresholds = precision_recall_curve(y_test, y_pred_proba)
    pr_auc = auc(recall, precision)
    
    # Find precision and recall at optimal threshold
    optimal_idx = np.argmin(np.abs(thresholds - optimal_threshold))
    optimal_precision = precision[optimal_idx]
    optimal_recall = recall[optimal_idx]
    
    # Create plot
    plt.figure(figsize=(12, 8))
    plt.plot(recall, precision, label=f'{model_name} (AUC = {pr_auc:.3f})', linewidth=2)
    plt.scatter(optimal_recall, optimal_precision, color='red', s=100, zorder=5,
                label=f'Optimal Threshold ({optimal_threshold:.3f})')
    plt.xlabel('Recall')
    plt.ylabel('Precision')
    plt.title(f'Precision-Recall Curve with Optimal Threshold - {model_name}')
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    # Add baseline
    baseline_precision = np.sum(y_test) / len(y_test)
    plt.axhline(y=baseline_precision, color='red', linestyle='--', alpha=0.5,
                label=f'Baseline ({baseline_precision:.3f})')
    plt.legend()
    
    # Add text annotation for optimal point
    plt.annotate(f'Precision: {optimal_precision:.3f}\nRecall: {optimal_recall:.3f}',
                xy=(optimal_recall, optimal_precision),
                xytext=(optimal_recall + 0.05, optimal_precision - 0.05),
                arrowprops=dict(arrowstyle='->', color='red'),
                bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', alpha=0.7))
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        logger.info(f"Precision-Recall curve with threshold saved to {save_path}")
    
    plt.show()


def plot_multiple_precision_recall_curves(models: dict, X_test: np.ndarray, y_test: np.ndarray,
                                         save_path: Optional[str] = None):
    """
    Plot Precision-Recall curves for multiple models.
    
    Args:
        models: Dictionary of trained models
        X_test: Test features
        y_test: Test target
        save_path: Path to save the plot
    """
    plt.figure(figsize=(12, 8))
    
    # Plot baseline
    baseline_precision = np.sum(y_test) / len(y_test)
    plt.axhline(y=baseline_precision, color='red', linestyle='--', alpha=0.5,
                label=f'Baseline ({baseline_precision:.3f})')
    
    # Plot each model
    for model_name, model in models.items():
        y_pred_proba = model.predict_proba(X_test)[:, 1]
        precision, recall, _ = precision_recall_curve(y_test, y_pred_proba)
        pr_auc = auc(recall, precision)
        
        plt.plot(recall, precision, label=f'{model_name} (AUC = {pr_auc:.3f})', linewidth=2)
    
    plt.xlabel('Recall')
    plt.ylabel('Precision')
    plt.title('Precision-Recall Curves - Model Comparison')
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        logger.info(f"Multiple Precision-Recall curves saved to {save_path}")
    
    plt.show()


def plot_feature_importance(model: Any, feature_names: list, model_name: str = "Model",
                           top_n: int = 20, save_path: Optional[str] = None):
    """
    Plot feature importance for tree-based models.
    
    Args:
        model: Trained model with feature_importances_ attribute
        feature_names: List of feature names
        model_name: Name of the model
        top_n: Number of top features to show
        save_path: Path to save the plot
    """
    if not hasattr(model, 'feature_importances_'):
        logger.warning(f"Model {model_name} does not have feature_importances_ attribute")
        return
    
    # Get feature importance
    importance = model.feature_importances_
    feature_importance_df = pd.DataFrame({
        'feature': feature_names,
        'importance': importance
    }).sort_values('importance', ascending=False).head(top_n)
    
    # Create plot
    plt.figure(figsize=(12, 8))
    sns.barplot(data=feature_importance_df, x='importance', y='feature')
    plt.title(f'Top {top_n} Feature Importance - {model_name}')
    plt.xlabel('Importance')
    plt.ylabel('Features')
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        logger.info(f"Feature importance plot saved to {save_path}")
    
    plt.show()
