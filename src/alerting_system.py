"""
Alerting System for Revenue Anomalies

This module handles Slack and email alerts for critical anomalies,
with configurable thresholds and notification channels.
"""

import os
import json
import logging
import smtplib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AlertManager:
    """Manages alerts for revenue anomalies."""
    
    def __init__(self, 
                 database_url: str = None,
                 slack_webhook_url: str = None,
                 email_config: Dict = None):
        """
        Initialize the alert manager.
        
        Args:
            database_url: Database connection URL
            slack_webhook_url: Slack webhook URL for notifications
            email_config: Email configuration dictionary
        """
        self.database_url = database_url
        self.slack_webhook_url = slack_webhook_url or os.getenv('SLACK_WEBHOOK_URL')
        self.email_config = email_config or {
            'smtp_server': os.getenv('SMTP_SERVER', 'smtp.gmail.com'),
            'smtp_port': int(os.getenv('SMTP_PORT', '587')),
            'username': os.getenv('EMAIL_USERNAME'),
            'password': os.getenv('EMAIL_PASSWORD'),
            'from_email': os.getenv('FROM_EMAIL'),
            'to_emails': os.getenv('TO_EMAILS', '').split(',')
        }
        
        self.engine = None
        if database_url:
            self._setup_database()
    
    def _setup_database(self):
        """Setup database connection."""
        try:
            self.engine = create_engine(self.database_url)
            logger.info("Database connection established for alerting")
        except Exception as e:
            logger.error(f"Database setup failed: {e}")
    
    def get_critical_anomalies(self, 
                              hours: int = 1, 
                              severity_threshold: float = 0.8) -> List[Dict]:
        """
        Get critical anomalies from the database.
        
        Args:
            hours: Number of hours to look back
            severity_threshold: Minimum severity threshold
            
        Returns:
            List of critical anomalies
        """
        if not self.engine:
            return []
        
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT timestamp, actual_revenue, severity, anomaly_methods,
                           prophet_prediction, sarima_prediction, isolation_forest_score, z_score
                    FROM anomaly_detections 
                    WHERE timestamp >= NOW() - INTERVAL '%s hours'
                    AND is_anomaly = true
                    AND severity >= %s
                    ORDER BY severity DESC, timestamp DESC
                """ % (hours, severity_threshold))
                
                result = conn.execute(query)
                anomalies = []
                
                for row in result:
                    anomalies.append({
                        'timestamp': row[0],
                        'actual_revenue': float(row[1]),
                        'severity': float(row[2]),
                        'anomaly_methods': row[3].split(',') if row[3] else [],
                        'prophet_prediction': float(row[4]) if row[4] else None,
                        'sarima_prediction': float(row[5]) if row[5] else None,
                        'isolation_forest_score': float(row[6]) if row[6] else None,
                        'z_score': float(row[7]) if row[7] else None
                    })
                
                return anomalies
                
        except Exception as e:
            logger.error(f"Failed to get critical anomalies: {e}")
            return []
    
    def send_slack_alert(self, anomalies: List[Dict]) -> bool:
        """
        Send Slack alert for critical anomalies.
        
        Args:
            anomalies: List of critical anomalies
            
        Returns:
            True if successful, False otherwise
        """
        if not self.slack_webhook_url or not anomalies:
            return False
        
        try:
            # Prepare Slack message
            message = {
                "text": f"🚨 Critical Revenue Anomalies Detected",
                "attachments": []
            }
            
            for i, anomaly in enumerate(anomalies[:5]):  # Limit to top 5
                severity_emoji = "🔴" if anomaly['severity'] > 0.9 else "🟡"
                
                attachment = {
                    "color": "danger" if anomaly['severity'] > 0.9 else "warning",
                    "fields": [
                        {
                            "title": f"{severity_emoji} Anomaly #{i+1}",
                            "value": f"Time: {anomaly['timestamp']}\nRevenue: ${anomaly['actual_revenue']:,.2f}\nSeverity: {anomaly['severity']:.2f}\nMethods: {', '.join(anomaly['anomaly_methods'])}",
                            "short": False
                        }
                    ]
                }
                
                if anomaly['prophet_prediction']:
                    attachment["fields"].append({
                        "title": "Prophet Prediction",
                        "value": f"${anomaly['prophet_prediction']:,.2f}",
                        "short": True
                    })
                
                if anomaly['sarima_prediction']:
                    attachment["fields"].append({
                        "title": "SARIMA Prediction",
                        "value": f"${anomaly['sarima_prediction']:,.2f}",
                        "short": True
                    })
                
                message["attachments"].append(attachment)
            
            # Add footer
            message["attachments"].append({
                "footer": "Revenue Anomaly Detection System",
                "ts": int(datetime.now().timestamp())
            })
            
            # Send to Slack
            response = requests.post(
                self.slack_webhook_url,
                json=message,
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"Slack alert sent successfully for {len(anomalies)} anomalies")
                return True
            else:
                logger.error(f"Slack alert failed: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to send Slack alert: {e}")
            return False
    
    def send_email_alert(self, anomalies: List[Dict]) -> bool:
        """
        Send email alert for critical anomalies.
        
        Args:
            anomalies: List of critical anomalies
            
        Returns:
            True if successful, False otherwise
        """
        if not self.email_config.get('username') or not anomalies:
            return False
        
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.email_config['from_email']
            msg['To'] = ', '.join(self.email_config['to_emails'])
            msg['Subject'] = f"🚨 Critical Revenue Anomalies Detected - {len(anomalies)} alerts"
            
            # Create HTML body
            html_body = f"""
            <html>
            <body>
                <h2 style="color: #d32f2f;">Critical Revenue Anomalies Detected</h2>
                <p><strong>Alert Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p><strong>Number of Anomalies:</strong> {len(anomalies)}</p>
                
                <h3>Anomaly Details:</h3>
                <table border="1" style="border-collapse: collapse; width: 100%;">
                    <tr style="background-color: #f5f5f5;">
                        <th style="padding: 8px;">Time</th>
                        <th style="padding: 8px;">Revenue</th>
                        <th style="padding: 8px;">Severity</th>
                        <th style="padding: 8px;">Methods</th>
                        <th style="padding: 8px;">Predictions</th>
                    </tr>
            """
            
            for i, anomaly in enumerate(anomalies[:10]):  # Limit to top 10
                severity_color = "#d32f2f" if anomaly['severity'] > 0.9 else "#ff9800"
                predictions = []
                
                if anomaly['prophet_prediction']:
                    predictions.append(f"Prophet: ${anomaly['prophet_prediction']:,.2f}")
                if anomaly['sarima_prediction']:
                    predictions.append(f"SARIMA: ${anomaly['sarima_prediction']:,.2f}")
                
                html_body += f"""
                    <tr>
                        <td style="padding: 8px;">{anomaly['timestamp']}</td>
                        <td style="padding: 8px;">${anomaly['actual_revenue']:,.2f}</td>
                        <td style="padding: 8px; color: {severity_color}; font-weight: bold;">{anomaly['severity']:.2f}</td>
                        <td style="padding: 8px;">{', '.join(anomaly['anomaly_methods'])}</td>
                        <td style="padding: 8px;">{', '.join(predictions) if predictions else 'N/A'}</td>
                    </tr>
                """
            
            html_body += """
                </table>
                
                <h3>Recommended Actions:</h3>
                <ul>
                    <li>Review the dashboard for detailed analysis</li>
                    <li>Check system logs for any technical issues</li>
                    <li>Verify data sources and pipeline integrity</li>
                    <li>Consider adjusting detection thresholds if needed</li>
                </ul>
                
                <p><strong>Dashboard:</strong> <a href="http://localhost:8501">View Live Dashboard</a></p>
                
                <hr>
                <p style="color: #666; font-size: 12px;">
                    This alert was generated by the Revenue Anomaly Detection System.<br>
                    For questions or to modify alert settings, contact the data team.
                </p>
            </body>
            </html>
            """
            
            msg.attach(MIMEText(html_body, 'html'))
            
            # Send email
            server = smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port'])
            server.starttls()
            server.login(self.email_config['username'], self.email_config['password'])
            
            text = msg.as_string()
            server.sendmail(self.email_config['from_email'], self.email_config['to_emails'], text)
            server.quit()
            
            logger.info(f"Email alert sent successfully to {len(self.email_config['to_emails'])} recipients")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")
            return False
    
    def check_and_alert(self, 
                       hours: int = 1, 
                       severity_threshold: float = 0.8,
                       send_slack: bool = True,
                       send_email: bool = True) -> Dict:
        """
        Check for critical anomalies and send alerts.
        
        Args:
            hours: Number of hours to look back
            severity_threshold: Minimum severity threshold
            send_slack: Whether to send Slack alerts
            send_email: Whether to send email alerts
            
        Returns:
            Dictionary with alert results
        """
        logger.info(f"Checking for critical anomalies (last {hours} hours, severity >= {severity_threshold})")
        
        # Get critical anomalies
        anomalies = self.get_critical_anomalies(hours, severity_threshold)
        
        if not anomalies:
            logger.info("No critical anomalies found")
            return {
                'anomalies_found': 0,
                'slack_sent': False,
                'email_sent': False,
                'message': 'No critical anomalies detected'
            }
        
        logger.warning(f"Found {len(anomalies)} critical anomalies")
        
        # Send alerts
        slack_sent = False
        email_sent = False
        
        if send_slack:
            slack_sent = self.send_slack_alert(anomalies)
        
        if send_email:
            email_sent = self.send_email_alert(anomalies)
        
        return {
            'anomalies_found': len(anomalies),
            'slack_sent': slack_sent,
            'email_sent': email_sent,
            'anomalies': anomalies,
            'message': f'Alerted on {len(anomalies)} critical anomalies'
        }


class AlertScheduler:
    """Schedules and manages periodic alert checks."""
    
    def __init__(self, alert_manager: AlertManager):
        """Initialize the alert scheduler."""
        self.alert_manager = alert_manager
        self.last_check_time = None
    
    def run_periodic_check(self, 
                          interval_minutes: int = 15,
                          severity_threshold: float = 0.8) -> Dict:
        """
        Run periodic alert check.
        
        Args:
            interval_minutes: Check interval in minutes
            severity_threshold: Severity threshold for alerts
            
        Returns:
            Alert check results
        """
        current_time = datetime.now()
        
        # Check if enough time has passed since last check
        if (self.last_check_time and 
            (current_time - self.last_check_time).total_seconds() < interval_minutes * 60):
            return {'skipped': True, 'reason': 'Interval not reached'}
        
        # Run alert check
        result = self.alert_manager.check_and_alert(
            hours=1,
            severity_threshold=severity_threshold
        )
        
        self.last_check_time = current_time
        return result


def main():
    """Main function for testing the alerting system."""
    # Get configuration from environment variables
    database_url = os.getenv('DATABASE_URL', 'postgresql://airflow:airflow@postgres/airflow')
    
    # Create alert manager
    alert_manager = AlertManager(database_url=database_url)
    
    # Test alert check
    result = alert_manager.check_and_alert(
        hours=1,
        severity_threshold=0.7,
        send_slack=True,
        send_email=True
    )
    
    print("Alert Check Results:")
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
