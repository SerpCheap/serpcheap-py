from .client import SerpCheap
from .errors import SerpCheapError
from .types import (
    Ad,
    KnowledgeGraph,
    OrganicResult,
    RankMatch,
    RankResponse,
    RankStats,
    RelatedSearch,
    ScrapeOptions,
    ScrapeResponse,
    ScrapeStats,
    SearchResponse,
    SearchStats,
    Sitelink,
)

__version__ = "0.1.0"

__all__ = [
    "SerpCheap",
    "SerpCheapError",
    "ScrapeOptions",
    "ScrapeResponse",
    "ScrapeStats",
    "RankResponse",
    "RankMatch",
    "RankStats",
    "SearchResponse",
    "SearchStats",
    "OrganicResult",
    "Ad",
    "Sitelink",
    "KnowledgeGraph",
    "RelatedSearch",
    "__version__",
]
