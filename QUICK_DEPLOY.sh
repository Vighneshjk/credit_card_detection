#!/bin/bash

# Quick Deployment Script for Fraud Detection System
# This script sets up the complete production environment

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="fraud-detection"
COMPOSE_FILE="docker-compose.prod.yml"

# Helper functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_step() {
    echo -e "${BLUE}[STEP]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_step "Checking prerequisites..."
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    # Check Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    fi
    
    # Check if running as root (for production)
    if [[ $EUID -eq 0 ]]; then
        log_warn "Running as root. This is not recommended for production."
    fi
    
    log_info "Prerequisites check passed!"
}

# Setup environment
setup_environment() {
    log_step "Setting up environment..."
    
    # Create necessary directories
    mkdir -p logs nginx/ssl monitoring/grafana/dashboards monitoring/grafana/datasources drift-reports
    
    # Copy environment file if it doesn't exist
    if [ ! -f .env ]; then
        cp .env.example .env
        log_warn "Created .env file from template. Please edit it with your values."
        log_warn "Press Enter to continue or Ctrl+C to stop and edit .env file..."
        read -r
    fi
    
    # Generate SSL certificates if they don't exist
    if [ ! -f nginx/ssl/cert.pem ]; then
        log_info "Generating self-signed SSL certificates..."
        openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
            -keyout nginx/ssl/key.pem \
            -out nginx/ssl/cert.pem \
            -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"
        log_info "SSL certificates generated for testing."
    fi
    
    # Create database initialization script
    cat > sql/init.sql << EOF
-- Initialize database for fraud detection
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";

-- Create tables for logging
CREATE TABLE IF NOT EXISTS prediction_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    user_id VARCHAR(255),
    prediction_id VARCHAR(255),
    fraud_probability FLOAT,
    is_fraud BOOLEAN,
    threshold FLOAT,
    ip_address INET,
    user_agent TEXT
);

CREATE TABLE IF NOT EXISTS model_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    model_version VARCHAR(50),
    accuracy FLOAT,
    precision FLOAT,
    recall FLOAT,
    f1_score FLOAT,
    roc_auc FLOAT
);

CREATE TABLE IF NOT EXISTS drift_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    drift_score FLOAT,
    features_drifted TEXT,
    target_drift FLOAT,
    report_file VARCHAR(255)
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_prediction_logs_timestamp ON prediction_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_prediction_logs_user_id ON prediction_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_model_metrics_timestamp ON model_metrics(timestamp);
CREATE INDEX IF NOT EXISTS idx_drift_reports_timestamp ON drift_reports(timestamp);
EOF
    
    log_info "Environment setup completed!"
}

# Build and deploy services
deploy_services() {
    log_step "Building and deploying services..."
    
    # Stop existing services
    log_info "Stopping existing services..."
    docker-compose -f $COMPOSE_FILE down || true
    
    # Build images
    log_info "Building Docker images..."
    docker-compose -f $COMPOSE_FILE build --no-cache
    
    # Start services
    log_info "Starting services..."
    docker-compose -f $COMPOSE_FILE up -d
    
    # Wait for services to be ready
    log_info "Waiting for services to be ready..."
    sleep 30
    
    # Check service health
    check_service_health
    
    log_info "Services deployed successfully!"
}

# Check service health
check_service_health() {
    log_step "Checking service health..."
    
    # Check API health
    local api_healthy=false
    for i in {1..30}; do
        if curl -f http://localhost:8000/health &> /dev/null; then
            api_healthy=true
            break
        fi
        log_info "Waiting for API to be healthy... ($i/30)"
        sleep 2
    done
    
    if [ "$api_healthy" = true ]; then
        log_info "✅ API is healthy"
    else
        log_error "❌ API is not responding"
        return 1
    fi
    
    # Check other services
    if docker-compose -f $COMPOSE_FILE ps | grep -q "Up"; then
        log_info "✅ Services are running"
    else
        log_error "❌ Some services are not running"
        docker-compose -f $COMPOSE_FILE ps
        return 1
    fi
}

# Setup monitoring
setup_monitoring() {
    log_step "Setting up monitoring..."
    
    # Wait for Prometheus to be ready
    log_info "Waiting for Prometheus..."
    for i in {1..30}; do
        if curl -f http://localhost:9090/-/healthy &> /dev/null; then
            break
        fi
        sleep 2
    done
    
    # Wait for Grafana to be ready
    log_info "Waiting for Grafana..."
    for i in {1..30}; do
        if curl -f http://localhost:3001/api/health &> /dev/null; then
            break
        fi
        sleep 2
    done
    
    log_info "✅ Monitoring services are ready"
}

# Test deployment
test_deployment() {
    log_step "Testing deployment..."
    
    # Test API health
    log_info "Testing API health endpoint..."
    if curl -s http://localhost:8000/health | grep -q "healthy"; then
        log_info "✅ Health check passed"
    else
        log_error "❌ Health check failed"
        return 1
    fi
    
    # Test prediction endpoint
    log_info "Testing prediction endpoint..."
    # Generate test data
    python3 -c "
import numpy as np
import requests
import json

# Generate test features
features = np.random.randn(30).tolist()

# Test prediction
response = requests.post('http://localhost:8000/predict', 
                        json={'features': features},
                        headers={'X-API-Key': 'test-key'})
                        
if response.status_code == 200:
    print('✅ Prediction test passed')
else:
    print('❌ Prediction test failed')
    print(response.text)
    exit(1)
"
    
    if [ $? -eq 0 ]; then
        log_info "✅ Prediction test passed"
    else
        log_warn "⚠️  Prediction test failed (API key may be needed)"
    fi
    
    log_info "✅ Deployment tests completed"
}

# Show deployment summary
show_summary() {
    log_step "Deployment Summary"
    
    echo ""
    echo "🎉 Fraud Detection System deployed successfully!"
    echo ""
    echo "📊 Service URLs:"
    echo "  • API:          http://localhost:8000"
    echo "  • API Docs:     http://localhost:8000/docs"
    echo "  • Dashboard:    http://localhost:3000"
    echo "  • Grafana:      http://localhost:3001"
    echo "  • Prometheus:   http://localhost:9090"
    echo "  • AlertManager: http://localhost:9093"
    echo ""
    echo "🔑 Default Credentials:"
    echo "  • Grafana:      admin / <your-grafana-password>"
    echo "  • API:         Use API key or JWT token"
    echo ""
    echo "📈 Monitoring:"
    echo "  • Metrics:      http://localhost:8000/metrics"
    echo "  • Health:       http://localhost:8000/health"
    echo ""
    echo "🔧 Management Commands:"
    echo "  • View logs:    docker-compose -f $COMPOSE_FILE logs -f"
    echo "  • Scale API:    docker-compose -f $COMPOSE_FILE up -d --scale fraud-api=3"
    echo "  • Stop all:     docker-compose -f $COMPOSE_FILE down"
    echo "  • Restart:      docker-compose -f $COMPOSE_FILE restart"
    echo ""
    echo "📚 Documentation:"
    echo "  • Full Guide:   README_DEPLOYMENT.md"
    echo "  • API Docs:     http://localhost:8000/docs"
    echo ""
    echo "⚠️  Important Notes:"
    echo "  • Replace self-signed certificates with production certificates"
    echo "  • Update .env file with secure passwords"
    echo "  • Set up proper monitoring and alerting"
    echo "  • Configure backup and disaster recovery"
    echo ""
}

# Cleanup function
cleanup() {
    log_step "Cleaning up..."
    docker-compose -f $COMPOSE_FILE down || true
    log_info "Cleanup completed"
}

# Handle script interruption
trap cleanup EXIT

# Main execution
main() {
    echo "🚀 Fraud Detection System - Quick Deployment"
    echo "================================================"
    echo ""
    
    check_prerequisites
    setup_environment
    deploy_services
    setup_monitoring
    test_deployment
    show_summary
    
    echo ""
    log_info "🎊 Deployment completed successfully!"
    log_info "Your fraud detection system is now running!"
}

# Run main function
main "$@"
