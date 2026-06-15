from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from typing import Iterator, Optional

from .errors import SerpCheapError, map_api_error
from .types import RankResponse, ScrapeOptions, ScrapeResponse, SearchResponse
from .version import VERSION

_DEFAULT_BASE_URL = "https://api.serp.cheap"
_DEFAULT_TIMEOUT_MS = 15000
_DEFAULT_MAX_RETRIES = 2


class SerpCheap:
    """Official serp.cheap SERP API client: search(), scrape(), rank()."""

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
        return self._retrying(lambda: self._once(q=q, gl=gl, hl=hl, tbs=tbs, page=page, scrape=scrape))

    def scrape(
        self,
        url: str,
        *,
        render_js: bool = False,
        screenshot: bool = False,
        wait_for: Optional[str] = None,
        wait_ms: Optional[int] = None,
        screenshot_width: Optional[int] = None,
        screenshot_height: Optional[int] = None,
    ) -> ScrapeResponse:
        """Fetch and extract a single page. Retries transient errors with backoff."""
        payload: dict = {"url": url, "render_js": render_js, "screenshot": screenshot}
        if wait_for is not None:
            payload["wait_for"] = wait_for
        if wait_ms is not None:
            payload["wait_ms"] = wait_ms
        if screenshot_width is not None:
            payload["screenshot_width"] = screenshot_width
        if screenshot_height is not None:
            payload["screenshot_height"] = screenshot_height
        return self._retrying(
            lambda: self._post(
                "/v1/scrape",
                payload,
                lambda b: isinstance(b.get("url"), str),
                ScrapeResponse.from_dict,
            )
        )

    def rank(
        self,
        url: str,
        q: str,
        *,
        gl: str = "us",
        hl: Optional[str] = None,
        tbs: Optional[str] = None,
        pages: int = 1,
        match_type: str = "domain",
    ) -> RankResponse:
        """Find where a url/domain ranks for a keyword. Retries transient errors with backoff."""
        payload: dict = {"url": url, "q": q, "gl": gl, "pages": pages, "match_type": match_type}
        if hl:
            payload["hl"] = hl
        if tbs:
            payload["tbs"] = tbs
        return self._retrying(
            lambda: self._post(
                "/v1/rank",
                payload,
                lambda b: isinstance(b.get("matches"), list),
                RankResponse.from_dict,
            )
        )

    def _retrying(self, call):
        attempt = 0
        while True:
            try:
                return call()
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
        return self._post(
            "/v1/search",
            payload,
            lambda b: isinstance(b.get("organic"), list),
            SearchResponse.from_dict,
        )

    def _post(self, path, payload, valid, parse):
        req = urllib.request.Request(
            f"{self.base_url}{path}",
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

        if not isinstance(body, dict) or not valid(body):
            raise SerpCheapError(
                "invalid_response",
                "The API response did not match the expected shape.",
                status=status,
            )
        return parse(body)
