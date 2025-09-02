# Customer 360 Mini (Open-Source MDM)

An end-to-end **open-source Master Data Management (MDM)** example for **Customer 360** that demonstrates **probabilistic matching, survivorship, golden records with SCD2 history, data quality checks, lineage/catalog integration, and an HTTP API**—all runnable locally.

---

## What this shows
- Ingest messy customer data from multiple "systems" (CSV) into Postgres staging
- Probabilistic matching (Splink if available; graceful fallback to fuzzy rules)
- **Survivorship policy** with trust scores; **Golden Record** table with **SCD Type 2** history
- Data quality checks (Pandera) and example Great Expectations stub
- dbt models for publish/consumption
- FastAPI service to read goldens and search by attributes
- Catalog/lineage examples for DataHub or OpenMetadata (config stubs included)

> This is a portfolio-ready, realistic *mini* MDM. It is intentionally small, easy to run, and well-documented.

---

## Architecture (high level)
```
CSV (System A/B) ─┐
                  ├─► Ingest (pandas/SQLAlchemy) → Postgres (staging.*)
Reference data ───┘

Matching (Splink → fallback fuzzy) → clusters
Survivorship policy (YAML) → Golden record + trust scores → SCD2 history (mdm.*)

dbt models (publish) → analytics / BI
DQ checks (Pandera / GE)

FastAPI → /golden/{id}, /search?email=..., /status
Catalog (DataHub/OpenMetadata) → glossary, lineage, ownership (config stubs)
```

---

## Quickstart

### 0) Prereqs
- Docker + Docker Compose (for Postgres + API)
- Python 3.10+ and `pip` if you want to run scripts locally
- Optional: `splink` (v3+) and `duckdb` for best matching quality

### 1) Configure environment
Copy `.env.template` to `.env` and adjust if needed.
```bash
cp .env.template .env
```

### 2) Bring up Postgres + API
```bash
docker compose up -d --build
```

### 3) Create schema & load sample data
```bash
# create schema + tables
python scripts/00_seed_postgres.py

# load CSVs to staging.*
python scripts/01_ingest_csvs.py
```

### 4) Run matching → clusters
```bash
python scripts/02_run_matching.py
```

### 5) Apply survivorship → golden records (SCD2)
```bash
python scripts/03_survivorship.py
python scripts/04_publish_to_postgres.py
```

### 6) Data quality checks
```bash
python scripts/06_run_dq_checks.py
```

### 7) (Optional) dbt models
- Edit `dbt/profiles.yml.example` to match your Postgres creds
- Install dbt packages, then:
```bash
cd dbt
# create a real profiles.yml under ~/.dbt or set DBT_PROFILES_DIR, then:
dbt deps
dbt run
dbt test
```

### 8) Hit the API
```bash
curl "http://localhost:8000/status"
curl "http://localhost:8000/golden/1"
curl "http://localhost:8000/search?email=jane@example.com"
```

---

## Repo layout
```
api/                # FastAPI app (read/search goldens)
catalog/            # DataHub/OpenMetadata ingestion stubs
data/
  raw/              # Source CSVs from System A/B (synthetic)
  reference/        # Reference data (country codes, etc.)
db/                 # SQL schema for Postgres
dbt/                # dbt project (publish models)
dq/                 # Data quality rules + Great Expectations stub
mdm/                # Matching configs, survivorship rules
notebooks/          # Demo notebook: match explanation & ROC
scripts/            # Orchestrated steps
src/                # Reusable modules (io, matching, survivorship, scd2)
tests/              # Pytests for core logic
```

---

## Survivorship (policy-driven)
- **System priority**: prefer System A over B for designated attributes
- **Freshness**: prefer more recent `updated_at`
- **Completeness**: non-null wins
- **Verification**: verified email/phone (if flags exist) increases trust
- Final **trust_score** ∈ [0, 1]; low trust keeps cluster in review

See `mdm/configs/survivorship_policy.yaml`.

---

## SCD Type 2 (golden_customers)
- `valid_from`, `valid_to`, `is_current`
- Any material attribute change closes current row and opens a new version
- `source_record_ids` keeps provenance (JSON array)
- `change_reason` stores automated rationale (e.g., "survivorship_update: freshness")

---

## Matching
- Uses **Splink** (if installed) with blocking + probabilistic comparison of name, email, phone, and address parts
- If Splink not present, falls back to a **fuzzy rules engine** (rapidfuzz) combining exact & partial matches
- Outputs a cluster id per source record; one cluster → one golden

Configs in `mdm/configs/matching_rules.yaml` and `mdm/configs/blocking_rules.yaml`.

---

## Catalog & lineage (examples)
- `catalog/datahub_ingest.yml` and `catalog/openmetadata.yml` show how to register Postgres schemas/tables, glossary terms, and ownership
- Use the official quickstart guides to run those tools; then apply these configs

---

## Testing
```bash
pytest -q
```

---

## Notes
- This is intentionally minimal and vendor-neutral.
- You can swap Postgres → Delta/Iceberg and wire Spark, but Postgres keeps the demo fast to run.
- For real workloads, externalize storage, add Airflow/Dagster, secrets, and a UI for steward review.

---

## License
MIT
