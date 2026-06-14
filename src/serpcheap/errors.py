from __future__ import annotations

from typing import Any, Optional

RETRYABLE = frozenset(
    {
        "rate_limited",
        "too_many_concurrent_requests",
        "service_temporarily_unavailable",
        "result_timeout",
        "client_timeout",
        "network_error",
    }
)


class SerpCheapError(Exception):
    """Typed error mirroring the serp.cheap API error taxonomy."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status: Optional[int] = None,
        retry_after_ms: Optional[int] = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.retry_after_ms = retry_after_ms
        self.details = details

    @property
    def retryable(self) -> bool:
        return self.code in RETRYABLE

    def __repr__(self) -> str:
        return f"SerpCheapError(code={self.code!r}, status={self.status!r})"


def _rec(v: Any) -> dict:
    return v if isinstance(v, dict) else {}


def map_api_error(status: int, body: Any) -> SerpCheapError:
    """Map a non-2xx /v1/search response (status + parsed body) to a typed error."""
    b = _rec(body)
    api_code = b.get("error") if isinstance(b.get("error"), str) else ""
    msg = b.get("message") if isinstance(b.get("message"), str) else ""

    if api_code == "invalid_request":
        return SerpCheapError(
            "invalid_request",
            msg or "The request parameters were rejected.",
            status=status,
            details=b.get("details"),
        )
    if api_code == "missing_api_key":
        return SerpCheapError("missing_api_key", msg or "No API key was sent.", status=status)
    if api_code == "unknown_api_key":
        return SerpCheapError("unknown_api_key", "The API key is not recognized.", status=status)
    if api_code == "inactive_api_key":
        return SerpCheapError("inactive_api_key", "The API key is inactive.", status=status)
    if api_code == "account_blocked":
        return SerpCheapError("account_blocked", msg or "This account is blocked.", status=status)
    if api_code == "insufficient_credits":
        required = b.get("required") if isinstance(b.get("required"), (int, float)) else None
        balance = b.get("balance") if isinstance(b.get("balance"), (int, float)) else None
        detail = (
            f" (needs {required}, balance {balance})"
            if required is not None and balance is not None
            else ""
        )
        return SerpCheapError("insufficient_credits", f"Not enough credits{detail}.", status=status)
    if api_code == "rate_limited":
        retry_after_ms = (
            int(b["retry_after_ms"]) if isinstance(b.get("retry_after_ms"), (int, float)) else None
        )
        suffix = f"; retry in {retry_after_ms} ms" if retry_after_ms else ""
        return SerpCheapError(
            "rate_limited",
            f"Rate limit exceeded{suffix}.",
            status=status,
            retry_after_ms=retry_after_ms,
        )
    if api_code == "request_in_progress":
        return SerpCheapError("request_in_progress", "An identical request is in flight.", status=status)
    if api_code == "too_many_concurrent_requests":
        return SerpCheapError(
            "too_many_concurrent_requests", msg or "Too many concurrent requests.", status=status
        )
    if api_code == "service_temporarily_unavailable":
        return SerpCheapError(
            "service_temporarily_unavailable", msg or "Temporarily unavailable.", status=status
        )
    if api_code == "result_timeout":
        return SerpCheapError("result_timeout", msg or "The search timed out.", status=status)

    if status == 401:
        return SerpCheapError("unknown_api_key", msg or "Authentication failed.", status=status)
    if status == 403:
        return SerpCheapError("account_blocked", msg or "Access denied.", status=status)
    if status == 429:
        return SerpCheapError("rate_limited", "Rate limit exceeded.", status=status)
    if status >= 500:
        return SerpCheapError(
            "service_temporarily_unavailable", f"HTTP {status}.", status=status
        )
    return SerpCheapError("internal", msg or f"serp.cheap API returned HTTP {status}.", status=status)
