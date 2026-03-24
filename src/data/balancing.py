import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from typing import Tuple
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def apply_smote(X_train: np.ndarray, y_train: np.ndarray, 
                random_state: int = 42) -> Tuple[np.ndarray, np.ndarray]:
    """
    Apply SMOTE to balance the training data.
    
    Args:
        X_train: Training features
        y_train: Training target
        random_state: Random seed for reproducibility
        
    Returns:
        Tuple of (X_train_balanced, y_train_balanced)
    """
    # Calculate class distribution before SMOTE
    unique, counts = np.unique(y_train, return_counts=True)
    class_distribution = dict(zip(unique, counts))
    logger.info(f"Class distribution before SMOTE: {class_distribution}")
    
    # Apply SMOTE
    smote = SMOTE(random_state=random_state)
    X_train_balanced, y_train_balanced = smote.fit_resample(X_train, y_train)
    
    # Calculate class distribution after SMOTE
    unique_balanced, counts_balanced = np.unique(y_train_balanced, return_counts=True)
    balanced_distribution = dict(zip(unique_balanced, counts_balanced))
    logger.info(f"Class distribution after SMOTE: {balanced_distribution}")
    
    return X_train_balanced, y_train_balanced


def get_class_weights(y: np.ndarray) -> dict:
    """
    Calculate class weights for imbalanced dataset.
    
    Args:
        y: Target array
        
    Returns:
        Dictionary with class weights
    """
    unique, counts = np.unique(y, return_counts=True)
    total_samples = len(y)
    
    # Calculate weights inversely proportional to class frequencies
    class_weights = {}
    for class_label, count in zip(unique, counts):
        class_weights[class_label] = total_samples / (len(unique) * count)
    
    return class_weights


def calculate_scale_pos_weight(y_train: np.ndarray) -> float:
    """
    Calculate scale_pos_weight for XGBoost (ratio of negative to positive samples).
    
    Args:
        y_train: Training target
        
    Returns:
        Scale position weight for XGBoost
    """
    negative_count = np.sum(y_train == 0)
    positive_count = np.sum(y_train == 1)
    
    if positive_count == 0:
        raise ValueError("No positive samples found in training data")
    
    scale_pos_weight = negative_count / positive_count
    logger.info(f"Scale position weight for XGBoost: {scale_pos_weight:.2f}")
    
    return scale_pos_weight


def print_data_statistics(X_train: np.ndarray, X_test: np.ndarray, 
                         y_train: np.ndarray, y_test: np.ndarray):
    """
    Print comprehensive data statistics.
    
    Args:
        X_train: Training features
        X_test: Test features
        y_train: Training target
        y_test: Test target
    """
    print("=== Data Statistics ===")
    print(f"Training set shape: {X_train.shape}")
    print(f"Test set shape: {X_test.shape}")
    print(f"Training fraud cases: {np.sum(y_train)} ({np.mean(y_train)*100:.3f}%)")
    print(f"Test fraud cases: {np.sum(y_test)} ({np.mean(y_test)*100:.3f}%)")
    print(f"Feature count: {X_train.shape[1]}")
    print("========================")
