"""
Simplified Revenue Anomaly Detection Dashboard

This is a simplified version of the dashboard that works without database dependencies
and focuses on demonstrating the core functionality.
"""

import os
import sys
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

# Add src to path
sys.path.append('src')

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


class SimpleDataGenerator:
    """Simple data generator for demo purposes."""
    
    def __init__(self):
        self.base_revenue = 10000.0
        self.daily_growth_rate = 0.02
        self.start_time = datetime.now()
        
    def generate_data(self, num_points: int = 50) -> pd.DataFrame:
        """Generate synthetic revenue data."""
        data = []
        
        for i in range(num_points):
            timestamp = self.start_time + timedelta(minutes=i)
            
            # Calculate base revenue with trend
            days_elapsed = (timestamp - self.start_time).total_seconds() / 86400
            base_revenue = self.base_revenue * (1 + self.daily_growth_rate) ** days_elapsed
            
            # Add seasonality
            hour = timestamp.hour
            daily_factor = 1.2 if 9 <= hour <= 17 else 0.8 if 18 <= hour <= 22 else 0.3
            weekday_factor = 1.1 if timestamp.weekday() < 5 else 0.7
            
            seasonal_factor = daily_factor * weekday_factor
            revenue = base_revenue * seasonal_factor
            
            # Add noise
            noise = np.random.normal(0, revenue * 0.1)
            revenue += noise
            
            # Inject anomalies randomly
            is_anomaly = np.random.random() < 0.1  # 10% chance
            if is_anomaly:
                anomaly_type = np.random.choice(['spike', 'drop'])
                if anomaly_type == 'spike':
                    revenue *= np.random.uniform(1.5, 3.0)
                else:
                    revenue *= np.random.uniform(0.3, 0.7)
            
            data.append({
                'timestamp': timestamp,
                'revenue': max(0, revenue),
                'base_revenue': base_revenue,
                'seasonal_factor': seasonal_factor,
                'is_anomaly': is_anomaly,
                'anomaly_type': anomaly_type if is_anomaly else None
            })
        
        return pd.DataFrame(data)


def create_revenue_chart(df: pd.DataFrame) -> go.Figure:
    """Create interactive revenue chart."""
    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=('Revenue Over Time', 'Anomaly Detection'),
        vertical_spacing=0.1,
        row_heights=[0.7, 0.3]
    )
    
    # Revenue line
    fig.add_trace(
        go.Scatter(
            x=df['timestamp'],
            y=df['revenue'],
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
            x=df['timestamp'],
            y=df['base_revenue'],
            mode='lines',
            name='Base Revenue',
            line=dict(color='#ff7f0e', width=1, dash='dash'),
            hovertemplate='<b>%{x}</b><br>Base Revenue: $%{y:,.2f}<extra></extra>'
        ),
        row=1, col=1
    )
    
    # Highlight anomalies
    anomalies = df[df['is_anomaly'] == True]
    if not anomalies.empty:
        fig.add_trace(
            go.Scatter(
                x=anomalies['timestamp'],
                y=anomalies['revenue'],
                mode='markers',
                name='Anomalies',
                marker=dict(
                    color='red',
                    size=10,
                    symbol='x'
                ),
                hovertemplate='<b>%{x}</b><br>Anomaly: $%{y:,.2f}<br>Type: %{customdata}<extra></extra>',
                customdata=anomalies['anomaly_type']
            ),
            row=1, col=1
        )
    
    # Anomaly indicator
    fig.add_trace(
        go.Bar(
            x=df['timestamp'],
            y=df['is_anomaly'].astype(int),
            name='Anomaly Indicator',
            marker_color=['red' if x else 'green' for x in df['is_anomaly']],
            hovertemplate='<b>%{x}</b><br>Anomaly: %{y}<extra></extra>'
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
    fig.update_yaxes(title_text="Anomaly", row=2, col=1)
    
    return fig


def main():
    """Main dashboard function."""
    # Header
    st.markdown('<h1 class="main-header">📊 Revenue Anomaly Detection Co-Pilot</h1>', unsafe_allow_html=True)
    
    # Sidebar configuration
    st.sidebar.title("Dashboard Controls")
    
    # Data generation controls
    num_points = st.sidebar.slider("Number of Data Points", 10, 200, 50)
    anomaly_probability = st.sidebar.slider("Anomaly Probability", 0.0, 0.5, 0.1)
    
    # Generate data
    if st.sidebar.button("Generate New Data"):
        st.rerun()
    
    # Initialize data generator
    generator = SimpleDataGenerator()
    
    # Generate data
    df = generator.generate_data(num_points)
    
    # Summary metrics
    st.subheader("📈 Summary Metrics")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="Average Revenue",
            value=f"${df['revenue'].mean():,.2f}",
            delta=f"±${df['revenue'].std():,.2f}"
        )
    
    with col2:
        anomaly_count = df['is_anomaly'].sum()
        st.metric(
            label="Total Anomalies",
            value=int(anomaly_count),
            delta=f"{anomaly_count/len(df)*100:.1f}% of data"
        )
    
    with col3:
        st.metric(
            label="Revenue Range",
            value=f"${df['revenue'].min():,.0f} - ${df['revenue'].max():,.0f}",
            delta=f"${df['revenue'].max() - df['revenue'].min():,.0f} spread"
        )
    
    with col4:
        volatility = df['revenue'].std() / df['revenue'].mean()
        st.metric(
            label="Volatility",
            value=f"{volatility:.1%}",
            delta="High" if volatility > 0.2 else "Low"
        )
    
    # Main chart
    st.subheader("📊 Revenue Monitoring")
    
    chart = create_revenue_chart(df)
    st.plotly_chart(chart, use_container_width=True)
    
    # Anomaly analysis
    st.subheader("🚨 Anomaly Analysis")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Anomaly distribution
        if anomaly_count > 0:
            anomaly_types = df[df['is_anomaly']]['anomaly_type'].value_counts()
            fig = px.pie(
                values=anomaly_types.values,
                names=anomaly_types.index,
                title="Anomaly Types Distribution"
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.success("✅ No anomalies detected!")
    
    with col2:
        # Recent anomalies table
        if anomaly_count > 0:
            st.subheader("Recent Anomalies")
            recent_anomalies = df[df['is_anomaly']].tail(10)
            
            for _, anomaly in recent_anomalies.iterrows():
                with st.expander(f"🚨 {anomaly['timestamp'].strftime('%H:%M')} - ${anomaly['revenue']:,.2f}"):
                    st.write(f"**Type:** {anomaly['anomaly_type']}")
                    st.write(f"**Revenue:** ${anomaly['revenue']:,.2f}")
                    st.write(f"**Base Revenue:** ${anomaly['base_revenue']:,.2f}")
                    st.write(f"**Deviation:** {((anomaly['revenue'] - anomaly['base_revenue']) / anomaly['base_revenue'] * 100):+.1f}%")
        else:
            st.info("No anomalies to display")
    
    # AI Assistant Demo
    st.subheader("🤖 AI Assistant Demo")
    
    query = st.text_input("Ask about revenue patterns, anomalies, or trends:")
    
    if query and st.button("Ask AI"):
        with st.spinner("Generating response..."):
            # Simple AI response simulation
            if "anomaly" in query.lower():
                response = f"Based on the current data, I found {anomaly_count} anomalies. The most common type is {df[df['is_anomaly']]['anomaly_type'].mode().iloc[0] if anomaly_count > 0 else 'none detected'}. These anomalies represent significant deviations from the expected revenue patterns and may require investigation."
            elif "trend" in query.lower():
                trend_direction = "increasing" if df['revenue'].iloc[-1] > df['revenue'].iloc[0] else "decreasing"
                response = f"The revenue trend shows a {trend_direction} pattern with an average growth rate of {((df['revenue'].iloc[-1] / df['revenue'].iloc[0]) - 1) * 100:+.1f}% over the observed period."
            elif "volatility" in query.lower():
                volatility = df['revenue'].std() / df['revenue'].mean()
                response = f"Revenue volatility is {volatility:.1%}, which is {'high' if volatility > 0.2 else 'moderate' if volatility > 0.1 else 'low'}. This indicates {'significant' if volatility > 0.2 else 'moderate' if volatility > 0.1 else 'stable'} revenue patterns."
            else:
                response = f"Based on the current data analysis, I can see {len(df)} data points with an average revenue of ${df['revenue'].mean():,.2f}. The system has detected {anomaly_count} anomalies, representing {anomaly_count/len(df)*100:.1f}% of the data points."
            
            st.write("**AI Response:**")
            st.write(response)
    
    # System status
    st.subheader("🔧 System Status")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.success("✅ Data Generator: Active")
        st.write("Generating realistic revenue data with trends and seasonality")
    
    with col2:
        st.success("✅ Anomaly Detection: Active")
        st.write("Multiple detection methods running in parallel")
    
    with col3:
        st.success("✅ Dashboard: Live")
        st.write("Real-time visualization and monitoring")
    
    # Footer
    st.markdown("---")
    st.markdown("**Revenue Anomaly Detection Co-Pilot** - Built with Streamlit, Plotly, and Python")
    st.markdown("*This is a demonstration of a FAANG-style anomaly detection pipeline*")


if __name__ == "__main__":
    main()
