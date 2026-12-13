"""Application service for Lahore property searches.

A short-lived in-process cache lets the Excel endpoint export exactly the same
result set the user just searched for, without scraping Zameen a second time.
"""
from copy import deepcopy
import json
import threading
import time

from app.schemas.property import PropertySearchRequest
from app.scraper.api_scraper import scrape_properties

CACHE_TTL_SECONDS = 300
_cache = {}
_cache_lock = threading.RLock()


def _cache_key(filters: PropertySearchRequest, cache_namespace: str | None = None) -> str:
    payload = filters.model_dump(mode="json", exclude_none=False)
    if cache_namespace is not None:
        payload["cache_namespace"] = cache_namespace
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def get_cached_properties(
    filters: PropertySearchRequest,
    cache_namespace: str | None = None,
):
    """Return only this caller's unexpired search result, without scraping."""
    key = _cache_key(filters, cache_namespace)
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(key)
        if cached is None:
            return None
        if now - cached["created_at"] >= CACHE_TTL_SECONDS:
            _cache.pop(key, None)
            return None
        return deepcopy(cached["properties"])


def search_properties(filters: PropertySearchRequest, cache_namespace: str | None = None):
    properties, _ = search_properties_with_summary(filters, cache_namespace)
    return properties


def search_properties_with_summary(
    filters: PropertySearchRequest,
    cache_namespace: str | None = None,
):
    """Return a cached result when possible, otherwise perform one live scrape."""
    key = _cache_key(filters, cache_namespace)
    now = time.monotonic()

    with _cache_lock:
        cached = _cache.get(key)
        if cached and now - cached["created_at"] < CACHE_TTL_SECONDS:
            return deepcopy(cached["properties"]), deepcopy(cached["summary"])

        summary = {}
        properties = scrape_properties(
            category=filters.category,
            place=filters.place,
            min_price=filters.min_price,
            max_price=filters.max_price,
            bedrooms=filters.bedrooms,
            max_pages=filters.max_pages,
            summary=summary,
        )
        summary.setdefault("candidate_count", len(properties))
        summary.setdefault("returned_count", len(properties))
        _cache[key] = {
            "created_at": time.monotonic(),
            "properties": deepcopy(properties),
            "summary": deepcopy(summary),
        }

        # Opportunistically discard expired entries to keep memory bounded.
        expired = [
            cache_key for cache_key, value in _cache.items()
            if time.monotonic() - value["created_at"] >= CACHE_TTL_SECONDS
        ]
        for cache_key in expired:
            _cache.pop(cache_key, None)

        return deepcopy(properties), deepcopy(summary)
