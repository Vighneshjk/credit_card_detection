#!/usr/bin/env python3
"""
Simple drift monitoring script for fraud detection.
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.data.preprocessing import preprocess_data
from src.data.data_splitting import prepare_data_splits
from src.models.persistence import load_all_artifacts

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_reference_data(data_path: str):
    """
    Load reference data for drift monitoring.
    """
    logger.info("Loading reference data...")
    
    # Load and preprocess data
    df = pd.read_csv(data_path)
    df_processed = preprocess_data(df)
    
    # Split data to get training set as reference
    X_train, X_test, y_train, y_test = prepare_data_splits(df_processed, test_size=0.2, random_state=42)
    
    # Combine features and target for reference
    reference_data = X_train.copy()
    reference_data['target'] = y_train
    
    logger.info(f"Reference data loaded: {reference_data.shape}")
    return reference_data

def simulate_production_data(reference_data: pd.DataFrame, drift_factor: float = 0.1):
    """
    Simulate production data with some drift.
    """
    logger.info("Simulating production data with drift...")
    
    # Create production data by adding noise and drift
    production_data = reference_data.copy()
    
    # Add random noise to features
    feature_columns = [col for col in production_data.columns if col != 'target']
    
    for col in feature_columns:
        # Add drift
        noise = np.random.normal(0, drift_factor, size=len(production_data))
        production_data[col] = production_data[col] + noise
    
    # Simulate some change in fraud rate
    fraud_indices = production_data[production_data['target'] == 1].index
    if len(fraud_indices) > 0:
        # Randomly flip some fraud cases to non-fraud
        flip_count = int(len(fraud_indices) * 0.2)  # Flip 20% of fraud cases
        flip_indices = np.random.choice(fraud_indices, flip_count, replace=False)
        production_data.loc[flip_indices, 'target'] = 0
    
    logger.info(f"Production data simulated with drift factor: {drift_factor}")
    return production_data

def analyze_drift(reference_data: pd.DataFrame, production_data: pd.DataFrame):
    """
    Analyze drift between reference and production data.
    """
    logger.info("Analyzing drift...")
    
    feature_columns = [col for col in reference_data.columns if col != 'target']
    
    drift_results = {}
    
    for col in feature_columns:
        # Calculate basic statistics
        ref_mean = reference_data[col].mean()
        prod_mean = production_data[col].mean()
        ref_std = reference_data[col].std()
        prod_std = production_data[col].std()
        
        # Calculate drift metrics
        mean_drift = abs(prod_mean - ref_mean) / ref_std if ref_std > 0 else 0
        std_drift = abs(prod_std - ref_std) / ref_std if ref_std > 0 else 0
        
        drift_results[col] = {
            'reference_mean': ref_mean,
            'production_mean': prod_mean,
            'reference_std': ref_std,
            'production_std': prod_std,
            'mean_drift': mean_drift,
            'std_drift': std_drift
        }
    
    # Analyze target drift
    ref_fraud_rate = reference_data['target'].mean()
    prod_fraud_rate = production_data['target'].mean()
    target_drift = abs(prod_fraud_rate - ref_fraud_rate) / ref_fraud_rate if ref_fraud_rate > 0 else 0
    
    drift_results['target'] = {
        'reference_fraud_rate': ref_fraud_rate,
        'production_fraud_rate': prod_fraud_rate,
        'target_drift': target_drift
    }
    
    return drift_results

def create_drift_visualizations(reference_data: pd.DataFrame, production_data: pd.DataFrame, drift_results: dict):
    """
    Create visualizations for drift analysis.
    """
    logger.info("Creating drift visualizations...")
    
    # Create plots directory
    os.makedirs('drift_plots', exist_ok=True)
    
    # 1. Plot feature distributions for top drifted features
    feature_drift_scores = {}
    for col, metrics in drift_results.items():
        if col != 'target':
            feature_drift_scores[col] = metrics['mean_drift'] + metrics['std_drift']
    
    # Get top 10 drifted features
    top_features = sorted(feature_drift_scores.items(), key=lambda x: x[1], reverse=True)[:10]
    
    fig, axes = plt.subplots(2, 5, figsize=(20, 10))
    fig.suptitle('Top 10 Drifted Features: Reference vs Production', fontsize=16)
    
    for i, (feature, drift_score) in enumerate(top_features):
        row, col = i // 5, i % 5
        ax = axes[row, col]
        
        # Plot distributions
        ax.hist(reference_data[feature], alpha=0.5, label='Reference', bins=50, density=True)
        ax.hist(production_data[feature], alpha=0.5, label='Production', bins=50, density=True)
        ax.set_title(f'{feature} (Drift: {drift_score:.3f})')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('drift_plots/feature_distributions.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # 2. Plot fraud rate drift
    fig, ax = plt.subplots(1, 1, figsize=(10, 6))
    
    fraud_rates = [drift_results['target']['reference_fraud_rate'], 
                  drift_results['target']['production_fraud_rate']]
    labels = ['Reference', 'Production']
    
    bars = ax.bar(labels, fraud_rates, color=['blue', 'red'], alpha=0.7)
    ax.set_ylabel('Fraud Rate')
    ax.set_title(f'Fraud Rate Drift: {drift_results["target"]["target_drift"]:.3f}')
    ax.grid(True, alpha=0.3)
    
    # Add value labels on bars
    for bar, rate in zip(bars, fraud_rates):
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{rate:.4f}', ha='center', va='bottom')
    
    plt.tight_layout()
    plt.savefig('drift_plots/fraud_rate_drift.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # 3. Create drift summary heatmap
    drift_matrix = []
    features = list(feature_drift_scores.keys())[:10]  # Top 10 features
    
    for feature in features:
        metrics = drift_results[feature]
        drift_matrix.append([
            metrics['mean_drift'],
            metrics['std_drift']
        ])
    
    drift_matrix = np.array(drift_matrix).T
    
    fig, ax = plt.subplots(1, 1, figsize=(12, 8))
    sns.heatmap(drift_matrix, 
                xticklabels=features,
                yticklabels=['Mean Drift', 'Std Drift'],
                annot=True, 
                cmap='RdYlBu_r',
                center=0,
                ax=ax)
    ax.set_title('Drift Metrics Heatmap (Top 10 Features)')
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig('drift_plots/drift_heatmap.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    logger.info("Drift visualizations saved to drift_plots/")

def generate_drift_report(drift_results: dict):
    """
    Generate a text report of drift analysis.
    """
    logger.info("Generating drift report...")
    
    report = []
    report.append("=" * 80)
    report.append("DATA DRIFT MONITORING REPORT")
    report.append("=" * 80)
    report.append(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("")
    
    # Target drift
    target_metrics = drift_results['target']
    report.append("TARGET DRIFT:")
    report.append(f"  Reference Fraud Rate: {target_metrics['reference_fraud_rate']:.6f}")
    report.append(f"  Production Fraud Rate: {target_metrics['production_fraud_rate']:.6f}")
    report.append(f"  Target Drift: {target_metrics['target_drift']:.6f}")
    report.append("")
    
    # Feature drift summary
    report.append("FEATURE DRIFT SUMMARY:")
    report.append(f"{'Feature':<20} {'Mean Drift':<12} {'Std Drift':<12} {'Total Drift':<12}")
    report.append("-" * 60)
    
    feature_drift_scores = {}
    for col, metrics in drift_results.items():
        if col != 'target':
            total_drift = metrics['mean_drift'] + metrics['std_drift']
            feature_drift_scores[col] = total_drift
            report.append(f"{col:<20} {metrics['mean_drift']:<12.6f} {metrics['std_drift']:<12.6f} {total_drift:<12.6f}")
    
    # Top drifted features
    report.append("")
    report.append("TOP 10 DRIFTED FEATURES:")
    top_features = sorted(feature_drift_scores.items(), key=lambda x: x[1], reverse=True)[:10]
    for i, (feature, drift_score) in enumerate(top_features, 1):
        report.append(f"  {i}. {feature}: {drift_score:.6f}")
    
    report.append("")
    report.append("RECOMMENDATIONS:")
    
    # Analyze drift severity
    max_drift = max(feature_drift_scores.values()) if feature_drift_scores else 0
    target_drift = target_metrics['target_drift']
    
    if max_drift > 0.5:
        report.append("  ⚠️  HIGH FEATURE DRIFT DETECTED!")
        report.append("     - Consider retraining the model")
        report.append("     - Investigate data pipeline changes")
    elif max_drift > 0.2:
        report.append("  🔶 MODERATE FEATURE DRIFT DETECTED")
        report.append("     - Monitor closely")
        report.append("     - Plan model retraining")
    else:
        report.append("  ✅ LOW FEATURE DRIFT")
        report.append("     - Model performance should be stable")
    
    if target_drift > 0.3:
        report.append("  ⚠️  HIGH TARGET DRIFT DETECTED!")
        report.append("     - Fraud patterns have changed significantly")
        report.append("     - Immediate model retraining recommended")
    elif target_drift > 0.1:
        report.append("  🔶 MODERATE TARGET DRIFT")
        report.append("     - Fraud rate is changing")
        report.append("     - Consider model update")
    else:
        report.append("  ✅ LOW TARGET DRIFT")
        report.append("     - Fraud rate is stable")
    
    report.append("")
    report.append("=" * 80)
    
    # Save report
    report_text = "\n".join(report)
    with open('drift_report.txt', 'w') as f:
        f.write(report_text)
    
    logger.info("Drift report saved to drift_report.txt")
    print(report_text)

def main():
    """
    Main drift monitoring pipeline.
    """
    logger.info("Starting drift monitoring pipeline...")
    
    try:
        # Load reference data
        data_path = "data/creditcard.csv"
        reference_data = load_reference_data(data_path)
        
        # Simulate production data
        production_data = simulate_production_data(reference_data, drift_factor=0.15)
        
        # Analyze drift
        drift_results = analyze_drift(reference_data, production_data)
        
        # Create visualizations
        create_drift_visualizations(reference_data, production_data, drift_results)
        
        # Generate report
        generate_drift_report(drift_results)
        
        logger.info("Drift monitoring pipeline completed successfully!")
        
    except Exception as e:
        logger.error(f"Drift monitoring pipeline failed: {str(e)}")
        raise

if __name__ == "__main__":
    main()
