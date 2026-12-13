import logging
import time
import math
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.encoders import jsonable_encoder
import requests
from sqlalchemy import select

from app.routes.accounts import finish_search_credit, get_current_user, reserve_search_credit
from app.database import SessionLocal
from app.middleware.rate_limiter import limiter
from app.models.property import Property
from app.models.search_run import SearchRun
from app.schemas.property import PropertySearchRequest
from app.services.property_service import get_cached_properties, search_properties_with_summary
from app.scraper.excel_exporter import save_excel

logger = logging.getLogger(__name__)
router = APIRouter()

PROJECT_DIR = Path(__file__).resolve().parents[2]
EXPORT_DIR = PROJECT_DIR / "exports"
EXPORT_DIR.mkdir(exist_ok=True)


def _save_search_results(user_id, request, summary, properties):
    with SessionLocal.begin() as session:
        search_run = SearchRun(
            user_id=user_id,
            filters=request.model_dump(mode="json", exclude_none=False),
            summary=summary,
            status="completed",
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        session.add(search_run)
        session.flush()
        for item in properties:
            listing_id = item.get("Listing ID")
            if not listing_id:
                raise ValueError("A scraped property is missing its listing ID.")
            session.add(
                Property(
                    search_run_id=search_run.id,
                    listing_id=str(listing_id),
                    data=jsonable_encoder(item),
                )
            )


@router.post("/properties/search")
@limiter.limit("5/minute")
def search(
    request: Request,
    filters: PropertySearchRequest,
    user: dict = Depends(get_current_user),
):
    """Return matching Lahore properties for sale as JSON."""
    reservation_id = reserve_search_credit(user["id"])
    try:
        properties, search_summary = search_properties_with_summary(
            filters,
            cache_namespace=str(user["id"]),
        )
        _save_search_results(user["id"], filters, search_summary, properties)
    except Exception:
        try:
            finish_search_credit(reservation_id, successful=False)
        except Exception:
            logger.exception("Could not release reserved search credit")
        logger.exception("Property search failed")
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve property listings from the source.",
        )
    try:
        finish_search_credit(reservation_id, successful=True)
    except Exception as exc:
        logger.exception("Could not charge reserved search credit")
        try:
            finish_search_credit(reservation_id, successful=False)
        except Exception:
            logger.exception("Could not release reserved search credit after charge failure")
        raise HTTPException(
            status_code=500,
            detail="The search completed but its credit could not be recorded. Please contact support.",
        ) from exc
    return {
        "status": "success",
        "total": len(properties),
        "search_summary": search_summary,
        "properties": [
            {key: value for key, value in item.items() if key != "_source"}
            for item in properties
        ],
    }

@router.post("/properties/export")
def export(request: PropertySearchRequest, user: dict = Depends(get_current_user)):
    """Export the current user's cached search without starting another scrape."""
    try:
        properties = get_cached_properties(request, cache_namespace=str(user["id"]))
        if properties is None:
            raise HTTPException(
                status_code=409,
                detail="Run this search first before exporting its results.",
            )
        filename = f"lahore_properties_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
        path = EXPORT_DIR / filename
        save_excel(properties, path)
        return FileResponse(
            path=path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=filename,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("Property export failed")
        raise HTTPException(
            status_code=502,
            detail="Unable to generate the property export.",
        )


@router.get("/properties/{listing_id}/details")
def property_details(listing_id: str):
    """Return the latest saved API result for a listing."""
    with SessionLocal() as session:
        saved = session.scalar(
            select(Property)
            .join(SearchRun, Property.search_run_id == SearchRun.id)
            .where(Property.listing_id == listing_id)
            .order_by(SearchRun.id.desc())
            .limit(1)
        )
    if saved is None:
        raise HTTPException(status_code=404, detail="This property is not present in saved search results.")
    property_data = dict(saved.data)
    property_data.pop("_source", None)
    return {"status": "success", "property": property_data}


_nearby_cache = {}
_NEARBY_TTL = 6 * 60 * 60
_NEARBY_FAILURE_TTL = 5 * 60


def _distance_m(lat1, lon1, lat2, lon2):
    radius = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return int(2 * radius * math.asin(math.sqrt(a)))


@router.get("/properties/{listing_id}/nearby")
def nearby_places(
    listing_id: str,
    lat: float = Query(..., ge=24, le=38),
    lon: float = Query(..., ge=60, le=78),
    radius: int = Query(1500, ge=300, le=3000),
):
    """Return nearby public places from OpenStreetMap (not Zameen)."""
    key = (round(lat, 5), round(lon, 5), radius)
    now = time.monotonic()
    cached = _nearby_cache.get(key)
    if cached:
        ttl = _NEARBY_TTL if cached[1].get("available", True) else _NEARBY_FAILURE_TTL
        if now - cached[0] < ttl:
            return {"status": "success", "source": "OpenStreetMap", **cached[1]}

    query = f"""[out:json][timeout:15];(
      nwr(around:{radius},{lat},{lon})[amenity~"^(school|college|university|hospital|clinic|pharmacy|bank|place_of_worship|restaurant|cafe|fast_food|library|fuel|bus_station)$"];
      nwr(around:{radius},{lat},{lon})[leisure~"^(park|garden|playground)$"];
      nwr(around:{radius},{lat},{lon})[shop~"^(mall|supermarket|department_store)$"];
      nwr(around:{radius},{lat},{lon})[tourism~"^(attraction|museum)$"];
    );out center tags;"""
    elements = None
    # Public Overpass instances occasionally reject or throttle requests. Try
    # independent mirrors before returning an upstream error to the browser.
    endpoints = (
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    )
    last_error = None
    for endpoint in endpoints:
        try:
            response = requests.post(
                endpoint,
                data={"data": query},
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; LahorePropertyFinder/1.1; nearby places)",
                    "Accept": "application/json",
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                },
                timeout=(5, 12),
            )
            response.raise_for_status()
            payload = response.json()
            elements = payload.get("elements", [])
            break
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            logger.warning("Overpass endpoint %s failed for listing %s: %s", endpoint, listing_id, exc)

    if elements is None:
        # Keep the property detail page and map usable when public Overpass
        # mirrors are throttled or offline. Do not turn a POI outage into a
        # failed property page request.
        logger.warning("Nearby lookup unavailable for listing %s: %s", listing_id, last_error)
        fallback = {
            "available": False,
            "message": "Nearby places are temporarily unavailable from OpenStreetMap. The property map is still available; please try again later.",
            "places": [],
        }
        _nearby_cache[key] = (now, fallback)
        return {"status": "success", "source": "OpenStreetMap", **fallback}

    places, seen = [], set()
    for element in elements:
        tags = element.get("tags") or {}
        name = tags.get("name") or tags.get("name:en")
        if not name:
            continue
        plat, plon = element.get("lat"), element.get("lon")
        if plat is None or plon is None:
            center = element.get("center") or {}
            plat, plon = center.get("lat"), center.get("lon")
        if plat is None or plon is None:
            continue
        category = next((tags.get(k) for k in ("amenity", "leisure", "shop") if tags.get(k)), "place")
        identity = (str(name).casefold(), round(float(plat), 5), round(float(plon), 5))
        if identity in seen:
            continue
        seen.add(identity)
        places.append({
            "name": name,
            "category": category.replace("_", " ").title(),
            "lat": float(plat),
            "lon": float(plon),
            "distance_m": _distance_m(lat, lon, float(plat), float(plon)),
        })
    places.sort(key=lambda item: item["distance_m"])
    places = places[:40]
    result = {"available": True, "places": places}
    _nearby_cache[key] = (now, result)
    return {"status": "success", "source": "OpenStreetMap", **result}


@router.get("/media/image")
def proxy_property_image(url: str = Query(..., min_length=12, max_length=2048)):
    """Proxy approved Zameen/CDN images; never fetch arbitrary user-supplied hosts."""
    from urllib.parse import urlparse

    def is_allowed(host):
        host = (host or "").lower().rstrip(".")
        # Public Zameen/CDN hosts only. The dev S3 bucket used by some API
        # records returns AccessDenied (403), so it is intentionally excluded.
        return host == "zameen.com" or host.endswith(".zameen.com")

    parsed = urlparse(url)
    if parsed.scheme != "https" or not is_allowed(parsed.hostname) or parsed.port not in (None, 443):
        raise HTTPException(status_code=400, detail="This image host is not approved.")
    try:
        upstream = requests.get(
            url,
            headers={
                "Referer": "https://www.zameen.com/",
                "User-Agent": "Mozilla/5.0 (compatible; LahorePropertyFinder/1.1)",
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            },
            timeout=(8, 20),
            allow_redirects=True,
            stream=True,
        )
        upstream.raise_for_status()
        final_host = urlparse(upstream.url).hostname
        if not is_allowed(final_host):
            raise HTTPException(status_code=415, detail="The image redirected to an unapproved host.")
        content_type = upstream.headers.get("Content-Type", "").split(";", 1)[0].lower()
        if not content_type.startswith("image/"):
            raise HTTPException(status_code=415, detail="The source did not return an image.")
        content_length = int(upstream.headers.get("Content-Length") or 0)
        if content_length > 12 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="The source image is too large.")
        chunks, total_bytes = [], 0
        for chunk in upstream.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue
            total_bytes += len(chunk)
            if total_bytes > 12 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="The source image is too large.")
            chunks.append(chunk)
        content = b"".join(chunks)
        upstream.close()
        return Response(
            content=content,
            media_type=content_type,
            headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"},
        )
    except requests.RequestException as exc:
        logger.warning("Property image proxy failed for %s: %s", parsed.hostname, exc)
        raise HTTPException(status_code=502, detail="The property image could not be loaded from the source.")
