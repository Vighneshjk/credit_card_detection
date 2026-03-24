#!/usr/bin/env python3
"""
Final test for fraud detection API.
"""

import requests
import numpy as np

def test_api():
    base_url = "http://localhost:8002"
    
    print("🚀 Testing Credit Card Fraud Detection API")
    print("=" * 50)
    
    # Test health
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
    
    # Test with exactly 30 features
    print("\n2️⃣ Testing Prediction with 30 features...")
    
    # Create exactly 30 features
    features = np.random.randn(30).tolist()
    print(f"   Features length: {len(features)}")
    
    try:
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
        else:
            print(f"   ❌ Prediction Failed: {response.status_code}")
            print(f"   Response: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Error: {str(e)}")
    
    print("\n" + "=" * 50)
    print("🎉 API Testing Complete!")
    print(f"\n📊 API is running at: {base_url}")
    print(f"📚 Interactive docs: {base_url}/docs")

if __name__ == "__main__":
    test_api()
