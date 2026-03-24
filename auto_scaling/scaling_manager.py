#!/usr/bin/env python3
"""
Auto-scaling manager for fraud detection system.
"""

import os
import sys
import logging
import time
import json
import requests
import psutil
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import redis
import docker
from prometheus_client import CollectorRegistry, Gauge, Counter

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ScalingMetrics:
    """Collect and analyze scaling metrics"""
    
    def __init__(self):
        self.redis_client = redis.Redis(host='redis', port=6379, db=2, decode_responses=True)
        self.docker_client = docker.from_env()
        self.registry = CollectorRegistry()
        
        # Custom metrics
        self.active_instances = Gauge('active_api_instances', 'Number of active API instances', registry=self.registry)
        self.avg_cpu_usage = Gauge('avg_cpu_usage_percent', 'Average CPU usage across instances', registry=self.registry)
        self.avg_memory_usage = Gauge('avg_memory_usage_percent', 'Average memory usage across instances', registry=self.registry)
        self.request_rate = Gauge('request_rate_per_second', 'Current request rate', registry=self.registry)
        self.response_time = Gauge('avg_response_time_seconds', 'Average response time', registry=self.registry)
        self.queue_depth = Gauge('request_queue_depth', 'Current request queue depth', registry=self.registry)
        
    def get_system_metrics(self) -> Dict[str, Any]:
        """Get current system metrics"""
        try:
            # Get API containers
            api_containers = self.docker_client.containers.list(
                filters={"label": "com.docker.compose.service=fraud-api"}
            )
            
            if not api_containers:
                return {"error": "No API containers found"}
            
            # Collect metrics from all instances
            total_cpu = 0
            total_memory = 0
            running_count = 0
            
            for container in api_containers:
                if container.status == 'running':
                    stats = container.stats(stream=False)
                    
                    # CPU usage
                    cpu_delta = stats['cpu_stats']['cpu_usage']['total_usage'] - stats['precpu_stats']['cpu_usage']['total_usage']
                    system_cpu_delta = stats['cpu_stats']['system_cpu_usage'] - stats['precpu_stats']['system_cpu_usage']
                    cpu_percent = (cpu_delta / system_cpu_delta) * len(stats['cpu_stats']['cpu_usage']['percpu_usage']) * 100
                    total_cpu += cpu_percent
                    
                    # Memory usage
                    memory_usage = stats['memory_stats']['usage']
                    memory_limit = stats['memory_stats']['limit']
                    memory_percent = (memory_usage / memory_limit) * 100
                    total_memory += memory_percent
                    
                    running_count += 1
            
            avg_cpu = total_cpu / running_count if running_count > 0 else 0
            avg_memory = total_memory / running_count if running_count > 0 else 0
            
            # Get request metrics from Redis
            request_rate = self.get_request_rate()
            response_time = self.get_response_time()
            queue_depth = self.get_queue_depth()
            
            metrics = {
                "timestamp": datetime.now().isoformat(),
                "active_instances": running_count,
                "avg_cpu_usage": avg_cpu,
                "avg_memory_usage": avg_memory,
                "request_rate": request_rate,
                "avg_response_time": response_time,
                "queue_depth": queue_depth,
                "total_cpu": total_cpu,
                "total_memory": total_memory
            }
            
            # Update Prometheus metrics
            self.active_instances.set(running_count)
            self.avg_cpu_usage.set(avg_cpu)
            self.avg_memory_usage.set(avg_memory)
            self.request_rate.set(request_rate)
            self.response_time.set(response_time)
            self.queue_depth.set(queue_depth)
            
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to get system metrics: {str(e)}")
            return {"error": str(e)}
    
    def get_request_rate(self) -> float:
        """Calculate current request rate"""
        try:
            # Get recent requests from Redis
            now = time.time()
            recent_requests = 0
            
            for i in range(60):  # Check last 60 seconds
                timestamp = int(now - i)
                count = self.redis_client.get(f"requests:{timestamp}")
                if count:
                    recent_requests += int(count)
            
            return recent_requests / 60.0  # requests per second
            
        except Exception as e:
            logger.error(f"Failed to get request rate: {str(e)}")
            return 0.0
    
    def get_response_time(self) -> float:
        """Get average response time"""
        try:
            # Get recent response times
            response_times = self.redis_client.lrange("recent_response_times", 0, 99)
            if not response_times:
                return 0.0
            
            times = [float(rt) for rt in response_times]
            return sum(times) / len(times)
            
        except Exception as e:
            logger.error(f"Failed to get response time: {str(e)}")
            return 0.0
    
    def get_queue_depth(self) -> int:
        """Get current request queue depth"""
        try:
            return self.redis_client.llen("request_queue")
        except Exception as e:
            logger.error(f"Failed to get queue depth: {str(e)}")
            return 0
    
    def store_metrics(self, metrics: Dict[str, Any]):
        """Store metrics in Redis"""
        try:
            timestamp = metrics["timestamp"]
            
            # Store latest metrics
            self.redis_client.hset("latest_metrics", mapping={
                "timestamp": timestamp,
                "active_instances": str(metrics["active_instances"]),
                "avg_cpu_usage": str(metrics["avg_cpu_usage"]),
                "avg_memory_usage": str(metrics["avg_memory_usage"]),
                "request_rate": str(metrics["request_rate"]),
                "avg_response_time": str(metrics["avg_response_time"]),
                "queue_depth": str(metrics["queue_depth"])
            })
            
            # Store historical data
            history_key = f"metrics_history:{datetime.now().strftime('%Y-%m-%d')}"
            self.redis_client.lpush(history_key, json.dumps(metrics))
            self.redis_client.expire(history_key, 86400 * 7)  # Keep 7 days
            
        except Exception as e:
            logger.error(f"Failed to store metrics: {str(e)}")

class AutoScaler:
    """Auto-scaling engine"""
    
    def __init__(self):
        self.metrics_collector = ScalingMetrics()
        self.redis_client = redis.Redis(host='redis', port=6379, db=2, decode_responses=True)
        self.docker_client = docker.from_env()
        
        # Scaling configuration
        self.config = {
            "min_instances": int(os.getenv("MIN_INSTANCES", "2")),
            "max_instances": int(os.getenv("MAX_INSTANCES", "10")),
            "scale_up_threshold": float(os.getenv("SCALE_UP_CPU_THRESHOLD", "70")),  # CPU %
            "scale_down_threshold": float(os.getenv("SCALE_DOWN_CPU_THRESHOLD", "30")),  # CPU %
            "scale_up_memory_threshold": float(os.getenv("SCALE_UP_MEMORY_THRESHOLD", "80")),  # Memory %
            "scale_down_memory_threshold": float(os.getenv("SCALE_DOWN_MEMORY_THRESHOLD", "40")),  # Memory %
            "scale_up_response_time": float(os.getenv("SCALE_UP_RESPONSE_TIME", "1.0")),  # seconds
            "scale_down_response_time": float(os.getenv("SCALE_DOWN_RESPONSE_TIME", "0.2")),  # seconds
            "scale_up_queue_depth": int(os.getenv("SCALE_UP_QUEUE_DEPTH", "100")),
            "scale_down_queue_depth": int(os.getenv("SCALE_DOWN_QUEUE_DEPTH", "10")),
            "cooldown_period": int(os.getenv("SCALING_COOLDOWN", "300")),  # seconds
            "evaluation_interval": int(os.getenv("SCALING_EVALUATION_INTERVAL", "30"))  # seconds
        }
        
        self.last_scale_time = 0
        self.load_scaling_config()
    
    def load_scaling_config(self):
        """Load scaling configuration from Redis"""
        try:
            stored_config = self.redis_client.hgetall("scaling_config")
            if stored_config:
                for key, value in stored_config.items():
                    if key in self.config:
                        # Convert to appropriate type
                        if key in ["min_instances", "max_instances", "scale_up_queue_depth", "scale_down_queue_depth", "cooldown_period", "evaluation_interval"]:
                            self.config[key] = int(value)
                        else:
                            self.config[key] = float(value)
        except Exception as e:
            logger.error(f"Failed to load scaling config: {str(e)}")
    
    def should_scale_up(self, metrics: Dict[str, Any]) -> bool:
        """Determine if scaling up is needed"""
        reasons = []
        
        # Check CPU usage
        if metrics["avg_cpu_usage"] > self.config["scale_up_threshold"]:
            reasons.append(f"High CPU usage: {metrics['avg_cpu_usage']:.1f}% > {self.config['scale_up_threshold']}%")
        
        # Check memory usage
        if metrics["avg_memory_usage"] > self.config["scale_up_memory_threshold"]:
            reasons.append(f"High memory usage: {metrics['avg_memory_usage']:.1f}% > {self.config['scale_up_memory_threshold']}%")
        
        # Check response time
        if metrics["avg_response_time"] > self.config["scale_up_response_time"]:
            reasons.append(f"High response time: {metrics['avg_response_time']:.3f}s > {self.config['scale_up_response_time']}s")
        
        # Check queue depth
        if metrics["queue_depth"] > self.config["scale_up_queue_depth"]:
            reasons.append(f"High queue depth: {metrics['queue_depth']} > {self.config['scale_up_queue_depth']}")
        
        # Check if at max instances
        if metrics["active_instances"] >= self.config["max_instances"]:
            return False, ["Already at maximum instances"]
        
        return len(reasons) > 0, reasons
    
    def should_scale_down(self, metrics: Dict[str, Any]) -> bool:
        """Determine if scaling down is needed"""
        reasons = []
        
        # Check CPU usage
        if metrics["avg_cpu_usage"] < self.config["scale_down_threshold"]:
            reasons.append(f"Low CPU usage: {metrics['avg_cpu_usage']:.1f}% < {self.config['scale_down_threshold']}%")
        
        # Check memory usage
        if metrics["avg_memory_usage"] < self.config["scale_down_memory_threshold"]:
            reasons.append(f"Low memory usage: {metrics['avg_memory_usage']:.1f}% < {self.config['scale_down_memory_threshold']}%")
        
        # Check response time
        if metrics["avg_response_time"] < self.config["scale_down_response_time"]:
            reasons.append(f"Low response time: {metrics['avg_response_time']:.3f}s < {self.config['scale_down_response_time']}s")
        
        # Check queue depth
        if metrics["queue_depth"] < self.config["scale_down_queue_depth"]:
            reasons.append(f"Low queue depth: {metrics['queue_depth']} < {self.config['scale_down_queue_depth']}")
        
        # Check if at min instances
        if metrics["active_instances"] <= self.config["min_instances"]:
            return False, ["Already at minimum instances"]
        
        return len(reasons) > 0, reasons
    
    def scale_up(self, reason: str) -> bool:
        """Scale up by adding one instance"""
        try:
            # Get current service
            service = self.docker_client.services.list(filters={"name": "fraud-detection_fraud-api"})[0]
            
            # Check current replicas
            current_replicas = service.spec['Mode']['Replicated']['Replicas']
            
            if current_replicas >= self.config["max_instances"]:
                logger.warning(f"Cannot scale up: already at max instances ({current_replicas})")
                return False
            
            new_replicas = current_replicas + 1
            
            # Update service
            service.scale(new_replicas)
            
            # Update last scale time
            self.last_scale_time = time.time()
            
            logger.info(f"Scaled up to {new_replicas} instances. Reason: {reason}")
            
            # Store scaling event
            self.store_scaling_event("scale_up", current_replicas, new_replicas, reason)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to scale up: {str(e)}")
            return False
    
    def scale_down(self, reason: str) -> bool:
        """Scale down by removing one instance"""
        try:
            # Get current service
            service = self.docker_client.services.list(filters={"name": "fraud-detection_fraud-api"})[0]
            
            # Check current replicas
            current_replicas = service.spec['Mode']['Replicated']['Replicas']
            
            if current_replicas <= self.config["min_instances"]:
                logger.warning(f"Cannot scale down: already at min instances ({current_replicas})")
                return False
            
            new_replicas = current_replicas - 1
            
            # Update service
            service.scale(new_replicas)
            
            # Update last scale time
            self.last_scale_time = time.time()
            
            logger.info(f"Scaled down to {new_replicas} instances. Reason: {reason}")
            
            # Store scaling event
            self.store_scaling_event("scale_down", current_replicas, new_replicas, reason)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to scale down: {str(e)}")
            return False
    
    def store_scaling_event(self, action: str, old_instances: int, new_instances: int, reason: str):
        """Store scaling event in Redis"""
        try:
            event = {
                "timestamp": datetime.now().isoformat(),
                "action": action,
                "old_instances": old_instances,
                "new_instances": new_instances,
                "reason": reason
            }
            
            self.redis_client.lpush("scaling_events", json.dumps(event))
            self.redis_client.ltrim("scaling_events", 0, 999)  # Keep last 1000 events
            
        except Exception as e:
            logger.error(f"Failed to store scaling event: {str(e)}")
    
    def evaluate_scaling(self) -> bool:
        """Evaluate if scaling is needed"""
        try:
            # Check cooldown period
            if time.time() - self.last_scale_time < self.config["cooldown_period"]:
                logger.debug("Still in cooldown period")
                return False
            
            # Get current metrics
            metrics = self.metrics_collector.get_system_metrics()
            
            if "error" in metrics:
                logger.error(f"Cannot evaluate scaling: {metrics['error']}")
                return False
            
            # Store metrics
            self.metrics_collector.store_metrics(metrics)
            
            # Check if scaling up is needed
            should_up, up_reasons = self.should_scale_up(metrics)
            if should_up:
                reason = "; ".join(up_reasons)
                return self.scale_up(reason)
            
            # Check if scaling down is needed
            should_down, down_reasons = self.should_scale_down(metrics)
            if should_down:
                reason = "; ".join(down_reasons)
                return self.scale_down(reason)
            
            logger.info(f"No scaling needed. Current instances: {metrics['active_instances']}")
            return False
            
        except Exception as e:
            logger.error(f"Failed to evaluate scaling: {str(e)}")
            return False
    
    def start_auto_scaling(self):
        """Start auto-scaling loop"""
        logger.info("Starting auto-scaling manager...")
        
        while True:
            try:
                self.evaluate_scaling()
                time.sleep(self.config["evaluation_interval"])
                
            except KeyboardInterrupt:
                logger.info("Auto-scaling stopped by user")
                break
            except Exception as e:
                logger.error(f"Auto-scaling error: {str(e)}")
                time.sleep(60)  # Wait 1 minute before retrying
    
    def get_scaling_status(self) -> Dict[str, Any]:
        """Get current scaling status"""
        try:
            metrics = self.metrics_collector.get_system_metrics()
            
            if "error" in metrics:
                return {"error": metrics["error"]}
            
            # Get recent scaling events
            events_json = self.redis_client.lrange("scaling_events", 0, 9)
            events = [json.loads(event) for event in events_json]
            
            status = {
                "current_instances": metrics["active_instances"],
                "min_instances": self.config["min_instances"],
                "max_instances": self.config["max_instances"],
                "last_scale_time": self.last_scale_time,
                "cooldown_remaining": max(0, self.config["cooldown_period"] - (time.time() - self.last_scale_time)),
                "current_metrics": metrics,
                "recent_events": events,
                "config": self.config
            }
            
            return status
            
        except Exception as e:
            logger.error(f"Failed to get scaling status: {str(e)}")
            return {"error": str(e)}

def main():
    """Main function for auto-scaling"""
    logger.info("Starting auto-scaling manager...")
    
    scaler = AutoScaler()
    
    try:
        # Start auto-scaling
        scaler.start_auto_scaling()
        
    except Exception as e:
        logger.error(f"Auto-scaling manager failed: {str(e)}")
        raise

if __name__ == "__main__":
    main()
