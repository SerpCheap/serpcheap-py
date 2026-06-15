from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from typing import Iterator, Optional

from .errors import SerpCheapError, map_api_error
from .types import ScrapeOptions, SearchResponse
from .version import VERSION

_DEFAULT_BASE_URL = "https://api.serp.cheap"
_DEFAULT_TIMEOUT_MS = 15000
_DEFAULT_MAX_RETRIES = 2


class SerpCheap:
    """Official serp.cheap SERP API client. One method: search()."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = _DEFAULT_BASE_URL,
        timeout_ms: int = _DEFAULT_TIMEOUT_MS,
        max_retries: int = _DEFAULT_MAX_RETRIES,
    ) -> None:
        if not api_key:
            raise SerpCheapError(
                "missing_api_key",
                "An API key is required. Get one at https://app.serp.cheap.",
            )
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout_ms = timeout_ms
        self.max_retries = max_retries

    def search(
        self,
        q: str,
        *,
        gl: str = "us",
        hl: Optional[str] = None,
        tbs: Optional[str] = None,
        page: int = 1,
        scrape: Optional[ScrapeOptions] = None,
    ) -> SearchResponse:
        """Run a Google search. Retries transient errors (429/503/timeout) with backoff."""
        attempt = 0
        while True:
            try:
                return self._once(q=q, gl=gl, hl=hl, tbs=tbs, page=page, scrape=scrape)
            except SerpCheapError as e:
                if not e.retryable or attempt >= self.max_retries:
                    raise
                wait = e.retry_after_ms if e.retry_after_ms is not None else min(2000, 200 * 2**attempt)
                time.sleep(wait / 1000)
                attempt += 1

    def search_pages(
        self,
        q: str,
        *,
        gl: str = "us",
        hl: Optional[str] = None,
        tbs: Optional[str] = None,
        from_: int = 1,
        to: int = 10,
        scrape: Optional[ScrapeOptions] = None,
    ) -> Iterator[SearchResponse]:
        """Lazily fetch pages [from_..to] (inclusive). Stops on the first empty page."""
        for page in range(from_, to + 1):
            res = self.search(q, gl=gl, hl=hl, tbs=tbs, page=page, scrape=scrape)
            yield res
            if len(res.organic) == 0:
                return

    def _once(
        self,
        *,
        q: str,
        gl: str,
        hl: Optional[str],
        tbs: Optional[str],
        page: int,
        scrape: Optional[ScrapeOptions],
    ) -> SearchResponse:
        payload = {"q": q, "gl": gl, "page": page}
        if hl:
            payload["hl"] = hl
        if tbs:
            payload["tbs"] = tbs
        if scrape is not None:
            payload["scrape"] = scrape.to_dict()

        req = urllib.request.Request(
            f"{self.base_url}/v1/search",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "content-type": "application/json",
                "x-api-key": self.api_key,
                "user-agent": f"serpcheap-python/{VERSION}",
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_ms / 1000) as resp:
                raw = resp.read()
                status = resp.status
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                body = json.loads(raw)
            except Exception:
                body = {}
            raise map_api_error(e.code, body) from None
        except (socket.timeout, TimeoutError):
            raise SerpCheapError(
                "client_timeout", f"No response within {self.timeout_ms} ms."
            ) from None
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                raise SerpCheapError(
                    "client_timeout", f"No response within {self.timeout_ms} ms."
                ) from None
            redacted = str(e.reason).replace(self.api_key, "[redacted]")
            raise SerpCheapError(
                "network_error", f"Could not reach {self.base_url}: {redacted}"
            ) from None

        try:
            body = json.loads(raw)
        except Exception:
            raise SerpCheapError(
                "invalid_response", "The API returned a non-JSON body.", status=status
            ) from None

        if not isinstance(body, dict) or not isinstance(body.get("organic"), list):
            raise SerpCheapError(
                "invalid_response",
                "The API response did not match the expected shape.",
                status=status,
            )
        return SearchResponse.from_dict(body)
