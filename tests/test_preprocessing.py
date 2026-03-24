import unittest
import numpy as np
import pandas as pd
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.data.preprocessing import feature_engineering, separate_features_target, preprocess_data


class TestPreprocessing(unittest.TestCase):
    """
    Test cases for data preprocessing functions.
    """
    
    def setUp(self):
        """
        Set up test data.
        """
        # Create sample data
        np.random.seed(42)
        self.sample_data = pd.DataFrame({
            'Time': np.random.randint(0, 86400, 100),
            'V1': np.random.randn(100),
            'V2': np.random.randn(100),
            'V3': np.random.randn(100),
            'Amount': np.random.exponential(100, 100),
            'Class': np.random.choice([0, 1], 100, p=[0.99, 0.01])
        })
        
        # Save sample data to temporary file
        self.temp_file = "test_data.csv"
        self.sample_data.to_csv(self.temp_file, index=False)
    
    def tearDown(self):
        """
        Clean up test data.
        """
        if os.path.exists(self.temp_file):
            os.remove(self.temp_file)
    
    def test_feature_engineering(self):
        """
        Test feature engineering function.
        """
        result = feature_engineering(self.sample_data)
        
        # Check that original columns are preserved except Time and Amount
        self.assertIn('V1', result.columns)
        self.assertIn('V2', result.columns)
        self.assertIn('V3', result.columns)
        self.assertIn('Class', result.columns)
        
        # Check that Time and Amount are dropped
        self.assertNotIn('Time', result.columns)
        self.assertNotIn('Amount', result.columns)
        
        # Check that new features are added
        self.assertIn('Amount_Log', result.columns)
        self.assertIn('Hour', result.columns)
        
        # Check that Amount_Log is log-transformed
        expected_amount_log = np.log1p(self.sample_data['Amount'])
        np.testing.assert_array_almost_equal(result['Amount_Log'], expected_amount_log)
        
        # Check that Hour is calculated correctly
        expected_hour = (self.sample_data['Time'] // 3600) % 24
        np.testing.assert_array_equal(result['Hour'], expected_hour)
    
    def test_separate_features_target(self):
        """
        Test separate_features_target function.
        """
        X, y = separate_features_target(self.sample_data)
        
        # Check that target is separated correctly
        self.assertEqual(len(y), len(self.sample_data))
        np.testing.assert_array_equal(y.values, self.sample_data['Class'].values)
        
        # Check that features don't include target
        self.assertNotIn('Class', X.columns)
        self.assertEqual(X.shape[1], self.sample_data.shape[1] - 1)
    
    def test_preprocess_data(self):
        """
        Test complete preprocessing pipeline.
        """
        X, y = preprocess_data(self.temp_file)
        
        # Check that data is loaded correctly
        self.assertEqual(len(X), len(self.sample_data))
        self.assertEqual(len(y), len(self.sample_data))
        
        # Check that features are engineered
        self.assertIn('Amount_Log', X.columns)
        self.assertIn('Hour', X.columns)
        self.assertNotIn('Time', X.columns)
        self.assertNotIn('Amount', X.columns)


if __name__ == '__main__':
    unittest.main()
