"""CLI: python -m jobradar.extract"""

from __future__ import annotations

import argparse
import logging
from datetime import date
from pathlib import Path

from jobradar.extract.paths import DEFAULT_COMPANIES_PATH, DEFAULT_RAW_ROOT
from jobradar.extract.runner import run_extract
from jobradar.logging_setup import setup_logging

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch raw job postings from Greenhouse, Lever, and Ashby.",
    )
    parser.add_argument(
        "--companies",
        type=Path,
        default=DEFAULT_COMPANIES_PATH,
        help="Path to companies.yaml",
    )
    parser.add_argument(
        "--raw-root",
        type=Path,
        default=DEFAULT_RAW_ROOT,
        help="Directory for data/raw/<date>/… files",
    )
    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        default=None,
        help="Run date YYYY-MM-DD (default: today)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=None,
        help="Seconds to wait before each request (default: env or 0.5)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    args = build_parser().parse_args(argv)
    summary = run_extract(
        companies_path=args.companies,
        raw_root=args.raw_root,
        run_date=args.date,
        delay_seconds=args.delay,
    )

    logger.info(
        "extract | summary | ok=%d failed=%d jobs=%d sources=%s",
        len(summary.succeeded),
        len(summary.failed),
        summary.total_jobs,
        sorted(summary.sources_seen),
    )
    for item in summary.failed:
        logger.error("extract | fail | %s | %s | %s", item.ats, item.name.lower(), item.error)

    # Week 1 done when at least one success from each of the 3 sources
    required = {"greenhouse", "lever", "ashby"}
    if not required.issubset(summary.sources_seen):
        missing = sorted(required - summary.sources_seen)
        logger.error("extract | missing sources: %s", missing)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
