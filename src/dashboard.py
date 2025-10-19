"""
Real-Time Revenue Anomaly Detection Dashboard

This Streamlit dashboard provides live visualization of revenue data,
anomaly detection results, and LLM-powered explanations.
"""

import os
import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Import our custom modules
from llm_explainer import AnomalyExplanationService

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Revenue Anomaly Detection Co-Pilot",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .anomaly-alert {
        background-color: #ffebee;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #f44336;
        margin: 1rem 0;
    }
    .normal-status {
        background-color: #e8f5e8;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #4caf50;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)


class DashboardDataManager:
    """Manages data retrieval and processing for the dashboard."""
    
    def __init__(self, database_url: str):
        """Initialize the data manager."""
        self.engine = create_engine(database_url)
        self.explanation_service = AnomalyExplanationService(database_url)
    
    def get_revenue_data(self, hours: int = 24) -> pd.DataFrame:
        """Get revenue data for the specified time period."""
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT timestamp, revenue, base_revenue, seasonal_factor, 
                           active_anomalies, anomaly_types
                    FROM revenue_data 
                    WHERE timestamp >= NOW() - INTERVAL '%s hours'
                    ORDER BY timestamp DESC
                """ % hours)
                
                df = pd.read_sql(query, conn)
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                return df
                
        except Exception as e:
            logger.error(f"Failed to get revenue data: {e}")
            return pd.DataFrame()
    
    def get_anomaly_data(self, hours: int = 24) -> pd.DataFrame:
        """Get anomaly detection data for the specified time period."""
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT timestamp, actual_revenue, is_anomaly, severity, 
                           anomaly_methods, prophet_prediction, sarima_prediction,
                           isolation_forest_score, z_score
                    FROM anomaly_detections 
                    WHERE timestamp >= NOW() - INTERVAL '%s hours'
                    ORDER BY timestamp DESC
                """ % hours)
                
                df = pd.read_sql(query, conn)
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                return df
                
        except Exception as e:
            logger.error(f"Failed to get anomaly data: {e}")
            return pd.DataFrame()
    
    def get_summary_stats(self, hours: int = 24) -> Dict:
        """Get summary statistics for the specified time period."""
        try:
            with self.engine.connect() as conn:
                # Revenue stats
                revenue_query = text("""
                    SELECT 
                        COUNT(*) as total_points,
                        AVG(revenue) as avg_revenue,
                        MIN(revenue) as min_revenue,
                        MAX(revenue) as max_revenue,
                        STDDEV(revenue) as std_revenue,
                        COUNT(CASE WHEN active_anomalies > 0 THEN 1 END) as anomaly_points
                    FROM revenue_data 
                    WHERE timestamp >= NOW() - INTERVAL '%s hours'
                """ % hours)
                
                revenue_stats = conn.execute(revenue_query).fetchone()
                
                # Anomaly stats
                anomaly_query = text("""
                    SELECT 
                        COUNT(*) as total_anomalies,
                        AVG(severity) as avg_severity,
                        MAX(severity) as max_severity,
                        COUNT(CASE WHEN severity > 0.7 THEN 1 END) as high_severity_anomalies
                    FROM anomaly_detections 
                    WHERE timestamp >= NOW() - INTERVAL '%s hours'
                    AND is_anomaly = true
                """ % hours)
                
                anomaly_stats = conn.execute(anomaly_query).fetchone()
                
                return {
                    'total_points': int(revenue_stats[0]) if revenue_stats[0] else 0,
                    'avg_revenue': float(revenue_stats[1]) if revenue_stats[1] else 0,
                    'min_revenue': float(revenue_stats[2]) if revenue_stats[2] else 0,
                    'max_revenue': float(revenue_stats[3]) if revenue_stats[3] else 0,
                    'std_revenue': float(revenue_stats[4]) if revenue_stats[4] else 0,
                    'anomaly_points': int(revenue_stats[5]) if revenue_stats[5] else 0,
                    'total_anomalies': int(anomaly_stats[0]) if anomaly_stats[0] else 0,
                    'avg_severity': float(anomaly_stats[1]) if anomaly_stats[1] else 0,
                    'max_severity': float(anomaly_stats[2]) if anomaly_stats[2] else 0,
                    'high_severity_anomalies': int(anomaly_stats[3]) if anomaly_stats[3] else 0
                }
                
        except Exception as e:
            logger.error(f"Failed to get summary stats: {e}")
            return {}


def create_revenue_chart(revenue_df: pd.DataFrame, anomaly_df: pd.DataFrame) -> go.Figure:
    """Create interactive revenue chart with anomaly highlights."""
    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=('Revenue Over Time', 'Anomaly Severity'),
        vertical_spacing=0.1,
        row_heights=[0.7, 0.3]
    )
    
    # Revenue line
    fig.add_trace(
        go.Scatter(
            x=revenue_df['timestamp'],
            y=revenue_df['revenue'],
            mode='lines',
            name='Revenue',
            line=dict(color='#1f77b4', width=2),
            hovertemplate='<b>%{x}</b><br>Revenue: $%{y:,.2f}<extra></extra>'
        ),
        row=1, col=1
    )
    
    # Base revenue line
    fig.add_trace(
        go.Scatter(
            x=revenue_df['timestamp'],
            y=revenue_df['base_revenue'],
            mode='lines',
            name='Base Revenue',
            line=dict(color='#ff7f0e', width=1, dash='dash'),
            hovertemplate='<b>%{x}</b><br>Base Revenue: $%{y:,.2f}<extra></extra>'
        ),
        row=1, col=1
    )
    
    # Highlight anomalies
    if not anomaly_df.empty:
        anomalies = anomaly_df[anomaly_df['is_anomaly'] == True]
        if not anomalies.empty:
            fig.add_trace(
                go.Scatter(
                    x=anomalies['timestamp'],
                    y=anomalies['actual_revenue'],
                    mode='markers',
                    name='Anomalies',
                    marker=dict(
                        color='red',
                        size=10,
                        symbol='x'
                    ),
                    hovertemplate='<b>%{x}</b><br>Anomaly: $%{y:,.2f}<br>Severity: %{customdata}<extra></extra>',
                    customdata=anomalies['severity']
                ),
                row=1, col=1
            )
    
    # Anomaly severity bar chart
    if not anomaly_df.empty:
        fig.add_trace(
            go.Bar(
                x=anomaly_df['timestamp'],
                y=anomaly_df['severity'],
                name='Anomaly Severity',
                marker_color=['red' if x > 0 else 'green' for x in anomaly_df['severity']],
                hovertemplate='<b>%{x}</b><br>Severity: %{y:.2f}<extra></extra>'
            ),
            row=2, col=1
        )
    
    # Update layout
    fig.update_layout(
        height=600,
        showlegend=True,
        hovermode='x unified',
        title_text="Real-Time Revenue Monitoring",
        title_x=0.5
    )
    
    fig.update_xaxes(title_text="Time", row=2, col=1)
    fig.update_yaxes(title_text="Revenue ($)", row=1, col=1)
    fig.update_yaxes(title_text="Severity", row=2, col=1)
    
    return fig


def create_prediction_chart(anomaly_df: pd.DataFrame) -> go.Figure:
    """Create chart showing actual vs predicted values."""
    if anomaly_df.empty:
        return go.Figure()
    
    fig = go.Figure()
    
    # Actual revenue
    fig.add_trace(
        go.Scatter(
            x=anomaly_df['timestamp'],
            y=anomaly_df['actual_revenue'],
            mode='lines',
            name='Actual Revenue',
            line=dict(color='#1f77b4', width=2)
        )
    )
    
    # Prophet predictions
    prophet_data = anomaly_df.dropna(subset=['prophet_prediction'])
    if not prophet_data.empty:
        fig.add_trace(
            go.Scatter(
                x=prophet_data['timestamp'],
                y=prophet_data['prophet_prediction'],
                mode='lines',
                name='Prophet Prediction',
                line=dict(color='#ff7f0e', width=1, dash='dot')
            )
        )
    
    # SARIMA predictions
    sarima_data = anomaly_df.dropna(subset=['sarima_prediction'])
    if not sarima_data.empty:
        fig.add_trace(
            go.Scatter(
                x=sarima_data['timestamp'],
                y=sarima_data['sarima_prediction'],
                mode='lines',
                name='SARIMA Prediction',
                line=dict(color='#2ca02c', width=1, dash='dot')
            )
        )
    
    fig.update_layout(
        title="Actual vs Predicted Revenue",
        xaxis_title="Time",
        yaxis_title="Revenue ($)",
        height=400
    )
    
    return fig


def create_anomaly_distribution_chart(anomaly_df: pd.DataFrame) -> go.Figure:
    """Create chart showing anomaly distribution by method."""
    if anomaly_df.empty:
        return go.Figure()
    
    # Count anomalies by method
    method_counts = {}
    for methods_str in anomaly_df['anomaly_methods'].dropna():
        methods = methods_str.split(',')
        for method in methods:
            method = method.strip()
            method_counts[method] = method_counts.get(method, 0) + 1
    
    if not method_counts:
        return go.Figure()
    
    fig = go.Figure(data=[
        go.Pie(
            labels=list(method_counts.keys()),
            values=list(method_counts.values()),
            hole=0.3
        )
    ])
    
    fig.update_layout(
        title="Anomaly Detection Methods Distribution",
        height=400
    )
    
    return fig


def main():
    """Main dashboard function."""
    # Header
    st.markdown('<h1 class="main-header">📊 Revenue Anomaly Detection Co-Pilot</h1>', unsafe_allow_html=True)
    
    # Sidebar configuration
    st.sidebar.title("Dashboard Controls")
    
    # Time period selection
    time_period = st.sidebar.selectbox(
        "Select Time Period",
        ["Last 1 Hour", "Last 6 Hours", "Last 24 Hours", "Last 7 Days"],
        index=2
    )
    
    # Map selection to hours
    time_mapping = {
        "Last 1 Hour": 1,
        "Last 6 Hours": 6,
        "Last 24 Hours": 24,
        "Last 7 Days": 168
    }
    hours = time_mapping[time_period]
    
    # Auto-refresh toggle
    auto_refresh = st.sidebar.checkbox("Auto-refresh (30s)", value=True)
    
    # Initialize data manager
    database_url = os.getenv('DATABASE_URL', 'postgresql://airflow:airflow@postgres/airflow')
    data_manager = DashboardDataManager(database_url)
    
    # Get data
    revenue_df = data_manager.get_revenue_data(hours)
    anomaly_df = data_manager.get_anomaly_data(hours)
    summary_stats = data_manager.get_summary_stats(hours)
    
    # Summary metrics
    st.subheader("📈 Summary Metrics")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="Average Revenue",
            value=f"${summary_stats.get('avg_revenue', 0):,.2f}",
            delta=f"±${summary_stats.get('std_revenue', 0):,.2f}"
        )
    
    with col2:
        st.metric(
            label="Total Anomalies",
            value=summary_stats.get('total_anomalies', 0),
            delta=f"{summary_stats.get('high_severity_anomalies', 0)} high severity"
        )
    
    with col3:
        st.metric(
            label="Data Points",
            value=summary_stats.get('total_points', 0),
            delta=f"{summary_stats.get('anomaly_points', 0)} with anomalies"
        )
    
    with col4:
        avg_severity = summary_stats.get('avg_severity', 0)
        severity_color = "red" if avg_severity > 0.5 else "green"
        st.metric(
            label="Avg Severity",
            value=f"{avg_severity:.2f}",
            delta=f"Max: {summary_stats.get('max_severity', 0):.2f}"
        )
    
    # Main charts
    st.subheader("📊 Revenue Monitoring")
    
    if not revenue_df.empty:
        # Revenue chart
        revenue_chart = create_revenue_chart(revenue_df, anomaly_df)
        st.plotly_chart(revenue_chart, use_container_width=True)
        
        # Prediction chart
        prediction_chart = create_prediction_chart(anomaly_df)
        if prediction_chart.data:
            st.plotly_chart(prediction_chart, use_container_width=True)
    else:
        st.warning("No revenue data available for the selected time period.")
    
    # Anomaly analysis
    st.subheader("🚨 Anomaly Analysis")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Anomaly distribution
        distribution_chart = create_anomaly_distribution_chart(anomaly_df)
        if distribution_chart.data:
            st.plotly_chart(distribution_chart, use_container_width=True)
        else:
            st.info("No anomaly data available for visualization.")
    
    with col2:
        # Recent anomalies table
        if not anomaly_df.empty:
            recent_anomalies = anomaly_df[anomaly_df['is_anomaly'] == True].head(10)
            if not recent_anomalies.empty:
                st.subheader("Recent Anomalies")
                
                for _, anomaly in recent_anomalies.iterrows():
                    severity_color = "🔴" if anomaly['severity'] > 0.7 else "🟡"
                    
                    with st.expander(f"{severity_color} {anomaly['timestamp'].strftime('%Y-%m-%d %H:%M')} - ${anomaly['actual_revenue']:,.2f}"):
                        st.write(f"**Severity:** {anomaly['severity']:.2f}")
                        st.write(f"**Methods:** {anomaly['anomaly_methods']}")
                        
                        if pd.notna(anomaly['prophet_prediction']):
                            st.write(f"**Prophet Prediction:** ${anomaly['prophet_prediction']:,.2f}")
                        
                        if pd.notna(anomaly['sarima_prediction']):
                            st.write(f"**SARIMA Prediction:** ${anomaly['sarima_prediction']:,.2f}")
                        
                        # Generate LLM explanation
                        if st.button(f"Explain Anomaly", key=f"explain_{anomaly['timestamp']}"):
                            anomaly_data = {
                                'timestamp': anomaly['timestamp'].isoformat(),
                                'actual_revenue': anomaly['actual_revenue'],
                                'severity': anomaly['severity'],
                                'anomaly_methods': anomaly['anomaly_methods'].split(',') if pd.notna(anomaly['anomaly_methods']) else [],
                                'prophet_prediction': anomaly['prophet_prediction'],
                                'sarima_prediction': anomaly['sarima_prediction']
                            }
                            
                            explanation = data_manager.explanation_service.explain_anomaly(anomaly_data)
                            st.write("**AI Explanation:**")
                            st.write(explanation)
            else:
                st.success("✅ No anomalies detected in the selected time period!")
        else:
            st.info("No anomaly data available.")
    
    # LLM Query Interface
    st.subheader("🤖 AI Assistant")
    
    query = st.text_input("Ask about revenue patterns, anomalies, or trends:")
    
    if query and st.button("Ask AI"):
        with st.spinner("Generating response..."):
            response = data_manager.explanation_service.handle_query(query)
            st.write("**AI Response:**")
            st.write(response['response'])
    
    # Auto-refresh
    if auto_refresh:
        time.sleep(30)
        st.rerun()


if __name__ == "__main__":
    main()
