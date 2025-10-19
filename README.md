# Real-Time Revenue Anomaly Detection Co-Pilot

A comprehensive, FAANG-style pipeline that simulates realistic revenue time series data and applies forecasting, anomaly detection, and LLM-powered explanation in real time.

## 🚀 Features

- **Synthetic Data Generation**: Realistic revenue data with trends, seasonality, and injected anomalies
- **Real-Time Streaming**: Apache Kafka for continuous data ingestion and low-latency processing
- **Multiple Detection Methods**: Prophet forecasting, SARIMA, PyOD Isolation Forest, and statistical methods
- **LLM Integration**: Hugging Face models with LangChain for natural language explanations
- **Live Dashboard**: Streamlit-based real-time visualization with anomaly highlighting
- **Orchestration**: Apache Airflow for pipeline management and scheduled tasks
- **Alerting System**: Slack and email notifications for critical anomalies
- **Database Logging**: PostgreSQL for audit trails and historical analysis

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Data Producer │───▶│   Kafka Stream  │───▶│ Anomaly Detector│
│  (Synthetic)    │    │                 │    │   (Real-time)   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                         │
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Dashboard     │◀───│   PostgreSQL    │◀───│                 │
│  (Streamlit)    │    │   Database      │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                       ┌─────────────────┐
                       │   Airflow DAGs  │
                       │ (Orchestration) │
                       └─────────────────┘
```

## 🛠️ Technology Stack

- **Streaming**: Apache Kafka, Kafka Python
- **Orchestration**: Apache Airflow
- **Database**: PostgreSQL
- **ML/AI**: Prophet, SARIMA, PyOD, Scikit-learn
- **LLM**: Hugging Face Transformers, LangChain
- **Visualization**: Streamlit, Plotly
- **Containerization**: Docker, Docker Compose
- **Languages**: Python 3.11

## 📋 Prerequisites

- Docker and Docker Compose
- Python 3.11+ (for local development)
- At least 4GB RAM and 2 CPU cores
- 10GB+ free disk space

## 🚀 Quick Start

### 1. Clone and Setup

```bash
git clone <repository-url>
cd time_series_forecasting
```

### 2. Environment Configuration

```bash
cp env.example .env
# Edit .env with your configuration (email, Slack webhook, etc.)
```

### 3. Start the System

```bash
# Start all services
docker-compose up -d

# Check service status
docker-compose ps
```

### 4. Access the Applications

- **Dashboard**: http://localhost:8501
- **Airflow UI**: http://localhost:8080 (admin/admin)
- **Kafka**: localhost:9092
- **PostgreSQL**: localhost:5432

## 📊 Usage

### Dashboard

The Streamlit dashboard provides:

- **Real-time Revenue Monitoring**: Live charts with anomaly highlights
- **Anomaly Analysis**: Detailed breakdown of detection methods
- **AI Assistant**: Natural language queries about revenue patterns
- **Summary Reports**: Comprehensive anomaly reports

### Data Generation

The synthetic data generator creates realistic revenue patterns:

- **Trend**: Linear daily growth (configurable rate)
- **Seasonality**: Daily (business hours) and weekly (weekday/weekend) patterns
- **Noise**: Gaussian noise for realism
- **Anomalies**: Spikes, drops, and level shifts injected at random intervals

### Anomaly Detection

Multiple detection methods work in parallel:

1. **Prophet**: Facebook's forecasting tool with confidence intervals
2. **SARIMA**: Seasonal ARIMA for time series forecasting
3. **Isolation Forest**: Unsupervised anomaly detection
4. **Statistical**: Z-score and IQR-based detection

### LLM Integration

The system uses Hugging Face models to:

- Explain detected anomalies in natural language
- Answer questions about revenue patterns
- Generate comprehensive reports
- Provide business recommendations

## 🔧 Configuration

### Environment Variables

Key configuration options in `.env`:

```bash
# Data Generation
PRODUCTION_INTERVAL=60  # Seconds between data points

# Alerting
ALERT_SEVERITY_THRESHOLD=0.8  # Minimum severity for alerts
SLACK_WEBHOOK_URL=https://hooks.slack.com/...
EMAIL_USERNAME=your-email@gmail.com

# LLM
HUGGINGFACE_MODEL=microsoft/DialoGPT-medium
```

### Customization

- **Anomaly Types**: Modify `anomaly_types` in `data_producer.py`
- **Detection Thresholds**: Adjust parameters in `anomaly_detector.py`
- **Dashboard Layout**: Customize `dashboard.py` for your needs
- **Alert Rules**: Modify `alerting_system.py` for custom notifications

## 📈 Monitoring

### Key Metrics

- **Revenue Trends**: Average, min, max, volatility
- **Anomaly Count**: Total and high-severity anomalies
- **Detection Performance**: Method effectiveness and accuracy
- **System Health**: Data pipeline status and latency

### Alerts

The system sends alerts for:

- High-severity anomalies (>0.8 severity)
- System failures or data quality issues
- Unusual patterns or trends
- Model performance degradation

## 🔍 Development

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run individual components
python src/data_producer.py
python src/anomaly_detector.py
python src/dashboard.py
```

### Adding New Detection Methods

1. Extend the `AnomalyDetector` class
2. Implement your detection logic
3. Add results to the anomaly detection pipeline
4. Update the dashboard to visualize new metrics

### Custom LLM Models

1. Update the model name in environment variables
2. Modify prompts in `llm_explainer.py`
3. Test with your specific use case
4. Adjust parameters for optimal performance

## 🧪 Testing

### Unit Tests

```bash
# Run tests for individual components
python -m pytest tests/test_data_producer.py
python -m pytest tests/test_anomaly_detector.py
```

### Integration Tests

```bash
# Test the full pipeline
docker-compose up -d
python tests/test_integration.py
```

## 📚 API Reference

### Data Producer API

```python
from src.data_producer import RevenueDataGenerator

generator = RevenueDataGenerator(
    base_revenue=10000.0,
    daily_growth_rate=0.02,
    anomaly_probability=0.05
)

data_point = generator.generate_revenue_point()
```

### Anomaly Detector API

```python
from src.anomaly_detector import AnomalyDetector

detector = AnomalyDetector(
    window_size=100,
    confidence_threshold=0.95
)

result = detector.detect_anomalies(data_point)
```

### LLM Explainer API

```python
from src.llm_explainer import AnomalyExplanationService

service = AnomalyExplanationService(database_url)
explanation = service.process_anomaly(anomaly_data)
```

## 🚨 Troubleshooting

### Common Issues

1. **Kafka Connection Failed**
   - Check if Kafka is running: `docker-compose ps kafka`
   - Verify network connectivity between containers

2. **Database Connection Error**
   - Ensure PostgreSQL is healthy: `docker-compose logs postgres`
   - Check database credentials in environment variables

3. **LLM Model Loading Issues**
   - Verify internet connection for model download
   - Check available disk space for model storage
   - Consider using a smaller model for testing

4. **High Memory Usage**
   - Reduce `window_size` in anomaly detector
   - Use a smaller LLM model
   - Increase Docker memory limits

### Performance Optimization

- **Data Volume**: Adjust `PRODUCTION_INTERVAL` for your needs
- **Detection Speed**: Reduce `window_size` for faster processing
- **Model Size**: Use smaller models for faster LLM responses
- **Database**: Add indexes for better query performance

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Apache Kafka for streaming infrastructure
- Apache Airflow for orchestration
- Facebook Prophet for forecasting
- Hugging Face for pre-trained models
- Streamlit for dashboard framework

## 📞 Support

For questions, issues, or contributions:

- Create an issue in the repository
- Contact the development team
- Check the documentation wiki

---

**Built with ❤️ for the data science community**
