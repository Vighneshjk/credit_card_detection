import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.base import BaseEstimator, TransformerMixin
from typing import Tuple


class DataPreprocessor(BaseEstimator, TransformerMixin):
    """
    Custom preprocessor that handles scaling and can be fitted on training data only.
    """
    
    def __init__(self):
        self.scaler = StandardScaler()
        self.fitted = False
    
    def fit(self, X, y=None):
        """
        Fit the scaler on the training data.
        
        Args:
            X: Training features
            y: Target (ignored)
            
        Returns:
            Self
        """
        self.scaler.fit(X)
        self.fitted = True
        return self
    
    def transform(self, X, y=None):
        """
        Transform the data using the fitted scaler.
        
        Args:
            X: Features to transform
            y: Target (ignored)
            
        Returns:
            Transformed features
        """
        if not self.fitted:
            raise ValueError("Preprocessor must be fitted before transforming data")
        return self.scaler.transform(X)


def split_data(X: pd.DataFrame, y: pd.Series, test_size: float = 0.2, 
               random_state: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """
    Split the data into train and test sets with stratification.
    
    Args:
        X: Features
        y: Target
        test_size: Proportion of data for testing
        random_state: Random seed for reproducibility
        
    Returns:
        Tuple of (X_train, X_test, y_train, y_test)
    """
    return train_test_split(
        X, y, 
        test_size=test_size, 
        random_state=random_state, 
        stratify=y
    )


def scale_features(X_train: pd.DataFrame, X_test: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray, StandardScaler]:
    """
    Scale features using StandardScaler fitted only on training data.
    
    Args:
        X_train: Training features
        X_test: Test features
        
    Returns:
        Tuple of (X_train_scaled, X_test_scaled, fitted_scaler)
    """
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    return X_train_scaled, X_test_scaled, scaler


def prepare_data_splits(X: pd.DataFrame, y: pd.Series, test_size: float = 0.2, 
                        random_state: int = 42) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, StandardScaler]:
    """
    Complete data preparation pipeline: splitting and scaling.
    
    Args:
        X: Features
        y: Target
        test_size: Proportion of data for testing
        random_state: Random seed for reproducibility
        
    Returns:
        Tuple of (X_train_scaled, X_test_scaled, y_train, y_test, fitted_scaler)
    """
    # Split data
    X_train, X_test, y_train, y_test = split_data(X, y, test_size, random_state)
    
    # Scale features
    X_train_scaled, X_test_scaled, scaler = scale_features(X_train, X_test)
    
    return X_train_scaled, X_test_scaled, y_train, y_test, scaler
