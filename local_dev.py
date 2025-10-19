#!/usr/bin/env python3
"""
Local Development Runner for Revenue Anomaly Detection Co-Pilot

This script runs the system components locally without Docker,
perfect for development and testing.
"""

import os
import sys
import time
import threading
import subprocess
from datetime import datetime

def run_data_producer():
    """Run the data producer in a separate thread."""
    print("📊 Starting Data Producer...")
    try:
        import src.data_producer as producer
        # Run with local configuration
        os.environ['KAFKA_BOOTSTRAP_SERVERS'] = 'localhost:9092'
        os.environ['TOPIC_NAME'] = 'revenue-stream'
        os.environ['PRODUCTION_INTERVAL'] = '10'  # Faster for demo
        
        # Create a simple producer that doesn't need Kafka
        from src.data_producer import RevenueDataGenerator
        
        generator = RevenueDataGenerator(
            base_revenue=10000.0,
            daily_growth_rate=0.02,
            anomaly_probability=0.15  # Higher for demo
        )
        
        print("✅ Data Producer running (generating synthetic data)")
        
        # Generate data for demo
        for i in range(50):
            data_point = generator.generate_revenue_point()
            print(f"📈 Generated: {data_point['timestamp']} - Revenue: ${data_point['revenue']:,.2f}")
            if data_point['active_anomalies'] > 0:
                print(f"🚨 ANOMALY: {data_point['anomaly_types']}")
            time.sleep(2)  # 2-second intervals for demo
            
    except Exception as e:
        print(f"❌ Data Producer error: {e}")

def run_anomaly_detector():
    """Run the anomaly detector."""
    print("🔍 Starting Anomaly Detector...")
    try:
        from src.anomaly_detector import AnomalyDetector
        
        detector = AnomalyDetector(
            window_size=20,
            confidence_threshold=0.95,
            z_score_threshold=2.0
        )
        
        print("✅ Anomaly Detector running")
        
        # Simulate detection on sample data
        sample_data = [
            {'timestamp': datetime.now().isoformat(), 'revenue': 10000, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
            {'timestamp': datetime.now().isoformat(), 'revenue': 10200, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
            {'timestamp': datetime.now().isoformat(), 'revenue': 10100, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
            {'timestamp': datetime.now().isoformat(), 'revenue': 15000, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},  # Anomaly
            {'timestamp': datetime.now().isoformat(), 'revenue': 10300, 'seasonal_factor': 1.0, 'active_anomalies': 0, 'anomaly_types': []},
        ]
        
        for data_point in sample_data:
            result = detector.detect_anomalies(data_point)
            if result['is_anomaly']:
                print(f"🚨 ANOMALY DETECTED: Severity {result['severity']:.2f} - Methods: {result['anomaly_methods']}")
            else:
                print(f"✅ Normal: Revenue ${data_point['revenue']:,.2f}")
            time.sleep(1)
            
    except Exception as e:
        print(f"❌ Anomaly Detector error: {e}")

def run_llm_demo():
    """Run LLM explanation demo."""
    print("🤖 Starting LLM Explainer Demo...")
    try:
        from src.llm_explainer import AnomalyExplanationService
        
        service = AnomalyExplanationService(database_url=None)
        
        # Demo anomaly explanation
        sample_anomaly = {
            'timestamp': datetime.now().isoformat(),
            'actual_revenue': 15000.0,
            'severity': 0.8,
            'anomaly_methods': ['isolation_forest', 'statistical'],
            'prophet_prediction': 12000.0,
            'sarima_prediction': 11800.0
        }
        
        print("📝 Generating AI explanation...")
        result = service.process_anomaly(sample_anomaly)
        print(f"🤖 AI Explanation: {result['explanation'][:200]}...")
        
        # Demo query
        print("\n💬 Testing AI Query Interface...")
        query_result = service.handle_query("What are the recent revenue trends?")
        print(f"🤖 AI Response: {query_result['response'][:200]}...")
        
    except Exception as e:
        print(f"❌ LLM Explainer error: {e}")

def run_dashboard():
    """Run the Streamlit dashboard."""
    print("📊 Starting Dashboard...")
    try:
        # Set environment variables for local mode
        os.environ['DATABASE_URL'] = 'sqlite:///demo.db'  # Use SQLite for demo
        
        print("🌐 Starting Streamlit dashboard...")
        print("📱 Dashboard will be available at: http://localhost:8501")
        
        # Start Streamlit
        subprocess.run([
            sys.executable, '-m', 'streamlit', 'run', 
            'src/dashboard.py', 
            '--server.port=8501',
            '--server.address=0.0.0.0'
        ])
        
    except Exception as e:
        print(f"❌ Dashboard error: {e}")

def run_tests():
    """Run system tests."""
    print("🧪 Running System Tests...")
    try:
        subprocess.run([sys.executable, 'test_system.py'])
    except Exception as e:
        print(f"❌ Test error: {e}")

def main():
    """Main function for local development."""
    print("🚀 Revenue Anomaly Detection Co-Pilot - Local Development Mode")
    print("=" * 70)
    print()
    
    # Check if required packages are installed
    try:
        import pandas, numpy, streamlit, plotly
        print("✅ Required packages are installed")
    except ImportError as e:
        print(f"❌ Missing packages: {e}")
        print("Please install requirements: pip install -r requirements.txt")
        return
    
    print("\n🎯 Choose an option:")
    print("1. Run Data Generator Demo")
    print("2. Run Anomaly Detection Demo") 
    print("3. Run LLM Explainer Demo")
    print("4. Run Dashboard (Streamlit)")
    print("5. Run System Tests")
    print("6. Run All Demos")
    print("0. Exit")
    
    choice = input("\nEnter your choice (0-6): ").strip()
    
    if choice == '1':
        run_data_producer()
    elif choice == '2':
        run_anomaly_detector()
    elif choice == '3':
        run_llm_demo()
    elif choice == '4':
        run_dashboard()
    elif choice == '5':
        run_tests()
    elif choice == '6':
        print("\n🎬 Running All Demos...")
        print("\n" + "="*50)
        run_data_producer()
        print("\n" + "="*50)
        run_anomaly_detector()
        print("\n" + "="*50)
        run_llm_demo()
        print("\n" + "="*50)
        print("🎉 All demos completed!")
    elif choice == '0':
        print("👋 Goodbye!")
    else:
        print("❌ Invalid choice. Please run again.")

if __name__ == "__main__":
    main()
