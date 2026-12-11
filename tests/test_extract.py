"""Extract tests use saved fixtures — no network calls."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest
import yaml

from jobradar.extract import ashby, greenhouse, lever
from jobradar.extract.paths import raw_output_path, slugify_company
from jobradar.extract.runner import run_extract
from jobradar.http_client import ExtractHTTPError, get_with_retries


def test_slugify_company() -> None:
    assert slugify_company("ActiveCampaign") == "activecampaign"
    assert slugify_company("  Foo Bar  ") == "foo_bar"


def test_raw_output_path(tmp_path: Path) -> None:
    path = raw_output_path(
        source="greenhouse",
        company_name="Stripe",
        run_date=date(2026, 12, 11),
        raw_root=tmp_path,
    )
    assert path == tmp_path / "2026-12-11" / "greenhouse_stripe.json"


def test_greenhouse_extract_saves_fixture(
    tmp_path: Path, greenhouse_sample: dict, httpx_mock_transport
) -> None:
    transport = httpx_mock_transport(
        {
            "https://boards-api.greenhouse.io/v1/boards/discord/jobs": greenhouse_sample,
        }
    )
    with httpx.Client(transport=transport) as client:
        path = greenhouse.extract_company(
            company_name="Discord",
            board_token="discord",
            client=client,
            run_date=date(2026, 12, 11),
            raw_root=tmp_path,
            delay_seconds=0,
        )
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert path.name == "greenhouse_discord.json"
    assert greenhouse.count_jobs(saved) == greenhouse.count_jobs(greenhouse_sample)


def test_lever_extract_saves_fixture(tmp_path: Path, lever_sample: list, httpx_mock_transport) -> None:
    transport = httpx_mock_transport(
        {
            "https://api.lever.co/v0/postings/wealthfront?mode=json": lever_sample,
        }
    )
    with httpx.Client(transport=transport) as client:
        path = lever.extract_company(
            company_name="Wealthfront",
            board_token="wealthfront",
            client=client,
            run_date=date(2026, 12, 11),
            raw_root=tmp_path,
            delay_seconds=0,
        )
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert path.name == "lever_wealthfront.json"
    assert lever.count_jobs(saved) == 2


def test_ashby_extract_saves_fixture(tmp_path: Path, ashby_sample: dict, httpx_mock_transport) -> None:
    transport = httpx_mock_transport(
        {
            "https://api.ashbyhq.com/posting-api/job-board/linear": ashby_sample,
        }
    )
    with httpx.Client(transport=transport) as client:
        path = ashby.extract_company(
            company_name="Linear",
            board_token="linear",
            client=client,
            run_date=date(2026, 12, 11),
            raw_root=tmp_path,
            delay_seconds=0,
        )
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert path.name == "ashby_linear.json"
    assert ashby.count_jobs(saved) == 2


def test_run_extract_all_three_sources(
    tmp_path: Path,
    greenhouse_sample: dict,
    lever_sample: list,
    ashby_sample: dict,
    httpx_mock_transport,
) -> None:
    companies = {
        "companies": [
            {"name": "Discord", "ats": "greenhouse", "board_token": "discord"},
            {"name": "Wealthfront", "ats": "lever", "board_token": "wealthfront"},
            {"name": "Linear", "ats": "ashby", "board_token": "linear"},
            {"name": "GoneCo", "ats": "greenhouse", "board_token": "does-not-exist"},
        ]
    }
    companies_path = tmp_path / "companies.yaml"
    companies_path.write_text(yaml.safe_dump(companies), encoding="utf-8")
    raw_root = tmp_path / "raw"

    transport = httpx_mock_transport(
        {
            "https://boards-api.greenhouse.io/v1/boards/discord/jobs": greenhouse_sample,
            "https://api.lever.co/v0/postings/wealthfront?mode=json": lever_sample,
            "https://api.ashbyhq.com/posting-api/job-board/linear": ashby_sample,
            "https://boards-api.greenhouse.io/v1/boards/does-not-exist/jobs": httpx.Response(
                404, json={"error": "not found"}
            ),
        }
    )
    with httpx.Client(transport=transport) as client:
        summary = run_extract(
            companies_path=companies_path,
            raw_root=raw_root,
            run_date=date(2026, 12, 11),
            delay_seconds=0,
            client=client,
        )

    assert len(summary.succeeded) == 3
    assert len(summary.failed) == 1
    assert summary.failed[0].name == "GoneCo"
    assert {"greenhouse", "lever", "ashby"} == summary.sources_seen
    assert (raw_root / "2026-12-11" / "greenhouse_discord.json").exists()
    assert (raw_root / "2026-12-11" / "lever_wealthfront.json").exists()
    assert (raw_root / "2026-12-11" / "ashby_linear.json").exists()


def test_retries_then_succeeds(httpx_mock_transport) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, json={"error": "busy"})
        return httpx.Response(200, json={"jobs": [{"id": 1}]})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        payload = get_with_retries(
            "https://example.test/jobs",
            client=client,
            delay_seconds=0,
            company="demo",
            source="test",
        )
    assert payload == {"jobs": [{"id": 1}]}
    assert calls["n"] == 3


def test_non_retryable_404(httpx_mock_transport) -> None:
    transport = httpx_mock_transport(
        {"https://example.test/missing": httpx.Response(404, json={"error": "missing"})}
    )
    with httpx.Client(transport=transport) as client:
        with pytest.raises(ExtractHTTPError) as excinfo:
            get_with_retries(
                "https://example.test/missing",
                client=client,
                delay_seconds=0,
                company="demo",
                source="test",
            )
    assert excinfo.value.status_code == 404


@pytest.fixture
def httpx_mock_transport():
    """Build a MockTransport from a URL → JSON-or-Response map."""

    def factory(mapping: dict):
        def handler(request: httpx.Request) -> httpx.Response:
            key = str(request.url)
            if key not in mapping:
                return httpx.Response(404, json={"error": f"unexpected url {key}"})
            value = mapping[key]
            if isinstance(value, httpx.Response):
                return value
            return httpx.Response(200, json=value)

        return httpx.MockTransport(handler)

    return factory
