#!/bin/bash

# AWS Deployment Script for Fraud Detection System
# This script deploys the complete fraud detection system to AWS

set -e

# Configuration
AWS_REGION="us-west-2"
ECR_REPOSITORY="fraud-detection"
CLUSTER_NAME="fraud-detection-cluster"
SERVICE_NAME="fraud-detection"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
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

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check AWS CLI
    if ! command -v aws &> /dev/null; then
        log_error "AWS CLI is not installed. Please install it first."
        exit 1
    fi
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed. Please install it first."
        exit 1
    fi
    
    # Check kubectl
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl is not installed. Please install it first."
        exit 1
    fi
    
    # Check AWS credentials
    if ! aws sts get-caller-identity &> /dev/null; then
        log_error "AWS credentials are not configured. Please run 'aws configure'."
        exit 1
    fi
    
    log_info "Prerequisites check passed!"
}

# Create ECR repository
create_ecr_repository() {
    log_info "Creating ECR repository..."
    
    # Get AWS account ID
    AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
    ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
    
    # Create repository if it doesn't exist
    if ! aws ecr describe-repositories --repository-names ${ECR_REPOSITORY} --region ${AWS_REGION} &> /dev/null; then
        aws ecr create-repository --repository-name ${ECR_REPOSITORY} --region ${AWS_REGION}
        log_info "ECR repository created: ${ECR_REPOSITORY}"
    else
        log_info "ECR repository already exists: ${ECR_REPOSITORY}"
    fi
}

# Build and push Docker images
build_and_push_images() {
    log_info "Building and pushing Docker images..."
    
    # Login to ECR
    aws ecr get-login-password --region ${AWS_REGION} | docker login --username AWS --password-stdin ${ECR_URI}
    
    # Build and push API image
    log_info "Building API image..."
    docker build -f Dockerfile.prod -t ${ECR_URI}/${ECR_REPOSITORY}:latest .
    docker push ${ECR_URI}/${ECR_REPOSITORY}:latest
    
    # Build and push drift monitor image
    log_info "Building drift monitor image..."
    docker build -f Dockerfile.drift -t ${ECR_URI}/${ECR_REPOSITORY}-drift:latest .
    docker push ${ECR_URI}/${ECR_REPOSITORY}-drift:latest
    
    # Build and push dashboard image
    log_info "Building dashboard image..."
    cd dashboard
    docker build -t ${ECR_URI}/${ECR_REPOSITORY}-dashboard:latest .
    docker push ${ECR_URI}/${ECR_REPOSITORY}-dashboard:latest
    cd ..
    
    log_info "All images built and pushed successfully!"
}

# Create ECS cluster
create_ecs_cluster() {
    log_info "Creating ECS cluster..."
    
    # Create cluster if it doesn't exist
    if ! aws ecs describe-clusters --clusters ${CLUSTER_NAME} --region ${AWS_REGION} | grep -q "ACTIVE"; then
        aws ecs create-cluster --cluster-name ${CLUSTER_NAME} --region ${AWS_REGION}
        log_info "ECS cluster created: ${CLUSTER_NAME}"
    else
        log_info "ECS cluster already exists: ${CLUSTER_NAME}"
    fi
}

# Create task definitions
create_task_definitions() {
    log_info "Creating task definitions..."
    
    # API task definition
    cat > api-task-definition.json << EOF
{
    "family": "${SERVICE_NAME}-api",
    "networkMode": "awsvpc",
    "requiresCompatibilities": ["FARGATE"],
    "cpu": "512",
    "memory": "1024",
    "executionRoleArn": "arn:aws:iam::${AWS_ACCOUNT_ID}:role/ecsTaskExecutionRole",
    "taskRoleArn": "arn:aws:iam::${AWS_ACCOUNT_ID}:role/ecsTaskRole",
    "containerDefinitions": [
        {
            "name": "fraud-api",
            "image": "${ECR_URI}/${ECR_REPOSITORY}:latest",
            "portMappings": [
                {
                    "containerPort": 8000,
                    "protocol": "tcp"
                }
            ],
            "environment": [
                {
                    "name": "ENVIRONMENT",
                    "value": "production"
                }
            ],
            "logConfiguration": {
                "logDriver": "awslogs",
                "options": {
                    "awslogs-group": "/ecs/${SERVICE_NAME}",
                    "awslogs-region": "${AWS_REGION}",
                    "awslogs-stream-prefix": "ecs"
                }
            },
            "healthCheck": {
                "command": ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"],
                "interval": 30,
                "timeout": 5,
                "retries": 3,
                "startPeriod": 60
            }
        }
    ]
}
EOF
    
    # Register task definition
    aws ecs register-task-definition --cli-input-json file://api-task-definition.json --region ${AWS_REGION}
    
    log_info "Task definitions created!"
}

# Create ECS service
create_ecs_service() {
    log_info "Creating ECS service..."
    
    # Get VPC and subnets
    VPC_ID=$(aws ec2 describe-vpcs --region ${AWS_REGION} --filters Name=isDefault,Values=true --query Vpcs[0].VpcId --output text)
    SUBNETS=$(aws ec2 describe-subnets --region ${AWS_REGION} --filters Name=vpc-id,Values=${VPC_ID} --query Subnets[0:2].SubnetId --output text | tr '\t' ',')
    
    # Create security group
    SG_ID=$(aws ec2 create-security-group --group-name ${SERVICE_NAME}-sg --description "Security group for fraud detection" --vpc-id ${VPC_ID} --region ${AWS_REGION} --query GroupId --output text)
    
    # Allow inbound traffic on port 8000
    aws ec2 authorize-security-group-ingress --group-id ${SG_ID} --protocol tcp --port 8000 --cidr 0.0.0.0/0 --region ${AWS_REGION}
    
    # Create service if it doesn't exist
    if ! aws ecs describe-services --cluster ${CLUSTER_NAME} --services ${SERVICE_NAME} --region ${AWS_REGION} | grep -q "ACTIVE"; then
        aws ecs create-service \
            --cluster ${CLUSTER_NAME} \
            --service-name ${SERVICE_NAME} \
            --task-definition ${SERVICE_NAME}-api \
            --desired-count 2 \
            --launch-type FARGATE \
            --network-configuration "awsvpcConfiguration={subnets=[${SUBNETS}],securityGroups=[${SG_ID}],assignPublicIp=ENABLED}" \
            --deployment-configuration "maximumPercent=200,minimumHealthyPercent=50" \
            --region ${AWS_REGION}
        
        log_info "ECS service created: ${SERVICE_NAME}"
    else
        log_info "ECS service already exists: ${SERVICE_NAME}"
    fi
}

# Create Application Load Balancer
create_load_balancer() {
    log_info "Creating Application Load Balancer..."
    
    # Create target group
    TARGET_GROUP_ARN=$(aws elbv2 create-target-group \
        --name ${SERVICE_NAME}-tg \
        --protocol HTTP \
        --port 8000 \
        --target-type ip \
        --health-check-path /health \
        --health-check-interval-seconds 30 \
        --health-check-timeout-seconds 5 \
        --healthy-threshold-count 2 \
        --unhealthy-threshold-count 3 \
        --vpc-id ${VPC_ID} \
        --region ${AWS_REGION} \
        --query TargetGroups[0].TargetGroupArn \
        --output text)
    
    # Create load balancer
    LB_ARN=$(aws elbv2 create-load-balancer \
        --name ${SERVICE_NAME}-lb \
        --subnets $(echo ${SUBNETS} | tr ',' ' ') \
        --security-groups ${SG_ID} \
        --scheme internet-facing \
        --type application \
        --region ${AWS_REGION} \
        --query LoadBalancers[0].LoadBalancerArn \
        --output text)
    
    # Wait for load balancer to be active
    aws elbv2 wait load-balancer-available --load-balancer-arns ${LB_ARN} --region ${AWS_REGION}
    
    # Create listener
    aws elbv2 create-listener \
        --load-balancer-arn ${LB_ARN} \
        --protocol HTTP \
        --port 80 \
        --default-actions Type=forward,TargetGroupArn=${TARGET_GROUP_ARN} \
        --region ${AWS_REGION}
    
    log_info "Load balancer created successfully!"
}

# Set up auto scaling
setup_auto_scaling() {
    log_info "Setting up auto scaling..."
    
    # Register target group with auto scaling
    aws application-autoscaling register-scalable-target \
        --resource-id service/${CLUSTER_NAME}/${SERVICE_NAME} \
        --scalable-dimension ecs:service:DesiredCount \
        --service-namespace ecs \
        --min-capacity 2 \
        --max-capacity 10 \
        --region ${AWS_REGION}
    
    # Create scale-out policy
    aws application-autoscaling put-scaling-policy \
        --policy-name ${SERVICE_NAME}-scale-out \
        --resource-id service/${CLUSTER_NAME}/${SERVICE_NAME} \
        --scalable-dimension ecs:service:DesiredCount \
        --service-namespace ecs \
        --policy-type TargetTrackingScaling \
        --target-tracking-scaling-policy-configuration TargetValue=75.0,PredefinedMetricSpecification=PredefinedMetricType=ALBRequestCountPerTarget,ScaleOutCooldown=300,ScaleInCooldown=300 \
        --region ${AWS_REGION}
    
    log_info "Auto scaling configured!"
}

# Set up CloudWatch alerts
setup_cloudwatch_alerts() {
    log_info "Setting up CloudWatch alerts..."
    
    # Create alarm for high CPU utilization
    aws cloudwatch put-metric-alarm \
        --alarm-name ${SERVICE_NAME}-high-cpu \
        --alarm-description "High CPU utilization for fraud detection service" \
        --metric-name CPUUtilization \
        --namespace AWS/ECS \
        --statistic Average \
        --period 300 \
        --threshold 80 \
        --comparison-operator GreaterThanThreshold \
        --evaluation-periods 2 \
        --alarm-actions ${SNS_TOPIC_ARN} \
        --region ${AWS_REGION}
    
    # Create alarm for high memory utilization
    aws cloudwatch put-metric-alarm \
        --alarm-name ${SERVICE_NAME}-high-memory \
        --alarm-description "High memory utilization for fraud detection service" \
        --metric-name MemoryUtilization \
        --namespace AWS/ECS \
        --statistic Average \
        --period 300 \
        --threshold 85 \
        --comparison-operator GreaterThanThreshold \
        --evaluation-periods 2 \
        --alarm-actions ${SNS_TOPIC_ARN} \
        --region ${AWS_REGION}
    
    log_info "CloudWatch alerts configured!"
}

# Main deployment function
main() {
    log_info "Starting AWS deployment for Fraud Detection System..."
    
    check_prerequisites
    create_ecr_repository
    build_and_push_images
    create_ecs_cluster
    create_task_definitions
    create_ecs_service
    create_load_balancer
    setup_auto_scaling
    setup_cloudwatch_alerts
    
    # Get load balancer DNS name
    LB_DNS=$(aws elbv2 describe-load-balancers --names ${SERVICE_NAME}-lb --region ${AWS_REGION} --query LoadBalancers[0].DNSName --output text)
    
    log_info "Deployment completed successfully!"
    log_info "Load Balancer DNS: ${LB_DNS}"
    log_info "API Endpoint: http://${LB_DNS}"
    log_info "Health Check: http://${LB_DNS}/health"
    
    # Cleanup temporary files
    rm -f api-task-definition.json
    
    log_info "Deployment finished! 🎉"
}

# Run main function
main "$@"
