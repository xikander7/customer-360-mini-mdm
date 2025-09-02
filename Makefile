.PHONY: up down seed ingest match survive publish dq api

up:
	docker compose up -d --build

down:
	docker compose down -v

seed:
	python scripts/00_seed_postgres.py

ingest:
	python scripts/01_ingest_csvs.py

match:
	python scripts/02_run_matching.py

survive:
	python scripts/03_survivorship.py

publish:
	python scripts/04_publish_to_postgres.py

dq:
	python scripts/06_run_dq_checks.py

api:
	uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
