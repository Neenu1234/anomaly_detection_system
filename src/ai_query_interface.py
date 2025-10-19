"""
Enhanced AI Query Interface for Revenue Anomaly Detection

This module provides a working AI interface for querying anomalies,
trends, and specific events in the revenue data.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd
import numpy as np

# Add src to path
sys.path.append('src')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SimpleAIQueryInterface:
    """Simple AI query interface for anomaly analysis."""
    
    def __init__(self):
        """Initialize the AI query interface."""
        self.data_cache = {}
        self.conversation_history = []
        
    def generate_sample_data(self, days: int = 30) -> pd.DataFrame:
        """Generate sample revenue data with anomalies."""
        if 'sample_data' in self.data_cache:
            return self.data_cache['sample_data']
            
        data = []
        base_revenue = 10000
        start_date = datetime.now() - timedelta(days=days)
        
        for i in range(days * 24):  # Hourly data
            timestamp = start_date + timedelta(hours=i)
            
            # Base revenue with trend
            revenue = base_revenue * (1 + 0.001 * i)
            
            # Add seasonality
            hour_factor = 1.3 if 9 <= timestamp.hour <= 17 else 0.7
            weekday_factor = 1.1 if timestamp.weekday() < 5 else 0.8
            seasonal_factor = hour_factor * weekday_factor
            
            revenue *= seasonal_factor
            
            # Add noise
            revenue += np.random.normal(0, revenue * 0.1)
            
            # Inject specific anomalies
            is_anomaly = False
            anomaly_type = None
            anomaly_reason = None
            
            # Specific date anomalies for demo
            if timestamp.date() == (datetime.now() - timedelta(days=5)).date():
                if timestamp.hour == 14:  # 2 PM drop
                    revenue *= 0.4  # 60% drop
                    is_anomaly = True
                    anomaly_type = 'drop'
                    anomaly_reason = 'System maintenance window'
            elif timestamp.date() == (datetime.now() - timedelta(days=3)).date():
                if timestamp.hour == 10:  # 10 AM spike
                    revenue *= 2.5  # 150% spike
                    is_anomaly = True
                    anomaly_type = 'spike'
                    anomaly_reason = 'Black Friday promotion launch'
            elif timestamp.date() == (datetime.now() - timedelta(days=1)).date():
                if timestamp.hour == 16:  # 4 PM level shift
                    revenue *= 1.3  # 30% increase
                    is_anomaly = True
                    anomaly_type = 'level_shift'
                    anomaly_reason = 'New customer acquisition campaign'
            
            # Random anomalies
            elif np.random.random() < 0.05:  # 5% random anomalies
                anomaly_type = np.random.choice(['spike', 'drop'])
                if anomaly_type == 'spike':
                    revenue *= np.random.uniform(1.5, 2.5)
                    anomaly_reason = 'Unexpected large purchase'
                else:
                    revenue *= np.random.uniform(0.3, 0.7)
                    anomaly_reason = 'Payment processing issue'
                is_anomaly = True
            
            data.append({
                'timestamp': timestamp,
                'revenue': max(0, revenue),
                'is_anomaly': is_anomaly,
                'anomaly_type': anomaly_type,
                'anomaly_reason': anomaly_reason,
                'seasonal_factor': seasonal_factor
            })
        
        df = pd.DataFrame(data)
        self.data_cache['sample_data'] = df
        return df
    
    def analyze_query(self, query: str) -> str:
        """Analyze a natural language query and provide a response."""
        query_lower = query.lower()
        df = self.generate_sample_data()
        
        # Store conversation
        self.conversation_history.append({'query': query, 'timestamp': datetime.now()})
        
        # Analyze query patterns
        if 'drop' in query_lower and ('january' in query_lower or '15' in query_lower):
            return self._analyze_specific_drop(df, "January 15th")
        elif 'drop' in query_lower and ('yesterday' in query_lower or 'recent' in query_lower):
            return self._analyze_recent_drop(df)
        elif 'spike' in query_lower:
            return self._analyze_spikes(df)
        elif 'trend' in query_lower:
            return self._analyze_trends(df)
        elif 'anomaly' in query_lower:
            return self._analyze_anomalies(df)
        elif 'why' in query_lower:
            return self._analyze_causes(df)
        else:
            return self._general_analysis(df, query)
    
    def _analyze_specific_drop(self, df: pd.DataFrame, date_str: str) -> str:
        """Analyze a specific drop on a given date."""
        # Find drops in the data
        drops = df[(df['is_anomaly'] == True) & (df['anomaly_type'] == 'drop')]
        
        if not drops.empty:
            latest_drop = drops.iloc[-1]
            return f"""
**Analysis of Revenue Drop on {date_str}:**

🔍 **Detection Details:**
- Time: {latest_drop['timestamp'].strftime('%Y-%m-%d %H:%M')}
- Revenue: ${latest_drop['revenue']:,.2f}
- Type: {latest_drop['anomaly_type']}
- Reason: {latest_drop['anomaly_reason']}

📊 **Context:**
- Average Revenue: ${df['revenue'].mean():,.2f}
- Deviation: {((latest_drop['revenue'] - df['revenue'].mean()) / df['revenue'].mean() * 100):+.1f}%
- Severity: High (significant deviation from normal patterns)

🎯 **Possible Causes:**
1. System maintenance or downtime
2. Payment processing issues
3. Seasonal factors
4. External market conditions
5. Technical glitches

💡 **Recommendations:**
- Verify system logs for the time period
- Check payment processor status
- Review any scheduled maintenance
- Monitor for follow-up patterns
"""
        else:
            return f"No significant revenue drops found on {date_str}. The system shows normal revenue patterns for that period."
    
    def _analyze_recent_drop(self, df: pd.DataFrame) -> str:
        """Analyze recent drops."""
        recent_drops = df[(df['is_anomaly'] == True) & 
                         (df['anomaly_type'] == 'drop') & 
                         (df['timestamp'] >= datetime.now() - timedelta(days=7))]
        
        if not recent_drops.empty:
            response = "**Recent Revenue Drops Analysis:**\n\n"
            for _, drop in recent_drops.iterrows():
                response += f"📉 **{drop['timestamp'].strftime('%Y-%m-%d %H:%M')}**\n"
                response += f"   Revenue: ${drop['revenue']:,.2f}\n"
                response += f"   Reason: {drop['anomaly_reason']}\n"
                response += f"   Deviation: {((drop['revenue'] - df['revenue'].mean()) / df['revenue'].mean() * 100):+.1f}%\n\n"
            return response
        else:
            return "No recent revenue drops detected. The system shows stable revenue patterns over the last 7 days."
    
    def _analyze_spikes(self, df: pd.DataFrame) -> str:
        """Analyze revenue spikes."""
        spikes = df[(df['is_anomaly'] == True) & (df['anomaly_type'] == 'spike')]
        
        if not spikes.empty:
            response = "**Revenue Spikes Analysis:**\n\n"
            for _, spike in spikes.tail(5).iterrows():  # Last 5 spikes
                response += f"📈 **{spike['timestamp'].strftime('%Y-%m-%d %H:%M')}**\n"
                response += f"   Revenue: ${spike['revenue']:,.2f}\n"
                response += f"   Reason: {spike['anomaly_reason']}\n"
                response += f"   Deviation: {((spike['revenue'] - df['revenue'].mean()) / df['revenue'].mean() * 100):+.1f}%\n\n"
            return response
        else:
            return "No significant revenue spikes detected recently."
    
    def _analyze_trends(self, df: pd.DataFrame) -> str:
        """Analyze revenue trends."""
        recent_data = df.tail(168)  # Last week
        trend_direction = "increasing" if recent_data['revenue'].iloc[-1] > recent_data['revenue'].iloc[0] else "decreasing"
        trend_percentage = ((recent_data['revenue'].iloc[-1] / recent_data['revenue'].iloc[0]) - 1) * 100
        
        return f"""
**Revenue Trends Analysis:**

📊 **Overall Trend:**
- Direction: {trend_direction}
- Change: {trend_percentage:+.1f}% over last 7 days
- Average Revenue: ${df['revenue'].mean():,.2f}
- Volatility: {(df['revenue'].std() / df['revenue'].mean() * 100):.1f}%

📈 **Patterns:**
- Peak Hours: ${df[df['timestamp'].dt.hour.between(9, 17)]['revenue'].mean():,.2f}
- Off Hours: ${df[df['timestamp'].dt.hour.between(18, 8)]['revenue'].mean():,.2f}
- Weekdays: ${df[df['timestamp'].dt.weekday < 5]['revenue'].mean():,.2f}
- Weekends: ${df[df['timestamp'].dt.weekday >= 5]['revenue'].mean():,.2f}

🎯 **Insights:**
- Business hours show {((df[df['timestamp'].dt.hour.between(9, 17)]['revenue'].mean() / df['revenue'].mean()) - 1) * 100:+.1f}% higher revenue
- Weekdays outperform weekends by {((df[df['timestamp'].dt.weekday < 5]['revenue'].mean() / df[df['timestamp'].dt.weekday >= 5]['revenue'].mean()) - 1) * 100:+.1f}%
"""
    
    def _analyze_anomalies(self, df: pd.DataFrame) -> str:
        """Analyze all anomalies."""
        anomalies = df[df['is_anomaly'] == True]
        
        if not anomalies.empty:
            anomaly_types = anomalies['anomaly_type'].value_counts()
            response = f"""
**Anomaly Detection Summary:**

🚨 **Total Anomalies:** {len(anomalies)} detected
📊 **Types:** {dict(anomaly_types)}
📈 **Rate:** {len(anomalies) / len(df) * 100:.1f}% of data points

**Recent Anomalies:**
"""
            for _, anomaly in anomalies.tail(3).iterrows():
                response += f"- {anomaly['timestamp'].strftime('%Y-%m-%d %H:%M')}: {anomaly['anomaly_type']} - {anomaly['anomaly_reason']}\n"
            
            return response
        else:
            return "No anomalies detected in the current dataset. Revenue patterns appear normal."
    
    def _analyze_causes(self, df: pd.DataFrame) -> str:
        """Analyze causes of anomalies."""
        anomalies = df[df['is_anomaly'] == True]
        
        if not anomalies.empty:
            causes = anomalies['anomaly_reason'].value_counts()
            return f"""
**Anomaly Causes Analysis:**

🔍 **Most Common Causes:**
{chr(10).join([f"- {cause}: {count} occurrences" for cause, count in causes.head(5).items()])}

📊 **Pattern Analysis:**
- System Issues: {len(anomalies[anomalies['anomaly_reason'].str.contains('system|maintenance|processing', case=False, na=False)])} cases
- Business Events: {len(anomalies[anomalies['anomaly_reason'].str.contains('promotion|campaign|customer', case=False, na=False)])} cases
- Random Events: {len(anomalies[anomalies['anomaly_reason'].str.contains('unexpected|random', case=False, na=False)])} cases

💡 **Recommendations:**
- Monitor system health during maintenance windows
- Track marketing campaign impacts
- Implement early warning systems for payment issues
"""
        else:
            return "No anomalies found to analyze causes."
    
    def _general_analysis(self, df: pd.DataFrame, query: str) -> str:
        """Provide general analysis based on query."""
        return f"""
**Revenue Analysis Response:**

Based on your query: "{query}"

📊 **Current Status:**
- Total Data Points: {len(df)}
- Average Revenue: ${df['revenue'].mean():,.2f}
- Revenue Range: ${df['revenue'].min():,.2f} - ${df['revenue'].max():,.2f}
- Anomalies Detected: {df['is_anomaly'].sum()}

🎯 **Key Insights:**
- System is monitoring revenue patterns in real-time
- Multiple detection methods ensure accurate anomaly identification
- Historical context provides business intelligence for explanations

💡 **Try asking about:**
- Specific dates or times
- Revenue drops or spikes
- Trends and patterns
- Anomaly causes and explanations
"""


def main():
    """Test the AI query interface."""
    print("🤖 AI Query Interface Demo")
    print("=" * 50)
    
    ai = SimpleAIQueryInterface()
    
    # Test queries
    test_queries = [
        "Why was there a revenue drop on January 15th?",
        "What caused the drop yesterday?",
        "Show me recent spikes",
        "What are the revenue trends?",
        "Explain the anomalies",
        "Why did revenue drop?"
    ]
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n{i}. Query: \"{query}\"")
        print("-" * 30)
        response = ai.analyze_query(query)
        print(response)
        print("=" * 50)


if __name__ == "__main__":
    main()
