.PHONY: help install dev test lint format check run docker-build docker-up docker-down

help:
	@echo "FraudTrace OSINT Agent — Task Commands:"
	@echo "  make install       Install project in editable mode"
	@echo "  make dev           Run development uvicorn server"
	@echo "  make test          Run pytest suite"
	@echo "  make lint          Run ruff linter"
	@echo "  make format        Format code with ruff"
	@echo "  make check         Run lint, format check, and mypy type checks"
	@echo "  make docker-build  Build Docker image"
	@echo "  make docker-up     Start Docker compose stack"
	@echo "  make docker-down   Stop Docker compose stack"

install:
	pip install -e .

dev:
	uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

test:
	pytest --tb=short -v

lint:
	ruff check .

format:
	ruff format .

check:
	ruff check .
	ruff format --check .
	mypy app tests

docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-down:
	docker compose down
