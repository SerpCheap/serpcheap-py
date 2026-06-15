from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class ScrapeOptions:
    render_js: bool = False
    screenshot: bool = False
    top_n: int = 5
    wait_for: Optional[str] = None
    wait_ms: Optional[int] = None
    screenshot_width: Optional[int] = None
    screenshot_height: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "render_js": self.render_js,
            "screenshot": self.screenshot,
            "top_n": self.top_n,
        }
        if self.wait_for is not None:
            d["wait_for"] = self.wait_for
        if self.wait_ms is not None:
            d["wait_ms"] = self.wait_ms
        if self.screenshot_width is not None:
            d["screenshot_width"] = self.screenshot_width
        if self.screenshot_height is not None:
            d["screenshot_height"] = self.screenshot_height
        return d


@dataclass(frozen=True)
class Sitelink:
    title: str
    link: str

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Sitelink":
        return cls(title=d.get("title", ""), link=d.get("link", ""))


@dataclass(frozen=True)
class OrganicResult:
    position: int
    title: str
    link: str
    snippet: str
    date: Optional[str] = None
    sitelinks: Optional[List[Sitelink]] = None
    content: Optional[str] = None
    screenshot_url: Optional[str] = None
    scrape_error: Optional[str] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "OrganicResult":
        sl = d.get("sitelinks")
        return cls(
            position=d.get("position", 0),
            title=d.get("title", ""),
            link=d.get("link", ""),
            snippet=d.get("snippet", ""),
            date=d.get("date"),
            sitelinks=[Sitelink.from_dict(s) for s in sl] if isinstance(sl, list) else None,
            content=d.get("content"),
            screenshot_url=d.get("screenshot_url"),
            scrape_error=d.get("scrape_error"),
        )


@dataclass(frozen=True)
class Ad:
    position: int
    title: str
    link: str
    block: str
    displayed_link: Optional[str] = None
    snippet: Optional[str] = None
    sitelinks: Optional[List[Sitelink]] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Ad":
        sl = d.get("sitelinks")
        return cls(
            position=d.get("position", 0),
            title=d.get("title", ""),
            link=d.get("link", ""),
            block=d.get("block", ""),
            displayed_link=d.get("displayedLink"),
            snippet=d.get("snippet"),
            sitelinks=[Sitelink.from_dict(s) for s in sl] if isinstance(sl, list) else None,
        )


@dataclass(frozen=True)
class RelatedSearch:
    query: str
    link: str

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RelatedSearch":
        return cls(query=d.get("query", ""), link=d.get("link", ""))


@dataclass(frozen=True)
class KnowledgeGraph:
    title: str
    image_url: Optional[str] = None
    description: Optional[str] = None
    description_source: Optional[str] = None
    description_link: Optional[str] = None
    attributes: Optional[Dict[str, str]] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "KnowledgeGraph":
        return cls(
            title=d.get("title", ""),
            image_url=d.get("imageUrl"),
            description=d.get("description"),
            description_source=d.get("descriptionSource"),
            description_link=d.get("descriptionLink"),
            attributes=d.get("attributes"),
        )


@dataclass(frozen=True)
class SearchStats:
    balance: int
    cost: int
    cached: bool

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SearchStats":
        return cls(
            balance=d.get("balance", 0),
            cost=d.get("cost", 0),
            cached=bool(d.get("cached", False)),
        )


@dataclass(frozen=True)
class ScrapeStats:
    balance: int
    cost: int

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ScrapeStats":
        return cls(balance=d.get("balance", 0), cost=d.get("cost", 0))


@dataclass(frozen=True)
class ScrapeResponse:
    url: str
    status: Optional[int] = None
    title: Optional[str] = None
    content: Optional[str] = None
    content_text: Optional[str] = None
    screenshot_url: Optional[str] = None
    stats: Optional[ScrapeStats] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ScrapeResponse":
        stats = d.get("stats")
        return cls(
            url=d.get("url", ""),
            status=d.get("status"),
            title=d.get("title"),
            content=d.get("content"),
            content_text=d.get("content_text"),
            screenshot_url=d.get("screenshot_url"),
            stats=ScrapeStats.from_dict(stats) if isinstance(stats, dict) else None,
        )


@dataclass(frozen=True)
class RankMatch:
    rank: int
    page: int
    position_on_page: int
    link: str
    title: str

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RankMatch":
        return cls(
            rank=d.get("rank", 0),
            page=d.get("page", 0),
            position_on_page=d.get("position_on_page", 0),
            link=d.get("link", ""),
            title=d.get("title", ""),
        )


@dataclass(frozen=True)
class RankStats:
    balance: int
    cost: int
    pages_cached: int
    pages_fresh: int

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RankStats":
        return cls(
            balance=d.get("balance", 0),
            cost=d.get("cost", 0),
            pages_cached=d.get("pages_cached", 0),
            pages_fresh=d.get("pages_fresh", 0),
        )


@dataclass(frozen=True)
class RankResponse:
    url: str
    search: str
    gl: str
    match_type: str
    pages_scanned: int
    found: bool
    rank: Optional[int] = None
    matches: List[RankMatch] = field(default_factory=list)
    organic: List[OrganicResult] = field(default_factory=list)
    partial: bool = False
    pages_failed: List[int] = field(default_factory=list)
    stats: Optional[RankStats] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RankResponse":
        matches = d.get("matches")
        organic = d.get("organic")
        failed = d.get("pages_failed")
        stats = d.get("stats")
        return cls(
            url=d.get("url", ""),
            search=d.get("search", ""),
            gl=d.get("gl", ""),
            match_type=d.get("match_type", ""),
            pages_scanned=d.get("pages_scanned", 0),
            found=bool(d.get("found", False)),
            rank=d.get("rank"),
            matches=[RankMatch.from_dict(m) for m in matches] if isinstance(matches, list) else [],
            organic=[OrganicResult.from_dict(o) for o in organic] if isinstance(organic, list) else [],
            partial=bool(d.get("partial", False)),
            pages_failed=[int(p) for p in failed] if isinstance(failed, list) else [],
            stats=RankStats.from_dict(stats) if isinstance(stats, dict) else None,
        )


@dataclass(frozen=True)
class SearchResponse:
    search: str
    page: int
    organic: List[OrganicResult] = field(default_factory=list)
    ads: Optional[List[Ad]] = None
    knowledge_graph: Optional[KnowledgeGraph] = None
    people_also_ask: Optional[List[str]] = None
    related_searches: Optional[List[RelatedSearch]] = None
    stats: Optional[SearchStats] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SearchResponse":
        organic = d.get("organic")
        ads = d.get("ads")
        kg = d.get("knowledgeGraph")
        rel = d.get("relatedSearches")
        stats = d.get("stats")
        return cls(
            search=d.get("search", ""),
            page=d.get("page", 1),
            organic=[OrganicResult.from_dict(o) for o in organic] if isinstance(organic, list) else [],
            ads=[Ad.from_dict(a) for a in ads] if isinstance(ads, list) else None,
            knowledge_graph=KnowledgeGraph.from_dict(kg) if isinstance(kg, dict) else None,
            people_also_ask=d.get("peopleAlsoAsk"),
            related_searches=[RelatedSearch.from_dict(r) for r in rel] if isinstance(rel, list) else None,
            stats=SearchStats.from_dict(stats) if isinstance(stats, dict) else None,
        )
