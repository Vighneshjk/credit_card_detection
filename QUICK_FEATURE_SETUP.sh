#!/bin/bash

# Quick Setup Script for Production Features
# This script sets up all the requested production features

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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
    
    # Check if running in the right directory
    if [ ! -f "train_model.py" ]; then
        log_error "Please run this script from the project root directory"
        exit 1
    fi
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi
    
    # Check Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi
    
    log_info "Prerequisites check passed!"
}

# Setup environment
setup_environment() {
    log_step "Setting up environment..."
    
    # Create necessary directories
    mkdir -p logs nginx/ssl monitoring/grafana/dashboards monitoring/grafana/datasources drift-reports api_security load_balancer auto_scaling
    
    # Copy environment file if it doesn't exist
    if [ ! -f .env ]; then
        cp .env.example .env
        log_warn "Created .env file from template"
        log_warn "Please edit .env with your configuration before continuing"
        echo "Press Enter to continue or Ctrl+C to stop and edit .env file..."
        read -r
    fi
    
    # Generate SSL certificates for testing
    if [ ! -f nginx/ssl/cert.pem ]; then
        log_info "Generating SSL certificates..."
        openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
            -keyout nginx/ssl/key.pem \
            -out nginx/ssl/cert.pem \
            -subj "/C=US/ST=State/L=City/O=FraudDetection/CN=localhost"
    fi
    
    log_info "Environment setup completed!"
}

# Setup monitoring and automated alerts
setup_monitoring() {
    log_step "Setting up monitoring and automated alerts..."
    
    # Create monitoring configuration
    cat > monitoring/monitoring_config.json << EOF
{
  "drift_monitoring": {
    "enabled": true,
    "check_interval": 300,
    "drift_threshold": 0.5,
    "target_drift_threshold": 0.3,
    "alert_channels": ["email", "slack", "webhook"]
  },
  "performance_monitoring": {
    "enabled": true,
    "check_interval": 60,
    "response_time_threshold": 1.0,
    "error_rate_threshold": 0.05,
    "cpu_threshold": 80,
    "memory_threshold": 85
  },
  "alerts": {
    "email": {
      "enabled": false,
      "smtp_server": "smtp.gmail.com",
      "smtp_port": 587,
      "recipients": ["admin@yourcompany.com"]
    },
    "slack": {
      "enabled": false,
      "webhook_url": "https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK"
    },
    "webhook": {
      "enabled": false,
      "url": "https://your-webhook-endpoint.com/alerts"
    }
  }
}
EOF
    
    log_info "Monitoring configuration created"
}

# Setup load balancing
setup_load_balancing() {
    log_step "Setting up load balancing..."
    
    # Copy load balancer configuration
    cp load_balancer/nginx.conf nginx/nginx.conf
    
    # Create upstream configuration
    cat > nginx/upstream.conf << EOF
upstream fraud_api_backend {
    least_conn;
    server fraud-api-1:8000 max_fails=3 fail_timeout=30s weight=3;
    server fraud-api-2:8000 max_fails=3 fail_timeout=30s weight=2;
    server fraud-api-3:8000 max_fails=3 fail_timeout=30s weight=1;
    keepalive 32;
}

upstream dashboard_backend {
    least_conn;
    server dashboard-1:3000 max_fails=3 fail_timeout=30s;
    server dashboard-2:3000 max_fails=3 fail_timeout=30s;
    keepalive 16;
}
EOF
    
    log_info "Load balancer configuration created"
}

# Setup auto-scaling
setup_auto_scaling() {
    log_step "Setting up auto-scaling..."
    
    # Create scaling configuration
    cat > auto_scaling/scaling_config.json << EOF
{
  "min_instances": 2,
  "max_instances": 10,
  "scale_up_thresholds": {
    "cpu_usage": 70,
    "memory_usage": 80,
    "response_time": 1.0,
    "queue_depth": 100
  },
  "scale_down_thresholds": {
    "cpu_usage": 30,
    "memory_usage": 40,
    "response_time": 0.2,
    "queue_depth": 10
  },
  "cooldown_period": 300,
  "evaluation_interval": 30
}
EOF
    
    log_info "Auto-scaling configuration created"
}

# Setup API security
setup_api_security() {
    log_step "Setting up API security..."
    
    # Create security configuration
    cat > api_security/security_config.json << EOF
{
  "rate_limiting": {
    "enabled": true,
    "default_limit": 100,
    "auth_limit": 20,
    "predict_limit": 10
  },
  "ip_filtering": {
    "whitelist_enabled": false,
    "blacklist_enabled": true,
    "allowed_ips": [],
    "blocked_ips": []
  },
  "authentication": {
    "required": true,
    "jwt_expiration_hours": 24,
    "api_key_rotation_days": 90
  },
  "request_validation": {
    "max_request_size": 10485760,
    "allowed_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
  },
  "audit_logging": {
    "enabled": true,
    "retention_days": 30
  }
}
EOF
    
    log_info "API security configuration created"
}

# Setup real-time dashboard
setup_dashboard() {
    log_step "Setting up real-time dashboard..."
    
    # Install dashboard dependencies
    if [ -d "dashboard" ]; then
        cd dashboard
        log_info "Installing dashboard dependencies..."
        npm install
        cd ..
    fi
    
    # Create dashboard configuration
    cat > dashboard/src/config.js << EOF
export const config = {
  apiUrl: process.env.REACT_APP_API_URL || 'http://localhost:8000',
  wsUrl: process.env.REACT_APP_WS_URL || 'ws://localhost:8000',
  refreshInterval: 30000, // 30 seconds
  maxChartPoints: 100,
  alertRetention: 1000,
  theme: {
    primaryColor: '#1890ff',
    successColor: '#52c41a',
    warningColor: '#faad14',
    errorColor: '#ff4d4f'
  }
};
EOF
    
    log_info "Dashboard configuration created"
}

# Update requirements.txt
update_requirements() {
    log_step "Updating requirements.txt..."
    
    # Add new dependencies
    cat >> requirements.txt << EOF

# Monitoring and alerting
prometheus-client==0.16.0
redis==4.5.4
docker==6.1.0
psutil==5.9.4

# Security
bcrypt==4.0.1
cryptography==41.0.1
PyJWT==2.8.0
hmac

# Real-time features
websockets==11.0.3
socketio-client==5.8.0

# Dashboard dependencies (for reference)
# React dependencies are in dashboard/package.json
EOF
    
    log_info "Requirements.txt updated"
}

# Create production Docker Compose file
create_production_compose() {
    log_step "Creating production Docker Compose file..."
    
    cat > docker-compose.features.yml << EOF
version: '3.8'

services:
  # Main API with security
  fraud-api:
    build:
      context: .
      dockerfile: Dockerfile.prod
    container_name: fraud-api
    ports:
      - "8000:8000"
    environment:
      - ENVIRONMENT=production
      - RATE_LIMIT_ENABLED=true
      - AUTH_REQUIRED=true
      - AUDIT_LOGGING_ENABLED=true
    volumes:
      - ./models:/app/models:ro
      - ./logs:/app/logs
      - ./api_security:/app/api_security:ro
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    networks:
      - fraud-network
    depends_on:
      - redis
      - postgres

  # Load balancer
  nginx:
    image: nginx:alpine
    container_name: fraud-nginx
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/ssl:/etc/nginx/ssl:ro
      - ./logs/nginx:/var/log/nginx
    restart: unless-stopped
    depends_on:
      - fraud-api
    networks:
      - fraud-network

  # Redis for caching and rate limiting
  redis:
    image: redis:7-alpine
    container_name: fraud-redis
    ports:
      - "6379:6379"
    volumes:
      - redis-data:/data
    restart: unless-stopped
    command: redis-server --appendonly yes
    networks:
      - fraud-network

  # PostgreSQL for logging
  postgres:
    image: postgres:15-alpine
    container_name: fraud-postgres
    ports:
      - "5432:5432"
    environment:
      - POSTGRES_DB=fraud_detection
      - POSTGRES_USER=fraud_user
      - POSTGRES_PASSWORD=\${POSTGRES_PASSWORD}
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./sql/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    restart: unless-stopped
    networks:
      - fraud-network

  # Real-time dashboard
  dashboard:
    build:
      context: ./dashboard
      dockerfile: Dockerfile
    container_name: fraud-dashboard
    ports:
      - "3000:3000"
    environment:
      - REACT_APP_API_URL=http://localhost:8000
      - REACT_APP_WS_URL=ws://localhost:8000
    restart: unless-stopped
    depends_on:
      - fraud-api
    networks:
      - fraud-network

  # Monitoring service
  monitoring:
    build:
      context: .
      dockerfile: Dockerfile.monitoring
    container_name: fraud-monitoring
    volumes:
      - ./monitoring:/app/monitoring:ro
      - ./data:/app/data:ro
      - ./models:/app/models:ro
      - ./logs:/app/logs
    restart: unless-stopped
    depends_on:
      - redis
      - postgres
    networks:
      - fraud-network

  # Auto-scaling manager
  auto-scaling:
    build:
      context: .
      dockerfile: Dockerfile.scaling
    container_name: fraud-auto-scaling
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./auto_scaling:/app/auto_scaling:ro
    restart: unless-stopped
    depends_on:
      - fraud-api
    networks:
      - fraud-network

volumes:
  redis-data:
  postgres-data:

networks:
  fraud-network:
    driver: bridge
EOF
    
    log_info "Production Docker Compose file created"
}

# Create monitoring Dockerfile
create_monitoring_dockerfile() {
    log_step "Creating monitoring Dockerfile..."
    
    cat > Dockerfile.monitoring << EOF
FROM python:3.10-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy monitoring code
COPY monitoring/ ./monitoring/
COPY src/ ./src/

# Create necessary directories
RUN mkdir -p logs data models

# Run monitoring service
CMD ["python", "monitoring/automated_alerts.py"]
EOF
    
    log_info "Monitoring Dockerfile created"
}

# Create scaling Dockerfile
create_scaling_dockerfile() {
    log_step "Creating scaling Dockerfile..."
    
    cat > Dockerfile.scaling << EOF
FROM python:3.10-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Docker CLI for scaling
RUN apt-get update && apt-get install -y docker.io && rm -rf /var/lib/apt/lists/*

# Copy scaling code
COPY auto_scaling/ ./auto_scaling/

# Run auto-scaling manager
CMD ["python", "auto_scaling/scaling_manager.py"]
EOF
    
    log_info "Scaling Dockerfile created"
}

# Create startup scripts
create_startup_scripts() {
    log_step "Creating startup scripts..."
    
    # Main startup script
    cat > start_production.sh << EOF
#!/bin/bash

echo "🚀 Starting Fraud Detection System with Production Features..."

# Start all services
docker-compose -f docker-compose.features.yml up -d

# Wait for services to be ready
echo "Waiting for services to start..."
sleep 30

# Check service health
echo "Checking service health..."
curl -f http://localhost:8000/health || echo "❌ API not ready"
curl -f http://localhost:3000 || echo "❌ Dashboard not ready"

echo "✅ Production features started!"
echo ""
echo "📊 Services:"
echo "  • API:           http://localhost:8000"
echo "  • Dashboard:     http://localhost:3000"
echo "  • Load Balancer: http://localhost (port 80)"
echo "  • Monitoring:    Check logs with: docker-compose -f docker-compose.features.yml logs monitoring"
echo "  • Auto-scaling:  Check logs with: docker-compose -f docker-compose.features.yml logs auto-scaling"
echo ""
echo "🔧 Management:"
echo "  • Scale API:     docker-compose -f docker-compose.features.yml up -d --scale fraud-api=5"
echo "  • View logs:     docker-compose -f docker-compose.features.yml logs -f"
echo "  • Stop all:      docker-compose -f docker-compose.features.yml down"
EOF
    
    # Monitoring script
    cat > monitor_system.sh << EOF
#!/bin/bash

echo "📊 System Monitoring Dashboard"
echo "=========================="

# Show service status
echo "📋 Service Status:"
docker-compose -f docker-compose.features.yml ps

echo ""
echo "📈 Resource Usage:"
docker stats --no-stream

echo ""
echo "🔍 Recent Alerts:"
docker logs fraud-monitoring --tail 20 | grep -i "alert\|critical\|warning" || echo "No recent alerts"

echo ""
echo "⚖️ Scaling Events:"
docker logs fraud-auto-scaling --tail 10 | grep -i "scale" || echo "No recent scaling events"

echo ""
echo "📊 API Metrics:"
curl -s http://localhost:8000/metrics | head -10 || echo "Metrics not available"
EOF
    
    chmod +x start_production.sh monitor_system.sh
    
    log_info "Startup scripts created"
}

# Show summary
show_summary() {
    log_step "Production Features Setup Complete!"
    
    echo ""
    echo "🎉 All production features have been configured!"
    echo ""
    echo "📋 Features Configured:"
    echo "  ✅ Automated Drift Alerts"
    echo "  ✅ Load Balancing & Auto-scaling"
    echo "  ✅ API Security & Authentication"
    echo "  ✅ Real-time Monitoring Dashboard"
    echo ""
    echo "🚀 Quick Start:"
    echo "  1. Edit .env file with your configuration"
    echo "  2. Run: ./start_production.sh"
    echo "  3. Monitor with: ./monitor_system.sh"
    echo ""
    echo "📊 Access Points:"
    echo "  • API:           http://localhost:8000"
    echo "  • Dashboard:     http://localhost:3000"
    echo "  • Load Balancer: http://localhost"
    echo ""
    echo "🔧 Configuration Files:"
    echo "  • Monitoring:    monitoring/monitoring_config.json"
    echo "  • Scaling:      auto_scaling/scaling_config.json"
    echo "  • Security:      api_security/security_config.json"
    echo "  • Load Balancer: nginx/nginx.conf"
    echo ""
    echo "📚 Documentation:"
    echo "  • Full Guide:    README_DEPLOYMENT.md"
    echo "  • API Docs:      http://localhost:8000/docs"
    echo ""
    echo "⚠️  Important:"
    echo "  • Update .env with your actual credentials"
    echo "  • Replace self-signed SSL certificates for production"
    echo "  • Configure alert channels (email/Slack/webhook)"
    echo "  • Set up proper monitoring and backup strategies"
    echo ""
}

# Main execution
main() {
    echo "🚀 Setting Up Production Features for Fraud Detection System"
    echo "=========================================================="
    echo ""
    
    check_prerequisites
    setup_environment
    setup_monitoring
    setup_load_balancing
    setup_auto_scaling
    setup_api_security
    setup_dashboard
    update_requirements
    create_production_compose
    create_monitoring_dockerfile
    create_scaling_dockerfile
    create_startup_scripts
    show_summary
    
    echo ""
    log_info "🎊 Production features setup completed!"
    log_info "Run './start_production.sh' to start the system with all features!"
}

# Run main function
main "$@"
