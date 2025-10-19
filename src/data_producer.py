"""
Synthetic Revenue Data Generator

This module generates realistic revenue time series data with:
- Linear daily growth trend
- Daily and weekly seasonality patterns
- Gaussian noise
- Injected anomalies (spikes, drops, level shifts)
"""

import os
import json
import time
import random
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from kafka import KafkaProducer
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RevenueDataGenerator:
    """Generates synthetic revenue data with realistic patterns and anomalies."""
    
    def __init__(self, 
                 base_revenue: float = 10000.0,
                 daily_growth_rate: float = 0.02,
                 noise_level: float = 0.1,
                 anomaly_probability: float = 0.05):
        """
        Initialize the revenue data generator.
        
        Args:
            base_revenue: Starting revenue value
            daily_growth_rate: Daily growth rate (2% default)
            noise_level: Standard deviation of Gaussian noise (10% default)
            anomaly_probability: Probability of injecting an anomaly (5% default)
        """
        self.base_revenue = base_revenue
        self.daily_growth_rate = daily_growth_rate
        self.noise_level = noise_level
        self.anomaly_probability = anomaly_probability
        
        # Initialize time tracking
        self.start_time = datetime.now()
        self.current_time = self.start_time
        
        # Anomaly types and their parameters
        self.anomaly_types = {
            'spike': {'magnitude_range': (1.5, 3.0), 'duration_range': (1, 3)},
            'drop': {'magnitude_range': (0.3, 0.7), 'duration_range': (1, 5)},
            'level_shift': {'magnitude_range': (0.5, 1.5), 'duration_range': (10, 30)}
        }
        
        # Active anomalies tracking
        self.active_anomalies: List[Dict] = []
        
    def _calculate_base_revenue(self, timestamp: datetime) -> float:
        """Calculate base revenue with trend."""
        days_elapsed = (timestamp - self.start_time).total_seconds() / 86400
        return self.base_revenue * (1 + self.daily_growth_rate) ** days_elapsed
    
    def _calculate_seasonality(self, timestamp: datetime) -> float:
        """Calculate seasonal components (daily and weekly patterns)."""
        # Daily seasonality (higher revenue during business hours)
        hour = timestamp.hour
        daily_factor = 1.0
        if 9 <= hour <= 17:  # Business hours
            daily_factor = 1.2
        elif 18 <= hour <= 22:  # Evening
            daily_factor = 0.8
        else:  # Night/early morning
            daily_factor = 0.3
            
        # Weekly seasonality (higher revenue on weekdays)
        weekday = timestamp.weekday()
        weekly_factor = 1.0
        if weekday < 5:  # Monday-Friday
            weekly_factor = 1.1
        else:  # Weekend
            weekly_factor = 0.7
            
        return daily_factor * weekly_factor
    
    def _generate_anomaly(self, timestamp: datetime) -> Optional[Dict]:
        """Generate a new anomaly if probability threshold is met."""
        if random.random() > self.anomaly_probability:
            return None
            
        anomaly_type = random.choice(list(self.anomaly_types.keys()))
        params = self.anomaly_types[anomaly_type]
        
        magnitude = random.uniform(*params['magnitude_range'])
        duration = random.randint(*params['duration_range'])
        
        anomaly = {
            'type': anomaly_type,
            'magnitude': magnitude,
            'start_time': timestamp,
            'duration_minutes': duration,
            'end_time': timestamp + timedelta(minutes=duration)
        }
        
        self.active_anomalies.append(anomaly)
        logger.info(f"Generated {anomaly_type} anomaly: {magnitude:.2f}x magnitude for {duration} minutes")
        
        return anomaly
    
    def _apply_active_anomalies(self, revenue: float, timestamp: datetime) -> float:
        """Apply currently active anomalies to revenue."""
        modified_revenue = revenue
        
        # Remove expired anomalies
        self.active_anomalies = [a for a in self.active_anomalies 
                                if a['end_time'] > timestamp]
        
        # Apply active anomalies
        for anomaly in self.active_anomalies:
            if anomaly['start_time'] <= timestamp <= anomaly['end_time']:
                if anomaly['type'] == 'spike':
                    modified_revenue *= anomaly['magnitude']
                elif anomaly['type'] == 'drop':
                    modified_revenue *= anomaly['magnitude']
                elif anomaly['type'] == 'level_shift':
                    modified_revenue *= anomaly['magnitude']
                    
        return modified_revenue
    
    def generate_revenue_point(self, timestamp: Optional[datetime] = None) -> Dict:
        """
        Generate a single revenue data point.
        
        Args:
            timestamp: Specific timestamp (uses current time if None)
            
        Returns:
            Dictionary containing revenue data point
        """
        if timestamp is None:
            timestamp = self.current_time
            self.current_time += timedelta(minutes=1)  # Advance by 1 minute
        
        # Calculate base revenue with trend
        base_revenue = self._calculate_base_revenue(timestamp)
        
        # Apply seasonality
        seasonal_factor = self._calculate_seasonality(timestamp)
        revenue = base_revenue * seasonal_factor
        
        # Generate new anomaly if needed
        self._generate_anomaly(timestamp)
        
        # Apply active anomalies
        revenue = self._apply_active_anomalies(revenue, timestamp)
        
        # Add Gaussian noise
        noise = np.random.normal(0, revenue * self.noise_level)
        revenue += noise
        
        # Ensure non-negative revenue
        revenue = max(0, revenue)
        
        return {
            'timestamp': timestamp.isoformat(),
            'revenue': round(revenue, 2),
            'base_revenue': round(base_revenue, 2),
            'seasonal_factor': round(seasonal_factor, 3),
            'active_anomalies': len(self.active_anomalies),
            'anomaly_types': [a['type'] for a in self.active_anomalies]
        }


class KafkaRevenueProducer:
    """Kafka producer for streaming revenue data."""
    
    def __init__(self, 
                 bootstrap_servers: str = "localhost:9092",
                 topic: str = "revenue-stream"):
        """
        Initialize Kafka producer.
        
        Args:
            bootstrap_servers: Kafka bootstrap servers
            topic: Kafka topic name
        """
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.producer = None
        self.data_generator = RevenueDataGenerator()
        
    def _create_producer(self):
        """Create Kafka producer."""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                retries=3,
                retry_backoff_ms=100,
                request_timeout_ms=30000
            )
            logger.info(f"Connected to Kafka at {self.bootstrap_servers}")
        except Exception as e:
            logger.error(f"Failed to create Kafka producer: {e}")
            raise
    
    def start_producing(self, interval_seconds: int = 60):
        """
        Start producing revenue data to Kafka.
        
        Args:
            interval_seconds: Interval between data points in seconds
        """
        if self.producer is None:
            self._create_producer()
        
        logger.info(f"Starting revenue data production every {interval_seconds} seconds")
        
        try:
            while True:
                # Generate revenue data point
                data_point = self.data_generator.generate_revenue_point()
                
                # Send to Kafka
                future = self.producer.send(
                    self.topic,
                    value=data_point,
                    key=data_point['timestamp']
                )
                
                # Log the data point
                logger.info(f"Produced: {data_point['timestamp']} - Revenue: ${data_point['revenue']:,}")
                
                # Wait for the message to be sent
                future.get(timeout=10)
                
                # Sleep for the specified interval
                time.sleep(interval_seconds)
                
        except KeyboardInterrupt:
            logger.info("Stopping revenue data production...")
        except Exception as e:
            logger.error(f"Error in data production: {e}")
        finally:
            if self.producer:
                self.producer.close()


def main():
    """Main function to run the revenue data producer."""
    # Get configuration from environment variables
    bootstrap_servers = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
    topic = os.getenv('TOPIC_NAME', 'revenue-stream')
    interval_seconds = int(os.getenv('PRODUCTION_INTERVAL', '60'))
    
    # Create and start producer
    producer = KafkaRevenueProducer(
        bootstrap_servers=bootstrap_servers,
        topic=topic
    )
    
    producer.start_producing(interval_seconds)


if __name__ == "__main__":
    main()
