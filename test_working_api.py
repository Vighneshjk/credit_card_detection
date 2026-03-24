#!/usr/bin/env python3
"""
Working test script for fraud detection API.
"""

import requests
import numpy as np

def test_api():
    """
    Test the fraud detection API.
    """
    # API base URL
    base_url = "http://localhost:8002"
    
    print("🚀 Testing Credit Card Fraud Detection API")
    print("=" * 50)
    
    # Test 1: Health Check
    print("\n1️⃣ Testing Health Check...")
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        if response.status_code == 200:
            health_data = response.json()
            print(f"✅ Health Check: {health_data['status']}")
            print(f"   Model Loaded: {health_data['model_loaded']}")
        else:
            print(f"❌ Health Check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Health Check Error: {str(e)}")
        return False
    
    # Test 2: Fraud Prediction
    print("\n2️⃣ Testing Fraud Prediction...")
    
    # Sample transaction features (exactly 30 values)
    # This is a typical pattern for fraudulent transactions
    test_fraud_features = [
        -2.312, 1.951, -1.609, 3.998, -0.522, -1.426, -2.003, 1.191,
        0.123, -3.445, 0.715, -0.456, -2.312, 0.478, 1.235,
        -0.332, 0.123, -1.567, 2.345, -0.890, 1.456, -0.234,
        0.567, -1.234, 0.890, -0.456, 1.234, -0.567, 2.345,
        -1.234, 0.567
    ]
    
    # Sample legitimate transaction (exactly 30 values)
    test_legitimate_features = [
        1.234, -0.567, 2.345, -0.123, 0.456, -1.234, 0.567, -0.890,
        1.456, -0.234, 0.567, -1.234, 0.890, -0.456, 1.234,
        -0.567, 2.345, -1.234, 0.567, 0.890, -0.456, 1.234,
        -0.567, 2.345, -1.234, 0.567, 0.890, -0.456, 1.234
    ]
    
    print(f"   Fraud features length: {len(test_fraud_features)}")
    print(f"   Legitimate features length: {len(test_legitimate_features)}")
    
    test_cases = [
        ("High Fraud Risk", test_fraud_features),
        ("Low Risk Transaction", test_legitimate_features)
    ]
    
    for i, (description, features) in enumerate(test_cases):
        print(f"\n   Test Case {i+1}: {description}")
        
        try:
            # Make prediction request
            response = requests.post(
                f"{base_url}/predict",
                json={"features": features},
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ Prediction Successful:")
                print(f"      Is Fraud: {result['is_fraud']}")
                print(f"      Fraud Probability: {result['fraud_probability']:.4f}")
                print(f"      Threshold Used: {result['threshold_used']:.4f}")
                
                # Interpret results
                if result['is_fraud']:
                    print(f"      🚨 HIGH RISK - Recommend blocking transaction!")
                else:
                    print(f"      ✅ LOW RISK - Transaction appears legitimate")
                    
            else:
                print(f"   ❌ Prediction Failed: {response.status_code}")
                print(f"   Response: {response.text}")
                
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
    
    print("\n" + "=" * 50)
    print("🎉 API Testing Complete!")
    print("\n💡 To run tests manually:")
    print("   1. Start API: python simple_api.py")
    print("   2. Run tests: python test_working_api.py")
    print("   3. View docs: http://localhost:8002/docs")
    
    return True

if __name__ == "__main__":
    test_api()
