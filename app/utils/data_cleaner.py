import html
import re
from datetime import datetime, timedelta
from urllib.parse import urlparse

SQM_PER_MARLA = 20.9032704
SQFT_PER_MARLA = 225


def clean_text(value):
    if value is None or value == "":
        return None
    if isinstance(value, (dict, list)):
        return None
    text = html.unescape(str(value))
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip() or None


def room_count_from_amenities(amenities, room_name):
    pattern = re.compile(rf"^\s*{re.escape(room_name)}\s*:\s*(\d+)\s*$", re.IGNORECASE)
    for amenity in amenities or []:
        match = pattern.match(str(amenity))
        if match:
            return int(match.group(1))
    return None


def _walk_dicts(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_dicts(child)


def _first_text(objects, keys):
    for obj in objects:
        for key in keys:
            value = obj.get(key)
            text = clean_text(value)
            if text:
                return text
    return None


def _coordinates(*sources):
    for root in sources:
        for obj in _walk_dicts(root):
            lat = obj.get("latitude", obj.get("lat"))
            lon = obj.get("longitude", obj.get("lng", obj.get("lon")))
            try:
                lat, lon = float(lat), float(lon)
            except (TypeError, ValueError):
                continue
            if 24 <= lat <= 38 and 60 <= lon <= 78:
                exact = obj.get("hasExactLocation", obj.get("exactLocation", obj.get("isExact")))
                if isinstance(exact, str):
                    exact = exact.strip().casefold() in {"true", "1", "yes", "exact"}
                return lat, lon, bool(exact) if exact is not None else None
    return None, None, None

def _image_urls(*sources):
    urls, seen = [], set()
    image_context = re.compile(r"image|photo|picture|thumbnail|cover|gallery|media", re.I)
    url_fields = {"url", "src", "href", "imageurl", "photourl", "original", "large", "medium", "thumbnail", "path"}

    def add(candidate):
        if not isinstance(candidate, str):
            return
        candidate = candidate.strip().replace("\\/", "/")
        if candidate.startswith("//"):
            candidate = "https:" + candidate
        if candidate.startswith("http://"):
            candidate = "https://" + candidate[7:]
        if not candidate.startswith("https://"):
            return
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").lower()
        trusted = host == "zameen.com" or host.endswith(".zameen.com")
        looks_like_image = bool(re.search(r"image|photo|media|thumbnail|\.(?:jpe?g|png|webp|avif)(?:$|[?#])", parsed.path, re.I))
        if trusted and looks_like_image and candidate not in seen:
            seen.add(candidate)
            urls.append(candidate)

    def add_photo_id(raw_id):
        if raw_id is None or isinstance(raw_id, bool):
            return
        pid = str(raw_id).strip()
        if pid.isdigit():
            add(f"https://media.zameen.com/thumbnails/{pid}-800x600.webp")

    def walk(value, parent_key="", in_image=False):
        if isinstance(value, dict):
            if in_image:
                add_photo_id(value.get("id"))
            for key, child in value.items():
                key_text = str(key)
                child_context = in_image or bool(image_context.search(key_text))
                if isinstance(child, str) and (child_context or key_text.lower() in url_fields):
                    add(child)
                else:
                    walk(child, key_text, child_context)
        elif isinstance(value, list):
            is_photo_id_list = parent_key.lower() in {"photoids", "photo_ids", "imageids", "image_ids"}
            for child in value:
                if is_photo_id_list and isinstance(child, (int, str)):
                    add_photo_id(child)
                elif isinstance(child, str) and (in_image or image_context.search(parent_key) or child.startswith(("https://", "http://", "//"))):
                    add(child)
                else:
                    walk(child, parent_key, in_image or bool(image_context.search(parent_key)))
        elif isinstance(value, str) and in_image:
            add(value)

    for source in sources:
        walk(source or {})
    return urls[:40]



def _listing_tier(*sources):
    for source in sources:
        for obj in _walk_dicts(source):
            for key in ("listingTier", "product", "tier", "listingProduct", "productName"):
                value = obj.get(key)
                if isinstance(value, dict):
                    value = value.get("name") or value.get("slug") or value.get("title") or value.get("type")
                if isinstance(value, str) and value.strip():
                    tier = value.strip().replace("_", " ").replace("-", " ").casefold()
                    if "super" in tier and "hot" in tier:
                        return "Super Hot"
                    if tier == "hot" or tier.endswith(" hot"):
                        return "Hot"
                    if tier in {"basic", "normal", "standard"}:
                        return tier.title()
                    if tier in {"featured", "premium", "platinum", "titanium"}:
                        return tier.title()
    return None


def clean_row(src, listing_data=None):
    listing_data = listing_data or {}
    objects = list(_walk_dicts(listing_data)) + list(_walk_dicts(src))
    raw_amenities = src.get("amenities") or listing_data.get("extractedAmenities") or []
    amenities = []
    amenity_items = raw_amenities if isinstance(raw_amenities, list) else [raw_amenities]
    for item in amenity_items:
        if isinstance(item, str):
            amenities.append(item)
        elif isinstance(item, dict):
            label = item.get("name") or item.get("label") or item.get("title") or item.get("value")
            if label is not None:
                amenities.append(str(label))

    locations = [item for item in (src.get("location") or []) if isinstance(item, dict)]
    after_city = [item.get("name") for item in locations if item.get("level", 0) >= 3 and item.get("name")]
    area = after_city[0] if after_city else None
    sub_area = " > ".join(after_city[1:]) if len(after_city) > 1 else None

    categories = [item for item in (src.get("category") or []) if isinstance(item, dict)]
    property_type = (categories[-1].get("nameSingular") or categories[-1].get("name")) if categories else None

    sqm = src.get("area")
    marla = round(sqm / SQM_PER_MARLA, 2) if isinstance(sqm, (int, float)) else None
    sqft = round(marla * SQFT_PER_MARLA) if marla is not None else None

    agency_obj = src.get("agency") or listing_data.get("agency") or {}
    if not isinstance(agency_obj, dict):
        agency_obj = {}
    agency_name = agency_obj.get("name") or _first_text(objects, ("agencyName", "agency_name"))
    agency_id = agency_obj.get("id") or agency_obj.get("agencyId")
    contact_name = clean_text(src.get("contactName")) or _first_text(
        objects, ("contactName", "agentName", "advertiserName", "contactPerson")
    )

    mobile = None
    for obj in objects:
        for key in ("mobile", "phone", "phoneNumber", "phone_number", "contactNumber"):
            value = obj.get(key)
            if isinstance(value, str) and re.search(r"\d{7,}", value):
                mobile = value.strip()
                break
        if mobile:
            break
    phone_obj = src.get("phoneNumber") or listing_data.get("phoneNumber")
    if not mobile and isinstance(phone_obj, dict):
        mobile = phone_obj.get("mobile") or phone_obj.get("phone")

    posted = src.get("postedAt") or src.get("createdAt")
    posted_dt = (
        datetime(1970, 1, 1) + timedelta(seconds=posted, hours=5)
        if isinstance(posted, (int, float))
        else None
    )

    rooms = src.get("rooms") or listing_data.get("rooms") or room_count_from_amenities(amenities, "Bedrooms")
    baths = src.get("baths") or listing_data.get("baths") or room_count_from_amenities(amenities, "Bathrooms")

    slug_value = src.get("slug") or listing_data.get("slug")
    # Never stringify nested API objects into the literal URL path
    # "[object Object]"; only accept a real text slug.
    slug = clean_text(slug_value)
    listing_url = f"https://www.zameen.com/Property/{slug}.html" if slug else listing_data.get("listingUrl")
    image_urls = _image_urls(
        listing_data.get("extractedImages") or [],
        listing_data.get("photos"),
        src.get("photos"),
        src.get("coverPhoto"),
        src,
    )
    latitude, longitude, exact_location = _coordinates(listing_data, src)
    whatsapp = _first_text(objects, ("whatsapp", "whatsApp", "whatsappNumber"))
    agency_url_value = agency_obj.get("url") or agency_obj.get("profileUrl")
    agency_url = agency_url_value.strip() if isinstance(agency_url_value, str) else None

    geography = src.get("geography")
    return {
        "Listing ID": clean_text(src.get("externalID") or listing_data.get("externalID")),
        "Listing URL": listing_url,
        "Listing Slug": slug,
        "Images": image_urls,
        "Property Type": property_type,
        "Area": area,
        "Sub-Area": sub_area,
        "Price (PKR)": src.get("price") or listing_data.get("price"),
        "Bedrooms": rooms,
        "Bathrooms": baths,
        "Area (Marla)": marla,
        "Area (Sq Ft)": sqft,
        "Agency": clean_text(agency_name),
        "Agency ID": agency_id,
        "Agency URL": agency_url,
        "Contact Name": contact_name,
        "Mobile": mobile,
        "WhatsApp": whatsapp,
        "Listing Tier": _listing_tier(src, listing_data),
        "Date Posted (PKT)": posted_dt,
        "Description": clean_text(
            src.get("description")
            or src.get("shortDescription")
            or listing_data.get("description")
        ),
        "Amenities": amenities or None,
        "Latitude": latitude,
        "Longitude": longitude,
        "Has Exact Location": exact_location,
        "amenities": raw_amenities,
        "geography": geography,
        "coverPhoto": src.get("coverPhoto"),
        "photoCount": src.get("photoCount"),
        "shortDescription": src.get("shortDescription"),
        "furnishingStatus": src.get("furnishingStatus"),
        "completionStatus": src.get("completionStatus"),
        "agency": src.get("agency"),
        "contactName": src.get("contactName"),
        "phoneNumber": src.get("phoneNumber"),
    }
