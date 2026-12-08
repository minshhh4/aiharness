.PHONY: install test lint run serve docker k8s-apply
install:
	pip install -e ".[dev]"
test:
	pytest -q
lint:
	ruff check . && ruff format --check .
run:
	aiharness run suites/basic.yaml --min-pass-rate 0.8
serve:
	aiharness serve --port 8000
docker:
	docker build -t aiharness:dev .
k8s-apply:
	kubectl apply -k k8s/
