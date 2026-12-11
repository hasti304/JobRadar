"""Shared pytest fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture
def greenhouse_sample(fixtures_dir: Path) -> dict:
    return json.loads((fixtures_dir / "greenhouse_sample.json").read_text(encoding="utf-8"))


@pytest.fixture
def lever_sample(fixtures_dir: Path) -> list:
    return json.loads((fixtures_dir / "lever_sample.json").read_text(encoding="utf-8"))


@pytest.fixture
def ashby_sample(fixtures_dir: Path) -> dict:
    return json.loads((fixtures_dir / "ashby_sample.json").read_text(encoding="utf-8"))
