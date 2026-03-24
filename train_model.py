#!/usr/bin/env python3
"""
Main training script for credit card fraud detection.
This script trains multiple models and saves the best one.
"""

import os
import sys
import logging
import numpy as np
import pandas as pd

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.data.preprocessing import preprocess_data
from src.data.data_splitting import prepare_data_splits
from src.data.balancing import apply_smote, calculate_scale_pos_weight, print_data_statistics
from src.models.training import train_all_models
from src.models.evaluation import evaluate_all_models, compare_models, get_best_model, optimize_threshold
from src.models.visualization import (
    plot_confusion_matrix, plot_precision_recall_curve_with_threshold,
    plot_multiple_precision_recall_curves
)
from src.models.persistence import save_all_artifacts

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """
    Main training pipeline.
    """
    logger.info("Starting credit card fraud detection training pipeline...")
    
    # Check if data file exists
    data_path = "data/creditcard.csv"
    if not os.path.exists(data_path):
        logger.error(f"Data file not found: {data_path}")
        logger.info("Please download the Kaggle Credit Card Fraud Detection dataset and place it in the data/ folder")
        return
    
    try:
        # 1. Load and preprocess data
        logger.info("Step 1: Loading and preprocessing data...")
        X, y = preprocess_data(data_path)
        logger.info(f"Data loaded successfully. Shape: {X.shape}")
        
        # 2. Split and scale data
        logger.info("Step 2: Splitting and scaling data...")
        X_train_scaled, X_test_scaled, y_train, y_test, scaler = prepare_data_splits(
            X, y, test_size=0.2, random_state=42
        )
        
        # Print data statistics
        print_data_statistics(X_train_scaled, X_test_scaled, y_train, y_test)
        
        # 3. Apply SMOTE to training data
        logger.info("Step 3: Applying SMOTE to balance training data...")
        X_train_balanced, y_train_balanced = apply_smote(X_train_scaled, y_train, random_state=42)
        
        # 4. Calculate scale_pos_weight for XGBoost
        scale_pos_weight = calculate_scale_pos_weight(y_train)
        
        # 5. Train all models
        logger.info("Step 4: Training all models...")
        models = train_all_models(
            X_train_balanced, y_train_balanced,
            X_train_scaled, y_train,  # Use original training data for validation
            scale_pos_weight,
            random_state=42
        )
        
        # 6. Evaluate all models
        logger.info("Step 5: Evaluating all models...")
        all_metrics = evaluate_all_models(models, X_test_scaled, y_test)
        
        # 7. Compare models
        comparison_df = compare_models(all_metrics)
        
        # 8. Get best model based on ROC AUC
        best_model_name, best_model, best_score = get_best_model(
            models, all_metrics, metric='roc_auc'
        )
        
        logger.info(f"Best model: {best_model_name} with ROC AUC: {best_score:.4f}")
        
        # 9. Optimize threshold for best model
        logger.info("Step 6: Optimizing decision threshold...")
        y_pred_proba = best_model.predict_proba(X_test_scaled)[:, 1]
        optimal_threshold, best_f1 = optimize_threshold(y_test, y_pred_proba)
        
        # 10. Create visualizations
        logger.info("Step 7: Creating visualizations...")
        
        # Create models directory for plots
        os.makedirs("models/plots", exist_ok=True)
        
        # Plot confusion matrix for best model
        plot_confusion_matrix(
            best_model, X_test_scaled, y_test,
            model_name=best_model_name,
            save_path="models/plots/confusion_matrix.png"
        )
        
        # Plot precision-recall curve with optimal threshold
        plot_precision_recall_curve_with_threshold(
            best_model, X_test_scaled, y_test,
            optimal_threshold,
            model_name=best_model_name,
            save_path="models/plots/precision_recall_curve.png"
        )
        
        # Plot multiple precision-recall curves
        plot_multiple_precision_recall_curves(
            models, X_test_scaled, y_test,
            save_path="models/plots/all_precision_recall_curves.png"
        )
        
        # 11. Save best model and artifacts
        logger.info("Step 8: Saving model artifacts...")
        save_all_artifacts(
            best_model, scaler, optimal_threshold,
            model_dir="models"
        )
        
        # 12. Save evaluation results
        results_df = pd.DataFrame(all_metrics).T
        results_df.to_csv("models/evaluation_results.csv")
        
        logger.info("Training pipeline completed successfully!")
        logger.info(f"Best model ({best_model_name}) saved to models/")
        logger.info(f"Optimal threshold: {optimal_threshold:.4f}")
        logger.info(f"Best F1 score: {best_f1:.4f}")
        
        # Print final summary
        print("\n" + "="*60)
        print("TRAINING PIPELINE SUMMARY")
        print("="*60)
        print(f"Dataset shape: {X.shape}")
        print(f"Training samples: {len(X_train_scaled)}")
        print(f"Test samples: {len(X_test_scaled)}")
        print(f"Fraud cases in train: {np.sum(y_train)} ({np.mean(y_train)*100:.3f}%)")
        print(f"Fraud cases in test: {np.sum(y_test)} ({np.mean(y_test)*100:.3f}%)")
        print(f"\nBest model: {best_model_name}")
        print(f"Best ROC AUC: {best_score:.4f}")
        print(f"Optimal threshold: {optimal_threshold:.4f}")
        print(f"Best F1 score: {best_f1:.4f}")
        print("="*60)
        
    except Exception as e:
        logger.error(f"Training pipeline failed: {str(e)}")
        raise


if __name__ == "__main__":
    main()
