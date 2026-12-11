"""Pipeline orchestrator.

Week 1: extract only. Later weeks add validate → transform → dedupe → load → report.
"""

from __future__ import annotations

import argparse
import logging

from jobradar.extract.runner import run_extract
from jobradar.logging_setup import setup_logging

logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    parser = argparse.ArgumentParser(description="Run the JobRadar pipeline.")
    parser.add_argument(
        "--steps",
        default="extract",
        help="Comma-separated steps to run (Week 1 supports: extract)",
    )
    args = parser.parse_args(argv)
    steps = [s.strip().lower() for s in args.steps.split(",") if s.strip()]

    for step in steps:
        if step == "extract":
            summary = run_extract()
            required = {"greenhouse", "lever", "ashby"}
            if not required.issubset(summary.sources_seen):
                logger.error(
                    "run | extract incomplete; missing %s",
                    sorted(required - summary.sources_seen),
                )
                return 1
            continue
        logger.error("run | step '%s' is not implemented yet (Week 1 is extract-only)", step)
        return 1

    logger.info("run | finished steps=%s", steps)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
