"""Paths and raw-file helpers for the extract step."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COMPANIES_PATH = REPO_ROOT / "config" / "companies.yaml"
DEFAULT_RAW_ROOT = REPO_ROOT / "data" / "raw"


def slugify_company(name: str) -> str:
    """Turn a company display name into a filesystem-safe slug."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower())
    return slug.strip("_") or "company"


def raw_output_path(
    *,
    source: str,
    company_name: str,
    run_date: date | None = None,
    raw_root: Path = DEFAULT_RAW_ROOT,
) -> Path:
    """Return data/raw/<date>/<source>_<company>.json."""
    day = (run_date or date.today()).isoformat()
    filename = f"{source}_{slugify_company(company_name)}.json"
    return raw_root / day / filename


def save_raw_json(path: Path, payload: Any) -> Path:
    """Write raw JSON exactly as received (pretty-printed for readability)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
