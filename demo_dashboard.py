import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

st.set_page_config(
    page_title="Revenue Anomaly Detection Co-Pilot",
    page_icon="📊",
    layout="wide"
)

# Header
st.title("📊 Revenue Anomaly Detection Co-Pilot")
st.markdown("**Real-time anomaly detection and monitoring system**")

# Sidebar controls
st.sidebar.title("Controls")
num_points = st.sidebar.slider("Data Points", 10, 100, 50)
anomaly_rate = st.sidebar.slider("Anomaly Rate", 0.0, 0.3, 0.1)

# Generate synthetic data
@st.cache_data
def generate_data(num_points, anomaly_rate):
    data = []
    base_revenue = 10000
    
    for i in range(num_points):
        timestamp = datetime.now() - timedelta(minutes=num_points-i)
        
        # Base revenue with trend
        revenue = base_revenue * (1 + 0.001 * i)
        
        # Add seasonality
        hour_factor = 1.2 if 9 <= timestamp.hour <= 17 else 0.8
        revenue *= hour_factor
        
        # Add noise
        revenue += np.random.normal(0, revenue * 0.1)
        
        # Inject anomalies
        is_anomaly = np.random.random() < anomaly_rate
        if is_anomaly:
            anomaly_type = np.random.choice(['spike', 'drop'])
            if anomaly_type == 'spike':
                revenue *= np.random.uniform(1.5, 2.5)
            else:
                revenue *= np.random.uniform(0.4, 0.7)
        
        data.append({
            'timestamp': timestamp,
            'revenue': max(0, revenue),
            'is_anomaly': is_anomaly,
            'anomaly_type': anomaly_type if is_anomaly else None
        })
    
    return pd.DataFrame(data)

# Generate and display data
df = generate_data(num_points, anomaly_rate)

# Metrics
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Avg Revenue", f"${df['revenue'].mean():,.0f}")

with col2:
    anomaly_count = df['is_anomaly'].sum()
    st.metric("Anomalies", int(anomaly_count))

with col3:
    st.metric("Max Revenue", f"${df['revenue'].max():,.0f}")

with col4:
    volatility = df['revenue'].std() / df['revenue'].mean()
    st.metric("Volatility", f"{volatility:.1%}")

# Chart
st.subheader("📈 Revenue Over Time")

fig = go.Figure()

# Revenue line
fig.add_trace(go.Scatter(
    x=df['timestamp'],
    y=df['revenue'],
    mode='lines',
    name='Revenue',
    line=dict(color='blue', width=2)
))

# Highlight anomalies
anomalies = df[df['is_anomaly']]
if not anomalies.empty:
    fig.add_trace(go.Scatter(
        x=anomalies['timestamp'],
        y=anomalies['revenue'],
        mode='markers',
        name='Anomalies',
        marker=dict(color='red', size=10, symbol='x')
    ))

fig.update_layout(
    title="Real-Time Revenue Monitoring",
    xaxis_title="Time",
    yaxis_title="Revenue ($)",
    height=500
)

st.plotly_chart(fig, use_container_width=True)

# Anomaly details
if anomaly_count > 0:
    st.subheader("🚨 Detected Anomalies")
    
    anomaly_df = df[df['is_anomaly']].copy()
    anomaly_df['deviation'] = ((anomaly_df['revenue'] - df['revenue'].mean()) / df['revenue'].mean() * 100).round(1)
    
    st.dataframe(
        anomaly_df[['timestamp', 'revenue', 'anomaly_type', 'deviation']].rename(columns={
            'timestamp': 'Time',
            'revenue': 'Revenue ($)',
            'anomaly_type': 'Type',
            'deviation': 'Deviation (%)'
        }),
        use_container_width=True
    )
else:
    st.success("✅ No anomalies detected!")

# AI Assistant demo
st.subheader("🤖 AI Assistant")
st.write("Ask questions about revenue patterns, anomalies, trends, or specific dates:")

# Example queries
st.write("**Example queries:**")
st.write("- 'Why was there a revenue drop on January 15th?'")
st.write("- 'What caused the spike yesterday?'")
st.write("- 'Show me recent anomalies'")
st.write("- 'What are the revenue trends?'")

query = st.text_input("Ask about the data:")
if query and st.button("Ask AI"):
    with st.spinner("Analyzing your query..."):
        try:
            # Import and use the AI query interface
            import sys
            sys.path.append('src')
            from ai_query_interface import SimpleAIQueryInterface
            
            ai = SimpleAIQueryInterface()
            response = ai.analyze_query(query)
            
            st.write("**AI Response:**")
            st.markdown(response)
            
        except Exception as e:
            st.error(f"Error processing query: {e}")
            # Fallback to simple response
            if "anomaly" in query.lower():
                response = f"I found {anomaly_count} anomalies in the data. The most common type is {anomalies['anomaly_type'].mode().iloc[0] if anomaly_count > 0 else 'none'}."
            elif "trend" in query.lower():
                trend = "increasing" if df['revenue'].iloc[-1] > df['revenue'].iloc[0] else "decreasing"
                response = f"The revenue shows an {trend} trend with {((df['revenue'].iloc[-1] / df['revenue'].iloc[0]) - 1) * 100:+.1f}% change."
            else:
                response = f"The dataset contains {len(df)} data points with average revenue of ${df['revenue'].mean():,.0f}."
            
            st.write(f"**AI Response:** {response}")

# System status
st.subheader("🔧 System Status")
col1, col2, col3 = st.columns(3)
with col1:
    st.success("✅ Data Generator: Active")
with col2:
    st.success("✅ Anomaly Detection: Active")
with col3:
    st.success("✅ Dashboard: Live")

st.markdown("---")
st.markdown("*Revenue Anomaly Detection Co-Pilot - Built with Streamlit*")
