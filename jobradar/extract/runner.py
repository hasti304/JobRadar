"""Orchestrate extract across all companies in companies.yaml."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Callable

import httpx
import yaml

from jobradar.extract import ashby, greenhouse, lever
from jobradar.extract.paths import DEFAULT_COMPANIES_PATH, DEFAULT_RAW_ROOT
from jobradar.http_client import ExtractHTTPError

logger = logging.getLogger(__name__)

ExtractorFn = Callable[..., Path]

EXTRACTORS: dict[str, ExtractorFn] = {
    "greenhouse": greenhouse.extract_company,
    "lever": lever.extract_company,
    "ashby": ashby.extract_company,
}


@dataclass
class CompanyResult:
    name: str
    ats: str
    board_token: str
    ok: bool
    path: Path | None = None
    jobs: int = 0
    error: str | None = None


@dataclass
class ExtractSummary:
    run_date: date
    results: list[CompanyResult] = field(default_factory=list)

    @property
    def succeeded(self) -> list[CompanyResult]:
        return [r for r in self.results if r.ok]

    @property
    def failed(self) -> list[CompanyResult]:
        return [r for r in self.results if not r.ok]

    @property
    def sources_seen(self) -> set[str]:
        return {r.ats for r in self.succeeded}

    @property
    def total_jobs(self) -> int:
        return sum(r.jobs for r in self.succeeded)


def load_companies(path: Path = DEFAULT_COMPANIES_PATH) -> list[dict[str, Any]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    companies = data.get("companies") or []
    if not isinstance(companies, list):
        raise ValueError(f"Expected companies list in {path}")
    return companies


def _job_count(ats: str, payload_path: Path) -> int:
    import json

    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    if ats == "greenhouse":
        return greenhouse.count_jobs(payload)
    if ats == "lever":
        return lever.count_jobs(payload)
    if ats == "ashby":
        return ashby.count_jobs(payload)
    return 0


def run_extract(
    *,
    companies_path: Path = DEFAULT_COMPANIES_PATH,
    raw_root: Path = DEFAULT_RAW_ROOT,
    run_date: date | None = None,
    delay_seconds: float | None = None,
    timeout: float | None = None,
    client: httpx.Client | None = None,
) -> ExtractSummary:
    """Fetch every company board and save raw JSON. One company failure does not stop others."""
    day = run_date or date.today()
    if delay_seconds is None:
        delay = float(os.getenv("JOBRADAR_REQUEST_DELAY_SECONDS", "0.5"))
    else:
        delay = delay_seconds
    if timeout is None:
        timeout = float(os.getenv("JOBRADAR_REQUEST_TIMEOUT_SECONDS", "30"))

    companies = load_companies(companies_path)
    summary = ExtractSummary(run_date=day)
    owns_client = client is None
    http = client or httpx.Client(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "JobRadar/0.1 (+https://github.com/hasti304/JobRadar)"},
    )

    logger.info(
        "extract | start | %d companies | date=%s | raw_root=%s",
        len(companies),
        day.isoformat(),
        raw_root,
    )

    try:
        for company in companies:
            name = str(company.get("name", "")).strip()
            ats = str(company.get("ats", "")).strip().lower()
            board_token = str(company.get("board_token", "")).strip()
            result = CompanyResult(name=name, ats=ats, board_token=board_token, ok=False)

            if not name or not ats or not board_token:
                result.error = "missing name, ats, or board_token"
                logger.error("extract | %s | %s | %s", ats or "?", name or "?", result.error)
                summary.results.append(result)
                continue

            extractor = EXTRACTORS.get(ats)
            if extractor is None:
                result.error = f"unsupported ats '{ats}'"
                logger.error("extract | %s | %s | %s", ats, name.lower(), result.error)
                summary.results.append(result)
                continue

            try:
                path = extractor(
                    company_name=name,
                    board_token=board_token,
                    client=http,
                    run_date=day,
                    raw_root=raw_root,
                    delay_seconds=delay,
                    timeout=timeout,
                )
                result.ok = True
                result.path = path
                result.jobs = _job_count(ats, path)
            except ExtractHTTPError as exc:
                result.error = str(exc)
                logger.error("extract | %s | %s | failed: %s", ats, name.lower(), exc)
            except Exception as exc:  # noqa: BLE001 — isolate per-company failures
                result.error = f"{type(exc).__name__}: {exc}"
                logger.exception("extract | %s | %s | unexpected failure", ats, name.lower())

            summary.results.append(result)
    finally:
        if owns_client:
            http.close()

    logger.info(
        "extract | done | ok=%d failed=%d jobs=%d sources=%s",
        len(summary.succeeded),
        len(summary.failed),
        summary.total_jobs,
        ",".join(sorted(summary.sources_seen)) or "-",
    )
    return summary
