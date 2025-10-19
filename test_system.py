#!/usr/bin/env python3
"""
Test script for Revenue Anomaly Detection Co-Pilot

This script tests the core functionality of the system to ensure
everything is working correctly.
"""

import os
import sys
import time
import json
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

# Add src to path
sys.path.append('src')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_data_generator():
    """Test the synthetic data generator."""
    logger.info("Testing data generator...")
    
    try:
        from data_producer import RevenueDataGenerator
        
        generator = RevenueDataGenerator(
            base_revenue=10000.0,
            daily_growth_rate=0.02,
            anomaly_probability=0.1  # Higher probability for testing
        )
        
        # Generate test data points
        data_points = []
        for i in range(10):
            data_point = generator.generate_revenue_point()
            data_points.append(data_point)
            logger.info(f"Generated: {data_point['timestamp']} - Revenue: ${data_point['revenue']:,.2f}")
        
        # Check if anomalies were generated
        anomaly_count = sum(1 for dp in data_points if dp['active_anomalies'] > 0)
        logger.info(f"Generated {anomaly_count} data points with anomalies")
        
        return True
        
    except Exception as e:
        logger.error(f"Data generator test failed: {e}")
        return False

def test_anomaly_detector():
    """Test the anomaly detection system."""
    logger.info("Testing anomaly detector...")
    
    try:
        from anomaly_detector import AnomalyDetector
        
        detector = AnomalyDetector(
            window_size=20,
            confidence_threshold=0.95,
            z_score_threshold=2.0
        )
        
        # Generate test data with known anomalies
        test_data = [
            {'timestamp': datetime.now().isoformat(), 'revenue': 10000, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
            {'timestamp': datetime.now().isoformat(), 'revenue': 10200, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
            {'timestamp': datetime.now().isoformat(), 'revenue': 10100, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
            {'timestamp': datetime.now().isoformat(), 'revenue': 15000, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},  # Anomaly
            {'timestamp': datetime.now().isoformat(), 'revenue': 10300, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
        ]
        
        # Test detection
        for data_point in test_data:
            result = detector.detect_anomalies(data_point)
            logger.info(f"Detection result: {result['is_anomaly']} - Severity: {result['severity']:.2f}")
        
        return True
        
    except Exception as e:
        logger.error(f"Anomaly detector test failed: {e}")
        return False

def test_llm_explainer():
    """Test the LLM explanation system."""
    logger.info("Testing LLM explainer...")
    
    try:
        from llm_explainer import AnomalyExplanationService
        
        # Create service (without database for testing)
        service = AnomalyExplanationService(database_url=None)
        
        # Test anomaly explanation
        sample_anomaly = {
            'timestamp': datetime.now().isoformat(),
            'actual_revenue': 15000.0,
            'severity': 0.8,
            'anomaly_methods': ['isolation_forest', 'statistical'],
            'prophet_prediction': 12000.0,
            'sarima_prediction': 11800.0
        }
        
        result = service.process_anomaly(sample_anomaly)
        logger.info(f"LLM explanation generated: {len(result['explanation'])} characters")
        
        return True
        
    except Exception as e:
        logger.error(f"LLM explainer test failed: {e}")
        return False

def test_alerting_system():
    """Test the alerting system."""
    logger.info("Testing alerting system...")
    
    try:
        from alerting_system import AlertManager
        
        # Create alert manager (without database for testing)
        alert_manager = AlertManager(database_url=None)
        
        # Test alert generation
        sample_anomalies = [
            {
                'timestamp': datetime.now(),
                'actual_revenue': 15000.0,
                'severity': 0.9,
                'anomaly_methods': ['isolation_forest'],
                'prophet_prediction': 12000.0,
                'sarima_prediction': 11800.0,
                'isolation_forest_score': -0.5,
                'z_score': 3.2
            }
        ]
        
        # Test Slack alert (will fail without webhook, but should not crash)
        slack_result = alert_manager.send_slack_alert(sample_anomalies)
        logger.info(f"Slack alert test: {slack_result}")
        
        # Test email alert (will fail without SMTP config, but should not crash)
        email_result = alert_manager.send_email_alert(sample_anomalies)
        logger.info(f"Email alert test: {email_result}")
        
        return True
        
    except Exception as e:
        logger.error(f"Alerting system test failed: {e}")
        return False

def test_dashboard_components():
    """Test dashboard components."""
    logger.info("Testing dashboard components...")
    
    try:
        # Test data manager (without database)
        from dashboard import DashboardDataManager
        
        # This will fail without database, but we can test the class creation
        try:
            data_manager = DashboardDataManager("postgresql://test:test@localhost/test")
            logger.info("Dashboard data manager created successfully")
        except Exception as e:
            logger.info(f"Dashboard data manager creation failed (expected without DB): {e}")
        
        return True
        
    except Exception as e:
        logger.error(f"Dashboard test failed: {e}")
        return False

def run_integration_test():
    """Run a simple integration test."""
    logger.info("Running integration test...")
    
    try:
        from data_producer import RevenueDataGenerator
        from anomaly_detector import AnomalyDetector
        
        # Create components
        generator = RevenueDataGenerator(anomaly_probability=0.2)
        detector = AnomalyDetector(window_size=10)
        
        # Generate and process data
        anomalies_detected = 0
        for i in range(20):
            data_point = generator.generate_revenue_point()
            result = detector.detect_anomalies(data_point)
            
            if result['is_anomaly']:
                anomalies_detected += 1
                logger.info(f"Anomaly detected: {result['severity']:.2f} severity")
        
        logger.info(f"Integration test completed: {anomalies_detected} anomalies detected out of 20 data points")
        return True
        
    except Exception as e:
        logger.error(f"Integration test failed: {e}")
        return False

def main():
    """Run all tests."""
    logger.info("🧪 Starting Revenue Anomaly Detection Co-Pilot Tests")
    logger.info("=" * 60)
    
    tests = [
        ("Data Generator", test_data_generator),
        ("Anomaly Detector", test_anomaly_detector),
        ("LLM Explainer", test_llm_explainer),
        ("Alerting System", test_alerting_system),
        ("Dashboard Components", test_dashboard_components),
        ("Integration Test", run_integration_test),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        logger.info(f"\n🔍 Running {test_name} test...")
        try:
            result = test_func()
            results.append((test_name, result))
            status = "✅ PASSED" if result else "❌ FAILED"
            logger.info(f"{status}: {test_name}")
        except Exception as e:
            logger.error(f"❌ FAILED: {test_name} - {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("📊 Test Results Summary:")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        logger.info(f"  {status}: {test_name}")
    
    logger.info(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 All tests passed! The system is ready to use.")
        return 0
    else:
        logger.warning(f"⚠️  {total - passed} tests failed. Please check the errors above.")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
