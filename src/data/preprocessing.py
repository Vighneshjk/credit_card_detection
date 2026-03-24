import pandas as pd
import numpy as np
from typing import Tuple


def load_data(file_path: str) -> pd.DataFrame:
    """
    Load the credit card fraud dataset.
    
    Args:
        file_path: Path to the CSV file
        
    Returns:
        DataFrame with the loaded data
    """
    return pd.read_csv(file_path)


def feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply feature engineering to the dataset.
    
    Args:
        df: Input DataFrame
        
    Returns:
        DataFrame with engineered features
    """
    df = df.copy()
    
    # Log transform Amount to reduce skewness
    df['Amount_Log'] = np.log1p(df['Amount'])
    
    # Extract Hour from Time (Time is in seconds, convert to hours)
    df['Hour'] = (df['Time'] // 3600) % 24
    
    # Drop original Time and Amount columns
    df = df.drop(['Time', 'Amount'], axis=1)
    
    return df


def separate_features_target(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Separate features and target.
    
    Args:
        df: Input DataFrame
        
    Returns:
        Tuple of (features, target)
    """
    X = df.drop('Class', axis=1)
    y = df['Class']
    return X, y


def preprocess_data(file_path: str) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Complete preprocessing pipeline.
    
    Args:
        file_path: Path to the raw data file
        
    Returns:
        Tuple of (processed_features, target)
    """
    # Load data
    df = load_data(file_path)
    
    # Apply feature engineering
    df_processed = feature_engineering(df)
    
    # Separate features and target
    X, y = separate_features_target(df_processed)
    
    return X, y
