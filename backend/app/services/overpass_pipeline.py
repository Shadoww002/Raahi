"""City-agnostic Overpass seed, cleaning, deduplication, and validation pipeline.

All geographic bounds, neighborhood anchors, and file paths are read from
data/cities/<city_id>.json so new cities require zero code changes.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.config.city_loader import CityConfig, get_repo_root, load_city_config
from app.models.place import (
    BestTimeOfDay,
    BudgetTier,
    ConfidenceLevel,
    CrowdLevel,
    IndoorOutdoor,
    MobilityAccess,
    OsmType,
    PLACE_CSV_COLUMNS,
    Place,
    PlaceCategory,
)
from app.services.geo import assign_zone, haversine_meters

DEFAULT_OVERPASS_ENDPOINTS: list[str] = [
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]

_SIMPLE_HOURS_RE = re.compile(
    r"^(?:(?:Mo|Mon|Tu|Tue|We|Wed|Th|Thu|Fr|Fri|Sa|Sat|Su|Sun|Daily)(?:\s*-\s*(?:Mo|Mon|Tu|Tue|We|Wed|Th|Thu|Fr|Fri|Sa|Sat|Su|Sun))?\s+)?(\d{1,2}:\d{2})(?:\s*(?:AM|PM))?\s*-\s*(\d{1,2}:\d{2})(?:\s*(?:AM|PM))?$",
    re.IGNORECASE,
)
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_NON_WORD_RE = re.compile(r"[^a-z0-9\s]+")

_NOISE_NAMES = {"", "unnamed", "none", "null", "unknown", "test", "na", "n/a", "ground"}

_COMMERCIAL_RETAIL_SHOPS = {
    "supermarket",
    "mall",
    "department_store",
    "convenience",
    "general",
    "electronics",
    "clothes",
    "furniture",
    "hardware",
    "chemist",
    "jewelry",
    "mobile_phone",
}

_BUSINESS_NOISE_PATTERNS = (
    "pvt. ltd",
    "pvt ltd",
    "private limited",
    "solutions",
    "enterprises",
    "consultancy",
    "technologies",
    "infotech",
    "general store",
    "supermarket",
    "smart bazaar",
    "big bazar",
    "varun bazar",
    "vegetable market",
    "farmers market",
    "shopping center",
    "shopping centre",
    "public parking",
    "metal staircase",
    "shooting location",
    "swimming allowed",
)

_CHAIN_KEYWORDS = (
    "mcdonald",
    "pizza hut",
    "domino's",
    "dominos",
    "kfc",
    "burger king",
    "starbucks",
    "subway",
    "cafe coffee day",
    "costa coffee",
    "baskin robbins",
    "dunkin",
    "taco bell",
    "barista",
)

_GENERIC_SHRINE_EXACT = {
    "shiv mandir",
    "shiv temple",
    "lord shiva temple",
    "lod shiva mandir",
    "hanuman mandir",
    "hanuman temple",
    "hanuman jii mandir",
    "ganesh mandir",
    "ganesh temple",
    "balaji mandir",
    "balaji ka mandir",
    "mahadev mandir",
    "mahadev temple",
    "krishna temple",
    "radhakrishna temple",
    "sai baba temple",
    "ram mandir",
    "mata mandir",
    "durga mata temple",
    "kali temple",
    "santoshi mata mandir",
}

_WEEKDAY_ORDER = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
_WEEKDAY_ALIASES = {
    "mo": 0, "mon": 0, "monday": 0,
    "tu": 1, "tue": 1, "tuesday": 1,
    "we": 2, "wed": 2, "wednesday": 2,
    "th": 3, "thu": 3, "thursday": 3,
    "fr": 4, "fri": 4, "friday": 4,
    "sa": 5, "sat": 5, "saturday": 5,
    "su": 6, "sun": 6, "sunday": 6,
}

# Priority-ordered OSM tag mapping tables
_ATTRACTION_TOURISM = {
    "attraction": "landmark",
    "museum": "museum",
    "viewpoint": "viewpoint",
    "gallery": "art_gallery",
    "zoo": "zoo_wildlife",
    "theme_park": "theme_park",
}

_ATTRACTION_HISTORIC = {
    "fort": "fort_palace",
    "castle": "fort_palace",
    "palace": "fort_palace",
    "monument": "monument",
    "memorial": "monument",
    "archaeological_site": "heritage_site",
    "ruins": "heritage_site",
    "heritage": "heritage_site",
    "stepwell": "stepwell",
    "city_gate": "heritage_gate",
    "gate": "heritage_gate",
}

_STAY_TOURISM = {"hotel", "hostel", "guest_house", "resort", "motel", "homestay"}
_FOOD_AMENITY = {"restaurant", "cafe", "fast_food", "food_court", "ice_cream"}
_FOOD_SHOP = {"bakery", "confectionery"}

# Category-level planning defaults (ALWAYS flagged as estimates when used)
_CATEGORY_DEFAULT_HOURS: dict[str, tuple[str, str]] = {
    "fort_palace": ("09:00", "17:30"),
    "monument": ("09:00", "17:30"),
    "museum": ("09:30", "17:00"),
    "art_gallery": ("10:00", "18:00"),
    "heritage_site": ("08:00", "18:00"),
    "stepwell": ("07:00", "18:00"),
    "heritage_gate": ("00:00", "23:59"),
    "landmark": ("09:00", "18:00"),
    "viewpoint": ("06:00", "20:00"),
    "temple_spiritual": ("06:00", "20:30"),
    "park_garden": ("06:00", "20:00"),
    "bazaar_shopping": ("10:30", "21:00"),
    "zoo_wildlife": ("09:00", "17:30"),
    "theme_park": ("10:00", "20:00"),
    "cafe": ("08:30", "22:00"),
    "street_food": ("10:00", "22:30"),
    "sweets_snacks": ("08:30", "21:30"),
    "casual_dining": ("11:30", "22:30"),
    "fine_dining": ("12:00", "23:00"),
    "hostel": ("00:00", "23:59"),
    "guesthouse": ("00:00", "23:59"),
    "budget_hotel": ("00:00", "23:59"),
    "mid_hotel": ("00:00", "23:59"),
    "luxury_hotel": ("00:00", "23:59"),
    "heritage_haveli": ("00:00", "23:59"),
}

_ESTIMATED_DURATION_MIN: dict[str, int] = {
    "fort_palace": 120,
    "monument": 60,
    "museum": 90,
    "art_gallery": 60,
    "heritage_site": 60,
    "stepwell": 45,
    "heritage_gate": 20,
    "landmark": 60,
    "viewpoint": 45,
    "temple_spiritual": 45,
    "park_garden": 60,
    "bazaar_shopping": 90,
    "zoo_wildlife": 120,
    "theme_park": 150,
    "cafe": 45,
    "street_food": 30,
    "sweets_snacks": 25,
    "casual_dining": 60,
    "fine_dining": 90,
}

# Category-level INR price estimates (marked price_is_estimate=True)
_STAY_PRICE_ESTIMATES: dict[str, tuple[BudgetTier, int, int]] = {
    "hostel": (BudgetTier.BUDGET, 450, 1200),
    "guesthouse": (BudgetTier.BUDGET, 900, 2200),
    "budget_hotel": (BudgetTier.BUDGET, 1200, 2800),
    "mid_hotel": (BudgetTier.MID, 2800, 6000),
    "heritage_haveli": (BudgetTier.MID, 4000, 11000),
    "luxury_hotel": (BudgetTier.LUXURY, 9000, 28000),
}

_FOOD_PRICE_ESTIMATES: dict[str, tuple[BudgetTier, int, int]] = {
    "street_food": (BudgetTier.BUDGET, 80, 250),
    "sweets_snacks": (BudgetTier.BUDGET, 100, 350),
    "cafe": (BudgetTier.MID, 250, 700),
    "casual_dining": (BudgetTier.MID, 350, 1000),
    "fine_dining": (BudgetTier.LUXURY, 1200, 3200),
}

_WORSHIP_KEYWORDS = (
    "mandir",
    "temple",
    "masjid",
    "mosque",
    "gurudwara",
    "gurdwara",
    "church",
    "cathedral",
    "dargah",
    "govind",
    "birla",
    "moti dungri",
    "galta",
    "shila devi",
    "akshardham",
    "chulgiri",
)

_CIVIC_GARDEN_KEYWORDS = (
    "central park",
    "ram niwas",
    "sisodia",
    "vidyadhar",
    "kanak",
    "smriti van",
    "jawahar circle",
    "kesar kyari",
    "botanical",
    "zoological",
    "mughal garden",
    "jal mahal",
)

_PARK_NOISE_PATTERNS = (
    "block park",
    "small park",
    "main park",
    "xyz",
    "sector ",
    "colony park",
    "villa ",
    "a block",
    "b block",
    "c block",
    "d block",
)

_STAY_NOISE_KEYWORDS = ("boy's pg", "boys pg", "girl's pg", "girls pg", "paying guest", "student hostel")


def build_overpass_query(city_cfg: CityConfig, timeout_s: int = 45) -> str:
    """Build a city-agnostic Overpass QL query using the city's bounding box."""
    bbox = city_cfg.bbox.to_overpass_str()
    return (
        f"[out:json][timeout:{timeout_s}];\n"
        "(\n"
        f'  nwr["tourism"~"^(attraction|museum|viewpoint|gallery|zoo|theme_park)$"]["name"]({bbox});\n'
        f'  nwr["historic"~"^(fort|castle|palace|monument|memorial|archaeological_site|ruins|heritage|stepwell|city_gate|gate)$"]["name"]({bbox});\n'
        f'  nwr["tourism"~"^(hotel|hostel|guest_house|resort|motel|homestay)$"]["name"]({bbox});\n'
        f'  nwr["amenity"~"^(restaurant|cafe|fast_food|food_court|ice_cream)$"]["name"]({bbox});\n'
        f'  nwr["shop"~"^(bakery|confectionery|bazaar|craft|handicraft)$"]["name"]({bbox});\n'
        f'  nwr["shop"]["name"~"Bazar|Bazaar",i]({bbox});\n'
        f'  nwr["amenity"="marketplace"]["name"]({bbox});\n'
        f'  nwr["leisure"~"^(park|garden)$"]["name"]({bbox});\n'
        f'  nwr["amenity"="place_of_worship"]["name"]({bbox});\n'
        ");\n"
        "out center tags;\n"
    )


def fetch_overpass_elements(
    city_cfg: CityConfig,
    endpoints: list[str] | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Fetch raw OSM elements from Overpass mirrors with sequential fallback."""
    query = build_overpass_query(city_cfg, timeout_s=int(timeout_s))
    mirrors = endpoints or DEFAULT_OVERPASS_ENDPOINTS
    errors: list[str] = []

    for endpoint in mirrors:
        try:
            with httpx.Client(timeout=timeout_s) as client:
                resp = client.post(
                    endpoint,
                    data={"data": query},
                    headers={"User-Agent": "Raahi-Travel-App/0.1 (B.E. Student Project)"},
                )
            if resp.status_code != 200:
                errors.append(f"{endpoint}: HTTP {resp.status_code}")
                continue
            payload = resp.json()
            elements = payload.get("elements", [])
            if not isinstance(elements, list) or len(elements) == 0:
                errors.append(f"{endpoint}: empty elements list")
                continue
            return {
                "city_id": city_cfg.city_id,
                "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
                "endpoint_used": endpoint,
                "bbox": city_cfg.bbox.model_dump(),
                "osm3s": payload.get("osm3s", {}),
                "element_count": len(elements),
                "elements": elements,
            }
        except Exception as exc:
            errors.append(f"{endpoint}: {exc!r}")

    raise RuntimeError(
        "All Overpass API mirrors failed: " + "; ".join(errors)
    )


def _slugify(text: str, max_len: int = 36) -> str:
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = _SLUG_RE.sub("-", normalized.lower()).strip("-")
    return (slug[:max_len].strip("-") or "place")


def _has_latin_text(text: str) -> bool:
    return any("a" <= ch.lower() <= "z" for ch in text)


def _select_display_names(tags: dict[str, str]) -> tuple[str, str]:
    """Pick clean primary Latin/English display name + local/alternate name.

    Preserves local English names like 'Jal Mahal' when OSM puts an alternate
    translation like 'Lake Palace' in name:en, while using name:en whenever
    primary 'name' is in non-Latin script (e.g., Hindi 'एल्बर्ट हॉल').
    """
    name_raw = tags.get("name", "").strip()
    name_en = tags.get("name:en", "").strip()
    name_hi = tags.get("name:hi", "").strip()

    if name_raw and _has_latin_text(name_raw):
        primary = name_raw.split("|", 1)[0].strip() if "|" in name_raw else name_raw
    elif name_en:
        primary = name_en
    else:
        primary = name_raw

    local_candidates = [c for c in (name_hi, name_en, name_raw) if c and c != primary]
    name_local = local_candidates[0] if local_candidates else ""
    return primary, name_local


def _normalize_name_tokens(name: str, city_display_name: str) -> set[str]:
    lowered = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    cleaned = _NON_WORD_RE.sub(" ", lowered)
    stop = {"the", "hotel", "restaurant", "cafe", "museum", "jaipur", city_display_name.lower()}
    tokens = {tok for tok in cleaned.split() if tok and tok not in stop}
    return tokens or set(cleaned.split())


def _token_jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _overlap_coefficient(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def _extract_coords(element: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in element and "lon" in element:
        return float(element["lat"]), float(element["lon"])
    center = element.get("center")
    if isinstance(center, dict) and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None


def _is_valid_place_name(name: str) -> bool:
    stripped = name.strip()
    if len(stripped) < 3 or stripped.lower() in _NOISE_NAMES:
        return False
    if stripped.isdigit():
        return False
    return True


def _map_osm_category(
    tags: dict[str, str], name_lower: str
) -> tuple[PlaceCategory, str, str] | None:
    """Deterministically map OSM tags into (category, subcategory, stay_tier)."""
    tourism = tags.get("tourism", "").lower()
    historic = tags.get("historic", "").lower()
    amenity = tags.get("amenity", "").lower()
    shop = tags.get("shop", "").lower()
    leisure = tags.get("leisure", "").lower()

    if any(pat in name_lower for pat in _BUSINESS_NOISE_PATTERNS):
        return None
    if shop in _COMMERCIAL_RETAIL_SHOPS:
        return None

    # 1. Explicit attractions & museums first (prefer historic fort/palace subtype if present)
    if tourism in _ATTRACTION_TOURISM:
        if historic in _ATTRACTION_HISTORIC:
            return PlaceCategory.ATTRACTION, _ATTRACTION_HISTORIC[historic], ""
        return PlaceCategory.ATTRACTION, _ATTRACTION_TOURISM[tourism], ""

    # 2. Stays (skip non-tourist student PGs)
    if tourism in _STAY_TOURISM:
        if any(kw in name_lower for kw in _STAY_NOISE_KEYWORDS):
            return None
        if any(kw in name_lower for kw in ("haveli", "palace", "heritage")):
            return PlaceCategory.STAY, "heritage_haveli", "heritage_haveli"
        if tourism == "hostel":
            return PlaceCategory.STAY, "hostel", "hostel"
        if tourism in {"guest_house", "homestay"}:
            return PlaceCategory.STAY, "guesthouse", "budget"
        stars_raw = tags.get("stars", "").strip()
        try:
            stars = float(stars_raw) if stars_raw else 0.0
        except ValueError:
            stars = 0.0
        if stars >= 4.0 or any(
            kw in name_lower
            for kw in ("marriott", "oberoi", "taj", "leela", "hyatt", "itc", "fairmont", "radisson")
        ):
            return PlaceCategory.STAY, "luxury_hotel", "luxury"
        if stars >= 3.0 or tourism == "resort":
            return PlaceCategory.STAY, "mid_hotel", "mid"
        return PlaceCategory.STAY, "budget_hotel", "budget"

    # 3. Historic forts, monuments, stepwells, palaces (avoid classifying temples tagged historic=castle)
    if historic in _ATTRACTION_HISTORIC:
        if any(kw in name_lower for kw in ("temple", "mandir", "mosque", "masjid")):
            return PlaceCategory.ATTRACTION, "temple_spiritual", ""
        return PlaceCategory.ATTRACTION, _ATTRACTION_HISTORIC[historic], ""

    # 4. Food & drink (skip multinational QSR/coffee chains)
    if amenity in _FOOD_AMENITY:
        if any(ck in name_lower for ck in _CHAIN_KEYWORDS):
            return None
        if amenity == "cafe":
            return PlaceCategory.FOOD, "cafe", ""
        if amenity in {"fast_food", "food_court", "ice_cream"}:
            return PlaceCategory.FOOD, "street_food", ""
        if any(kw in name_lower for kw in ("fine dining", "palace", "baradari", "suvarna", "peshawri")):
            return PlaceCategory.FOOD, "fine_dining", ""
        return PlaceCategory.FOOD, "casual_dining", ""

    if shop in _FOOD_SHOP:
        return PlaceCategory.FOOD, "sweets_snacks", ""

    # 5. Bazaars & handicrafts
    if (
        amenity == "marketplace"
        or shop in {"bazaar", "craft", "handicraft"}
        or ("bazar" in name_lower or "bazaar" in name_lower)
    ):
        return PlaceCategory.ATTRACTION, "bazaar_shopping", ""

    # 6. Notable places of worship (avoid tiny neighborhood shrines unless well-documented)
    if amenity == "place_of_worship":
        has_notability = any(
            tags.get(k)
            for k in ("wikidata", "wikipedia", "wikimedia_commons", "heritage", "website", "url")
        )
        if not has_notability and name_lower.strip() in _GENERIC_SHRINE_EXACT:
            return None
        if has_notability or any(kw in name_lower for kw in _WORSHIP_KEYWORDS):
            if has_notability or len(name_lower.split()) >= 2:
                return PlaceCategory.ATTRACTION, "temple_spiritual", ""
        return None

    # 7. Civic parks & historic gardens (exclude residential colony parks/grounds)
    if leisure in {"park", "garden"}:
        if any(pat in name_lower for pat in _PARK_NOISE_PATTERNS):
            return None
        has_notability = any(
            tags.get(k)
            for k in ("wikidata", "wikipedia", "wikimedia_commons", "heritage", "tourism", "historic", "website", "url")
        )
        is_civic = any(kw in name_lower for kw in _CIVIC_GARDEN_KEYWORDS)
        if has_notability or is_civic:
            return PlaceCategory.ATTRACTION, "park_garden", ""
        return None

    return None


def _compute_richness_score(tags: dict[str, str], subcategory: str) -> int:
    """Compute transparent 0..100 OSM metadata + heritage significance score."""
    score = 0
    if tags.get("wikidata") or tags.get("wikipedia"):
        score += 28
    if tags.get("heritage:operator") == "whc" or tags.get("ref:whc"):
        score += 18
    if tags.get("opening_hours"):
        score += 12
    if tags.get("website") or tags.get("contact:website") or tags.get("url") or tags.get("heritage:website"):
        score += 8
    if tags.get("phone") or tags.get("contact:phone"):
        score += 6
    if tags.get("wikimedia_commons") or (
        "commons.wikimedia.org" in tags.get("image", "").lower()
    ):
        score += 10
    if tags.get("addr:street") or tags.get("addr:full"):
        score += 6

    secondary_keys = ("name:en", "cuisine", "fee", "wheelchair", "stars")
    present_secondary = sum(1 for k in secondary_keys if tags.get(k))
    score += min(10, present_secondary * 4)

    if subcategory in {"fort_palace", "monument", "museum", "heritage_haveli", "landmark"}:
        score += 22
    elif subcategory in {"temple_spiritual", "viewpoint", "bazaar_shopping", "stepwell", "heritage_site"}:
        score += 10

    return min(100, score)


def _confidence_from_score(score: int) -> ConfidenceLevel:
    if score >= 45:
        return ConfidenceLevel.HIGH
    if score >= 20:
        return ConfidenceLevel.MEDIUM
    return ConfidenceLevel.LOW


def _assemble_address(tags: dict[str, str]) -> str:
    if tags.get("addr:full"):
        return tags["addr:full"].strip()
    parts = [
        tags.get("addr:housenumber", "").strip(),
        tags.get("addr:street", "").strip(),
        tags.get("addr:suburb", "").strip() or tags.get("addr:neighbourhood", "").strip(),
        tags.get("addr:postcode", "").strip(),
    ]
    return ", ".join(p for p in parts if p)


def _normalize_hhmm(raw: str, is_close: bool = False) -> str | None:
    hh_str, mm_str = raw.split(":")
    hh, mm = int(hh_str), int(mm_str)
    if is_close and hh == 24 and mm == 0:
        return "23:59"
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return None


def _expand_day_spec(spec: str) -> list[int]:
    """Expand OSM weekday expressions such as 'Mo-Fr', 'Tu-Su', or 'Sa,Su' into weekday ints 0..6."""
    indices: list[int] = []
    for part in spec.split(","):
        token = part.strip().lower()
        if not token:
            continue
        if token == "daily":
            return [0, 1, 2, 3, 4, 5, 6]
        if "-" in token:
            bits = token.split("-", 1)
            start = _WEEKDAY_ALIASES.get(bits[0].strip())
            end = _WEEKDAY_ALIASES.get(bits[1].strip())
            if start is not None and end is not None:
                if start <= end:
                    indices.extend(range(start, end + 1))
                else:
                    indices.extend(list(range(start, 7)) + list(range(0, end + 1)))
        elif token in _WEEKDAY_ALIASES:
            indices.append(_WEEKDAY_ALIASES[token])
    return list(dict.fromkeys(indices))


def parse_osm_opening_hours(
    opening_hours_osm: str, subcategory: str
) -> tuple[str, str, bool, dict[str, str], list[int]]:
    """Parse OSM opening_hours string into open/close, estimate flag, weekday map, and closed days."""
    raw = opening_hours_osm.strip()
    if raw:
        if raw.upper() == "24/7":
            by_day = {d: "00:00-23:59" for d in _WEEKDAY_ORDER}
            return "00:00", "23:59", False, by_day, []

        # Parse multi-clause weekday rules e.g. 'Mo-Su 09:00-17:30; Tu off' or 'Mo-Sa 09:30-17:00'
        clauses = [c.strip() for c in raw.split(";") if c.strip()]
        by_day_idx: dict[int, str] = {}
        first_open: str | None = None
        first_close: str | None = None
        parsed_any = False

        for clause in clauses:
            off_match = re.match(
                r"^([A-Za-z,\-\s]+?)\s+(?:off|closed)$",
                clause,
                re.IGNORECASE,
            )
            if off_match:
                for d_idx in _expand_day_spec(off_match.group(1)):
                    by_day_idx[d_idx] = "closed"
                    parsed_any = True
                continue

            time_match = re.match(
                r"^(?:([A-Za-z,\-]+)\s+)?(\d{1,2}:\d{2})(?:\s*(?:AM|PM))?\s*-\s*(\d{1,2}:\d{2})(?:\s*(?:AM|PM))?$",
                clause,
                re.IGNORECASE,
            )
            if time_match:
                day_spec = (time_match.group(1) or "").strip()
                open_t = _normalize_hhmm(time_match.group(2), is_close=False)
                close_t = _normalize_hhmm(time_match.group(3), is_close=True)
                if open_t and close_t and (close_t > open_t or close_t in {"00:00", "01:00", "02:00"}):
                    eff_close = "23:59" if close_t <= open_t else close_t
                    days = _expand_day_spec(day_spec) if day_spec else list(range(7))
                    if not days:
                        continue
                    for d_idx in days:
                        by_day_idx[d_idx] = f"{open_t}-{eff_close}"
                    if first_open is None:
                        first_open, first_close = open_t, eff_close
                    parsed_any = True

        if parsed_any and first_open and first_close:
            hours_map = {
                _WEEKDAY_ORDER[i]: by_day_idx.get(i, "closed")
                for i in range(7)
            }
            closed_days = [i for i in range(7) if hours_map[_WEEKDAY_ORDER[i]] == "closed"]
            return first_open, first_close, False, hours_map, closed_days

    default_open, default_close = _CATEGORY_DEFAULT_HOURS.get(subcategory, ("09:00", "18:00"))
    return default_open, default_close, True, {}, []


def _resolve_hours(
    opening_hours_osm: str, subcategory: str
) -> tuple[str, str, bool]:
    """Return (typical_open_time, typical_close_time, hours_is_estimate)."""
    open_t, close_t, is_est, _by_day, _closed = parse_osm_opening_hours(
        opening_hours_osm, subcategory
    )
    return open_t, close_t, is_est


def _derive_vibes(category: PlaceCategory, subcategory: str, tags: dict[str, str], name_lower: str) -> list[str]:
    vibes: list[str] = []
    if subcategory in {"fort_palace", "monument", "heritage_site", "stepwell", "heritage_gate", "heritage_haveli", "landmark"}:
        vibes.extend(["heritage", "photography"])
    if subcategory in {"museum", "art_gallery"}:
        vibes.extend(["art_culture", "heritage"])
    if subcategory == "temple_spiritual":
        vibes.extend(["spiritual", "heritage"])
    if subcategory in {"park_garden", "viewpoint", "zoo_wildlife"}:
        vibes.extend(["nature", "photography"])
    if subcategory == "bazaar_shopping":
        vibes.extend(["shopping", "heritage"])
    if category == PlaceCategory.FOOD:
        vibes.append("food")
        if "rooftop" in name_lower or "bar" in name_lower or tags.get("bar") == "yes":
            vibes.append("nightlife")
        if subcategory == "street_food":
            vibes.append("shopping")
    if category == PlaceCategory.STAY and not vibes:
        vibes.append("heritage" if subcategory == "heritage_haveli" else "wellness")
    if not vibes:
        vibes.append("heritage")
    return list(dict.fromkeys(vibes))


def _derive_suitable_groups(category: PlaceCategory, subcategory: str) -> list[str]:
    if subcategory == "hostel":
        return ["solo", "group"]
    if subcategory in {"fort_palace", "viewpoint", "stepwell"}:
        return ["solo", "couple", "family", "group"]
    if subcategory == "temple_spiritual":
        return ["solo", "couple", "family", "group", "seniors"]
    if category == PlaceCategory.FOOD:
        return ["solo", "couple", "family", "group", "kids", "seniors"]
    return ["solo", "couple", "family", "group", "seniors"]


def _derive_diet_tags(category: PlaceCategory, subcategory: str, tags: dict[str, str], name_lower: str) -> list[str]:
    if category != PlaceCategory.FOOD:
        return []
    diet: list[str] = []
    cuisine = tags.get("cuisine", "").lower()
    if tags.get("diet:vegetarian") in {"yes", "only"} or "veg" in name_lower or subcategory == "sweets_snacks":
        diet.append("veg")
    if tags.get("diet:vegan") in {"yes", "only"}:
        diet.append("vegan")
    if tags.get("diet:jain") in {"yes", "only"}:
        diet.append("jain_friendly")
    if subcategory == "street_food":
        diet.append("street_food")
    if subcategory == "sweets_snacks":
        diet.append("sweets")
    if subcategory == "cafe" or "coffee" in cuisine:
        diet.append("cafe")
    if any(k in cuisine or k in name_lower for k in ("rajasthani", "indian", "thali", "dal", "kachori", "lassi")):
        diet.append("rajasthani")
    if not diet:
        diet.append("veg" if "pure veg" in name_lower else "casual")
    return list(dict.fromkeys(diet))


def _derive_best_time(category: PlaceCategory, subcategory: str) -> BestTimeOfDay:
    if subcategory in {"fort_palace", "stepwell", "temple_spiritual", "park_garden"}:
        return BestTimeOfDay.MORNING
    if subcategory in {"viewpoint", "bazaar_shopping"}:
        return BestTimeOfDay.EVENING
    if subcategory in {"museum", "art_gallery", "zoo_wildlife"}:
        return BestTimeOfDay.MORNING
    if category == PlaceCategory.FOOD:
        return BestTimeOfDay.EVENING if subcategory in {"casual_dining", "fine_dining", "street_food"} else BestTimeOfDay.ANY
    return BestTimeOfDay.ANY


def _derive_mobility(subcategory: str, tags: dict[str, str]) -> MobilityAccess:
    wc = tags.get("wheelchair", "").lower()
    if wc == "yes":
        return MobilityAccess.EASY
    if wc == "no":
        return MobilityAccess.MODERATE_STAIRS
    if subcategory in {"fort_palace", "viewpoint", "stepwell"}:
        return MobilityAccess.MODERATE_STAIRS
    if subcategory in {"museum", "art_gallery", "park_garden", "cafe", "mid_hotel", "luxury_hotel"}:
        return MobilityAccess.EASY
    return MobilityAccess.UNKNOWN


def _derive_indoor_outdoor(category: PlaceCategory, subcategory: str) -> IndoorOutdoor:
    if category in {PlaceCategory.STAY, PlaceCategory.FOOD}:
        return IndoorOutdoor.INDOOR if subcategory != "street_food" else IndoorOutdoor.MIXED
    if subcategory in {"museum", "art_gallery"}:
        return IndoorOutdoor.INDOOR
    if subcategory in {"park_garden", "viewpoint", "bazaar_shopping", "stepwell", "zoo_wildlife"}:
        return IndoorOutdoor.OUTDOOR
    return IndoorOutdoor.MIXED


def _derive_crowd_level(score: int, subcategory: str) -> CrowdLevel:
    if score >= 50 or subcategory in {"fort_palace", "bazaar_shopping"}:
        return CrowdLevel.HIGH
    if score >= 20:
        return CrowdLevel.MEDIUM
    return CrowdLevel.LOW


def _element_to_candidate(
    element: dict[str, Any], city_cfg: CityConfig
) -> tuple[Place, dict[str, str], int] | None:
    tags_raw = element.get("tags") or {}
    tags: dict[str, str] = {str(k): str(v) for k, v in tags_raw.items() if v is not None}

    coords = _extract_coords(element)
    if coords is None:
        return None
    lat, lon = coords
    if not city_cfg.bbox.contains(lat, lon):
        return None

    name, name_local = _select_display_names(tags)
    if not _is_valid_place_name(name):
        return None

    name_lower = name.lower()
    mapped = _map_osm_category(tags, name_lower)
    if mapped is None:
        return None
    category, subcategory, stay_tier = mapped

    osm_type_str = str(element.get("type", "node")).lower()
    if osm_type_str not in {"node", "way", "relation"}:
        return None
    osm_type = OsmType(osm_type_str)
    osm_id = int(element["id"])
    osm_ref = f"{osm_type.value[0]}{osm_id}"

    richness = _compute_richness_score(tags, subcategory)
    confidence = _confidence_from_score(richness)

    # Filter bare un-enriched food/stay pins with zero secondary details
    if category in {PlaceCategory.FOOD, PlaceCategory.STAY} and richness == 0:
        has_any_detail = any(
            tags.get(k)
            for k in ("cuisine", "stars", "brand", "addr:street", "addr:suburb", "opening_hours", "phone", "website", "internet_access")
        )
        if not has_any_detail and osm_type == OsmType.NODE:
            return None

    area = assign_zone(lat, lon, tags, city_cfg)
    address = _assemble_address(tags)

    opening_hours_osm = tags.get("opening_hours", "").strip()
    open_t, close_t, hours_est, hours_by_day, closed_days = parse_osm_opening_hours(
        opening_hours_osm, subcategory
    )

    estimated_fields: list[str] = []
    if hours_est:
        estimated_fields.append("typical_hours")

    # Pricing & entry fees: NEVER invent exact fees!
    fee_tag = tags.get("fee", "").strip().lower()
    entry_fee_inr: int | None = None
    price_min_inr: int | None = None
    price_max_inr: int | None = None
    budget_tier = BudgetTier.UNKNOWN
    price_is_estimate = True

    if category == PlaceCategory.ATTRACTION:
        if fee_tag == "no" or subcategory in {"park_garden", "temple_spiritual", "bazaar_shopping", "heritage_gate"}:
            if fee_tag == "no":
                entry_fee_inr = 0
                budget_tier = BudgetTier.FREE
                price_is_estimate = False
            else:
                budget_tier = BudgetTier.FREE
                estimated_fields.append("entry_fee")
        else:
            estimated_fields.append("entry_fee")
            budget_tier = BudgetTier.MID if subcategory in {"fort_palace", "museum"} else BudgetTier.BUDGET
    elif category == PlaceCategory.STAY:
        budget_tier, price_min_inr, price_max_inr = _STAY_PRICE_ESTIMATES.get(
            subcategory, (BudgetTier.BUDGET, 1200, 3000)
        )
        estimated_fields.append("price_range")
    elif category == PlaceCategory.FOOD:
        budget_tier, price_min_inr, price_max_inr = _FOOD_PRICE_ESTIMATES.get(
            subcategory, (BudgetTier.MID, 300, 900)
        )
        estimated_fields.append("price_range")

    duration_min = _ESTIMATED_DURATION_MIN.get(subcategory, 0)
    if duration_min > 0:
        estimated_fields.append("duration")
    estimated_fields.append("crowd_level")

    wikimedia_commons = tags.get("wikimedia_commons", "").strip()
    if not wikimedia_commons and "commons.wikimedia.org" in tags.get("image", "").lower():
        wikimedia_commons = tags["image"].strip()
    image_attribution = (
        "Wikimedia Commons (via OpenStreetMap tag; verify license)"
        if wikimedia_commons
        else ""
    )

    website = (
        tags.get("website")
        or tags.get("contact:website")
        or tags.get("url")
        or tags.get("heritage:website")
        or ""
    ).strip()

    summary_keys = ("tourism", "historic", "amenity", "shop", "cuisine", "stars", "wheelchair", "fee", "wikipedia", "ref:whc")
    osm_tags_summary = json.dumps(
        {k: tags[k] for k in summary_keys if k in tags},
        ensure_ascii=False,
        sort_keys=True,
    )

    tag_bits = [f"{k}={tags[k]}" for k in ("historic", "tourism", "amenity", "cuisine") if k in tags]
    short_description = (
        f"{subcategory.replace('_', ' ').title()} in {area}"
        + (f" ({', '.join(tag_bits[:3])})" if tag_bits else "")
        + "."
    )

    place = Place(
        place_id=f"{city_cfg.city_id}-{category.value}-{_slugify(name)}-{osm_ref}",
        city=city_cfg.city_id,
        name=name,
        name_local=name_local,
        category=category,
        subcategory=subcategory,
        lat=round(lat, 6),
        lon=round(lon, 6),
        area=area,
        address=address,
        vibes=_derive_vibes(category, subcategory, tags, name_lower),
        suitable_groups=_derive_suitable_groups(category, subcategory),
        stay_tier=stay_tier,
        diet_tags=_derive_diet_tags(category, subcategory, tags, name_lower),
        budget_tier=budget_tier,
        price_min_inr=price_min_inr,
        price_max_inr=price_max_inr,
        entry_fee_inr=entry_fee_inr,
        price_is_estimate=price_is_estimate,
        opening_hours_osm=opening_hours_osm,
        typical_open_time=open_t,
        typical_close_time=close_t,
        hours_is_estimate=hours_est,
        opening_hours_by_day=hours_by_day,
        closed_weekdays=closed_days,
        best_time_of_day=_derive_best_time(category, subcategory),
        estimated_duration_min=duration_min,
        mobility_access=_derive_mobility(subcategory, tags),
        crowd_level=_derive_crowd_level(richness, subcategory),
        indoor_outdoor=_derive_indoor_outdoor(category, subcategory),
        phone=(tags.get("phone") or tags.get("contact:phone") or "").strip(),
        website=website,
        wikidata_id=tags.get("wikidata", "").strip(),
        wikimedia_commons=wikimedia_commons,
        image_attribution=image_attribution,
        osm_type=osm_type,
        osm_id=osm_id,
        osm_tags_summary=osm_tags_summary,
        short_description=short_description,
        estimated_fields=estimated_fields,
        popularity_rank_score=richness,
        source="osm:overpass",
        verified=False,
        last_verified_date="",
        confidence=confidence,
    )
    type_priority = {OsmType.RELATION: 3, OsmType.WAY: 2, OsmType.NODE: 1}.get(osm_type, 0)
    return place, tags, type_priority


def _merge_duplicate_metadata(winner: Place, donor: Place) -> Place:
    """Copy non-empty factual OSM fields from a merged duplicate into the canonical Place."""
    updates: dict[str, Any] = {}
    for field_name in ("name_local", "address", "phone", "website", "wikidata_id", "wikimedia_commons", "image_attribution"):
        if not getattr(winner, field_name) and getattr(donor, field_name):
            updates[field_name] = getattr(donor, field_name)

    if not winner.opening_hours_osm and donor.opening_hours_osm:
        updates["opening_hours_osm"] = donor.opening_hours_osm
        updates["typical_open_time"] = donor.typical_open_time
        updates["typical_close_time"] = donor.typical_close_time
        updates["hours_is_estimate"] = donor.hours_is_estimate
        updates["opening_hours_by_day"] = donor.opening_hours_by_day
        updates["closed_weekdays"] = donor.closed_weekdays
        if not donor.hours_is_estimate and "typical_hours" in winner.estimated_fields:
            updates["estimated_fields"] = [
                f for f in winner.estimated_fields if f != "typical_hours"
            ]

    if winner.entry_fee_inr is None and donor.entry_fee_inr is not None:
        updates["entry_fee_inr"] = donor.entry_fee_inr
        updates["price_is_estimate"] = donor.price_is_estimate

    # Promote canonical richness score if donor brought extra metadata
    if donor.popularity_rank_score > winner.popularity_rank_score:
        updates["popularity_rank_score"] = donor.popularity_rank_score
        updates["confidence"] = donor.confidence

    if not updates:
        return winner
    return winner.model_copy(update=updates)


def _load_media_map(
    city_cfg: CityConfig, repo_root: Path | None = None
) -> dict[str, dict[str, str]]:
    """Load optional city Wikimedia Commons attribution snapshot keyed by wikidata_id."""
    bundle = _load_media_bundle(city_cfg, repo_root=repo_root)
    by_qid = bundle.get("by_wikidata_id", {})
    return by_qid if isinstance(by_qid, dict) else {}


def _load_media_bundle(
    city_cfg: CityConfig, repo_root: Path | None = None
) -> dict:
    """Load full city Wikimedia Commons media manifest (by_wikidata_id, by_place_id, by_subcategory)."""
    if not getattr(city_cfg, "curated_media_json", ""):
        return {}
    path = city_cfg.resolve_path(city_cfg.curated_media_json, repo_root=repo_root)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except Exception:
        return {}


def _load_landmarks_overlay(
    city_cfg: CityConfig, repo_root: Path | None = None
) -> dict[str, Any]:
    """Load optional city curated landmarks, typo fixes, and noise exclusions."""
    rel = getattr(city_cfg, "curated_landmarks_json", "")
    if not rel:
        return {}
    path = city_cfg.resolve_path(rel, repo_root=repo_root)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except Exception:
        return {}


def _apply_landmark_overlay(place: Place, overlay: dict[str, Any]) -> Place | None:
    """Apply curated excludes, spelling normalizations, flagship highlights, and food boosts."""
    if not overlay:
        return place
    excludes = {str(n).strip().lower() for n in overlay.get("exclude_name_exact", [])}
    if place.name.strip().lower() in excludes:
        return None

    rename_map = overlay.get("rename_map", {})
    cleaned_name = str(rename_map.get(place.name, place.name)).strip()
    updates: dict[str, Any] = {}
    if cleaned_name != place.name:
        updates["name"] = cleaned_name

    name_l = cleaned_name.lower()

    if place.category == PlaceCategory.ATTRACTION:
        for spec in overlay.get("must_see_landmarks", []):
            aliases = [str(a).lower() for a in spec.get("aliases", [])]
            canonical_l = str(spec.get("name", "")).lower()
            if name_l == canonical_l or any(alias and alias in name_l for alias in aliases):
                prominence = int(spec.get("prominence", place.popularity_rank_score))
                new_score = max(place.popularity_rank_score, prominence)
                updates["popularity_rank_score"] = min(100, new_score)
                updates["confidence"] = ConfidenceLevel.HIGH
                if spec.get("is_must_see", False):
                    updates["is_must_see"] = True
                if spec.get("is_evening_experience", False):
                    updates["is_evening_experience"] = True
                if spec.get("subcategory"):
                    updates["subcategory"] = str(spec["subcategory"])
                if spec.get("best_time_of_day"):
                    updates["best_time_of_day"] = BestTimeOfDay(str(spec["best_time_of_day"]))
                if spec.get("short_description"):
                    updates["short_description"] = str(spec["short_description"])
                if spec.get("safety_note"):
                    updates["safety_note"] = str(spec["safety_note"])
                if spec.get("estimated_duration_min"):
                    updates["estimated_duration_min"] = int(spec["estimated_duration_min"])
                # Remove distance-killing template ambiguity on must-see palaces/viewpoints
                if spec.get("is_evening_experience") and "nightlife" not in place.vibes:
                    vibes = list(dict.fromkeys([*place.vibes, "photography"]))
                    updates["vibes"] = vibes
                break

    elif place.category == PlaceCategory.FOOD:
        iconic_kws = [str(k).lower() for k in overlay.get("iconic_local_food", [])]
        if any(k and k in name_l for k in iconic_kws):
            updates["popularity_rank_score"] = min(100, max(place.popularity_rank_score + 22, 68))
            updates["confidence"] = ConfidenceLevel.HIGH
            updates["diet_tags"] = list(dict.fromkeys([*place.diet_tags, "local_favourite"]))

    if not updates:
        return place
    return place.model_copy(update=updates)


def clean_overpass_payload(
    payload: dict[str, Any],
    city_cfg: CityConfig,
    repo_root: Path | None = None,
) -> list[Place]:
    """Transform raw Overpass JSON elements into deduplicated, validated Place records."""
    media_by_qid = _load_media_map(city_cfg, repo_root=repo_root)
    media_bundle = _load_media_bundle(city_cfg, repo_root=repo_root)
    by_place = media_bundle.get("by_place_id", {})
    by_subcat = media_bundle.get("by_subcategory", {})
    landmarks_overlay = _load_landmarks_overlay(city_cfg, repo_root=repo_root)
    candidates: list[tuple[Place, int, set[str]]] = []
    for element in payload.get("elements", []):
        converted = _element_to_candidate(element, city_cfg)
        if converted is None:
            continue
        place, _tags, type_priority = converted
        enriched = _apply_landmark_overlay(place, landmarks_overlay)
        if enriched is None:
            continue
        place = enriched
        if not place.wikimedia_commons:
            media = None
            if isinstance(by_place, dict):
                media = by_place.get(place.place_id)
            if not media and place.wikidata_id:
                media = media_by_qid.get(place.wikidata_id)
            if not media and isinstance(by_subcat, dict):
                pool = by_subcat.get(place.subcategory) or by_subcat.get(place.category.value)
                if isinstance(pool, list) and pool:
                    idx = sum((i + 1) * ord(ch) for i, ch in enumerate(place.place_id)) % len(pool)
                    media = pool[idx]
            if isinstance(media, dict) and media.get("thumb_url"):
                place = place.model_copy(
                    update={
                        "wikimedia_commons": str(media["thumb_url"]),
                        "image_attribution": str(
                            media.get("attribution", "Wikimedia Commons (license-verified)")
                        ),
                    }
                )
        tokens = _normalize_name_tokens(place.name, city_cfg.display_name)
        candidates.append((place, type_priority, tokens))

    # Deterministic richness-first order so the richest OSM object wins deduplication
    candidates.sort(
        key=lambda item: (
            -item[0].popularity_rank_score,
            -item[1],
            item[0].name.lower(),
            item[0].place_id,
        )
    )

    kept_by_cat: dict[PlaceCategory, list[tuple[Place, set[str]]]] = {
        cat: [] for cat in PlaceCategory
    }

    for place, _prio, tokens in candidates:
        bucket = kept_by_cat[place.category]
        merged = False
        for idx, (existing, ex_tokens) in enumerate(bucket):
            dist_m = haversine_meters(place.lat, place.lon, existing.lat, existing.lon)
            exact_norm = place.name.strip().lower() == existing.name.strip().lower()
            jaccard = _token_jaccard(tokens, ex_tokens)
            overlap = _overlap_coefficient(tokens, ex_tokens)
            is_dup = (
                (exact_norm and dist_m <= 500.0)
                or (jaccard >= 0.80 and dist_m <= 150.0)
                or (overlap >= 0.99 and dist_m <= 60.0 and len(tokens & ex_tokens) >= 2)
            )
            if is_dup:
                bucket[idx] = (_merge_duplicate_metadata(existing, place), ex_tokens)
                merged = True
                break
        if not merged:
            bucket.append((place, tokens))

    all_places: list[Place] = []
    for cat in (PlaceCategory.ATTRACTION, PlaceCategory.STAY, PlaceCategory.FOOD, PlaceCategory.TIP):
        cat_places = [p for p, _tok in kept_by_cat[cat]]
        cat_places.sort(key=lambda p: (-p.popularity_rank_score, p.name.lower(), p.place_id))
        all_places.extend(cat_places)

    return all_places


def write_places_csv(places: list[Place], output_path: Path) -> None:
    """Write validated Place records to CSV with stable column order."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=PLACE_CSV_COLUMNS)
        writer.writeheader()
        for place in places:
            writer.writerow(place.to_csv_row())


def select_top_for_verification(
    places: list[Place],
    attraction_limit: int = 30,
    food_limit: int = 15,
    stay_limit: int = 15,
) -> list[Place]:
    """Select balanced ~60 highest-ranked places for owner manual verification."""
    limits = {
        PlaceCategory.ATTRACTION: attraction_limit,
        PlaceCategory.FOOD: food_limit,
        PlaceCategory.STAY: stay_limit,
    }
    selected: list[Place] = []
    for cat, limit in limits.items():
        bucket = [p for p in places if p.category == cat]
        bucket.sort(key=lambda p: (-p.popularity_rank_score, p.name.lower(), p.place_id))
        selected.extend(bucket[:limit])
    return selected


def generate_verify_markdown(
    places: list[Place],
    city_cfg: CityConfig,
    output_path: Path,
    attraction_limit: int = 30,
    food_limit: int = 15,
    stay_limit: int = 15,
) -> int:
    """Generate data/VERIFY_ME.md checklist table for the top ~60 places."""
    top_places = select_top_for_verification(
        places,
        attraction_limit=attraction_limit,
        food_limit=food_limit,
        stay_limit=stay_limit,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [
        f"# {city_cfg.display_name} Verification Checklist (`VERIFY_ME.md`)",
        "",
        f"> Generated deterministically from `{city_cfg.places_csv}`. **Total items to verify: {len(top_places)}** "
        f"(Attractions: {sum(1 for p in top_places if p.category == PlaceCategory.ATTRACTION)}, "
        f"Food: {sum(1 for p in top_places if p.category == PlaceCategory.FOOD)}, "
        f"Stays: {sum(1 for p in top_places if p.category == PlaceCategory.STAY)}).",
        "",
        "## How to Verify",
        "1. Confirm **Opening Hours & Weekday Closures** (`opening_hours_osm` or current gate timings).",
        "2. Confirm **Price Range (INR)** per meal / per night or **Entry Fee (INR)** (Indian / Student / Foreign tourist).",
        "3. Confirm **Accessibility** (`easy` / `moderate_stairs` / `steep_climb`) and mark **Status** honestly.",
        "4. Once confirmed in `places.csv`, set `verified = true`, `verification_status = verified`, and `last_verified_date = YYYY-MM-DD`.",
        "",
        "| Done | Rank | Status | Category | Name | Area | Hours / Closed Days | Fee / Price Est. (INR) | Accessibility | Coords (OSM) | `place_id` |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    for idx, p in enumerate(top_places, start=1):
        check = "[x]" if p.verified else "[ ]"
        status_badge = "VERIFIED" if p.verified else p.verification_status.upper()
        must_badge = " ★ MUST-SEE" if p.is_must_see else ""
        hours_col = (
            f"`{p.opening_hours_osm}`"
            if p.opening_hours_osm
            else f"EST `{p.typical_open_time}-{p.typical_close_time}`"
        )
        if p.category == PlaceCategory.ATTRACTION:
            price_col = (
                "Free (OSM)"
                if p.entry_fee_inr == 0
                else (f"₹{p.entry_fee_inr}" if p.entry_fee_inr is not None else "VERIFY FEE")
            )
        elif p.price_min_inr is not None and p.price_max_inr is not None:
            price_col = f"EST ₹{p.price_min_inr}–₹{p.price_max_inr}"
        else:
            price_col = "VERIFY PRICE"
        osm_url = (
            f"https://www.openstreetmap.org/{p.osm_type.value}/{p.osm_id}"
            if p.osm_id
            else ""
        )
        coords_col = f"[{p.lat:.4f}, {p.lon:.4f}]({osm_url})" if osm_url else f"{p.lat:.4f}, {p.lon:.4f}"
        safe_name = p.name.replace("|", "/")
        lines.append(
            f"| {check} | {idx} (S={p.popularity_rank_score}){must_badge} | `{status_badge}` | `{p.category.value}/{p.subcategory}` | "
            f"**{safe_name}** | {p.area} | {hours_col} | {price_col} | `{p.mobility_access.value}` | {coords_col} | `{p.place_id}` |"
        )

    lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return len(top_places)


@dataclass
class ValidationReport:
    """Summary and errors from validating a city's places dataset."""

    city_id: str
    total_places: int = 0
    counts_by_category: dict[str, int] = field(default_factory=dict)
    counts_by_confidence: dict[str, int] = field(default_factory=dict)
    verified_count: int = 0
    osm_hours_count: int = 0
    wikidata_count: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return len(self.errors) == 0


def validate_city_dataset(
    city_id: str, repo_root: Path | None = None
) -> ValidationReport:
    """Validate places.csv against schema, bounds, provenance, and volume gates."""
    root = repo_root or get_repo_root()
    city_cfg = load_city_config(city_id, repo_root=root)
    csv_path = city_cfg.resolve_path(city_cfg.places_csv, repo_root=root)

    report = ValidationReport(city_id=city_id)
    if not csv_path.exists():
        report.errors.append(f"Missing CSV file: {csv_path}")
        return report

    seen_ids: set[str] = set()
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != PLACE_CSV_COLUMNS:
            report.errors.append(
                f"CSV header mismatch. Expected {PLACE_CSV_COLUMNS}, got {reader.fieldnames}"
            )
            return report

        for line_no, row in enumerate(reader, start=2):
            try:
                place = Place.from_csv_row(row)
            except Exception as exc:
                report.errors.append(f"Line {line_no}: schema error: {exc}")
                continue

            if place.city != city_cfg.city_id:
                report.errors.append(
                    f"Line {line_no} ({place.place_id}): city={place.city!r} != {city_cfg.city_id!r}"
                )

            if place.place_id in seen_ids:
                report.errors.append(f"Line {line_no}: duplicate place_id {place.place_id!r}")
            seen_ids.add(place.place_id)

            if not city_cfg.bbox.contains(place.lat, place.lon):
                report.errors.append(
                    f"Line {line_no} ({place.place_id}): coords ({place.lat}, {place.lon}) outside city bbox"
                )

            report.total_places += 1
            cat_key = place.category.value
            conf_key = place.confidence.value
            report.counts_by_category[cat_key] = report.counts_by_category.get(cat_key, 0) + 1
            report.counts_by_confidence[conf_key] = report.counts_by_confidence.get(conf_key, 0) + 1
            if place.verified:
                report.verified_count += 1
            if place.opening_hours_osm:
                report.osm_hours_count += 1
            if place.wikidata_id:
                report.wikidata_count += 1

    if report.total_places < city_cfg.min_places_threshold:
        report.errors.append(
            f"Loaded {report.total_places} places, below threshold {city_cfg.min_places_threshold}"
        )

    for required_cat in ("attraction", "food", "stay"):
        if report.counts_by_category.get(required_cat, 0) < 10:
            report.errors.append(
                f"Category {required_cat!r} has too few records: {report.counts_by_category.get(required_cat, 0)}"
            )

    return report
