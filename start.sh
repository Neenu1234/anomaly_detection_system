#!/bin/bash

# Revenue Anomaly Detection Co-Pilot Startup Script

echo "🚀 Starting Revenue Anomaly Detection Co-Pilot..."

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Check if Docker Compose is available
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose and try again."
    exit 1
fi

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp env.example .env
    echo "⚠️  Please edit .env file with your configuration before continuing."
    echo "   - Set your email credentials for alerts"
    echo "   - Configure Slack webhook URL if desired"
    echo "   - Adjust other settings as needed"
    read -p "Press Enter to continue after editing .env..."
fi

# Set Airflow UID for Linux systems
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    echo "🐧 Setting Airflow UID for Linux..."
    echo "AIRFLOW_UID=$(id -u)" >> .env
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p logs dags config plugins

# Start services
echo "🐳 Starting Docker services..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to start..."
sleep 30

# Check service health
echo "🔍 Checking service health..."

# Check Kafka
if docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list > /dev/null 2>&1; then
    echo "✅ Kafka is running"
else
    echo "❌ Kafka is not responding"
fi

# Check PostgreSQL
if docker-compose exec postgres pg_isready -U airflow > /dev/null 2>&1; then
    echo "✅ PostgreSQL is running"
else
    echo "❌ PostgreSQL is not responding"
fi

# Check Airflow
if curl -s http://localhost:8080/health > /dev/null 2>&1; then
    echo "✅ Airflow is running"
else
    echo "❌ Airflow is not responding"
fi

# Check Dashboard
if curl -s http://localhost:8501 > /dev/null 2>&1; then
    echo "✅ Dashboard is running"
else
    echo "❌ Dashboard is not responding"
fi

echo ""
echo "🎉 Revenue Anomaly Detection Co-Pilot is starting up!"
echo ""
echo "📊 Access your applications:"
echo "   Dashboard:     http://localhost:8501"
echo "   Airflow UI:    http://localhost:8080 (admin/admin)"
echo "   Kafka:         localhost:9092"
echo "   PostgreSQL:    localhost:5432"
echo ""
echo "📋 Useful commands:"
echo "   View logs:     docker-compose logs -f [service-name]"
echo "   Stop system:   docker-compose down"
echo "   Restart:       docker-compose restart [service-name]"
echo "   Status:        docker-compose ps"
echo ""
echo "🔧 Configuration:"
echo "   Edit settings: nano .env"
echo "   View config:   cat .env"
echo ""
echo "📚 Documentation:"
echo "   README:        cat README.md"
echo "   Help:          docker-compose help"
echo ""

# Show running services
echo "🏃 Currently running services:"
docker-compose ps

echo ""
echo "✨ Setup complete! The system is now generating synthetic revenue data"
echo "   and detecting anomalies in real-time. Check the dashboard to see"
echo "   live results and interact with the AI assistant."
