.PHONY: install test demo bulk research news jobs export docker-up docker-down

install:
	pip install -r requirements.txt --break-system-packages
	python -m playwright install chromium --with-deps || true

test:
	pytest -v

demo:
	python scripts/run_all.py --demo

bulk:
	python scripts/run_bulk.py

research:
	python scripts/run_research.py

news:
	python scripts/run_news.py

jobs:
	python scripts/run_jobs.py

export:
	python scripts/export_sheets.py

docker-up:
	docker compose up --build

docker-down:
	docker compose down
