# 🚀 Production Deployment Guide

This guide covers deploying the Credit Card Fraud Detection System to production with all enterprise features.

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Docker Deployment](#docker-deployment)
4. [Cloud Deployment](#cloud-deployment)
5. [Kubernetes Deployment](#kubernetes-deployment)
6. [Monitoring & Alerting](#monitoring--alerting)
7. [Security & Authentication](#security--authentication)
8. [Scaling & Performance](#scaling--performance)
9. [Troubleshooting](#troubleshooting)

## 🔧 Prerequisites

### Required Software
- **Docker** >= 20.10
- **Docker Compose** >= 2.0
- **kubectl** (for Kubernetes)
- **AWS CLI** (for AWS deployment)
- **Git**

### System Requirements
- **Minimum**: 4 CPU cores, 8GB RAM, 50GB storage
- **Recommended**: 8 CPU cores, 16GB RAM, 100GB storage
- **Production**: 16+ CPU cores, 32GB+ RAM, SSD storage

## 🌍 Environment Setup

### 1. Clone Repository
```bash
git clone <your-repo-url>
cd credit-card-fraud-detection
```

### 2. Configure Environment Variables
```bash
# Copy environment template
cp .env.example .env

# Edit with your values
nano .env
```

### 3. Generate SSL Certificates
```bash
# Create SSL directory
mkdir -p nginx/ssl

# Generate self-signed certificate (for testing)
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout nginx/ssl/key.pem \
  -out nginx/ssl/cert.pem

# For production, use Let's Encrypt or your organization's certificates
```

## 🐳 Docker Deployment

### Quick Start
```bash
# Build and start all services
docker-compose -f docker-compose.prod.yml up -d

# Check status
docker-compose -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.prod.yml logs -f
```

### Services Overview
| Service | Port | Description |
|---------|------|-------------|
| fraud-api | 8000 | Main fraud detection API |
| nginx | 80, 443 | Load balancer and SSL termination |
| dashboard | 3000 | React monitoring dashboard |
| postgres | 5432 | Database for logging |
| redis | 6379 | Caching and session storage |
| prometheus | 9090 | Metrics collection |
| grafana | 3001 | Visualization and alerting |
| alertmanager | 9093 | Alert management |

### Production Commands
```bash
# Scale API services
docker-compose -f docker-compose.prod.yml up -d --scale fraud-api=3

# Update services
docker-compose -f docker-compose.prod.yml pull
docker-compose -f docker-compose.prod.yml up -d

# Backup data
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U fraud_user fraud_detection > backup.sql

# Restore data
docker-compose -f docker-compose.prod.yml exec -T postgres psql -U fraud_user fraud_detection < backup.sql
```

## ☁️ Cloud Deployment

### AWS Deployment

#### 1. Setup AWS CLI
```bash
aws configure
# Enter your AWS credentials
```

#### 2. Deploy to AWS
```bash
# Make deploy script executable
chmod +x deploy/aws/deploy.sh

# Run deployment
./deploy/aws/deploy.sh
```

#### 3. AWS Services Used
- **ECS Fargate**: Container orchestration
- **Application Load Balancer**: Load balancing and SSL
- **RDS**: Managed PostgreSQL database
- **ElastiCache**: Managed Redis
- **CloudWatch**: Monitoring and logging
- **S3**: Model and data storage
- **IAM**: Security and access control

#### 4. AWS Architecture
```
Internet Gateway
    ↓
Application Load Balancer (Port 443)
    ↓
ECS Fargate Cluster (3+ instances)
    ↓
RDS PostgreSQL + ElastiCache Redis
```

### Google Cloud Deployment

#### 1. Setup GCP
```bash
gcloud auth login
gcloud config set project your-project-id
gcloud config set compute/zone us-central1-a
```

#### 2. Deploy to GKE
```bash
# Create GKE cluster
gcloud container clusters create fraud-detection \
  --num-nodes=3 \
  --machine-type=n1-standard-4 \
  --enable-autoscaling \
  --min-nodes=2 \
  --max-nodes=10

# Deploy services
kubectl apply -f deploy/kubernetes/k8s-deployment.yaml
```

### Azure Deployment

#### 1. Setup Azure CLI
```bash
az login
az account set --subscription your-subscription-id
```

#### 2. Deploy to AKS
```bash
# Create resource group
az group create --name fraud-detection --location eastus

# Create AKS cluster
az aks create \
  --resource-group fraud-detection \
  --name fraud-detection-aks \
  --node-count 3 \
  --enable-addons monitoring \
  --generate-ssh-keys

# Deploy services
kubectl apply -f deploy/kubernetes/k8s-deployment.yaml
```

## ☸️ Kubernetes Deployment

### 1. Prerequisites
```bash
# Install kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl

# Install Helm
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
```

### 2. Deploy to Kubernetes
```bash
# Apply all configurations
kubectl apply -f deploy/kubernetes/k8s-deployment.yaml

# Check deployment status
kubectl get pods -n fraud-detection
kubectl get services -n fraud-detection

# Get external IP
kubectl get ingress -n fraud-detection
```

### 3. Kubernetes Commands
```bash
# Scale deployment
kubectl scale deployment fraud-api --replicas=5 -n fraud-detection

# Update deployment
kubectl set image deployment/fraud-api fraud-api=your-registry/fraud-detection:v2.0.0 -n fraud-detection

# Check logs
kubectl logs -f deployment/fraud-api -n fraud-detection

# Port forward for testing
kubectl port-forward service/fraud-api-service 8000:8000 -n fraud-detection
```

## 📊 Monitoring & Alerting

### Prometheus Metrics

Access metrics at: `http://your-domain.com/metrics`

Key metrics:
- `http_requests_total` - Total HTTP requests
- `http_request_duration_seconds` - Request latency
- `predictions_total` - Total predictions made
- `fraud_predictions_total` - Fraud predictions
- `model_accuracy` - Current model accuracy
- `active_connections` - Active connections

### Grafana Dashboard

Access at: `http://your-domain.com:3001`

Default credentials:
- Username: `admin`
- Password: Set in `.env` file

### Alerting Rules

Critical alerts:
- API response time > 1s
- Error rate > 5%
- CPU usage > 80%
- Memory usage > 90%
- Disk space < 10%
- Model drift detected

### Slack Integration

Configure in `monitoring/alertmanager.yml`:
```yaml
slack_configs:
  - api_url: 'https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK'
    channel: '#fraud-alerts'
    title: '🚨 Fraud Detection Alert'
```

## 🔒 Security & Authentication

### API Security Features

1. **API Key Authentication**
   ```bash
   curl -H "X-API-Key: your-api-key" http://your-domain.com/predict
   ```

2. **JWT Token Authentication**
   ```bash
   # Login
   curl -X POST http://your-domain.com/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"admin123"}'
   
   # Use token
   curl -H "Authorization: Bearer your-jwt-token" http://your-domain.com/predict
   ```

3. **Rate Limiting**
   - API Key: 100 requests/minute
   - JWT Token: 50 requests/minute
   - Predictions: 10 requests/minute per user

4. **SSL/TLS Encryption**
   - All endpoints use HTTPS
   - HSTS headers enabled
   - Secure cookies only

### User Management

```bash
# Create new user
curl -X POST http://your-domain.com/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"analyst","password":"secure123","role":"analyst"}'

# Get API keys
curl -H "Authorization: Bearer your-jwt-token" http://your-domain.com/user/api-keys
```

### Security Headers

All responses include:
- `X-Frame-Options: DENY`
- `X-Content-Type-Options: nosniff`
- `X-XSS-Protection: 1; mode=block`
- `Strict-Transport-Security: max-age=31536000`

## 📈 Scaling & Performance

### Horizontal Scaling

#### Docker Compose
```bash
# Scale API services
docker-compose -f docker-compose.prod.yml up -d --scale fraud-api=5
```

#### Kubernetes
```bash
# Auto-scaling based on CPU
kubectl autoscale deployment fraud-api \
  --cpu-percent=70 \
  --min=3 \
  --max=20 \
  -n fraud-detection
```

#### AWS ECS
```bash
# Update desired count
aws ecs update-service \
  --cluster fraud-detection-cluster \
  --service fraud-detection \
  --desired-count 5
```

### Performance Optimization

1. **Caching**
   - Redis for session storage
   - Model predictions caching
   - API response caching

2. **Database Optimization**
   - Connection pooling
   - Read replicas for analytics
   - Index optimization

3. **Load Balancing**
   - Round-robin distribution
   - Health checks
   - Failover handling

4. **Resource Limits**
   ```yaml
   resources:
     requests:
       memory: "512Mi"
       cpu: "250m"
     limits:
       memory: "1Gi"
       cpu: "500m"
   ```

### Monitoring Performance

Key metrics to monitor:
- Response time (P95 < 500ms)
- Throughput (requests/second)
- Error rate (< 1%)
- Resource utilization (< 80%)
- Queue depth

## 🔧 Troubleshooting

### Common Issues

#### 1. Container Won't Start
```bash
# Check logs
docker-compose -f docker-compose.prod.yml logs fraud-api

# Common causes:
# - Missing model files
# - Incorrect permissions
# - Port conflicts
# - Environment variables
```

#### 2. High Memory Usage
```bash
# Check memory usage
docker stats

# Solutions:
# - Increase memory limits
# - Optimize model loading
# - Add more instances
```

#### 3. Database Connection Issues
```bash
# Check database connectivity
docker-compose -f docker-compose.prod.yml exec fraud-api ping postgres

# Common solutions:
# - Check credentials
# - Verify network connectivity
# - Restart database service
```

#### 4. SSL Certificate Issues
```bash
# Check certificate validity
openssl x509 -in nginx/ssl/cert.pem -text -noout

# Common solutions:
# - Renew certificates
# - Check file permissions
# - Verify certificate chain
```

### Health Checks

```bash
# API health
curl http://your-domain.com/health

# Database health
docker-compose -f docker-compose.prod.yml exec postgres pg_isready

# Redis health
docker-compose -f docker-compose.prod.yml exec redis redis-cli ping
```

### Logs and Debugging

```bash
# View all logs
docker-compose -f docker-compose.prod.yml logs -f

# View specific service logs
docker-compose -f docker-compose.prod.yml logs -f fraud-api

# Kubernetes logs
kubectl logs -f deployment/fraud-api -n fraud-detection
```

### Performance Testing

```bash
# Install Apache Bench
sudo apt-get install apache2-utils

# Load test
ab -n 1000 -c 10 http://your-domain.com/health

# Test prediction endpoint
ab -n 100 -c 5 -p test_data.json -T application/json http://your-domain.com/predict
```

## 📞 Support

### Monitoring Dashboard
- **Grafana**: `http://your-domain.com:3001`
- **Prometheus**: `http://your-domain.com:9090`
- **Application**: `http://your-domain.com:3000`

### Documentation
- **API Docs**: `http://your-domain.com/docs`
- **Metrics**: `http://your-domain.com/metrics`
- **Health**: `http://your-domain.com/health`

### Emergency Procedures

1. **Service Down**
   ```bash
   # Restart services
   docker-compose -f docker-compose.prod.yml restart
   ```

2. **High Load**
   ```bash
   # Scale up
   docker-compose -f docker-compose.prod.yml up -d --scale fraud-api=10
   ```

3. **Database Issues**
   ```bash
   # Restart database
   docker-compose -f docker-compose.prod.yml restart postgres
   ```

4. **Security Incident**
   ```bash
   # Revoke API keys
   # Update passwords
   # Check audit logs
   ```

## 🎯 Next Steps

1. **Set up CI/CD pipeline**
2. **Configure automated backups**
3. **Implement disaster recovery**
4. **Add comprehensive logging**
5. **Set up performance monitoring**
6. **Create runbooks for common issues**

---

**🎉 Your fraud detection system is now production-ready!**

For additional support, check the [troubleshooting section](#troubleshooting) or create an issue in the repository.
