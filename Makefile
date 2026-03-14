.PHONY: help build up down logs test lint format clean install dev prod

# Default target
help:
	@echo "Available commands:"
	@echo "  install     - Install dependencies"
	@echo "  dev         - Start development environment"
	@echo "  prod        - Start production environment"
	@echo "  build       - Build Docker images"
	@echo "  up          - Start services"
	@echo "  down        - Stop services"
	@echo "  logs        - Show logs"
	@echo "  test        - Run tests"
	@echo "  lint        - Run linting"
	@echo "  format      - Format code"
	@echo "  clean       - Clean up"
	@echo "  db-init     - Initialize database"
	@echo "  db-migrate  - Run database migrations"

# Install dependencies
install:
	pip install -r requirements.txt
	pip install -e .

# Development environment
dev:
	docker-compose -f docker-compose.dev.yml up --build

# Production environment
prod:
	docker-compose -f docker-compose.yml up --build -d

# Build Docker images
build:
	docker-compose build

# Start services
up:
	docker-compose up -d

# Stop services
down:
	docker-compose down

# Show logs
logs:
	docker-compose logs -f

# Show logs for specific service
logs-service:
	@if [ -z "$(SERVICE)" ]; then \
		echo "Usage: make logs-service SERVICE=service-name"; \
		exit 1; \
	fi
	docker-compose logs -f $(SERVICE)

# Run tests
test:
	pytest tests/ -v --cov=app --cov-report=html --cov-report=term-missing

# Run tests with coverage
test-cov:
	pytest tests/ -v --cov=app --cov-report=html

# Run linting
lint:
	flake8 app/ tests/
	mypy app/
	black --check app/ tests/
	isort --check-only app/ tests/

# Format code
format:
	black app/ tests/
	isort app/ tests/

# Clean up
clean:
	docker-compose down -v
	docker system prune -f
	rm -rf .coverage htmlcov/ .pytest_cache/ dist/ build/ *.egg-info/

# Database operations
db-init:
	docker-compose exec mysql mysql -u root -proot_password -e "CREATE DATABASE IF NOT EXISTS hr_assistant;"

db-migrate:
	alembic upgrade head

db-revision:
	alembic revision --autogenerate -m "$(MSG)"

# Development server (local)
run-dev:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production server (local)
run-prod:
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

# Shell access
shell:
	docker-compose exec hr-assistant bash

db-shell:
	docker-compose exec mysql mysql -u hr_user -phr_password hr_assistant

redis-shell:
	docker-compose exec redis redis-cli

# Health check
health:
	curl -f http://localhost:8000/health || exit 1

# Load testing
load-test:
	@if [ -z "$(URL)" ]; then \
		echo "Usage: make load-test URL=http://localhost:8000/chat/"; \
		exit 1; \
	fi
	hey -n 100 -c 10 -m POST -H "Content-Type: application/json" \
		-d '{"user_id":"test_user","message":"Hello, how are you?"}' \
		$(URL)

# Backup database
backup:
	docker-compose exec mysql mysqldump -u hr_user -phr_password hr_assistant > backup_$(shell date +%Y%m%d_%H%M%S).sql

# Restore database
restore:
	@if [ -z "$(FILE)" ]; then \
		echo "Usage: make restore FILE=backup.sql"; \
		exit 1; \
	fi
	docker-compose exec -T mysql mysql -u hr_user -phr_password hr_assistant < $(FILE)

# Monitor resources
monitor:
	docker stats

# Security scan
security:
	safety check
	bandit -r app/

# Performance profiling
profile:
	python -m cProfile -o profile.stats app/main.py

# Generate API documentation
docs:
	@echo "API Documentation available at: http://localhost:8000/docs"
	@echo "ReDoc Documentation available at: http://localhost:8000/redoc"

# Seed data
seed-data:
	python scripts/seed_data.py

# Environment setup
setup-env:
	cp .env.example .env
	@echo "Please edit .env file with your configuration"

# Quick start for development
quick-start: setup-env install dev
	@echo "Development environment started!"
	@echo "API available at: http://localhost:8000"
	@echo "API docs at: http://localhost:8000/docs"
