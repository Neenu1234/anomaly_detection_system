"""
Real-Time Anomaly Detection System

This module implements multiple anomaly detection methods:
- Prophet forecasting with confidence intervals
- SARIMA forecasting
- PyOD isolation forest
- Statistical methods (Z-score, IQR)
"""

import os
import json
import time
import logging
import pickle
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd
from kafka import KafkaConsumer, KafkaProducer
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# ML and forecasting imports
from prophet import Prophet
from statsmodels.tsa.statespace.sarimax import SARIMAX
from pyod.models.iforest import IForest
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest as SklearnIsolationForest

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AnomalyDetector:
    """Main anomaly detection class that combines multiple methods."""
    
    def __init__(self, 
                 window_size: int = 100,
                 confidence_threshold: float = 0.95,
                 z_score_threshold: float = 3.0):
        """
        Initialize the anomaly detector.
        
        Args:
            window_size: Number of recent points to consider for detection
            confidence_threshold: Confidence level for Prophet predictions
            z_score_threshold: Z-score threshold for statistical detection
        """
        self.window_size = window_size
        self.confidence_threshold = confidence_threshold
        self.z_score_threshold = z_score_threshold
        
        # Data storage
        self.revenue_data: List[Dict] = []
        self.predictions: List[Dict] = []
        
        # Models
        self.prophet_model = None
        self.sarima_model = None
        self.isolation_forest = None
        self.scaler = StandardScaler()
        
        # Model training flags
        self.prophet_trained = False
        self.sarima_trained = False
        self.isolation_trained = False
        
    def add_data_point(self, data_point: Dict):
        """Add a new data point to the detection window."""
        self.revenue_data.append(data_point)
        
        # Keep only the most recent window_size points
        if len(self.revenue_data) > self.window_size:
            self.revenue_data = self.revenue_data[-self.window_size:]
    
    def _prepare_prophet_data(self) -> pd.DataFrame:
        """Prepare data for Prophet model."""
        if len(self.revenue_data) < 10:
            return None
            
        df = pd.DataFrame(self.revenue_data)
        df['ds'] = pd.to_datetime(df['timestamp'])
        df['y'] = df['revenue']
        
        return df[['ds', 'y']]
    
    def _train_prophet_model(self):
        """Train Prophet model for forecasting."""
        df = self._prepare_prophet_data()
        if df is None or len(df) < 20:
            return False
            
        try:
            self.prophet_model = Prophet(
                interval_width=self.confidence_threshold,
                daily_seasonality=True,
                weekly_seasonality=True,
                yearly_seasonality=False
            )
            
            # Add custom seasonalities
            self.prophet_model.add_seasonality(
                name='hourly',
                period=24,
                fourier_order=8
            )
            
            self.prophet_model.fit(df)
            self.prophet_trained = True
            logger.info("Prophet model trained successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train Prophet model: {e}")
            return False
    
    def _predict_prophet(self, periods: int = 1) -> Optional[Dict]:
        """Make predictions using Prophet model."""
        if not self.prophet_trained or self.prophet_model is None:
            return None
            
        try:
            future = self.prophet_model.make_future_dataframe(periods=periods, freq='min')
            forecast = self.prophet_model.predict(future)
            
            # Get the latest prediction
            latest_pred = forecast.iloc[-1]
            
            return {
                'predicted_value': latest_pred['yhat'],
                'lower_bound': latest_pred['yhat_lower'],
                'upper_bound': latest_pred['yhat_upper'],
                'confidence': self.confidence_threshold
            }
            
        except Exception as e:
            logger.error(f"Prophet prediction failed: {e}")
            return None
    
    def _train_sarima_model(self):
        """Train SARIMA model for forecasting."""
        if len(self.revenue_data) < 30:
            return False
            
        try:
            df = pd.DataFrame(self.revenue_data)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp')
            
            # Simple SARIMA model
            self.sarima_model = SARIMAX(
                df['revenue'],
                order=(1, 1, 1),
                seasonal_order=(1, 1, 1, 24),  # Daily seasonality
                enforce_stationarity=False,
                enforce_invertibility=False
            )
            
            self.sarima_model = self.sarima_model.fit(disp=False)
            self.sarima_trained = True
            logger.info("SARIMA model trained successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train SARIMA model: {e}")
            return False
    
    def _predict_sarima(self, periods: int = 1) -> Optional[Dict]:
        """Make predictions using SARIMA model."""
        if not self.sarima_trained or self.sarima_model is None:
            return None
            
        try:
            forecast = self.sarima_model.forecast(steps=periods)
            conf_int = self.sarima_model.get_forecast(steps=periods).conf_int()
            
            return {
                'predicted_value': forecast.iloc[-1],
                'lower_bound': conf_int.iloc[-1, 0],
                'upper_bound': conf_int.iloc[-1, 1],
                'confidence': 0.95
            }
            
        except Exception as e:
            logger.error(f"SARIMA prediction failed: {e}")
            return None
    
    def _train_isolation_forest(self):
        """Train Isolation Forest model."""
        if len(self.revenue_data) < 20:
            return False
            
        try:
            df = pd.DataFrame(self.revenue_data)
            
            # Prepare features
            features = ['revenue', 'seasonal_factor']
            if 'active_anomalies' in df.columns:
                features.append('active_anomalies')
                
            X = df[features].fillna(0)
            
            # Scale features
            X_scaled = self.scaler.fit_transform(X)
            
            # Train Isolation Forest
            self.isolation_forest = IForest(
                contamination=0.1,  # Expect 10% anomalies
                random_state=42
            )
            
            self.isolation_forest.fit(X_scaled)
            self.isolation_trained = True
            logger.info("Isolation Forest model trained successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train Isolation Forest: {e}")
            return False
    
    def _detect_isolation_forest(self, data_point: Dict) -> Optional[Dict]:
        """Detect anomalies using Isolation Forest."""
        if not self.isolation_trained or self.isolation_forest is None:
            return None
            
        try:
            # Prepare features for the data point
            features = [data_point['revenue'], data_point['seasonal_factor']]
            if 'active_anomalies' in data_point:
                features.append(data_point['active_anomalies'])
            else:
                features.append(0)
                
            X = np.array(features).reshape(1, -1)
            X_scaled = self.scaler.transform(X)
            
            # Predict anomaly
            anomaly_score = self.isolation_forest.decision_function(X_scaled)[0]
            is_anomaly = self.isolation_forest.predict(X_scaled)[0] == -1
            
            return {
                'is_anomaly': bool(is_anomaly),
                'anomaly_score': float(anomaly_score),
                'method': 'isolation_forest'
            }
            
        except Exception as e:
            logger.error(f"Isolation Forest detection failed: {e}")
            return None
    
    def _detect_statistical(self, data_point: Dict) -> Dict:
        """Detect anomalies using statistical methods."""
        if len(self.revenue_data) < 10:
            return {'is_anomaly': False, 'method': 'statistical', 'reason': 'insufficient_data'}
            
        revenues = [point['revenue'] for point in self.revenue_data[-20:]]  # Last 20 points
        current_revenue = data_point['revenue']
        
        # Z-score detection
        mean_revenue = np.mean(revenues)
        std_revenue = np.std(revenues)
        
        if std_revenue == 0:
            z_score = 0
        else:
            z_score = abs(current_revenue - mean_revenue) / std_revenue
            
        z_score_anomaly = z_score > self.z_score_threshold
        
        # IQR detection
        q1 = np.percentile(revenues, 25)
        q3 = np.percentile(revenues, 75)
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        
        iqr_anomaly = current_revenue < lower_bound or current_revenue > upper_bound
        
        return {
            'is_anomaly': z_score_anomaly or iqr_anomaly,
            'z_score': z_score,
            'iqr_anomaly': iqr_anomaly,
            'method': 'statistical',
            'mean': mean_revenue,
            'std': std_revenue,
            'bounds': {'lower': lower_bound, 'upper': upper_bound}
        }
    
    def detect_anomalies(self, data_point: Dict) -> Dict:
        """
        Detect anomalies using multiple methods.
        
        Args:
            data_point: Revenue data point to analyze
            
        Returns:
            Dictionary containing anomaly detection results
        """
        # Add data point to window
        self.add_data_point(data_point)
        
        # Train models if needed
        if not self.prophet_trained and len(self.revenue_data) >= 20:
            self._train_prophet_model()
            
        if not self.sarima_trained and len(self.revenue_data) >= 30:
            self._train_sarima_model()
            
        if not self.isolation_trained and len(self.revenue_data) >= 20:
            self._train_isolation_forest()
        
        # Get predictions
        prophet_pred = self._predict_prophet()
        sarima_pred = self._predict_sarima()
        
        # Detect anomalies
        isolation_result = self._detect_isolation_forest(data_point)
        statistical_result = self._detect_statistical(data_point)
        
        # Combine results
        anomaly_results = {
            'timestamp': data_point['timestamp'],
            'actual_revenue': data_point['revenue'],
            'predictions': {
                'prophet': prophet_pred,
                'sarima': sarima_pred
            },
            'anomaly_detection': {
                'isolation_forest': isolation_result,
                'statistical': statistical_result
            }
        }
        
        # Determine overall anomaly status
        anomaly_methods = []
        if isolation_result and isolation_result['is_anomaly']:
            anomaly_methods.append('isolation_forest')
        if statistical_result['is_anomaly']:
            anomaly_methods.append('statistical')
            
        anomaly_results['is_anomaly'] = len(anomaly_methods) > 0
        anomaly_results['anomaly_methods'] = anomaly_methods
        
        # Calculate anomaly severity
        severity = 0
        if anomaly_results['is_anomaly']:
            if 'isolation_forest' in anomaly_methods:
                severity += 0.5
            if 'statistical' in anomaly_methods:
                severity += 0.5
                
        anomaly_results['severity'] = severity
        
        return anomaly_results


class KafkaAnomalyConsumer:
    """Kafka consumer for processing revenue data and detecting anomalies."""
    
    def __init__(self,
                 bootstrap_servers: str = "localhost:9092",
                 topic: str = "revenue-stream",
                 database_url: str = None):
        """
        Initialize Kafka consumer.
        
        Args:
            bootstrap_servers: Kafka bootstrap servers
            topic: Kafka topic name
            database_url: Database connection URL
        """
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.database_url = database_url
        self.consumer = None
        self.detector = AnomalyDetector()
        self.engine = None
        
        if database_url:
            self._setup_database()
    
    def _setup_database(self):
        """Setup database connection."""
        try:
            self.engine = create_engine(self.database_url)
            
            # Create tables if they don't exist
            with self.engine.connect() as conn:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS revenue_data (
                        id SERIAL PRIMARY KEY,
                        timestamp TIMESTAMP,
                        revenue DECIMAL(10,2),
                        base_revenue DECIMAL(10,2),
                        seasonal_factor DECIMAL(5,3),
                        active_anomalies INTEGER,
                        anomaly_types TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """))
                
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS anomaly_detections (
                        id SERIAL PRIMARY KEY,
                        timestamp TIMESTAMP,
                        actual_revenue DECIMAL(10,2),
                        is_anomaly BOOLEAN,
                        severity DECIMAL(3,2),
                        anomaly_methods TEXT,
                        prophet_prediction DECIMAL(10,2),
                        sarima_prediction DECIMAL(10,2),
                        isolation_forest_score DECIMAL(10,6),
                        z_score DECIMAL(10,6),
                        detection_data JSONB,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """))
                
            logger.info("Database setup completed")
            
        except Exception as e:
            logger.error(f"Database setup failed: {e}")
    
    def _create_consumer(self):
        """Create Kafka consumer."""
        try:
            self.consumer = KafkaConsumer(
                self.topic,
                bootstrap_servers=self.bootstrap_servers,
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                auto_offset_reset='latest',
                group_id='anomaly-detector-group',
                enable_auto_commit=True,
                auto_commit_interval_ms=1000
            )
            logger.info(f"Connected to Kafka topic: {self.topic}")
        except Exception as e:
            logger.error(f"Failed to create Kafka consumer: {e}")
            raise
    
    def _save_to_database(self, data_point: Dict, anomaly_result: Dict):
        """Save data to database."""
        if not self.engine:
            return
            
        try:
            with self.engine.connect() as conn:
                # Save revenue data
                conn.execute(text("""
                    INSERT INTO revenue_data 
                    (timestamp, revenue, base_revenue, seasonal_factor, active_anomalies, anomaly_types)
                    VALUES (:timestamp, :revenue, :base_revenue, :seasonal_factor, :active_anomalies, :anomaly_types)
                """), {
                    'timestamp': data_point['timestamp'],
                    'revenue': data_point['revenue'],
                    'base_revenue': data_point['base_revenue'],
                    'seasonal_factor': data_point['seasonal_factor'],
                    'active_anomalies': data_point['active_anomalies'],
                    'anomaly_types': ','.join(data_point['anomaly_types'])
                })
                
                # Save anomaly detection results
                prophet_pred = anomaly_result['predictions']['prophet']
                sarima_pred = anomaly_result['predictions']['sarima']
                isolation_result = anomaly_result['anomaly_detection']['isolation_forest']
                statistical_result = anomaly_result['anomaly_detection']['statistical']
                
                conn.execute(text("""
                    INSERT INTO anomaly_detections 
                    (timestamp, actual_revenue, is_anomaly, severity, anomaly_methods,
                     prophet_prediction, sarima_prediction, isolation_forest_score, z_score, detection_data)
                    VALUES (:timestamp, :actual_revenue, :is_anomaly, :severity, :anomaly_methods,
                            :prophet_prediction, :sarima_prediction, :isolation_forest_score, :z_score, :detection_data)
                """), {
                    'timestamp': anomaly_result['timestamp'],
                    'actual_revenue': anomaly_result['actual_revenue'],
                    'is_anomaly': anomaly_result['is_anomaly'],
                    'severity': anomaly_result['severity'],
                    'anomaly_methods': ','.join(anomaly_result['anomaly_methods']),
                    'prophet_prediction': prophet_pred['predicted_value'] if prophet_pred else None,
                    'sarima_prediction': sarima_pred['predicted_value'] if sarima_pred else None,
                    'isolation_forest_score': isolation_result['anomaly_score'] if isolation_result else None,
                    'z_score': statistical_result['z_score'] if statistical_result else None,
                    'detection_data': json.dumps(anomaly_result)
                })
                
        except Exception as e:
            logger.error(f"Failed to save to database: {e}")
    
    def start_consuming(self):
        """Start consuming revenue data and detecting anomalies."""
        if self.consumer is None:
            self._create_consumer()
        
        logger.info("Starting anomaly detection...")
        
        try:
            for message in self.consumer:
                data_point = message.value
                
                # Detect anomalies
                anomaly_result = self.detector.detect_anomalies(data_point)
                
                # Log results
                if anomaly_result['is_anomaly']:
                    logger.warning(f"ANOMALY DETECTED: {anomaly_result['timestamp']} - "
                                 f"Revenue: ${anomaly_result['actual_revenue']:,} - "
                                 f"Methods: {anomaly_result['anomaly_methods']} - "
                                 f"Severity: {anomaly_result['severity']}")
                else:
                    logger.info(f"Normal: {anomaly_result['timestamp']} - "
                              f"Revenue: ${anomaly_result['actual_revenue']:,}")
                
                # Save to database
                self._save_to_database(data_point, anomaly_result)
                
        except KeyboardInterrupt:
            logger.info("Stopping anomaly detection...")
        except Exception as e:
            logger.error(f"Error in anomaly detection: {e}")
        finally:
            if self.consumer:
                self.consumer.close()


def main():
    """Main function to run the anomaly detector."""
    # Get configuration from environment variables
    bootstrap_servers = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
    topic = os.getenv('TOPIC_NAME', 'revenue-stream')
    database_url = os.getenv('DATABASE_URL', 'postgresql://airflow:airflow@postgres/airflow')
    
    # Create and start consumer
    consumer = KafkaAnomalyConsumer(
        bootstrap_servers=bootstrap_servers,
        topic=topic,
        database_url=database_url
    )
    
    consumer.start_consuming()


if __name__ == "__main__":
    main()
