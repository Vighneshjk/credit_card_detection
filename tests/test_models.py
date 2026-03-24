import unittest
import numpy as np
import pandas as pd
import sys
import os
from unittest.mock import MagicMock, patch

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.models.training import train_logistic_regression, train_random_forest, train_xgboost_basic
from src.models.evaluation import evaluate_model, optimize_threshold
from src.models.persistence import save_model, load_model, save_threshold, load_threshold


class TestModels(unittest.TestCase):
    """
    Test cases for model training and evaluation functions.
    """
    
    def setUp(self):
        """
        Set up test data.
        """
        np.random.seed(42)
        # Create sample training data
        self.X_train = np.random.randn(100, 10)
        self.y_train = np.random.choice([0, 1], 100, p=[0.9, 0.1])
        
        # Create sample validation data
        self.X_val = np.random.randn(20, 10)
        self.y_val = np.random.choice([0, 1], 20, p=[0.9, 0.1])
        
        # Create sample test data
        self.X_test = np.random.randn(30, 10)
        self.y_test = np.random.choice([0, 1], 30, p=[0.9, 0.1])
    
    def test_train_logistic_regression(self):
        """
        Test logistic regression training.
        """
        model = train_logistic_regression(self.X_train, self.y_train)
        
        # Check that model is trained
        self.assertIsNotNone(model)
        
        # Check that model can make predictions
        predictions = model.predict(self.X_test)
        self.assertEqual(len(predictions), len(self.X_test))
        
        # Check that predictions are valid (0 or 1)
        unique_preds = np.unique(predictions)
        self.assertTrue(all(pred in [0, 1] for pred in unique_preds))
    
    def test_train_random_forest(self):
        """
        Test random forest training.
        """
        model = train_random_forest(self.X_train, self.y_train)
        
        # Check that model is trained
        self.assertIsNotNone(model)
        
        # Check that model can make predictions
        predictions = model.predict(self.X_test)
        self.assertEqual(len(predictions), len(self.X_test))
        
        # Check that predictions are valid (0 or 1)
        unique_preds = np.unique(predictions)
        self.assertTrue(all(pred in [0, 1] for pred in unique_preds))
    
    def test_train_xgboost_basic(self):
        """
        Test XGBoost training with early stopping.
        """
        scale_pos_weight = len(self.y_train[self.y_train == 0]) / len(self.y_train[self.y_train == 1])
        
        model = train_xgboost_basic(
            self.X_train, self.y_train, 
            self.X_val, self.y_val,
            scale_pos_weight
        )
        
        # Check that model is trained
        self.assertIsNotNone(model)
        
        # Check that model can make predictions
        predictions = model.predict(self.X_test)
        self.assertEqual(len(predictions), len(self.X_test))
        
        # Check that predictions are valid (0 or 1)
        unique_preds = np.unique(predictions)
        self.assertTrue(all(pred in [0, 1] for pred in unique_preds))
    
    def test_evaluate_model(self):
        """
        Test model evaluation.
        """
        # Train a simple model for testing
        model = train_logistic_regression(self.X_train, self.y_train)
        
        # Evaluate the model
        metrics = evaluate_model(model, self.X_test, self.y_test)
        
        # Check that all expected metrics are present
        self.assertIn('roc_auc', metrics)
        self.assertIn('average_precision', metrics)
        self.assertIn('f1', metrics)
        
        # Check that metrics are in valid ranges
        self.assertGreaterEqual(metrics['roc_auc'], 0)
        self.assertLessEqual(metrics['roc_auc'], 1)
        self.assertGreaterEqual(metrics['average_precision'], 0)
        self.assertLessEqual(metrics['average_precision'], 1)
        self.assertGreaterEqual(metrics['f1'], 0)
        self.assertLessEqual(metrics['f1'], 1)
    
    def test_optimize_threshold(self):
        """
        Test threshold optimization.
        """
        # Create mock predictions
        y_true = np.array([0, 0, 1, 1, 0, 1, 0, 1])
        y_pred_proba = np.array([0.1, 0.2, 0.8, 0.9, 0.3, 0.7, 0.4, 0.6])
        
        optimal_threshold, best_f1 = optimize_threshold(y_true, y_pred_proba)
        
        # Check that threshold is in valid range
        self.assertGreaterEqual(optimal_threshold, 0)
        self.assertLessEqual(optimal_threshold, 1)
        
        # Check that F1 score is in valid range
        self.assertGreaterEqual(best_f1, 0)
        self.assertLessEqual(best_f1, 1)
    
    @patch('os.makedirs')
    @patch('joblib.dump')
    def test_save_model(self, mock_joblib_dump, mock_makedirs):
        """
        Test model saving.
        """
        model = train_logistic_regression(self.X_train, self.y_train)
        model_path = "test_model.joblib"
        
        save_model(model, model_path)
        
        # Check that makedirs was called
        mock_makedirs.assert_called_once()
        
        # Check that joblib.dump was called
        mock_joblib_dump.assert_called_once_with(model, model_path)
    
    @patch('os.path.exists')
    @patch('joblib.load')
    def test_load_model(self, mock_joblib_load, mock_exists):
        """
        Test model loading.
        """
        # Mock file exists
        mock_exists.return_value = True
        
        # Mock loaded model
        mock_model = MagicMock()
        mock_joblib_load.return_value = mock_model
        
        model_path = "test_model.joblib"
        loaded_model = load_model(model_path)
        
        # Check that exists was called
        mock_exists.assert_called_once_with(model_path)
        
        # Check that joblib.load was called
        mock_joblib_load.assert_called_once_with(model_path)
        
        # Check that the loaded model is returned
        self.assertEqual(loaded_model, mock_model)
    
    @patch('os.path.exists')
    def test_load_model_not_found(self, mock_exists):
        """
        Test model loading when file doesn't exist.
        """
        # Mock file doesn't exist
        mock_exists.return_value = False
        
        model_path = "nonexistent_model.joblib"
        
        with self.assertRaises(FileNotFoundError):
            load_model(model_path)
    
    @patch('os.makedirs')
    @patch('joblib.dump')
    def test_save_threshold(self, mock_joblib_dump, mock_makedirs):
        """
        Test threshold saving.
        """
        threshold = 0.5
        threshold_path = "test_threshold.joblib"
        
        save_threshold(threshold, threshold_path)
        
        # Check that makedirs was called
        mock_makedirs.assert_called_once()
        
        # Check that joblib.dump was called
        mock_joblib_dump.assert_called_once_with(threshold, threshold_path)
    
    @patch('os.path.exists')
    @patch('joblib.load')
    def test_load_threshold(self, mock_joblib_load, mock_exists):
        """
        Test threshold loading.
        """
        # Mock file exists
        mock_exists.return_value = True
        
        # Mock loaded threshold
        mock_threshold = 0.5
        mock_joblib_load.return_value = mock_threshold
        
        threshold_path = "test_threshold.joblib"
        loaded_threshold = load_threshold(threshold_path)
        
        # Check that exists was called
        mock_exists.assert_called_once_with(threshold_path)
        
        # Check that joblib.load was called
        mock_joblib_load.assert_called_once_with(threshold_path)
        
        # Check that the loaded threshold is returned
        self.assertEqual(loaded_threshold, mock_threshold)


if __name__ == '__main__':
    unittest.main()
