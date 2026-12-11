# JobRadar

Daily job-market data pipeline that collects tech postings from public ATS APIs
(Greenhouse, Lever, Ashby), cleans them, stores them in Postgres, and shows
trends on a Streamlit dashboard.

> **Status:** Week 1 — extract only. Validate / transform / load / dashboard come later.

## Quick start (Week 1)

```bash
# Python 3.12+
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Optional: local Postgres for later weeks
cp .env.example .env
docker compose up -d

# Fetch raw jobs from all companies in config/companies.yaml
python -m jobradar.extract
# or
python -m jobradar.run

# Tests (offline; uses fixtures under tests/fixtures/)
pytest
```

Raw responses land in `data/raw/<YYYY-MM-DD>/<source>_<company>.json`
(git-ignored).

## Layout

See the project spec. Week 1 ships `config/`, `jobradar/extract/`,
`docker-compose.yml`, and extract tests. Later modules (`validate.py`,
`transform.py`, `dashboard/`, …) are placeholders for Weeks 2–4.

## Secrets

Copy `.env.example` → `.env`. Never commit `.env` or API keys.
