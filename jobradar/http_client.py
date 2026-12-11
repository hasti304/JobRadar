"""HTTP helpers with retries, exponential backoff, and request delays."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_DELAY_SECONDS = 0.5
RETRY_BACKOFF_SECONDS = (2.0, 4.0, 8.0)
RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class ExtractHTTPError(RuntimeError):
    """Raised when a company board fetch fails after retries."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def get_with_retries(
    url: str,
    *,
    client: httpx.Client | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    delay_seconds: float = DEFAULT_DELAY_SECONDS,
    company: str = "",
    source: str = "",
) -> Any:
    """GET JSON with up to 3 retries on network/transient errors (2s, 4s, 8s).

    Delays briefly before each attempt to be polite to public ATS APIs.
    Non-retryable HTTP errors (e.g. 404) fail immediately after logging.
    """
    owns_client = client is None
    http = client or httpx.Client(timeout=timeout, follow_redirects=True)
    last_error: Exception | None = None

    try:
        for attempt, backoff in enumerate((*RETRY_BACKOFF_SECONDS, None), start=1):
            if delay_seconds > 0:
                time.sleep(delay_seconds)

            try:
                response = http.get(url)
            except httpx.HTTPError as exc:
                last_error = ExtractHTTPError(
                    f"{source} | {company} | network error on attempt {attempt}: {exc}"
                )
                logger.warning("%s", last_error)
                if backoff is None:
                    break
                time.sleep(backoff)
                continue

            if response.status_code == 200:
                return response.json()

            if response.status_code in RETRYABLE_STATUS and backoff is not None:
                last_error = ExtractHTTPError(
                    f"{source} | {company} | HTTP {response.status_code} on attempt {attempt}",
                    status_code=response.status_code,
                )
                logger.warning("%s; retrying in %.0fs", last_error, backoff)
                time.sleep(backoff)
                continue

            raise ExtractHTTPError(
                f"{source} | {company} | HTTP {response.status_code} for {url}",
                status_code=response.status_code,
            )

        assert last_error is not None
        raise last_error
    finally:
        if owns_client:
            http.close()
