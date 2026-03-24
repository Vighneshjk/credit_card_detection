#!/usr/bin/env python3
"""
Automated drift alerts and monitoring system.
"""

import os
import sys
import logging
import json
import time
import smtplib
import requests
from datetime import datetime, timedelta
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart
from typing import Dict, List, Any, Optional
import redis
import pandas as pd
import numpy as np

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from working_drift_monitoring import load_and_preprocess_data, create_reference_and_production, analyze_drift
from src.models.persistence import load_all_artifacts

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class AlertManager:
    """Manages automated alerts for drift and system issues"""
    
    def __init__(self):
        self.redis_client = redis.Redis(host='redis', port=6379, db=1, decode_responses=True)
        self.alert_history_key = "alert_history"
        self.alert_config_key = "alert_config"
        self.load_alert_config()
        
    def load_alert_config(self):
        """Load alert configuration"""
        self.alert_config = {
            "drift_threshold": 0.5,
            "target_drift_threshold": 0.3,
            "performance_threshold": 0.8,
            "error_rate_threshold": 0.05,
            "response_time_threshold": 1.0,
            "email_enabled": os.getenv("EMAIL_ENABLED", "false").lower() == "true",
            "slack_enabled": os.getenv("SLACK_ENABLED", "false").lower() == "true",
            "webhook_enabled": os.getenv("WEBHOOK_ENABLED", "false").lower() == "true",
            "email_recipients": os.getenv("ALERT_EMAIL_RECIPIENTS", "").split(","),
            "slack_webhook": os.getenv("SLACK_WEBHOOK_URL", ""),
            "webhook_url": os.getenv("ALERT_WEBHOOK_URL", ""),
            "smtp_server": os.getenv("SMTP_SERVER", "smtp.gmail.com"),
            "smtp_port": int(os.getenv("SMTP_PORT", "587")),
            "smtp_username": os.getenv("SMTP_USERNAME", ""),
            "smtp_password": os.getenv("SMTP_PASSWORD", ""),
            "check_interval": int(os.getenv("ALERT_CHECK_INTERVAL", "300"))  # 5 minutes
        }
        
        # Store config in Redis
        self.redis_client.hset(self.alert_config_key, mapping=self.alert_config)
    
    def send_email_alert(self, subject: str, message: str, severity: str = "warning"):
        """Send email alert"""
        if not self.alert_config["email_enabled"]:
            logger.info("Email alerts disabled")
            return False
        
        try:
            msg = MimeMultipart()
            msg['From'] = self.alert_config["smtp_username"]
            msg['To'] = ", ".join(self.alert_config["email_recipients"])
            msg['Subject'] = f"[{severity.upper()}] Fraud Detection Alert: {subject}"
            
            # Add HTML formatting
            html_body = f"""
            <html>
                <body>
                    <h2 style="color: {'red' if severity == 'critical' else 'orange'};">
                        {severity.upper()} ALERT: {subject}
                    </h2>
                    <p>{message}</p>
                    <hr>
                    <p><small>Alert generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</small></p>
                    <p><small>Fraud Detection System Monitoring</small></p>
                </body>
            </html>
            """
            
            msg.attach(MimeText(html_body, 'html'))
            
            server = smtplib.SMTP(self.alert_config["smtp_server"], self.alert_config["smtp_port"])
            server.starttls()
            server.login(self.alert_config["smtp_username"], self.alert_config["smtp_password"])
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email alert sent: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email alert: {str(e)}")
            return False
    
    def send_slack_alert(self, title: str, message: str, severity: str = "warning"):
        """Send Slack alert"""
        if not self.alert_config["slack_enabled"] or not self.alert_config["slack_webhook"]:
            logger.info("Slack alerts disabled")
            return False
        
        try:
            color = "danger" if severity == "critical" else "warning"
            emoji = "🚨" if severity == "critical" else "⚠️"
            
            payload = {
                "username": "Fraud Detection Bot",
                "icon_emoji": emoji,
                "attachments": [
                    {
                        "color": color,
                        "title": f"{emoji} {title}",
                        "text": message,
                        "footer": "Fraud Detection System",
                        "ts": int(time.time())
                    }
                ]
            }
            
            response = requests.post(self.alert_config["slack_webhook"], json=payload)
            response.raise_for_status()
            
            logger.info(f"Slack alert sent: {title}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send Slack alert: {str(e)}")
            return False
    
    def send_webhook_alert(self, alert_data: Dict[str, Any]):
        """Send webhook alert"""
        if not self.alert_config["webhook_enabled"] or not self.alert_config["webhook_url"]:
            logger.info("Webhook alerts disabled")
            return False
        
        try:
            payload = {
                "alert_id": alert_data["id"],
                "timestamp": alert_data["timestamp"],
                "type": alert_data["type"],
                "severity": alert_data["severity"],
                "title": alert_data["title"],
                "message": alert_data["message"],
                "metrics": alert_data.get("metrics", {}),
                "source": "fraud-detection-system"
            }
            
            response = requests.post(self.alert_config["webhook_url"], json=payload)
            response.raise_for_status()
            
            logger.info(f"Webhook alert sent: {alert_data['title']}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send webhook alert: {str(e)}")
            return False
    
    def create_alert(self, alert_type: str, title: str, message: str, 
                    severity: str = "warning", metrics: Dict[str, Any] = None):
        """Create and send alert"""
        alert_id = f"alert_{int(time.time())}_{alert_type}"
        alert_data = {
            "id": alert_id,
            "timestamp": datetime.now().isoformat(),
            "type": alert_type,
            "severity": severity,
            "title": title,
            "message": message,
            "metrics": metrics or {}
        }
        
        # Store alert in Redis
        self.redis_client.hset(f"alert:{alert_id}", mapping=alert_data)
        self.redis_client.expire(f"alert:{alert_id}", 86400 * 7)  # Keep for 7 days
        
        # Add to alert history
        self.redis_client.lpush(self.alert_history_key, json.dumps(alert_data))
        self.redis_client.ltrim(self.alert_history_key, 0, 999)  # Keep last 1000 alerts
        
        # Send notifications
        success = True
        if self.alert_config["email_enabled"]:
            success &= self.send_email_alert(title, message, severity)
        
        if self.alert_config["slack_enabled"]:
            success &= self.send_slack_alert(title, message, severity)
        
        if self.alert_config["webhook_enabled"]:
            success &= self.send_webhook_alert(alert_data)
        
        logger.info(f"Alert created: {alert_id} - {title}")
        return success
    
    def check_drift_alerts(self, drift_results: Dict[str, Any]):
        """Check for drift alerts"""
        alerts_created = []
        
        # Check feature drift
        feature_drift_scores = {}
        for col, metrics in drift_results.items():
            if col != 'target':
                total_drift = metrics['mean_drift'] + metrics['std_drift']
                feature_drift_scores[col] = total_drift
        
        max_feature_drift = max(feature_drift_scores.values()) if feature_drift_scores else 0
        max_drift_feature = max(feature_drift_scores, key=feature_drift_scores.get) if feature_drift_scores else None
        
        if max_feature_drift > self.alert_config["drift_threshold"]:
            title = "HIGH FEATURE DRIFT DETECTED"
            message = f"""
            Maximum feature drift detected: {max_feature_drift:.4f}
            Most affected feature: {max_drift_feature}
            
            Top 5 drifted features:
            {chr(10).join([f"{feature}: {score:.4f}" for feature, score in sorted(feature_drift_scores.items(), key=lambda x: x[1], reverse=True)[:5]])}
            
            Recommendation: Consider retraining the model.
            """
            
            alert_id = self.create_alert(
                "drift", title, message, "critical",
                {"max_drift": max_feature_drift, "affected_feature": max_drift_feature}
            )
            alerts_created.append(alert_id)
        
        # Check target drift
        target_drift = drift_results.get('target', {}).get('target_drift', 0)
        if target_drift > self.alert_config["target_drift_threshold"]:
            title = "TARGET DRIFT DETECTED"
            message = f"""
            Target drift detected: {target_drift:.4f}
            Reference fraud rate: {drift_results['target']['reference_fraud_rate']:.6f}
            Production fraud rate: {drift_results['target']['production_fraud_rate']:.6f}
            
            Recommendation: Investigate changes in fraud patterns and consider model update.
            """
            
            alert_id = self.create_alert(
                "target_drift", title, message, "warning",
                {"target_drift": target_drift, "fraud_rate_change": target_drift}
            )
            alerts_created.append(alert_id)
        
        return alerts_created
    
    def check_performance_alerts(self, metrics: Dict[str, Any]):
        """Check for performance alerts"""
        alerts_created = []
        
        # Check model accuracy
        accuracy = metrics.get("model_accuracy", 0)
        if accuracy < self.alert_config["performance_threshold"]:
            title = "MODEL PERFORMANCE DEGRADATION"
            message = f"""
            Model accuracy dropped below threshold: {accuracy:.4f}
            Threshold: {self.alert_config['performance_threshold']:.4f}
            
            Current metrics:
            - Accuracy: {accuracy:.4f}
            - Error Rate: {metrics.get('error_rate', 0):.4f}
            - Response Time: {metrics.get('avg_response_time', 0):.4f}s
            
            Recommendation: Retrain model with recent data.
            """
            
            alert_id = self.create_alert(
                "performance", title, message, "warning",
                {"accuracy": accuracy, "error_rate": metrics.get('error_rate', 0)}
            )
            alerts_created.append(alert_id)
        
        # Check error rate
        error_rate = metrics.get("error_rate", 0)
        if error_rate > self.alert_config["error_rate_threshold"]:
            title = "HIGH ERROR RATE DETECTED"
            message = f"""
            Error rate exceeded threshold: {error_rate:.4f}
            Threshold: {self.alert_config['error_rate_threshold']:.4f}
            
            Recent errors may indicate system issues or data quality problems.
            """
            
            alert_id = self.create_alert(
                "error_rate", title, message, "critical",
                {"error_rate": error_rate}
            )
            alerts_created.append(alert_id)
        
        # Check response time
        response_time = metrics.get("avg_response_time", 0)
        if response_time > self.alert_config["response_time_threshold"]:
            title = "HIGH RESPONSE TIME DETECTED"
            message = f"""
            Average response time exceeded threshold: {response_time:.4f}s
            Threshold: {self.alert_config['response_time_threshold']:.4f}s
            
            System may be experiencing high load or performance issues.
            """
            
            alert_id = self.create_alert(
                "response_time", title, message, "warning",
                {"response_time": response_time}
            )
            alerts_created.append(alert_id)
        
        return alerts_created
    
    def get_recent_alerts(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent alerts"""
        alert_jsons = self.redis_client.lrange(self.alert_history_key, 0, limit - 1)
        return [json.loads(alert) for alert in alert_jsons]
    
    def get_alert_statistics(self) -> Dict[str, Any]:
        """Get alert statistics"""
        recent_alerts = self.get_recent_alerts(1000)
        
        stats = {
            "total_alerts": len(recent_alerts),
            "last_24h": 0,
            "last_1h": 0,
            "by_severity": {"critical": 0, "warning": 0, "info": 0},
            "by_type": {}
        }
        
        now = datetime.now()
        for alert in recent_alerts:
            alert_time = datetime.fromisoformat(alert["timestamp"])
            
            # Time-based stats
            if (now - alert_time).total_seconds() < 86400:  # Last 24h
                stats["last_24h"] += 1
            if (now - alert_time).total_seconds() < 3600:  # Last 1h
                stats["last_1h"] += 1
            
            # Severity stats
            severity = alert.get("severity", "info")
            if severity in stats["by_severity"]:
                stats["by_severity"][severity] += 1
            
            # Type stats
            alert_type = alert.get("type", "unknown")
            stats["by_type"][alert_type] = stats["by_type"].get(alert_type, 0) + 1
        
        return stats

class DriftMonitor:
    """Automated drift monitoring system"""
    
    def __init__(self):
        self.alert_manager = AlertManager()
        self.data_path = "data/creditcard.csv"
        self.last_check_key = "last_drift_check"
        
    def run_drift_check(self):
        """Run drift monitoring check"""
        logger.info("Starting automated drift check...")
        
        try:
            # Load and process data
            df_processed = load_and_preprocess_data(self.data_path)
            reference_data, production_data = create_reference_and_production(df_processed)
            
            # Analyze drift
            drift_results = analyze_drift(reference_data, production_data)
            
            # Check for alerts
            alerts = self.alert_manager.check_drift_alerts(drift_results)
            
            # Store results
            self.store_drift_results(drift_results)
            
            # Update last check time
            self.redis_client.set(self.last_check_key, datetime.now().isoformat())
            
            logger.info(f"Drift check completed. {len(alerts)} alerts created.")
            return drift_results, alerts
            
        except Exception as e:
            logger.error(f"Drift check failed: {str(e)}")
            # Create error alert
            self.alert_manager.create_alert(
                "system_error", "Drift Monitoring Failed", 
                f"Automated drift monitoring failed: {str(e)}", "critical"
            )
            return None, []
    
    def store_drift_results(self, drift_results: Dict[str, Any]):
        """Store drift results in Redis"""
        timestamp = datetime.now().isoformat()
        
        # Store latest results
        self.redis_client.hset("latest_drift_results", mapping={
            "timestamp": timestamp,
            "max_feature_drift": str(max([metrics['mean_drift'] + metrics['std_drift'] 
                                        for col, metrics in drift_results.items() 
                                        if col != 'target'], default=0)),
            "target_drift": str(drift_results.get('target', {}).get('target_drift', 0))
        })
        
        # Store historical data
        history_key = f"drift_history:{datetime.now().strftime('%Y-%m-%d')}"
        self.redis_client.lpush(history_key, json.dumps({
            "timestamp": timestamp,
            "results": drift_results
        }))
        self.redis_client.expire(history_key, 86400 * 30)  # Keep 30 days
    
    def start_monitoring(self):
        """Start continuous monitoring"""
        logger.info("Starting continuous drift monitoring...")
        
        while True:
            try:
                self.run_drift_check()
                
                # Sleep for configured interval
                time.sleep(self.alert_manager.alert_config["check_interval"])
                
            except KeyboardInterrupt:
                logger.info("Monitoring stopped by user")
                break
            except Exception as e:
                logger.error(f"Monitoring error: {str(e)}")
                time.sleep(60)  # Wait 1 minute before retrying

def main():
    """Main function for automated monitoring"""
    logger.info("Starting automated drift monitoring and alerting system...")
    
    monitor = DriftMonitor()
    
    try:
        # Run initial check
        monitor.run_drift_check()
        
        # Start continuous monitoring
        monitor.start_monitoring()
        
    except Exception as e:
        logger.error(f"Monitoring system failed: {str(e)}")
        raise

if __name__ == "__main__":
    main()
