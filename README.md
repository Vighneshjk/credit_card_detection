# Credit Card Fraud Detection System

A production-ready credit card fraud detection system built with Python, featuring machine learning models, REST API, containerization, and drift monitoring.

## 🚀 Features

- **Machine Learning Models**: Logistic Regression, Random Forest, and XGBoost with hyperparameter tuning
- **Data Preprocessing**: Feature engineering, SMOTE balancing, and standardized scaling
- **REST API**: FastAPI-based service with Pydantic validation
- **Containerization**: Docker and Docker Compose support
- **Drift Monitoring**: Evidently-based data and model drift detection
- **Comprehensive Testing**: Unit tests for all components
- **Visualization**: Confusion matrices, precision-recall curves, and model comparisons

## 📊 Dataset

This system uses the Kaggle Credit Card Fraud Detection dataset containing:
- **284,807 transactions** with **492 fraud cases** (0.17% fraud rate)
- **30 features**: V1-V28 (PCA components), Amount, and Time
- **Highly imbalanced** dataset requiring special handling

## 🏗️ Project Structure

```
credit-card-fraud-detection/
├── data/                          # Dataset storage
├── src/
│   ├── data/                      # Data processing modules
│   │   ├── preprocessing.py       # Feature engineering
│   │   ├── data_splitting.py      # Train/test split and scaling
│   │   └── balancing.py           # SMOTE balancing
│   ├── models/                    # ML model modules
│   │   ├── training.py            # Model training
│   │   ├── evaluation.py          # Model evaluation
│   │   ├── visualization.py       # Plotting utilities
│   │   └── persistence.py         # Model saving/loading
│   └── api/                       # REST API
│       └── main.py               # FastAPI application
├── models/                        # Saved model artifacts
├── notebooks/                     # Jupyter notebooks
├── tests/                         # Unit tests
├── requirements.txt               # Python dependencies
├── Dockerfile                     # Container configuration
├── docker-compose.yml            # Multi-container setup
├── train_model.py                # Training pipeline
├── drift_monitoring.py           # Drift detection
└── README.md                     # This file
```

## 🛠️ Installation

### Prerequisites

- Python 3.10+
- Docker and Docker Compose (optional, for containerization)

### Local Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd credit-card-fraud-detection
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Download the dataset**
   - Download the Kaggle Credit Card Fraud Detection dataset
   - Place `creditcard.csv` in the `data/` directory

### Docker Setup

1. **Build and run with Docker Compose**
   ```bash
   docker-compose up --build
   ```

2. **Access the API**
   - API will be available at `http://localhost:8000`
   - Interactive docs at `http://localhost:8000/docs`

## 🚀 Usage

### Training the Model

Run the training pipeline:

```bash
python train_model.py
```

This will:
- Load and preprocess the data
- Apply SMOTE balancing
- Train multiple models (Logistic Regression, Random Forest, XGBoost)
- Evaluate and compare models
- Save the best model and artifacts
- Generate visualizations

### Running the API

#### Local Development

```bash
cd src/api
python main.py
```

#### Docker

```bash
docker-compose up
```

### API Endpoints

#### Health Check
```bash
GET /health
```

#### Make Predictions
```bash
POST /predict
Content-Type: application/json

{
  "features": [1.0, 2.0, ..., 30.0]  # 30 features
}
```

Response:
```json
{
  "is_fraud": true,
  "fraud_probability": 0.8567,
  "threshold_used": 0.1234
}
```

#### Interactive Documentation
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Drift Monitoring

Run drift detection:

```bash
python drift_monitoring.py
```

This will:
- Load reference and production data
- Generate data drift reports
- Create classification performance drift reports
- Save HTML reports to `drift_reports/`

### Running Tests

```bash
# Run all tests
python tests/run_tests.py

# Run specific test file
python -m unittest tests.test_preprocessing
python -m unittest tests.test_models
python -m unittest tests.test_api
```

## 📈 Model Performance

The system trains and evaluates multiple models:

1. **Logistic Regression** (baseline)
   - Class weight balancing
   - L2 regularization

2. **Random Forest**
   - 100 trees
   - Class weight balancing
   - Feature importance analysis

3. **XGBoost** (typically best performer)
   - Scale position weighting for imbalance
   - Early stopping
   - Hyperparameter tuning with RandomizedSearchCV

### Evaluation Metrics

- **ROC AUC Score**: Area under ROC curve
- **Average Precision**: Area under Precision-Recall curve
- **F1 Score**: Harmonic mean of precision and recall
- **Classification Report**: Precision, recall, F1 per class

### Threshold Optimization

The system automatically finds the optimal decision threshold that maximizes the F1 score using the Precision-Recall curve.

## 🔧 Configuration

### Model Parameters

Key parameters can be adjusted in the training script:

- `test_size`: Train/test split ratio (default: 0.2)
- `random_state`: Random seed for reproducibility
- SMOTE parameters for balancing
- XGBoost hyperparameters for tuning

### API Configuration

- Host: `0.0.0.0`
- Port: `8000`
- Model artifacts path: `models/`

## 📊 Feature Engineering

The preprocessing pipeline includes:

1. **Log Transformation**: `Amount_Log = log1p(Amount)` to reduce skewness
2. **Hour Extraction**: `Hour = (Time // 3600) % 24` for temporal patterns
3. **Standard Scaling**: Zero mean, unit variance for all features
4. **SMOTE Balancing**: Synthetic minority oversampling for training data

## 🐳 Docker Details

### Dockerfile Features

- Based on `python:3.10-slim`
- Multi-stage build for optimization
- Health checks included
- Non-root user for security

### Docker Compose

- Single service deployment
- Volume mounting for logs and data
- Network isolation
- Restart policies

## 🧪 Testing Strategy

The test suite covers:

- **Data Preprocessing**: Feature engineering validation
- **Model Training**: Training pipeline integrity
- **API Endpoints**: Request/response validation
- **Model Persistence**: Save/load functionality
- **Error Handling**: Edge cases and failure modes

## 📝 Monitoring and Logging

### Logging Levels

- **INFO**: General progress and metrics
- **WARNING**: Potential issues
- **ERROR**: Failures and exceptions

### Model Artifacts

Saved artifacts include:
- `best_model.joblib`: Trained model
- `scaler.joblib`: Fitted StandardScaler
- `threshold.joblib`: Optimal decision threshold
- `evaluation_results.csv`: Performance metrics

### Visualization Outputs

- `confusion_matrix.png`: Model confusion matrix
- `precision_recall_curve.png`: PR curve with optimal threshold
- `all_precision_recall_curves.png`: Model comparison

## 🚀 Production Deployment

### Environment Variables

```bash
# API Configuration
HOST=0.0.0.0
PORT=8000

# Model Configuration
MODEL_PATH=models/best_model.joblib
SCALER_PATH=models/scaler.joblib
THRESHOLD_PATH=models/threshold.joblib
```

### Scaling Considerations

- **Horizontal Scaling**: Multiple API instances behind load balancer
- **Model Versioning**: Artifact versioning and A/B testing
- **Monitoring**: Prometheus metrics and Grafana dashboards
- **Logging**: Centralized logging with ELK stack

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Run the test suite
6. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Kaggle for the Credit Card Fraud Detection dataset
- Scikit-learn, XGBoost, and Imbalanced-Learn teams
- FastAPI and Uvicorn contributors
- Evidently team for drift monitoring tools

## 📞 Support

For issues and questions:
- Create an issue on GitHub
- Check the documentation
- Review the test cases for usage examples
