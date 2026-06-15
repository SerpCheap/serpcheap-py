import json
import os
import unittest

from _harness import Server, json_body, ok_responder

from serpcheap import ScrapeOptions, SerpCheap, SerpCheapError
from serpcheap.version import VERSION

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
FIXTURES = os.path.join(_ROOT, "contract", "fixtures", "cases.json")


def _golden():
    with open(FIXTURES) as f:
        return json.load(f)["golden"]


class TestRequestBuilding(unittest.TestCase):
    def _run(self, responder=None, **search_kw):
        responder = responder or ok_responder({"organic": []})
        with Server(responder) as srv:
            client = SerpCheap("my-key", base_url=srv.base_url)
            client.search("pizza", **search_kw)
            return srv.recorder

    def test_post_to_v1_search(self):
        rec = self._run()
        self.assertEqual(rec.method, "POST")
        self.assertEqual(rec.path, "/v1/search")

    def test_headers(self):
        rec = self._run()
        self.assertEqual(rec.headers["content-type"], "application/json")
        self.assertEqual(rec.headers["x-api-key"], "my-key")
        self.assertEqual(rec.headers["user-agent"], f"serpcheap-python/{VERSION}")
        self.assertTrue(VERSION)

    def test_body_has_query(self):
        rec = self._run()
        body = json.loads(rec.body)
        self.assertEqual(body["q"], "pizza")

    def test_gl_default(self):
        rec = self._run()
        self.assertEqual(json.loads(rec.body)["gl"], "us")

    def test_gl_passthrough(self):
        rec = self._run(gl="br")
        self.assertEqual(json.loads(rec.body)["gl"], "br")

    def test_page_default(self):
        rec = self._run()
        self.assertEqual(json.loads(rec.body)["page"], 1)

    def test_page_passthrough(self):
        rec = self._run(page=4)
        self.assertEqual(json.loads(rec.body)["page"], 4)

    def test_hl_tbs_omitted_by_default(self):
        rec = self._run()
        body = json.loads(rec.body)
        self.assertNotIn("hl", body)
        self.assertNotIn("tbs", body)

    def test_hl_tbs_included_when_set(self):
        rec = self._run(hl="en", tbs="qdr:d")
        body = json.loads(rec.body)
        self.assertEqual(body["hl"], "en")
        self.assertEqual(body["tbs"], "qdr:d")

    def test_scrape_omitted_by_default(self):
        rec = self._run()
        self.assertNotIn("scrape", json.loads(rec.body))

    def test_scrape_included_when_set(self):
        rec = self._run(
            scrape=ScrapeOptions(
                render_js=True,
                screenshot=True,
                top_n=3,
                wait_for="#main",
                wait_ms=500,
                screenshot_width=1280,
                screenshot_height=720,
            )
        )
        scrape = json.loads(rec.body)["scrape"]
        self.assertEqual(
            scrape,
            {
                "render_js": True,
                "screenshot": True,
                "top_n": 3,
                "wait_for": "#main",
                "wait_ms": 500,
                "screenshot_width": 1280,
                "screenshot_height": 720,
            },
        )

    def test_scrape_defaults_omit_optional_fields(self):
        rec = self._run(scrape=ScrapeOptions())
        scrape = json.loads(rec.body)["scrape"]
        self.assertEqual(scrape, {"render_js": False, "screenshot": False, "top_n": 5})
        self.assertNotIn("wait_for", scrape)
        self.assertNotIn("wait_ms", scrape)
        self.assertNotIn("screenshot_width", scrape)
        self.assertNotIn("screenshot_height", scrape)

    def test_trailing_slash_normalized(self):
        with Server(ok_responder({"organic": []})) as srv:
            client = SerpCheap("k", base_url=srv.base_url + "/")
            client.search("x")
            self.assertEqual(srv.recorder.path, "/v1/search")

    def test_custom_base_url_honored(self):
        with Server(ok_responder({"organic": []})) as srv:
            client = SerpCheap("k", base_url=srv.base_url)
            self.assertEqual(client.base_url, srv.base_url)
            client.search("x")
            self.assertEqual(srv.recorder.hits, 1)


class TestResponseParsing(unittest.TestCase):
    def test_full_golden(self):
        with Server(ok_responder(_golden())) as srv:
            res = SerpCheap("k", base_url=srv.base_url).search("best running shoes")

        self.assertEqual(len(res.organic), 3)
        self.assertEqual([o.position for o in res.organic], [1, 2, 3])
        self.assertEqual(res.organic[0].sitelinks[0].title, "Read more")
        self.assertEqual(res.organic[0].date, "May 13, 2026")

        self.assertIsNotNone(res.knowledge_graph)
        self.assertEqual(res.knowledge_graph.title, "Running shoe")
        self.assertEqual(res.knowledge_graph.description_source, "Wikipedia")
        self.assertEqual(res.knowledge_graph.attributes, {"Type": "Athletic shoe"})

        self.assertEqual(len(res.ads), 1)
        self.assertEqual(res.ads[0].block, "top")
        self.assertEqual(res.ads[0].displayed_link, "example.com/shop")

        self.assertEqual(res.people_also_ask, ["What is the #1 running shoe?", "Which brand is best?"])
        self.assertEqual(len(res.related_searches), 1)
        self.assertEqual(res.related_searches[0].query, "best running shoes men")

        self.assertEqual(res.stats.balance, 994)
        self.assertEqual(res.stats.cost, 6)
        self.assertFalse(res.stats.cached)

    def test_minimal(self):
        with Server(ok_responder({"organic": []})) as srv:
            res = SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertEqual(res.organic, [])
        self.assertIsNone(res.ads)
        self.assertIsNone(res.knowledge_graph)
        self.assertIsNone(res.people_also_ask)
        self.assertIsNone(res.related_searches)
        self.assertIsNone(res.stats)

    def test_camel_to_snake_mapping(self):
        body = {
            "search": "q",
            "page": 1,
            "organic": [],
            "ads": [{"position": 1, "title": "t", "link": "l", "block": "top", "displayedLink": "d.com"}],
            "knowledgeGraph": {"title": "T", "imageUrl": "i", "descriptionSource": "S", "descriptionLink": "L"},
            "relatedSearches": [{"query": "rq", "link": "rl"}],
        }
        with Server(ok_responder(body)) as srv:
            res = SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertEqual(res.knowledge_graph.image_url, "i")
        self.assertEqual(res.knowledge_graph.description_link, "L")
        self.assertEqual(res.ads[0].displayed_link, "d.com")
        self.assertEqual(res.related_searches[0].query, "rq")

    def test_organic_always_list_when_absent_value(self):
        with Server(ok_responder({"organic": []})) as srv:
            res = SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertIsInstance(res.organic, list)

    def test_organic_scrape_fields(self):
        body = {
            "organic": [
                {"position": 1, "title": "t", "link": "l", "snippet": "s", "content": "# Page", "screenshot_url": "https://shot/1.png"},
                {"position": 2, "title": "t2", "link": "l2", "snippet": "s2", "scrape_error": "timeout"},
            ]
        }
        with Server(ok_responder(body)) as srv:
            res = SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertEqual(res.organic[0].content, "# Page")
        self.assertEqual(res.organic[0].screenshot_url, "https://shot/1.png")
        self.assertIsNone(res.organic[0].scrape_error)
        self.assertIsNone(res.organic[1].content)
        self.assertEqual(res.organic[1].scrape_error, "timeout")

    def test_organic_without_scrape_fields(self):
        body = {"organic": [{"position": 1, "title": "t", "link": "l", "snippet": "s"}]}
        with Server(ok_responder(body)) as srv:
            res = SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertIsNone(res.organic[0].content)
        self.assertIsNone(res.organic[0].screenshot_url)
        self.assertIsNone(res.organic[0].scrape_error)

    def test_ad_without_optional_fields(self):
        body = {"organic": [], "ads": [{"position": 2, "title": "a", "link": "l", "block": "bottom"}]}
        with Server(ok_responder(body)) as srv:
            res = SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertIsNone(res.ads[0].displayed_link)
        self.assertIsNone(res.ads[0].snippet)
        self.assertIsNone(res.ads[0].sitelinks)


class TestInvalidResponse(unittest.TestCase):
    def test_non_json_body(self):
        def responder(rec, raw):
            return 200, "not json", None

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertEqual(ctx.exception.code, "invalid_response")

    def test_json_without_organic(self):
        with Server(ok_responder({"search": "x", "page": 1})) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertEqual(ctx.exception.code, "invalid_response")

    def test_json_array_body(self):
        def responder(rec, raw):
            return 200, json_body([1, 2, 3]), None

        with Server(responder) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url).search("x")
        self.assertEqual(ctx.exception.code, "invalid_response")


class TestSearchPages(unittest.TestCase):
    def test_yields_range(self):
        def responder(rec, raw):
            return 200, json_body({"organic": [{"position": 1, "title": "t", "link": "l", "snippet": "s"}]}), None

        with Server(responder) as srv:
            client = SerpCheap("k", base_url=srv.base_url)
            pages = list(client.search_pages("x", from_=2, to=4))
        self.assertEqual(len(pages), 3)
        self.assertEqual(srv.recorder.hits, 3)

    def test_stops_on_first_empty(self):
        state = {"n": 0}

        def responder(rec, raw):
            state["n"] += 1
            if state["n"] == 1:
                return 200, json_body({"organic": [{"position": 1, "title": "t", "link": "l", "snippet": "s"}]}), None
            return 200, json_body({"organic": []}), None

        with Server(responder) as srv:
            client = SerpCheap("k", base_url=srv.base_url)
            pages = list(client.search_pages("x", from_=1, to=10))
        self.assertEqual(len(pages), 2)
        self.assertEqual(srv.recorder.hits, 2)

    def test_respects_bounds_single_page(self):
        with Server(ok_responder({"organic": []})) as srv:
            client = SerpCheap("k", base_url=srv.base_url)
            pages = list(client.search_pages("x", from_=5, to=5))
        self.assertEqual(len(pages), 1)


class TestScrapeRequestBuilding(unittest.TestCase):
    def _run(self, responder=None, **scrape_kw):
        responder = responder or ok_responder({"url": "https://example.com"})
        with Server(responder) as srv:
            client = SerpCheap("my-key", base_url=srv.base_url)
            client.scrape("https://example.com", **scrape_kw)
            return srv.recorder

    def test_post_to_v1_scrape(self):
        rec = self._run()
        self.assertEqual(rec.method, "POST")
        self.assertEqual(rec.path, "/v1/scrape")

    def test_headers(self):
        rec = self._run()
        self.assertEqual(rec.headers["content-type"], "application/json")
        self.assertEqual(rec.headers["x-api-key"], "my-key")
        self.assertEqual(rec.headers["user-agent"], f"serpcheap-python/{VERSION}")

    def test_body_defaults(self):
        body = json.loads(self._run().body)
        self.assertEqual(
            body, {"url": "https://example.com", "render_js": False, "screenshot": False}
        )

    def test_optional_fields_omitted_by_default(self):
        body = json.loads(self._run().body)
        for k in ("wait_for", "wait_ms", "screenshot_width", "screenshot_height"):
            self.assertNotIn(k, body)

    def test_all_fields_included_when_set(self):
        rec = self._run(
            render_js=True,
            screenshot=True,
            wait_for="#main",
            wait_ms=500,
            screenshot_width=1280,
            screenshot_height=720,
        )
        self.assertEqual(
            json.loads(rec.body),
            {
                "url": "https://example.com",
                "render_js": True,
                "screenshot": True,
                "wait_for": "#main",
                "wait_ms": 500,
                "screenshot_width": 1280,
                "screenshot_height": 720,
            },
        )


class TestScrapeResponseParsing(unittest.TestCase):
    def test_full(self):
        body = {
            "url": "https://example.com",
            "status": 200,
            "title": "Example",
            "content": "# Example",
            "content_text": "Example",
            "screenshot_url": "https://shot/1.png",
            "stats": {"balance": 990, "cost": 4},
        }
        with Server(ok_responder(body)) as srv:
            res = SerpCheap("k", base_url=srv.base_url).scrape("https://example.com")
        self.assertEqual(res.url, "https://example.com")
        self.assertEqual(res.status, 200)
        self.assertEqual(res.title, "Example")
        self.assertEqual(res.content, "# Example")
        self.assertEqual(res.content_text, "Example")
        self.assertEqual(res.screenshot_url, "https://shot/1.png")
        self.assertEqual(res.stats.balance, 990)
        self.assertEqual(res.stats.cost, 4)

    def test_minimal(self):
        with Server(ok_responder({"url": "https://example.com"})) as srv:
            res = SerpCheap("k", base_url=srv.base_url).scrape("https://example.com")
        self.assertEqual(res.url, "https://example.com")
        self.assertIsNone(res.status)
        self.assertIsNone(res.title)
        self.assertIsNone(res.content)
        self.assertIsNone(res.content_text)
        self.assertIsNone(res.screenshot_url)
        self.assertIsNone(res.stats)

    def test_invalid_shape_raises(self):
        with Server(ok_responder({"status": 200})) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url).scrape("https://example.com")
        self.assertEqual(ctx.exception.code, "invalid_response")


class TestRankRequestBuilding(unittest.TestCase):
    def _run(self, responder=None, **rank_kw):
        responder = responder or ok_responder({"matches": []})
        with Server(responder) as srv:
            client = SerpCheap("my-key", base_url=srv.base_url)
            client.rank("example.com", "pizza", **rank_kw)
            return srv.recorder

    def test_post_to_v1_rank(self):
        rec = self._run()
        self.assertEqual(rec.method, "POST")
        self.assertEqual(rec.path, "/v1/rank")

    def test_headers(self):
        rec = self._run()
        self.assertEqual(rec.headers["x-api-key"], "my-key")
        self.assertEqual(rec.headers["user-agent"], f"serpcheap-python/{VERSION}")

    def test_body_defaults(self):
        body = json.loads(self._run().body)
        self.assertEqual(
            body,
            {"url": "example.com", "q": "pizza", "gl": "us", "pages": 1, "match_type": "domain"},
        )

    def test_hl_tbs_omitted_by_default(self):
        body = json.loads(self._run().body)
        self.assertNotIn("hl", body)
        self.assertNotIn("tbs", body)

    def test_passthrough(self):
        rec = self._run(gl="br", hl="pt", tbs="qdr:d", pages=5, match_type="exact")
        body = json.loads(rec.body)
        self.assertEqual(body["gl"], "br")
        self.assertEqual(body["hl"], "pt")
        self.assertEqual(body["tbs"], "qdr:d")
        self.assertEqual(body["pages"], 5)
        self.assertEqual(body["match_type"], "exact")


class TestRankResponseParsing(unittest.TestCase):
    def test_full(self):
        body = {
            "url": "example.com",
            "search": "pizza",
            "gl": "us",
            "match_type": "domain",
            "pages_scanned": 2,
            "found": True,
            "rank": 12,
            "matches": [
                {"rank": 12, "page": 2, "position_on_page": 2, "link": "https://example.com/x", "title": "X"}
            ],
            "organic": [
                {"position": 1, "title": "t", "link": "l", "snippet": "s"},
                {"position": 12, "title": "X", "link": "https://example.com/x", "snippet": "s2"},
            ],
            "partial": True,
            "pages_failed": [3],
            "stats": {"balance": 980, "cost": 12, "pages_cached": 1, "pages_fresh": 1},
        }
        with Server(ok_responder(body)) as srv:
            res = SerpCheap("k", base_url=srv.base_url).rank("example.com", "pizza", pages=2)
        self.assertEqual(res.url, "example.com")
        self.assertEqual(res.search, "pizza")
        self.assertEqual(res.gl, "us")
        self.assertEqual(res.match_type, "domain")
        self.assertEqual(res.pages_scanned, 2)
        self.assertTrue(res.found)
        self.assertEqual(res.rank, 12)
        self.assertEqual(len(res.matches), 1)
        self.assertEqual(res.matches[0].rank, 12)
        self.assertEqual(res.matches[0].page, 2)
        self.assertEqual(res.matches[0].position_on_page, 2)
        self.assertEqual(res.matches[0].link, "https://example.com/x")
        self.assertEqual(res.matches[0].title, "X")
        self.assertEqual(len(res.organic), 2)
        self.assertEqual(res.organic[1].position, 12)
        self.assertEqual(res.organic[1].link, "https://example.com/x")
        self.assertTrue(res.partial)
        self.assertEqual(res.pages_failed, [3])
        self.assertEqual(res.stats.balance, 980)
        self.assertEqual(res.stats.cost, 12)
        self.assertEqual(res.stats.pages_cached, 1)
        self.assertEqual(res.stats.pages_fresh, 1)

    def test_not_found(self):
        body = {
            "url": "example.com",
            "search": "pizza",
            "gl": "us",
            "match_type": "exact",
            "pages_scanned": 1,
            "found": False,
            "rank": None,
            "matches": [],
            "organic": [{"position": 1, "title": "t", "link": "l", "snippet": "s"}],
            "partial": False,
            "pages_failed": [],
        }
        with Server(ok_responder(body)) as srv:
            res = SerpCheap("k", base_url=srv.base_url).rank("example.com", "pizza")
        self.assertFalse(res.found)
        self.assertIsNone(res.rank)
        self.assertEqual(res.matches, [])
        self.assertEqual(len(res.organic), 1)
        self.assertFalse(res.partial)
        self.assertEqual(res.pages_failed, [])
        self.assertIsNone(res.stats)

    def test_invalid_shape_raises(self):
        with Server(ok_responder({"found": False})) as srv:
            with self.assertRaises(SerpCheapError) as ctx:
                SerpCheap("k", base_url=srv.base_url).rank("example.com", "pizza")
        self.assertEqual(ctx.exception.code, "invalid_response")


class TestConstructor(unittest.TestCase):
    def test_empty_key_raises(self):
        with self.assertRaises(SerpCheapError) as ctx:
            SerpCheap("")
        self.assertEqual(ctx.exception.code, "missing_api_key")

    def test_defaults(self):
        client = SerpCheap("k")
        self.assertEqual(client.base_url, "https://api.serp.cheap")
        self.assertEqual(client.timeout_ms, 15000)
        self.assertEqual(client.max_retries, 2)

    def test_kwargs_override(self):
        client = SerpCheap("k", base_url="https://x.test/", timeout_ms=500, max_retries=5)
        self.assertEqual(client.base_url, "https://x.test")
        self.assertEqual(client.timeout_ms, 500)
        self.assertEqual(client.max_retries, 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
