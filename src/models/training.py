import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import RandomizedSearchCV
from sklearn.metrics import classification_report, roc_auc_score, average_precision_score
from xgboost import XGBClassifier
from typing import Dict, Tuple, Any
import logging

logger = logging.getLogger(__name__)


def train_logistic_regression(X_train: np.ndarray, y_train: np.ndarray, 
                             random_state: int = 42) -> LogisticRegression:
    """
    Train a Logistic Regression model with balanced class weights.
    
    Args:
        X_train: Training features
        y_train: Training target
        random_state: Random seed for reproducibility
        
    Returns:
        Trained Logistic Regression model
    """
    logger.info("Training Logistic Regression model...")
    
    model = LogisticRegression(
        class_weight='balanced',
        random_state=random_state,
        max_iter=1000
    )
    
    model.fit(X_train, y_train)
    logger.info("Logistic Regression training completed")
    
    return model


def train_random_forest(X_train: np.ndarray, y_train: np.ndarray, 
                       random_state: int = 42) -> RandomForestClassifier:
    """
    Train a Random Forest model with balanced class weights.
    
    Args:
        X_train: Training features
        y_train: Training target
        random_state: Random seed for reproducibility
        
    Returns:
        Trained Random Forest model
    """
    logger.info("Training Random Forest model...")
    
    model = RandomForestClassifier(
        n_estimators=100,
        class_weight='balanced',
        random_state=random_state,
        n_jobs=-1
    )
    
    model.fit(X_train, y_train)
    logger.info("Random Forest training completed")
    
    return model


def train_xgboost_basic(X_train: np.ndarray, y_train: np.ndarray, 
                       X_val: np.ndarray, y_val: np.ndarray,
                       scale_pos_weight: float,
                       random_state: int = 42) -> XGBClassifier:
    """
    Train a basic XGBoost model with early stopping.
    
    Args:
        X_train: Training features
        y_train: Training target
        X_val: Validation features
        y_val: Validation target
        scale_pos_weight: Weight for positive class
        random_state: Random seed for reproducibility
        
    Returns:
        Trained XGBoost model
    """
    logger.info("Training XGBoost model...")
    
    model = XGBClassifier(
        n_estimators=300,
        learning_rate=0.05,
        scale_pos_weight=scale_pos_weight,
        random_state=random_state,
        n_jobs=-1,
        eval_metric='logloss'
    )
    
    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        verbose=False
    )
    
    logger.info(f"XGBoost training completed.")
    
    return model


def tune_xgboost_hyperparameters(X_train: np.ndarray, y_train: np.ndarray,
                                scale_pos_weight: float,
                                random_state: int = 42) -> XGBClassifier:
    """
    Tune XGBoost hyperparameters using RandomizedSearchCV.
    
    Args:
        X_train: Training features
        y_train: Training target
        scale_pos_weight: Weight for positive class
        random_state: Random seed for reproducibility
        
    Returns:
        Best XGBoost model from hyperparameter tuning
    """
    logger.info("Tuning XGBoost hyperparameters...")
    
    # Define parameter grid
    param_dist = {
        'n_estimators': [100, 200, 300, 400, 500],
        'max_depth': [3, 4, 5, 6, 7, 8],
        'learning_rate': [0.01, 0.05, 0.1, 0.2],
        'subsample': [0.6, 0.7, 0.8, 0.9, 1.0],
        'colsample_bytree': [0.6, 0.7, 0.8, 0.9, 1.0],
        'gamma': [0, 0.1, 0.2, 0.3, 0.4]
    }
    
    # Create base model
    xgb = XGBClassifier(
        scale_pos_weight=scale_pos_weight,
        random_state=random_state,
        n_jobs=-1,
        eval_metric='logloss'
    )
    
    # Perform randomized search
    random_search = RandomizedSearchCV(
        xgb,
        param_distributions=param_dist,
        n_iter=50,
        cv=3,
        scoring='roc_auc',
        random_state=random_state,
        n_jobs=-1,
        verbose=1
    )
    
    random_search.fit(X_train, y_train)
    
    logger.info(f"Best parameters found: {random_search.best_params_}")
    logger.info(f"Best ROC AUC score: {random_search.best_score_:.4f}")
    
    return random_search.best_estimator_


def train_all_models(X_train: np.ndarray, y_train: np.ndarray,
                    X_val: np.ndarray, y_val: np.ndarray,
                    scale_pos_weight: float,
                    random_state: int = 42) -> Dict[str, Any]:
    """
    Train all three models and return them in a dictionary.
    
    Args:
        X_train: Training features
        y_train: Training target
        X_val: Validation features
        y_val: Validation target
        scale_pos_weight: Weight for positive class
        random_state: Random seed for reproducibility
        
    Returns:
        Dictionary containing all trained models
    """
    models = {}
    
    # Train Logistic Regression
    models['logistic_regression'] = train_logistic_regression(X_train, y_train, random_state)
    
    # Train Random Forest
    models['random_forest'] = train_random_forest(X_train, y_train, random_state)
    
    # Train basic XGBoost
    models['xgboost_basic'] = train_xgboost_basic(
        X_train, y_train, X_val, y_val, scale_pos_weight, random_state
    )
    
    # Train tuned XGBoost
    models['xgboost_tuned'] = tune_xgboost_hyperparameters(
        X_train, y_train, scale_pos_weight, random_state
    )
    
    return models
