# Revenue Anomaly Detection Co-Pilot Makefile

.PHONY: help start stop restart status logs test clean build

# Default target
help:
	@echo "Revenue Anomaly Detection Co-Pilot"
	@echo "=================================="
	@echo ""
	@echo "Available commands:"
	@echo "  start     - Start all services"
	@echo "  stop      - Stop all services"
	@echo "  restart   - Restart all services"
	@echo "  status    - Show service status"
	@echo "  logs      - Show logs for all services"
	@echo "  test      - Run system tests"
	@echo "  clean     - Clean up containers and volumes"
	@echo "  build     - Build all Docker images"
	@echo "  dashboard - Open dashboard in browser"
	@echo "  airflow   - Open Airflow UI in browser"
	@echo ""

# Start all services
start:
	@echo "🚀 Starting Revenue Anomaly Detection Co-Pilot..."
	@./start.sh

# Stop all services
stop:
	@echo "🛑 Stopping all services..."
	@docker-compose down

# Restart all services
restart: stop start

# Show service status
status:
	@echo "📊 Service Status:"
	@docker-compose ps

# Show logs
logs:
	@echo "📋 Service Logs:"
	@docker-compose logs -f

# Run system tests
test:
	@echo "🧪 Running system tests..."
	@python test_system.py

# Clean up
clean:
	@echo "🧹 Cleaning up containers and volumes..."
	@docker-compose down -v
	@docker system prune -f

# Build Docker images
build:
	@echo "🔨 Building Docker images..."
	@docker-compose build

# Open dashboard
dashboard:
	@echo "📊 Opening dashboard..."
	@open http://localhost:8501 || xdg-open http://localhost:8501 || echo "Please open http://localhost:8501 in your browser"

# Open Airflow UI
airflow:
	@echo "🌪️ Opening Airflow UI..."
	@open http://localhost:8080 || xdg-open http://localhost:8080 || echo "Please open http://localhost:8080 in your browser"

# Quick start (alias for start)
quick-start: start

# Development mode (with logs)
dev:
	@echo "🔧 Starting in development mode..."
	@docker-compose up

# Production mode (detached)
prod:
	@echo "🏭 Starting in production mode..."
	@docker-compose up -d

# Check health
health:
	@echo "🏥 Checking service health..."
	@echo "Kafka:"
	@docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list || echo "Kafka not responding"
	@echo "PostgreSQL:"
	@docker-compose exec postgres pg_isready -U airflow || echo "PostgreSQL not responding"
	@echo "Airflow:"
	@curl -s http://localhost:8080/health > /dev/null && echo "Airflow healthy" || echo "Airflow not responding"
	@echo "Dashboard:"
	@curl -s http://localhost:8501 > /dev/null && echo "Dashboard healthy" || echo "Dashboard not responding"
