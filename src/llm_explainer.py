"""
LLM-Powered Anomaly Explanation System

This module integrates Hugging Face LLMs with LangChain to provide
natural language explanations for detected anomalies and supports
conversational queries about revenue patterns.
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# LangChain and Hugging Face imports
from langchain.llms import HuggingFacePipeline
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
from langchain.memory import ConversationBufferMemory
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AnomalyExplainer:
    """LLM-powered system for explaining anomalies and answering queries."""
    
    def __init__(self, 
                 model_name: str = "microsoft/DialoGPT-medium",
                 database_url: str = None,
                 max_length: int = 512):
        """
        Initialize the anomaly explainer.
        
        Args:
            model_name: Hugging Face model name
            database_url: Database connection URL
            max_length: Maximum length for model responses
        """
        self.model_name = model_name
        self.database_url = database_url
        self.max_length = max_length
        self.engine = None
        self.llm = None
        self.memory = ConversationBufferMemory()
        
        # Initialize components
        self._setup_database()
        self._setup_llm()
        
    def _setup_database(self):
        """Setup database connection."""
        if not self.database_url:
            return
            
        try:
            self.engine = create_engine(self.database_url)
            logger.info("Database connection established")
        except Exception as e:
            logger.error(f"Database setup failed: {e}")
    
    def _setup_llm(self):
        """Setup the language model."""
        try:
            # Load tokenizer and model
            tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device_map="auto" if torch.cuda.is_available() else None
            )
            
            # Add padding token if not present
            if tokenizer.pad_token is None:
                tokenizer.pad_token = tokenizer.eos_token
            
            # Create pipeline
            pipe = pipeline(
                "text-generation",
                model=model,
                tokenizer=tokenizer,
                max_length=self.max_length,
                temperature=0.7,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id
            )
            
            # Create LangChain LLM
            self.llm = HuggingFacePipeline(pipeline=pipe)
            logger.info(f"LLM loaded: {self.model_name}")
            
        except Exception as e:
            logger.error(f"Failed to setup LLM: {e}")
            # Fallback to a simpler model
            try:
                self.llm = HuggingFacePipeline.from_model_id(
                    model_id="distilgpt2",
                    task="text-generation",
                    model_kwargs={"temperature": 0.7, "max_length": self.max_length}
                )
                logger.info("Fallback LLM loaded: distilgpt2")
            except Exception as fallback_error:
                logger.error(f"Fallback LLM also failed: {fallback_error}")
                self.llm = None
    
    def _get_recent_anomalies(self, hours: int = 24) -> List[Dict]:
        """Get recent anomalies from database."""
        if not self.engine:
            return []
            
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT timestamp, actual_revenue, is_anomaly, severity, 
                           anomaly_methods, prophet_prediction, sarima_prediction,
                           isolation_forest_score, z_score
                    FROM anomaly_detections 
                    WHERE timestamp >= NOW() - INTERVAL '%s hours'
                    AND is_anomaly = true
                    ORDER BY timestamp DESC
                    LIMIT 10
                """ % hours)
                
                result = conn.execute(query)
                anomalies = []
                
                for row in result:
                    anomalies.append({
                        'timestamp': row[0],
                        'actual_revenue': float(row[1]),
                        'severity': float(row[3]),
                        'anomaly_methods': row[4].split(',') if row[4] else [],
                        'prophet_prediction': float(row[5]) if row[5] else None,
                        'sarima_prediction': float(row[6]) if row[6] else None,
                        'isolation_forest_score': float(row[7]) if row[7] else None,
                        'z_score': float(row[8]) if row[8] else None
                    })
                
                return anomalies
                
        except Exception as e:
            logger.error(f"Failed to get recent anomalies: {e}")
            return []
    
    def _get_revenue_stats(self, hours: int = 24) -> Dict:
        """Get revenue statistics for the specified time period."""
        if not self.engine:
            return {}
            
        try:
            with self.engine.connect() as conn:
                query = text("""
                    SELECT 
                        AVG(revenue) as avg_revenue,
                        MIN(revenue) as min_revenue,
                        MAX(revenue) as max_revenue,
                        STDDEV(revenue) as std_revenue,
                        COUNT(*) as total_points,
                        COUNT(CASE WHEN active_anomalies > 0 THEN 1 END) as anomaly_points
                    FROM revenue_data 
                    WHERE timestamp >= NOW() - INTERVAL '%s hours'
                """ % hours)
                
                result = conn.execute(query).fetchone()
                
                if result:
                    return {
                        'avg_revenue': float(result[0]) if result[0] else 0,
                        'min_revenue': float(result[1]) if result[1] else 0,
                        'max_revenue': float(result[2]) if result[2] else 0,
                        'std_revenue': float(result[3]) if result[3] else 0,
                        'total_points': int(result[4]) if result[4] else 0,
                        'anomaly_points': int(result[5]) if result[5] else 0
                    }
                
                return {}
                
        except Exception as e:
            logger.error(f"Failed to get revenue stats: {e}")
            return {}
    
    def explain_anomaly(self, anomaly_data: Dict) -> str:
        """
        Generate explanation for a specific anomaly.
        
        Args:
            anomaly_data: Dictionary containing anomaly information
            
        Returns:
            Natural language explanation of the anomaly
        """
        if not self.llm:
            return "LLM not available for explanation."
        
        # Prepare context data
        timestamp = anomaly_data.get('timestamp', 'Unknown time')
        actual_revenue = anomaly_data.get('actual_revenue', 0)
        severity = anomaly_data.get('severity', 0)
        methods = anomaly_data.get('anomaly_methods', [])
        
        # Get predictions for context
        prophet_pred = anomaly_data.get('prophet_prediction')
        sarima_pred = anomaly_data.get('sarima_prediction')
        
        # Create prompt template
        prompt_template = PromptTemplate(
            input_variables=["timestamp", "actual_revenue", "severity", "methods", "prophet_pred", "sarima_pred"],
            template="""
            You are a business analyst explaining revenue anomalies. Provide a clear, professional explanation.

            Anomaly Details:
            - Time: {timestamp}
            - Actual Revenue: ${actual_revenue:,.2f}
            - Severity: {severity:.2f}/1.0
            - Detection Methods: {methods}
            - Prophet Prediction: ${prophet_pred:,.2f} (if available)
            - SARIMA Prediction: ${sarima_pred:,.2f} (if available)

            Please explain:
            1. What type of anomaly this appears to be
            2. Possible business reasons for this anomaly
            3. Recommended actions to investigate
            4. Whether this requires immediate attention

            Keep the explanation concise but informative, suitable for business stakeholders.
            """
        )
        
        try:
            # Create chain
            chain = LLMChain(llm=self.llm, prompt=prompt_template)
            
            # Generate explanation
            explanation = chain.run(
                timestamp=timestamp,
                actual_revenue=actual_revenue,
                severity=severity,
                methods=', '.join(methods),
                prophet_pred=prophet_pred or 0,
                sarima_pred=sarima_pred or 0
            )
            
            return explanation.strip()
            
        except Exception as e:
            logger.error(f"Failed to generate explanation: {e}")
            return f"Anomaly detected at {timestamp}: Revenue ${actual_revenue:,.2f} with severity {severity:.2f}. Detection methods: {', '.join(methods)}."
    
    def answer_query(self, query: str) -> str:
        """
        Answer conversational queries about revenue patterns and anomalies.
        
        Args:
            query: User's question about revenue data
            
        Returns:
            Natural language response
        """
        if not self.llm:
            return "LLM not available for queries."
        
        # Get recent data for context
        recent_anomalies = self._get_recent_anomalies(hours=24)
        revenue_stats = self._get_revenue_stats(hours=24)
        
        # Create context string
        context = f"""
        Recent Revenue Data (Last 24 hours):
        - Average Revenue: ${revenue_stats.get('avg_revenue', 0):,.2f}
        - Min Revenue: ${revenue_stats.get('min_revenue', 0):,.2f}
        - Max Revenue: ${revenue_stats.get('max_revenue', 0):,.2f}
        - Standard Deviation: ${revenue_stats.get('std_revenue', 0):,.2f}
        - Total Data Points: {revenue_stats.get('total_points', 0)}
        - Anomaly Points: {revenue_stats.get('anomaly_points', 0)}
        
        Recent Anomalies: {len(recent_anomalies)} detected
        """
        
        # Create prompt template
        prompt_template = PromptTemplate(
            input_variables=["query", "context"],
            template="""
            You are a helpful business analyst assistant. Answer the user's question about revenue data and anomalies.

            Context:
            {context}

            User Question: {query}

            Please provide a helpful, accurate response based on the available data. If you need more specific information, suggest what additional data would be helpful.

            Response:
            """
        )
        
        try:
            # Create chain with memory
            chain = LLMChain(
                llm=self.llm, 
                prompt=prompt_template,
                memory=self.memory
            )
            
            # Generate response
            response = chain.run(query=query, context=context)
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"Failed to answer query: {e}")
            return f"I apologize, but I encountered an error processing your query: '{query}'. Please try rephrasing your question."
    
    def generate_summary_report(self, hours: int = 24) -> str:
        """
        Generate a summary report of recent anomalies and revenue patterns.
        
        Args:
            hours: Number of hours to include in the report
            
        Returns:
            Comprehensive summary report
        """
        if not self.llm:
            return "LLM not available for report generation."
        
        # Get data
        recent_anomalies = self._get_recent_anomalies(hours)
        revenue_stats = self._get_revenue_stats(hours)
        
        # Create prompt template
        prompt_template = PromptTemplate(
            input_variables=["hours", "anomaly_count", "anomalies", "stats"],
            template="""
            Generate a comprehensive business report for the last {hours} hours.

            Data Summary:
            - Total Anomalies Detected: {anomaly_count}
            - Average Revenue: ${stats[avg_revenue]:,.2f}
            - Revenue Range: ${stats[min_revenue]:,.2f} - ${stats[max_revenue]:,.2f}
            - Revenue Volatility (Std Dev): ${stats[std_revenue]:,.2f}
            - Data Points Analyzed: {stats[total_points]}
            - Points with Anomalies: {stats[anomaly_points]}

            Recent Anomalies:
            {anomalies}

            Please provide:
            1. Executive Summary
            2. Key Findings
            3. Risk Assessment
            4. Recommendations
            5. Next Steps

            Format this as a professional business report.
            """
        )
        
        try:
            # Format anomalies for the prompt
            anomalies_text = ""
            for i, anomaly in enumerate(recent_anomalies[:5], 1):  # Top 5 anomalies
                anomalies_text += f"{i}. {anomaly['timestamp']}: ${anomaly['actual_revenue']:,.2f} (Severity: {anomaly['severity']:.2f})\n"
            
            # Create chain
            chain = LLMChain(llm=self.llm, prompt=prompt_template)
            
            # Generate report
            report = chain.run(
                hours=hours,
                anomaly_count=len(recent_anomalies),
                anomalies=anomalies_text,
                stats=revenue_stats
            )
            
            return report.strip()
            
        except Exception as e:
            logger.error(f"Failed to generate report: {e}")
            return f"Report generation failed. Found {len(recent_anomalies)} anomalies in the last {hours} hours."


class AnomalyExplanationService:
    """Service class for handling anomaly explanations and queries."""
    
    def __init__(self, database_url: str = None):
        """Initialize the explanation service."""
        self.explainer = AnomalyExplainer(database_url=database_url)
    
    def process_anomaly(self, anomaly_data: Dict) -> Dict:
        """
        Process an anomaly and generate explanation.
        
        Args:
            anomaly_data: Anomaly detection result
            
        Returns:
            Dictionary with explanation and metadata
        """
        explanation = self.explainer.explain_anomaly(anomaly_data)
        
        return {
            'timestamp': anomaly_data.get('timestamp'),
            'anomaly_data': anomaly_data,
            'explanation': explanation,
            'generated_at': datetime.now().isoformat(),
            'model_used': self.explainer.model_name
        }
    
    def handle_query(self, query: str) -> Dict:
        """
        Handle a user query about revenue data.
        
        Args:
            query: User's question
            
        Returns:
            Dictionary with response and metadata
        """
        response = self.explainer.answer_query(query)
        
        return {
            'query': query,
            'response': response,
            'timestamp': datetime.now().isoformat(),
            'model_used': self.explainer.model_name
        }
    
    def generate_report(self, hours: int = 24) -> Dict:
        """
        Generate a summary report.
        
        Args:
            hours: Hours to include in report
            
        Returns:
            Dictionary with report and metadata
        """
        report = self.explainer.generate_summary_report(hours)
        
        return {
            'report': report,
            'period_hours': hours,
            'generated_at': datetime.now().isoformat(),
            'model_used': self.explainer.model_name
        }


def main():
    """Main function for testing the explanation service."""
    # Get configuration from environment variables
    database_url = os.getenv('DATABASE_URL', 'postgresql://airflow:airflow@postgres/airflow')
    
    # Create explanation service
    service = AnomalyExplanationService(database_url=database_url)
    
    # Test with sample anomaly data
    sample_anomaly = {
        'timestamp': datetime.now().isoformat(),
        'actual_revenue': 15000.0,
        'severity': 0.8,
        'anomaly_methods': ['isolation_forest', 'statistical'],
        'prophet_prediction': 12000.0,
        'sarima_prediction': 11800.0
    }
    
    # Generate explanation
    result = service.process_anomaly(sample_anomaly)
    print("Anomaly Explanation:")
    print(result['explanation'])
    print("\n" + "="*50 + "\n")
    
    # Test query
    query_result = service.handle_query("What are the recent revenue trends?")
    print("Query Response:")
    print(query_result['response'])
    print("\n" + "="*50 + "\n")
    
    # Generate report
    report_result = service.generate_report(hours=24)
    print("Summary Report:")
    print(report_result['report'])


if __name__ == "__main__":
    main()
