import time
import unittest

from _harness import Server, json_body, ok_responder

from serpcheap import SerpCheap, SerpCheapError

_OK = {"organic": []}


def _err(status, body):
    return status, json_body(body), None


class TestRetry(unittest.TestCase):
    def test_retryable_then_success(self):
        state = {"n": 0}

        def responder(rec, raw):
            state["n"] += 1
            if state["n"] == 1:
                return _err(503, {"error": "service_temporarily_unavailable", "retry_after_ms": 1})
            return 200, json_body(_OK), None

        with Server(responder) as srv:
            res = SerpCheap("k", base_url=srv.base_url, max_retries=2).search("x")
        self.assertEqual(res.organic, [])
        self.assertEqual(srv.recorder.hits, 2)

    def test_exhausts_max_retries(self):
        def responder(rec, raw):
            return _err(503, {"error": "service_temporarily_unavailable", "retry_after_ms": 1})

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url, max_retries=2).search("x")
        self.assertEqual(ctx.exception.code, "service_temporarily_unavailable")
        self.assertEqual(srv.recorder.hits, 3)

    def test_does_not_retry_400(self):
        def responder(rec, raw):
            return _err(400, {"error": "invalid_request"})

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError):
                SerpCheap("k", base_url=srv.base_url, max_retries=3).search("x")
        self.assertEqual(srv.recorder.hits, 1)

    def test_does_not_retry_401(self):
        def responder(rec, raw):
            return _err(401, {"error": "unknown_api_key"})

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError):
                SerpCheap("k", base_url=srv.base_url, max_retries=3).search("x")
        self.assertEqual(srv.recorder.hits, 1)

    def test_does_not_retry_402(self):
        def responder(rec, raw):
            return _err(402, {"error": "insufficient_credits"})

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError):
                SerpCheap("k", base_url=srv.base_url, max_retries=3).search("x")
        self.assertEqual(srv.recorder.hits, 1)

    def test_does_not_retry_403(self):
        def responder(rec, raw):
            return _err(403, {"error": "account_blocked"})

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError):
                SerpCheap("k", base_url=srv.base_url, max_retries=3).search("x")
        self.assertEqual(srv.recorder.hits, 1)

    def test_retry_after_ms_honored(self):
        state = {"n": 0}

        def responder(rec, raw):
            state["n"] += 1
            if state["n"] == 1:
                return _err(429, {"error": "rate_limited", "retry_after_ms": 1})
            return 200, json_body(_OK), None

        with Server(responder) as srv:
            start = time.monotonic()
            SerpCheap("k", base_url=srv.base_url, max_retries=1).search("x")
            elapsed = time.monotonic() - start
        self.assertEqual(srv.recorder.hits, 2)
        self.assertLess(elapsed, 1.0)

    def test_max_retries_zero(self):
        def responder(rec, raw):
            return _err(503, {"error": "service_temporarily_unavailable", "retry_after_ms": 1})

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError):
                SerpCheap("k", base_url=srv.base_url, max_retries=0).search("x")
        self.assertEqual(srv.recorder.hits, 1)

    def test_backoff_default_when_no_retry_after(self):
        state = {"n": 0}

        def responder(rec, raw):
            state["n"] += 1
            if state["n"] == 1:
                return _err(503, {"error": "service_temporarily_unavailable"})
            return 200, json_body(_OK), None

        with Server(responder) as srv:
            client = SerpCheap("k", base_url=srv.base_url, max_retries=1)
            client.search("x")
        self.assertEqual(srv.recorder.hits, 2)


class TestTimeoutAndNetwork(unittest.TestCase):
    def test_timeout(self):
        def responder(rec, raw):
            time.sleep(1.0)
            return 200, json_body(_OK), None

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url, timeout_ms=200, max_retries=0).search("x")
        self.assertEqual(ctx.exception.code, "client_timeout")

    def test_network_error_refused_port(self):
        secret = "SUPER-SECRET-KEY-123"
        client = SerpCheap(secret, base_url="http://127.0.0.1:1", max_retries=0)
        with self.assertRaises(SerpCheapError) as ctx:
            client.search("x")
        self.assertEqual(ctx.exception.code, "network_error")
        self.assertNotIn(secret, str(ctx.exception))

    def test_http_error_non_json_body(self):
        def responder(rec, raw):
            return 503, "<html>oops</html>", None

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url, max_retries=0).search("x")
        self.assertEqual(ctx.exception.code, "service_temporarily_unavailable")

    def test_urlerror_timeout_reason_maps_to_client_timeout(self):
        import socket
        import urllib.error
        from unittest import mock

        client = SerpCheap("k", base_url="http://127.0.0.1:9", max_retries=0)
        err = urllib.error.URLError(socket.timeout("timed out"))
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(SerpCheapError) as ctx:
                client.search("x")
        self.assertEqual(ctx.exception.code, "client_timeout")


if __name__ == "__main__":
    unittest.main(verbosity=2)
