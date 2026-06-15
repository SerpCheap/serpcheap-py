from .client import SerpCheap
from .errors import SerpCheapError
from .types import (
    Ad,
    KnowledgeGraph,
    OrganicResult,
    RelatedSearch,
    ScrapeOptions,
    SearchResponse,
    SearchStats,
    Sitelink,
)

__version__ = "0.1.0"

__all__ = [
    "SerpCheap",
    "SerpCheapError",
    "ScrapeOptions",
    "SearchResponse",
    "SearchStats",
    "OrganicResult",
    "Ad",
    "Sitelink",
    "KnowledgeGraph",
    "RelatedSearch",
    "__version__",
]
