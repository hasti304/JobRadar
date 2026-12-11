"""Ashby public job board extractor."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from jobradar.extract.paths import DEFAULT_RAW_ROOT, raw_output_path, save_raw_json
from jobradar.http_client import get_with_retries

logger = logging.getLogger(__name__)

SOURCE = "ashby"
API_URL = "https://api.ashbyhq.com/posting-api/job-board/{board_token}"


def fetch_jobs(
    board_token: str,
    *,
    company: str,
    client: httpx.Client | None = None,
    delay_seconds: float = 0.5,
    timeout: float = 30.0,
) -> Any:
    """Fetch the raw Ashby job-board payload for one board name."""
    url = API_URL.format(board_token=board_token)
    return get_with_retries(
        url,
        client=client,
        timeout=timeout,
        delay_seconds=delay_seconds,
        company=company,
        source=SOURCE,
    )


def count_jobs(payload: Any) -> int:
    if isinstance(payload, dict) and isinstance(payload.get("jobs"), list):
        return len(payload["jobs"])
    if isinstance(payload, list):
        return len(payload)
    return 0


def extract_company(
    *,
    company_name: str,
    board_token: str,
    client: httpx.Client | None = None,
    run_date: date | None = None,
    raw_root: Path = DEFAULT_RAW_ROOT,
    delay_seconds: float = 0.5,
    timeout: float = 30.0,
) -> Path:
    """Fetch Ashby jobs for one company and save raw JSON."""
    payload = fetch_jobs(
        board_token,
        company=company_name,
        client=client,
        delay_seconds=delay_seconds,
        timeout=timeout,
    )
    path = raw_output_path(
        source=SOURCE,
        company_name=company_name,
        run_date=run_date,
        raw_root=raw_root,
    )
    save_raw_json(path, payload)
    n = count_jobs(payload)
    logger.info("extract | %s | %s | %d jobs fetched", SOURCE, company_name.lower(), n)
    return path
