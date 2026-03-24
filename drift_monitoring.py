#!/usr/bin/env python3
"""
Drift monitoring script for credit card fraud detection.
This script uses evidently to monitor data and model drift.
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.data.preprocessing import preprocess_data
from src.data.data_splitting import prepare_data_splits
from src.models.persistence import load_all_artifacts

from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, ClassificationPreset
from evidently.ui.dashboard import Dashboard
from evidently.ui.workspace import Workspace

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_reference_data(data_path: str):
    """
    Load reference data for drift monitoring.
    
    Args:
        data_path: Path to the dataset
        
    Returns:
        Tuple of (reference_features, reference_target)
    """
    logger.info("Loading reference data...")
    
    # Preprocess data
    X, y = preprocess_data(data_path)
    
    # Split data to get reference set (training data)
    X_train, X_test, y_train, y_test, _ = prepare_data_splits(X, y, test_size=0.2, random_state=42)
    
    # Combine features and target for evidently
    reference_data = pd.DataFrame(X_train)
    reference_data['target'] = y_train.values
    reference_data['prediction'] = y_train.values  # Use actual target as prediction for reference
    
    logger.info(f"Reference data loaded: {reference_data.shape}")
    
    return reference_data


def load_production_data(production_data_path: str, model, scaler):
    """
    Load and prepare production data for drift monitoring.
    
    Args:
        production_data_path: Path to production data
        model: Trained model
        scaler: Fitted scaler
        
    Returns:
        Production data with predictions
    """
    logger.info("Loading production data...")
    
    # Preprocess data
    X, y = preprocess_data(production_data_path)
    
    # Scale features
    X_scaled = scaler.transform(X)
    
    # Get predictions
    y_pred_proba = model.predict_proba(X_scaled)[:, 1]
    y_pred = (y_pred_proba >= 0.5).astype(int)  # Use default threshold for monitoring
    
    # Combine features and target for evidently
    production_data = pd.DataFrame(X)
    production_data['target'] = y.values
    production_data['prediction'] = y_pred
    
    logger.info(f"Production data loaded: {production_data.shape}")
    
    return production_data


def create_data_drift_report(reference_data: pd.DataFrame, production_data: pd.DataFrame, 
                           output_path: str = "drift_report.html"):
    """
    Create a data drift report.
    
    Args:
        reference_data: Reference dataset
        production_data: Production dataset
        output_path: Path to save the report
    """
    logger.info("Creating data drift report...")
    
    # Create report with data drift preset
    report = Report(metrics=[DataDriftPreset()])
    
    # Run the report
    report.run(reference_data=reference_data, current_data=production_data)
    
    # Save the report
    report.save_html(output_path)
    
    logger.info(f"Data drift report saved to {output_path}")


def create_classification_drift_report(reference_data: pd.DataFrame, production_data: pd.DataFrame,
                                     output_path: str = "classification_drift_report.html"):
    """
    Create a classification performance drift report.
    
    Args:
        reference_data: Reference dataset
        production_data: Production dataset
        output_path: Path to save the report
    """
    logger.info("Creating classification drift report...")
    
    # Create report with classification preset
    report = Report(metrics=[ClassificationPreset()])
    
    # Run the report
    report.run(reference_data=reference_data, current_data=production_data)
    
    # Save the report
    report.save_html(output_path)
    
    logger.info(f"Classification drift report saved to {output_path}")


def create_comprehensive_drift_report(reference_data: pd.DataFrame, production_data: pd.DataFrame,
                                    output_dir: str = "drift_reports"):
    """
    Create comprehensive drift reports.
    
    Args:
        reference_data: Reference dataset
        production_data: Production dataset
        output_dir: Directory to save reports
    """
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate timestamp for reports
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create data drift report
    data_drift_path = os.path.join(output_dir, f"data_drift_{timestamp}.html")
    create_data_drift_report(reference_data, production_data, data_drift_path)
    
    # Create classification drift report
    classification_drift_path = os.path.join(output_dir, f"classification_drift_{timestamp}.html")
    create_classification_drift_report(reference_data, production_data, classification_drift_path)
    
    logger.info(f"Comprehensive drift reports saved to {output_dir}")


def simulate_production_data(reference_data: pd.DataFrame, drift_factor: float = 0.1) -> pd.DataFrame:
    """
    Simulate production data with some drift for demonstration.
    
    Args:
        reference_data: Reference dataset
        drift_factor: Factor to introduce drift
        
    Returns:
        Simulated production data
    """
    logger.info("Simulating production data with drift...")
    
    # Create a copy of reference data
    production_data = reference_data.copy()
    
    # Add some drift to numerical features
    feature_columns = [col for col in production_data.columns 
                      if col not in ['target', 'prediction']]
    
    for col in feature_columns:
        # Add random noise to simulate drift
        noise = np.random.normal(0, drift_factor, size=len(production_data))
        production_data[col] = production_data[col] + noise
    
    # Simulate some prediction changes
    production_data['prediction'] = production_data['prediction'].copy()
    # Randomly flip some predictions to simulate model drift
    flip_indices = np.random.choice(
        len(production_data), 
        size=int(len(production_data) * drift_factor * 0.1), 
        replace=False
    )
    production_data.loc[flip_indices, 'prediction'] = 1 - production_data.loc[flip_indices, 'prediction']
    
    logger.info(f"Production data simulated with drift factor: {drift_factor}")
    
    return production_data


def main():
    """
    Main drift monitoring pipeline.
    """
    logger.info("Starting drift monitoring pipeline...")
    
    try:
        # Check if data file exists
        data_path = "data/creditcard.csv"
        if not os.path.exists(data_path):
            logger.error(f"Data file not found: {data_path}")
            logger.info("Please download the Kaggle Credit Card Fraud Detection dataset and place it in the data/ folder")
            return
        
        # Check if model artifacts exist
        if not os.path.exists("models/best_model.joblib"):
            logger.error("Model artifacts not found. Please run train_model.py first.")
            return
        
        # Load model artifacts
        model, scaler, threshold = load_all_artifacts("models")
        
        # Load reference data
        reference_data = load_reference_data(data_path)
        
        # For demonstration, simulate production data
        # In practice, you would load actual production data
        production_data = simulate_production_data(reference_data, drift_factor=0.15)
        
        # Create comprehensive drift reports
        create_comprehensive_drift_report(reference_data, production_data)
        
        logger.info("Drift monitoring pipeline completed successfully!")
        
        # Print summary
        print("\n" + "="*60)
        print("DRIFT MONITORING SUMMARY")
        print("="*60)
        print(f"Reference data shape: {reference_data.shape}")
        print(f"Production data shape: {production_data.shape}")
        print(f"Reference fraud rate: {reference_data['target'].mean():.4f}")
        print(f"Production fraud rate: {production_data['target'].mean():.4f}")
        print(f"Reference prediction rate: {reference_data['prediction'].mean():.4f}")
        print(f"Production prediction rate: {production_data['prediction'].mean():.4f}")
        print("\nReports saved to drift_reports/ directory")
        print("="*60)
        
    except Exception as e:
        logger.error(f"Drift monitoring pipeline failed: {str(e)}")
        raise


if __name__ == "__main__":
    main()
