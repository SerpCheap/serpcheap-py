import unittest

import _harness  # noqa: F401  (puts src on sys.path)

from serpcheap.errors import RETRYABLE, SerpCheapError, map_api_error


class TestMapApiErrorByCode(unittest.TestCase):
    def test_invalid_request(self):
        e = map_api_error(400, {"error": "invalid_request", "message": "bad", "details": {"q": "required"}})
        self.assertEqual(e.code, "invalid_request")
        self.assertEqual(e.details, {"q": "required"})
        self.assertIn("bad", str(e))

    def test_invalid_request_default_message(self):
        e = map_api_error(400, {"error": "invalid_request"})
        self.assertEqual(e.code, "invalid_request")
        self.assertIn("rejected", str(e))

    def test_missing_api_key(self):
        self.assertEqual(map_api_error(401, {"error": "missing_api_key"}).code, "missing_api_key")

    def test_missing_api_key_custom_message(self):
        e = map_api_error(401, {"error": "missing_api_key", "message": "nope"})
        self.assertIn("nope", str(e))

    def test_unknown_api_key(self):
        self.assertEqual(map_api_error(401, {"error": "unknown_api_key"}).code, "unknown_api_key")

    def test_inactive_api_key(self):
        self.assertEqual(map_api_error(401, {"error": "inactive_api_key"}).code, "inactive_api_key")

    def test_account_blocked(self):
        self.assertEqual(map_api_error(403, {"error": "account_blocked"}).code, "account_blocked")

    def test_account_blocked_custom_message(self):
        e = map_api_error(403, {"error": "account_blocked", "message": "banned"})
        self.assertIn("banned", str(e))

    def test_insufficient_credits_with_amounts(self):
        e = map_api_error(402, {"error": "insufficient_credits", "required": 6, "balance": 2})
        self.assertEqual(e.code, "insufficient_credits")
        self.assertIn("6", str(e))
        self.assertIn("2", str(e))

    def test_insufficient_credits_without_amounts(self):
        e = map_api_error(402, {"error": "insufficient_credits"})
        self.assertEqual(e.code, "insufficient_credits")
        self.assertNotIn("needs", str(e))

    def test_rate_limited_with_retry_after(self):
        e = map_api_error(429, {"error": "rate_limited", "retry_after_ms": 1200})
        self.assertEqual(e.code, "rate_limited")
        self.assertEqual(e.retry_after_ms, 1200)
        self.assertIn("1200", str(e))

    def test_rate_limited_without_retry_after(self):
        e = map_api_error(429, {"error": "rate_limited"})
        self.assertEqual(e.code, "rate_limited")
        self.assertIsNone(e.retry_after_ms)

    def test_request_in_progress(self):
        self.assertEqual(map_api_error(409, {"error": "request_in_progress"}).code, "request_in_progress")

    def test_too_many_concurrent_requests(self):
        self.assertEqual(
            map_api_error(429, {"error": "too_many_concurrent_requests"}).code,
            "too_many_concurrent_requests",
        )

    def test_service_temporarily_unavailable(self):
        self.assertEqual(
            map_api_error(503, {"error": "service_temporarily_unavailable"}).code,
            "service_temporarily_unavailable",
        )

    def test_result_timeout(self):
        self.assertEqual(map_api_error(504, {"error": "result_timeout"}).code, "result_timeout")


class TestMapApiErrorByStatus(unittest.TestCase):
    def test_401_fallback(self):
        self.assertEqual(map_api_error(401, {}).code, "unknown_api_key")

    def test_403_fallback(self):
        self.assertEqual(map_api_error(403, {}).code, "account_blocked")

    def test_429_fallback(self):
        self.assertEqual(map_api_error(429, {}).code, "rate_limited")

    def test_500_fallback(self):
        self.assertEqual(map_api_error(500, {}).code, "service_temporarily_unavailable")

    def test_502_fallback(self):
        self.assertEqual(map_api_error(502, {}).code, "service_temporarily_unavailable")

    def test_503_fallback(self):
        self.assertEqual(map_api_error(503, {}).code, "service_temporarily_unavailable")

    def test_400_fallback_internal(self):
        self.assertEqual(map_api_error(400, {}).code, "internal")

    def test_418_fallback_internal(self):
        self.assertEqual(map_api_error(418, {}).code, "internal")

    def test_non_dict_body(self):
        self.assertEqual(map_api_error(401, None).code, "unknown_api_key")
        self.assertEqual(map_api_error(400, "boom").code, "internal")
        self.assertEqual(map_api_error(400, [1]).code, "internal")

    def test_empty_body_internal_message(self):
        e = map_api_error(400, {})
        self.assertIn("400", str(e))

    def test_unknown_code_falls_through_to_status(self):
        self.assertEqual(map_api_error(500, {"error": "weird_code"}).code, "service_temporarily_unavailable")

    def test_non_string_error_field(self):
        self.assertEqual(map_api_error(401, {"error": 123}).code, "unknown_api_key")


class TestRetryableProperty(unittest.TestCase):
    ALL_CODES = [
        "invalid_request",
        "missing_api_key",
        "unknown_api_key",
        "inactive_api_key",
        "account_blocked",
        "insufficient_credits",
        "rate_limited",
        "request_in_progress",
        "too_many_concurrent_requests",
        "service_temporarily_unavailable",
        "result_timeout",
        "client_timeout",
        "network_error",
        "invalid_response",
        "internal",
    ]
    EXPECTED_RETRYABLE = {
        "rate_limited",
        "too_many_concurrent_requests",
        "service_temporarily_unavailable",
        "result_timeout",
        "client_timeout",
        "network_error",
    }

    def test_each_code(self):
        for code in self.ALL_CODES:
            err = SerpCheapError(code, "m")
            self.assertEqual(err.retryable, code in self.EXPECTED_RETRYABLE, code)

    def test_retryable_set_matches(self):
        self.assertEqual(set(RETRYABLE), self.EXPECTED_RETRYABLE)


class TestErrorRepr(unittest.TestCase):
    def test_repr(self):
        e = SerpCheapError("rate_limited", "m", status=429)
        self.assertIn("rate_limited", repr(e))
        self.assertIn("429", repr(e))


if __name__ == "__main__":
    unittest.main(verbosity=2)
