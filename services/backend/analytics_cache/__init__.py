"""
Analytics cache (Phase 20, slice 8).

Content-hash-keyed TTL+LRU caches for the expensive parts of the semantic runtime:
semantic-model bundles and query results. ``default_cache`` is the shared instance.
"""

from .cache import CacheStats, TTLCache
from .keys import model_signature, query_signature
from .store import AnalyticsCache, default_cache

__all__ = [
    "TTLCache",
    "CacheStats",
    "AnalyticsCache",
    "default_cache",
    "model_signature",
    "query_signature",
]
