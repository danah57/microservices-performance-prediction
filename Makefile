.PHONY: help install test lint up down logs ps smoke loadtest

help:
	@echo "install   Install Python development dependencies"
	@echo "test      Run unit tests"
	@echo "lint      Run Ruff checks"
	@echo "up        Build and start the default local stack"
	@echo "down      Stop the stack (keeps named volumes)"
	@echo "logs      Follow Compose logs"
	@echo "ps        Show service status"
	@echo "smoke     Check health endpoints and checkout flow"
	@echo "loadtest  Start the optional Locust UI"

install:
	python -m pip install -e '.[dev,ml,dashboard,load,demo]'

test:
	pytest

lint:
	ruff check src examples dashboard scripts tests

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps

smoke:
	python scripts/smoke_test.py

loadtest:
	docker compose --profile loadtest up --build -d locust
	@echo "Locust UI: http://localhost:8089"
