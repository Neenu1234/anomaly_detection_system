"""
Airflow DAG for Revenue Anomaly Detection Pipeline

This DAG orchestrates the entire anomaly detection pipeline including:
- Model retraining
- Report generation
- LLM prompt updates
- Data quality checks
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.email import EmailOperator
from airflow.providers.postgres.operators.postgres import PostgresOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.models import Variable
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
import logging

# Default arguments
default_args = {
    'owner': 'data-team',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
    'email': ['admin@company.com']
}

# DAG definition
dag = DAG(
    'revenue_anomaly_detection_pipeline',
    default_args=default_args,
    description='Revenue anomaly detection and reporting pipeline',
    schedule_interval='0 */6 * * *',  # Every 6 hours
    catchup=False,
    tags=['revenue', 'anomaly-detection', 'ml', 'reporting']
)


def check_data_quality(**context):
    """Check data quality and completeness."""
    logging.info("Starting data quality check...")
    
    # Get database connection
    postgres_hook = PostgresHook(postgres_conn_id='postgres_default')
    engine = postgres_hook.get_sqlalchemy_engine()
    
    with engine.connect() as conn:
        # Check for missing data in the last 6 hours
        query = text("""
            SELECT 
                COUNT(*) as total_points,
                COUNT(CASE WHEN revenue IS NULL THEN 1 END) as null_revenue,
                COUNT(CASE WHEN timestamp IS NULL THEN 1 END) as null_timestamp,
                MIN(timestamp) as earliest_timestamp,
                MAX(timestamp) as latest_timestamp
            FROM revenue_data 
            WHERE timestamp >= NOW() - INTERVAL '6 hours'
        """)
        
        result = conn.execute(query).fetchone()
        
        total_points = result[0]
        null_revenue = result[1]
        null_timestamp = result[2]
        earliest = result[3]
        latest = result[4]
        
        logging.info(f"Data quality check results:")
        logging.info(f"Total points: {total_points}")
        logging.info(f"Null revenue: {null_revenue}")
        logging.info(f"Null timestamp: {null_timestamp}")
        logging.info(f"Time range: {earliest} to {latest}")
        
        # Check if we have sufficient data
        if total_points < 100:  # Expect at least 100 points in 6 hours
            raise ValueError(f"Insufficient data points: {total_points}")
        
        if null_revenue > 0 or null_timestamp > 0:
            raise ValueError(f"Data quality issues: {null_revenue} null revenue, {null_timestamp} null timestamps")
        
        # Store results in XCom for downstream tasks
        context['task_instance'].xcom_push(key='data_quality', value={
            'total_points': total_points,
            'null_revenue': null_revenue,
            'null_timestamp': null_timestamp,
            'earliest_timestamp': earliest.isoformat() if earliest else None,
            'latest_timestamp': latest.isoformat() if latest else None
        })
        
        logging.info("Data quality check completed successfully")


def retrain_models(**context):
    """Retrain ML models with recent data."""
    logging.info("Starting model retraining...")
    
    postgres_hook = PostgresHook(postgres_conn_id='postgres_default')
    engine = postgres_hook.get_sqlalchemy_engine()
    
    with engine.connect() as conn:
        # Get recent data for training
        query = text("""
            SELECT timestamp, revenue, seasonal_factor, active_anomalies
            FROM revenue_data 
            WHERE timestamp >= NOW() - INTERVAL '7 days'
            ORDER BY timestamp
        """)
        
        df = pd.read_sql(query, conn)
        
        if len(df) < 1000:  # Need sufficient data for training
            raise ValueError(f"Insufficient data for training: {len(df)} points")
        
        # Prepare data
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp')
        
        # Simple model retraining simulation
        # In a real implementation, you would retrain Prophet, SARIMA, etc.
        
        # Calculate model performance metrics
        recent_data = df.tail(100)
        revenue_mean = recent_data['revenue'].mean()
        revenue_std = recent_data['revenue'].std()
        
        # Store model metrics
        model_metrics = {
            'training_data_points': len(df),
            'recent_mean': float(revenue_mean),
            'recent_std': float(revenue_std),
            'retrained_at': datetime.now().isoformat()
        }
        
        context['task_instance'].xcom_push(key='model_metrics', value=model_metrics)
        
        logging.info(f"Model retraining completed. Trained on {len(df)} data points")
        logging.info(f"Recent revenue stats: mean={revenue_mean:.2f}, std={revenue_std:.2f}")


def generate_anomaly_report(**context):
    """Generate comprehensive anomaly report."""
    logging.info("Generating anomaly report...")
    
    postgres_hook = PostgresHook(postgres_conn_id='postgres_default')
    engine = postgres_hook.get_sqlalchemy_engine()
    
    with engine.connect() as conn:
        # Get anomaly statistics for the last 6 hours
        query = text("""
            SELECT 
                COUNT(*) as total_anomalies,
                AVG(severity) as avg_severity,
                MAX(severity) as max_severity,
                COUNT(CASE WHEN severity > 0.7 THEN 1 END) as high_severity_count,
                COUNT(CASE WHEN anomaly_methods LIKE '%isolation_forest%' THEN 1 END) as isolation_forest_count,
                COUNT(CASE WHEN anomaly_methods LIKE '%statistical%' THEN 1 END) as statistical_count
            FROM anomaly_detections 
            WHERE timestamp >= NOW() - INTERVAL '6 hours'
            AND is_anomaly = true
        """)
        
        anomaly_stats = conn.execute(query).fetchone()
        
        # Get revenue statistics
        revenue_query = text("""
            SELECT 
                AVG(revenue) as avg_revenue,
                MIN(revenue) as min_revenue,
                MAX(revenue) as max_revenue,
                STDDEV(revenue) as std_revenue,
                COUNT(*) as total_points
            FROM revenue_data 
            WHERE timestamp >= NOW() - INTERVAL '6 hours'
        """)
        
        revenue_stats = conn.execute(revenue_query).fetchone()
        
        # Generate report
        report = f"""
        REVENUE ANOMALY DETECTION REPORT
        Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        Period: Last 6 hours
        
        ANOMALY SUMMARY:
        - Total Anomalies Detected: {anomaly_stats[0] or 0}
        - Average Severity: {anomaly_stats[1] or 0:.2f}
        - Maximum Severity: {anomaly_stats[2] or 0:.2f}
        - High Severity Anomalies (>0.7): {anomaly_stats[3] or 0}
        
        DETECTION METHOD BREAKDOWN:
        - Isolation Forest Detections: {anomaly_stats[4] or 0}
        - Statistical Method Detections: {anomaly_stats[5] or 0}
        
        REVENUE SUMMARY:
        - Average Revenue: ${revenue_stats[0] or 0:,.2f}
        - Revenue Range: ${revenue_stats[1] or 0:,.2f} - ${revenue_stats[2] or 0:,.2f}
        - Revenue Volatility (Std Dev): ${revenue_stats[3] or 0:,.2f}
        - Total Data Points: {revenue_stats[4] or 0}
        
        RECOMMENDATIONS:
        """
        
        # Add recommendations based on data
        if anomaly_stats[0] and anomaly_stats[0] > 10:
            report += "- High number of anomalies detected. Consider investigating system issues.\n"
        
        if anomaly_stats[2] and anomaly_stats[2] > 0.8:
            report += "- High severity anomalies detected. Immediate attention required.\n"
        
        if revenue_stats[3] and revenue_stats[3] > revenue_stats[0] * 0.2:
            report += "- High revenue volatility detected. Monitor for unusual patterns.\n"
        
        if not anomaly_stats[0] or anomaly_stats[0] == 0:
            report += "- No anomalies detected. System operating normally.\n"
        
        # Store report
        context['task_instance'].xcom_push(key='anomaly_report', value=report)
        
        logging.info("Anomaly report generated successfully")


def update_llm_prompts(**context):
    """Update LLM prompts based on recent anomaly patterns."""
    logging.info("Updating LLM prompts...")
    
    postgres_hook = PostgresHook(postgres_conn_id='postgres_default')
    engine = postgres_hook.get_sqlalchemy_engine()
    
    with engine.connect() as conn:
        # Analyze recent anomaly patterns
        query = text("""
            SELECT anomaly_methods, severity, COUNT(*) as count
            FROM anomaly_detections 
            WHERE timestamp >= NOW() - INTERVAL '7 days'
            AND is_anomaly = true
            GROUP BY anomaly_methods, severity
            ORDER BY count DESC
            LIMIT 10
        """)
        
        patterns = conn.execute(query).fetchall()
        
        # Generate prompt updates based on patterns
        prompt_updates = {
            'common_patterns': [],
            'severity_distribution': {},
            'method_effectiveness': {},
            'updated_at': datetime.now().isoformat()
        }
        
        for pattern in patterns:
            methods, severity, count = pattern
            prompt_updates['common_patterns'].append({
                'methods': methods,
                'severity': float(severity),
                'count': count
            })
        
        # Store prompt updates
        context['task_instance'].xcom_push(key='prompt_updates', value=prompt_updates)
        
        logging.info(f"LLM prompts updated based on {len(patterns)} anomaly patterns")


def send_alerts(**context):
    """Send alerts for critical anomalies."""
    logging.info("Checking for critical anomalies...")
    
    postgres_hook = PostgresHook(postgres_conn_id='postgres_default')
    engine = postgres_hook.get_sqlalchemy_engine()
    
    with engine.connect() as conn:
        # Check for high severity anomalies in the last hour
        query = text("""
            SELECT timestamp, actual_revenue, severity, anomaly_methods
            FROM anomaly_detections 
            WHERE timestamp >= NOW() - INTERVAL '1 hour'
            AND is_anomaly = true
            AND severity > 0.8
            ORDER BY severity DESC
        """)
        
        critical_anomalies = conn.execute(query).fetchall()
        
        if critical_anomalies:
            alert_message = f"""
            CRITICAL ANOMALY ALERT
            
            {len(critical_anomalies)} high-severity anomalies detected in the last hour:
            
            """
            
            for anomaly in critical_anomalies:
                alert_message += f"""
            - Time: {anomaly[0]}
            - Revenue: ${anomaly[1]:,.2f}
            - Severity: {anomaly[2]:.2f}
            - Methods: {anomaly[3]}
            
            """
            
            alert_message += """
            Please investigate immediately.
            
            Best regards,
            Revenue Anomaly Detection System
            """
            
            # Store alert for email task
            context['task_instance'].xcom_push(key='alert_message', value=alert_message)
            context['task_instance'].xcom_push(key='critical_anomalies_count', value=len(critical_anomalies))
            
            logging.warning(f"Critical anomalies detected: {len(critical_anomalies)}")
        else:
            logging.info("No critical anomalies detected")
            context['task_instance'].xcom_push(key='critical_anomalies_count', value=0)


# Task definitions
data_quality_check = PythonOperator(
    task_id='check_data_quality',
    python_callable=check_data_quality,
    dag=dag
)

model_retraining = PythonOperator(
    task_id='retrain_models',
    python_callable=retrain_models,
    dag=dag
)

anomaly_reporting = PythonOperator(
    task_id='generate_anomaly_report',
    python_callable=generate_anomaly_report,
    dag=dag
)

llm_prompt_update = PythonOperator(
    task_id='update_llm_prompts',
    python_callable=update_llm_prompts,
    dag=dag
)

alert_check = PythonOperator(
    task_id='check_critical_anomalies',
    python_callable=send_alerts,
    dag=dag
)

# Email alert task (conditional)
send_email_alert = EmailOperator(
    task_id='send_email_alert',
    to=['admin@company.com', 'data-team@company.com'],
    subject='Critical Revenue Anomalies Detected',
    html_content="{{ ti.xcom_pull(task_ids='check_critical_anomalies', key='alert_message') }}",
    dag=dag,
    trigger_rule='none_failed'  # Only run if no upstream tasks failed
)

# Database cleanup task
database_cleanup = PostgresOperator(
    task_id='cleanup_old_data',
    postgres_conn_id='postgres_default',
    sql="""
        DELETE FROM revenue_data 
        WHERE timestamp < NOW() - INTERVAL '30 days';
        
        DELETE FROM anomaly_detections 
        WHERE timestamp < NOW() - INTERVAL '30 days';
    """,
    dag=dag
)

# Task dependencies
data_quality_check >> [model_retraining, anomaly_reporting, llm_prompt_update]
model_retraining >> alert_check
anomaly_reporting >> alert_check
llm_prompt_update >> alert_check
alert_check >> send_email_alert
alert_check >> database_cleanup
