import json
import os
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(_HERE, "..", "src"))

from serpcheap import SerpCheap, SerpCheapError  # noqa: E402

PORT = 8790
BASE_URL = f"http://127.0.0.1:{PORT}"
MOCK = os.path.join(_ROOT, "contract", "mockserver", "server.mjs")
FIXTURES = os.path.join(_ROOT, "contract", "fixtures", "cases.json")

_proc = None


def _wait_healthy(timeout_s=10):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{BASE_URL}/healthz", timeout=1) as r:
                if json.loads(r.read()).get("ok"):
                    return True
        except (urllib.error.URLError, OSError):
            time.sleep(0.1)
    return False


def setUpModule():
    global _proc
    _proc = subprocess.Popen(
        ["node", MOCK, str(PORT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if not _wait_healthy():
        _proc.terminate()
        raise RuntimeError("mock server did not become healthy")


def tearDownModule():
    if _proc is not None:
        _proc.terminate()
        try:
            _proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _proc.kill()


class TestParity(unittest.TestCase):
    def _client(self):
        return SerpCheap("test-key", base_url=BASE_URL, max_retries=2, timeout_ms=5000)

    def test_missing_api_key_raises_synchronously(self):
        with self.assertRaises(SerpCheapError) as ctx:
            SerpCheap("")
        self.assertEqual(ctx.exception.code, "missing_api_key")

    def test_cases(self):
        with open(FIXTURES) as f:
            fx = json.load(f)
        client = self._client()
        for case in fx["cases"]:
            with self.subTest(case=case["name"]):
                if "expectError" in case:
                    with self.assertRaises(SerpCheapError) as ctx:
                        client.search(q=case["q"])
                    self.assertEqual(ctx.exception.code, case["expectError"])
                    if "retryAfterMs" in case:
                        self.assertEqual(ctx.exception.retry_after_ms, case["retryAfterMs"])
                    print(f"  [ok] {case['name']} -> {ctx.exception.code}")
                else:
                    res = client.search(q=case["q"])
                    expect = case.get("expect", {})
                    if "organic" in expect:
                        self.assertEqual(len(res.organic), expect["organic"])
                    if expect.get("kg"):
                        self.assertIsNotNone(res.knowledge_graph)
                    if "ads" in expect:
                        self.assertEqual(len(res.ads or []), expect["ads"])
                    if "cached" in expect:
                        self.assertIsNotNone(res.stats)
                        self.assertEqual(res.stats.cached, expect["cached"])
                    print(f"  [ok] {case['name']} -> {len(res.organic)} organic")


if __name__ == "__main__":
    unittest.main(verbosity=2)
