"""
The analytics cache facade (Phase 20, slice 8) — namespaced TTL caches with the
tuning each layer needs:

  * **model**    — semantic model bundles. Expensive to build (introspect + discover +
    relationships + model + catalog), rarely changing → long TTL, small count.
  * **query**    — query results. Cheap-ish, change with every filter → short TTL,
    large count.
  * **forecast** — reserved namespace so runtime forecasting (Phase 14) can share the
    same eviction/stats machinery later.

A process-wide default instance is shared across requests; callers usually import
``default_cache``.
"""

from __future__ import annotations

from .cache import TTLCache


class AnalyticsCache:
    def __init__(
        self,
        model_ttl: float = 900.0,
        query_ttl: float = 300.0,
        forecast_ttl: float = 600.0,
    ):
        self.model = TTLCache(maxsize=64, ttl_seconds=model_ttl)
        self.query = TTLCache(maxsize=512, ttl_seconds=query_ttl)
        self.forecast = TTLCache(maxsize=256, ttl_seconds=forecast_ttl)

    # model bundles
    def get_model(self, key: str):
        return self.model.get(key)

    def put_model(self, key: str, value) -> None:
        self.model.put(key, value)

    # query results
    def get_query(self, key: str):
        return self.query.get(key)

    def put_query(self, key: str, value) -> None:
        self.query.put(key, value)

    def clear(self) -> None:
        self.model.clear()
        self.query.clear()
        self.forecast.clear()

    def stats(self) -> dict:
        from metric_intelligence.engine import intel_stats as _metric_stats
        from grain_intelligence.engine import intel_stats as _grain_stats
        from drill_intelligence.engine import intel_stats as _drill_stats
        return {
            "model": {**self.model.stats.as_dict(), "size": len(self.model)},
            "query": {**self.query.stats.as_dict(), "size": len(self.query)},
            "forecast": {**self.forecast.stats.as_dict(), "size": len(self.forecast)},
            "intelligence": {
                "metric_ranking": _metric_stats(),
                "grain_analysis": _grain_stats(),
                "drill_paths": _drill_stats(),
            },
        }


# Process-wide shared cache.
default_cache = AnalyticsCache()
