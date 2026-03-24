#!/usr/bin/env python3
"""
Quick script to verify the dataset format before training.
"""

import pandas as pd
import os
import sys

def verify_dataset():
    """
    Verify the credit card dataset format.
    """
    dataset_path = "data/creditcard.csv"
    
    # Check if file exists
    if not os.path.exists(dataset_path):
        print("❌ Dataset not found!")
        print(f"Please place 'creditcard.csv' in the 'data/' directory")
        print(f"Expected path: {dataset_path}")
        return False
    
    try:
        # Load the dataset
        print("📊 Loading dataset...")
        df = pd.read_csv(dataset_path)
        
        # Check basic properties
        print(f"✅ Dataset loaded successfully!")
        print(f"📏 Shape: {df.shape}")
        print(f"📋 Columns: {list(df.columns)}")
        
        # Check required columns
        required_columns = ['Time', 'V1', 'Amount', 'Class']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            print(f"❌ Missing required columns: {missing_columns}")
            return False
        
        print("✅ All required columns present!")
        
        # Check data types
        print(f"🔢 Data types:")
        print(df.dtypes)
        
        # Check for missing values
        missing_values = df.isnull().sum()
        if missing_values.any():
            print(f"⚠️  Missing values found:")
            print(missing_values[missing_values > 0])
        else:
            print("✅ No missing values!")
        
        # Check class distribution
        class_counts = df['Class'].value_counts()
        print(f"🎯 Class distribution:")
        print(f"   Legitimate (0): {class_counts[0]} ({class_counts[0]/len(df)*100:.3f}%)")
        print(f"   Fraud (1): {class_counts[1]} ({class_counts[1]/len(df)*100:.3f}%)")
        
        # Show sample data
        print(f"📄 Sample data (first 5 rows):")
        print(df.head())
        
        return True
        
    except Exception as e:
        print(f"❌ Error loading dataset: {str(e)}")
        return False

if __name__ == "__main__":
    success = verify_dataset()
    if success:
        print("\n🎉 Dataset verification passed! Ready for training.")
    else:
        print("\n❌ Dataset verification failed. Please fix the issues above.")
        sys.exit(1)
