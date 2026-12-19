.PHONY: install lint test run docker
install:
	pip install -r requirements-dev.txt
lint:
	ruff check . && ruff format --check .
test:
	pytest
run:
	gunicorn --bind 0.0.0.0:8080 app.main:app
docker:
	docker build -t sample-app:local --build-arg APP_VERSION=local .
