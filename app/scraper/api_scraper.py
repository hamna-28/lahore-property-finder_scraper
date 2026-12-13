import json
import re
import time
from typing import Optional

import requests

from app.utils.data_cleaner import clean_row

URL = (
    "https://search.zameen.com/_msearch?filter_path="
    "took%2C*.took%2C*.hits.total.*%2C*.hits.hits._source.*%2C*.hits.hits._score%2C*.error"
)
PAGE_SIZE = 25
MAX_PAGES = 25

HEADERS = {
    "accept": "*/*",
    "accept-language": "en-US,en;q=0.9",
    "content-type": "application/x-ndjson",
    "origin": "https://www.zameen.com",
    "referer": "https://www.zameen.com/",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}

def build_body(posted_before: int, offset: int, page_size: int = PAGE_SIZE) -> str:
    """Build the existing Lahore + active + for-sale Zameen query."""
    line1 = {"index": "zameen-production-ads-en"}
    line2 = {
        "from": offset,
        "size": page_size,
        "track_total_hits": 10000,
        "query": {
            "bool": {
                "filter": [
                    {"term": {"purpose": "for-sale"}},
                    {"match_phrase": {"location.slug": "/Lahore-1"}},
                    {"term": {"state": "active"}},
                    {"range": {"createdAt": {"lte": posted_before}}},
                ],
            }
        },
        "sort": [{"createdAt": {"order": "desc"}}],
    }
    return json.dumps(line1) + "\n" + json.dumps(line2) + "\n"

def fetch_page(
    session: requests.Session,
    posted_before: int,
    offset: int,
    retries: int = 3,
    page_size: int = PAGE_SIZE,
):
    for attempt in range(1, retries + 1):
        try:
            response = session.post(
                URL,
                data=build_body(posted_before, offset, page_size).encode("utf-8"),
                headers=HEADERS,
                timeout=30,
            )
            response.raise_for_status()
            responses = response.json().get("responses", [])
            if not responses:
                return []
            return responses[0].get("hits", {}).get("hits", [])
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"Zameen search error: {exc}; attempt {attempt}/{retries}")
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError("Zameen search request failed after retries")


def _normalise_text(value):
    value = str(value or "").casefold().strip()
    value = re.sub(r"[_/\\-]+", " ", value)
    value = re.sub(r"[^\w\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = re.sub(r"[^0-9.]", "", str(value).replace(",", ""))
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def _category_matches(src, requested_category):
    if not requested_category:
        return True

    requested = _normalise_text(requested_category)
    aliases = {
        "house": {"house", "houses", "home", "homes"},
        "flat": {"flat", "flats", "apartment", "apartments"},
        "plot": {"plot", "plots", "residential plot", "residential plots"},
        "commercial": {"commercial", "commercial property", "commercial properties"},
        "upper portion": {"upper portion", "upper portions"},
        "lower portion": {"lower portion", "lower portions"},
        "farm house": {"farm house", "farm houses", "farmhouse", "farmhouses"},
        "room": {"room", "rooms"},
    }
    accepted = aliases.get(requested, {requested})
    categories = src.get("category") or []
    if isinstance(categories, dict):
        categories = [categories]
    for item in categories:
        if not isinstance(item, dict):
            continue
        for key in ("nameSingular", "name", "seoName", "slug"):
            candidate = _normalise_text(item.get(key))
            candidate = re.sub(r"\s+properties?$", "", candidate)
            if candidate in accepted:
                return True
    return False


def _place_matches(src, requested_place):
    if not requested_place:
        return True
    needle = _normalise_text(requested_place)
    if not needle:
        return True

    candidates = []
    locations = src.get("location") or []
    if isinstance(locations, dict):
        locations = [locations]
    for item in locations:
        if isinstance(item, dict):
            for key in ("name", "name_l1", "slug", "slug_l1", "title"):
                value = _normalise_text(item.get(key))
                if value:
                    candidates.append(value)
        elif isinstance(item, str):
            value = _normalise_text(item)
            if value:
                candidates.append(value)

    for key in (
        "hierarchyPath", "locationPath", "slug", "title", "name",
        "description", "shortDescription",
    ):
        value = _normalise_text(src.get(key))
        if value:
            candidates.append(value)

    return any(needle == value or f" {needle} " in f" {value} " for value in candidates)


def _source_matches(src, category, place, min_price, max_price):
    if not _category_matches(src, category) or not _place_matches(src, place):
        return False
    price = _number(src.get("price"))
    if min_price is not None and (price is None or price < min_price):
        return False
    if max_price is not None and (price is None or price > max_price):
        return False
    return True


def _bedroom_matches(row, requested):
    if requested is None:
        return True
    rooms = _number(row.get("Bedrooms"))
    if rooms is None:
        return False
    return rooms >= 6 if requested == 6 else rooms == requested


def scrape_properties(
    category: Optional[str] = None,
    place: Optional[str] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    bedrooms: Optional[int] = None,
    max_pages: int = MAX_PAGES,
    summary: Optional[dict] = None,
):
    """Fetch and filter property records using only the Zameen search API."""
    max_pages = max(1, min(int(max_pages or MAX_PAGES), MAX_PAGES))
    session = requests.Session()
    posted_before = int(time.time())
    source_by_id = {}
    scanned_hits = 0

    for page in range(1, max_pages + 1):
        offset = (page - 1) * PAGE_SIZE
        hits = fetch_page(session, posted_before, offset, page_size=PAGE_SIZE)
        scanned_hits += len(hits)
        if not hits:
            break

        for hit in hits:
            src = hit.get("_source") or {}
            uid = src.get("externalID") or src.get("slug")
            if not uid or uid in source_by_id:
                continue
            if _source_matches(src, category, place, min_price, max_price):
                source_by_id[uid] = src

        if len(hits) < PAGE_SIZE:
            break

    rows_by_id = {}
    for uid, src in source_by_id.items():
        row = clean_row(src)
        row["_source"] = src
        if _bedroom_matches(row, bedrooms):
            rows_by_id[uid] = row

    properties = [rows_by_id[uid] for uid in source_by_id if uid in rows_by_id]
    if summary is not None:
        summary.update({
            "scanned_hits": scanned_hits,
            "candidate_count": len(source_by_id),
            "returned_count": len(properties),
        })
    return properties
