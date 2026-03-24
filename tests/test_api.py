import unittest
import json
import sys
import os
from unittest.mock import patch, MagicMock

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from fastapi.testclient import TestClient
from src.api.main import app, TransactionFeatures, PredictionResponse


class TestAPI(unittest.TestCase):
    """
    Test cases for FastAPI endpoints.
    """
    
    def setUp(self):
        """
        Set up test client.
        """
        self.client = TestClient(app)
        
        # Mock model artifacts
        self.mock_model = MagicMock()
        self.mock_scaler = MagicMock()
        self.mock_threshold = 0.5
        
        # Mock model predictions
        self.mock_model.predict_proba.return_value = np.array([[0.2, 0.8]])
        self.mock_scaler.transform.return_value = np.array([[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 
                                                           11, 12, 13, 14, 15, 16, 17, 18, 
                                                           19, 20, 21, 22, 23, 24, 25, 26, 
                                                           27, 28, 29, 30]])
    
    @patch('src.api.main.load_all_artifacts')
    def test_health_endpoint(self, mock_load_artifacts):
        """
        Test health check endpoint.
        """
        # Mock successful loading
        mock_load_artifacts.return_value = (self.mock_model, self.mock_scaler, self.mock_threshold)
        
        response = self.client.get("/health")
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertTrue(data["model_loaded"])
    
    @patch('src.api.main.load_all_artifacts')
    def test_predict_endpoint_success(self, mock_load_artifacts):
        """
        Test successful prediction endpoint.
        """
        # Mock successful loading
        mock_load_artifacts.return_value = (self.mock_model, self.mock_scaler, self.mock_threshold)
        
        # Test data
        test_data = {
            "features": [1.0] * 30
        }
        
        response = self.client.post("/predict", json=test_data)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Check response structure
        self.assertIn("is_fraud", data)
        self.assertIn("fraud_probability", data)
        self.assertIn("threshold_used", data)
        
        # Check prediction logic (0.8 >= 0.5 should be fraud)
        self.assertTrue(data["is_fraud"])
        self.assertEqual(data["fraud_probability"], 0.8)
        self.assertEqual(data["threshold_used"], 0.5)
    
    @patch('src.api.main.load_all_artifacts')
    def test_predict_endpoint_not_fraud(self, mock_load_artifacts):
        """
        Test prediction endpoint with non-fraudulent transaction.
        """
        # Mock successful loading
        mock_load_artifacts.return_value = (self.mock_model, self.mock_scaler, self.mock_threshold)
        
        # Mock model predictions for non-fraud
        self.mock_model.predict_proba.return_value = np.array([[0.9, 0.1]])
        
        # Test data
        test_data = {
            "features": [1.0] * 30
        }
        
        response = self.client.post("/predict", json=test_data)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Check prediction logic (0.1 < 0.5 should not be fraud)
        self.assertFalse(data["is_fraud"])
        self.assertEqual(data["fraud_probability"], 0.1)
        self.assertEqual(data["threshold_used"], 0.5)
    
    @patch('src.api.main.load_all_artifacts')
    def test_predict_endpoint_invalid_features_count(self, mock_load_artifacts):
        """
        Test prediction endpoint with invalid number of features.
        """
        # Mock successful loading
        mock_load_artifacts.return_value = (self.mock_model, self.mock_scaler, self.mock_threshold)
        
        # Test data with wrong number of features
        test_data = {
            "features": [1.0] * 29  # Only 29 features instead of 30
        }
        
        response = self.client.post("/predict", json=test_data)
        
        self.assertEqual(response.status_code, 422)  # Validation error
    
    @patch('src.api.main.load_all_artifacts')
    def test_predict_endpoint_model_not_loaded(self, mock_load_artifacts):
        """
        Test prediction endpoint when model is not loaded.
        """
        # Mock failed loading
        mock_load_artifacts.side_effect = FileNotFoundError("Model not found")
        
        # Test data
        test_data = {
            "features": [1.0] * 30
        }
        
        # This should trigger the startup event and fail
        with self.assertRaises(Exception):
            response = self.client.post("/predict", json=test_data)
    
    def test_root_endpoint(self):
        """
        Test root endpoint.
        """
        response = self.client.get("/")
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertIn("message", data)
        self.assertIn("version", data)
        self.assertIn("endpoints", data)
    
    def test_transaction_features_validation(self):
        """
        Test TransactionFeatures Pydantic model validation.
        """
        # Valid features
        valid_features = TransactionFeatures(features=[1.0] * 30)
        self.assertEqual(len(valid_features.features), 30)
        
        # Invalid features (too few)
        with self.assertRaises(ValueError):
            TransactionFeatures(features=[1.0] * 29)
        
        # Invalid features (too many)
        with self.assertRaises(ValueError):
            TransactionFeatures(features=[1.0] * 31)


if __name__ == '__main__':
    unittest.main()
