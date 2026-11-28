"""Natural-language preference parser with optional LLM support and deterministic fallback.

The LLM is used ONLY to map free-form text into a validated TripProfileInput JSON object.
If no API key is set or any network/validation error occurs, the deterministic
rule-based parser runs automatically so the application works 100% offline.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config.settings import Settings, get_settings
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    MobilityNeed,
    NLParseResponse,
    ParserMode,
    SeasonPref,
    StayTierPref,
    TravelGroupType,
    TripPace,
    TripProfileInput,
    VibeTag,
)

_NUMBER_WORDS: dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "couple": 2,
}

_DURATION_DAYS_RE = re.compile(
    r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:days?|d)\b"
)
_DURATION_NIGHTS_RE = re.compile(
    r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s*nights?\b"
)
_GROUP_COUNT_RE = re.compile(
    r"\b(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten)\s*"
    r"(?:people|persons|adults|travelers|travellers|friends|pax|members)\b"
)
_LAKH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac)s?\b")
_THOUSAND_K_RE = re.compile(r"(\d+(?:\.\d+)?)\s*k\b")
_INR_PREFIX_RE = re.compile(
    r"(?:₹|rs\.?|inr|under|below|around|budget(?:\s+of|\s+is)?)\s*(\d{3,7})\b"
)
_INR_SUFFIX_RE = re.compile(r"\b(\d{3,7})\s*(?:rs|inr|rupees)\b")

_VIBE_KEYWORDS: dict[VibeTag, tuple[str, ...]] = {
    VibeTag.HERITAGE: (
        "heritage", "fort", "forts", "palace", "palaces", "mahal", "monument",
        "monuments", "history", "historical", "architecture", "haveli", "jantar",
        "amber", "amer", "nahargarh", "jaigarh", "royal", "stepwell",
    ),
    VibeTag.SPIRITUAL: (
        "spiritual", "temple", "temples", "mandir", "religious", "darshan",
        "pilgrim", "gurudwara", "mosque", "shrine", "meditation", "peaceful",
    ),
    VibeTag.FOOD: (
        "food", "street food", "eat", "dining", "cuisine", "kachori", "lassi",
        "thali", "cafe", "cafes", "coffee", "mithai", "sweets", "foodie",
        "restaurant", "laal maas", "chaat", "breakfast",
    ),
    VibeTag.SHOPPING: (
        "shop", "shopping", "bazaar", "bazaars", "bazar", "market", "markets",
        "handicraft", "handicrafts", "textile", "textiles", "jewelry", "jewellery",
        "souvenir", "souvenirs", "block print", "johari", "bapu",
    ),
    VibeTag.NATURE: (
        "nature", "park", "parks", "garden", "gardens", "hill", "hills", "lake",
        "sunrise", "sunset", "trek", "treks", "hike", "hiking", "viewpoint",
        "wildlife", "zoo", "scenic", "outdoors",
    ),
    VibeTag.NIGHTLIFE: (
        "nightlife", "bar", "bars", "pub", "pubs", "club", "clubs", "rooftop",
        "party", "cocktail", "cocktails", "drinks", "brewery",
    ),
    VibeTag.PHOTOGRAPHY: (
        "photo", "photos", "photography", "instagram", "aesthetic", "photogenic",
        "camera", "portraits",
    ),
    VibeTag.ART_CULTURE: (
        "art", "arts", "culture", "cultural", "gallery", "museum", "museums",
        "craft", "crafts", "folk", "dance", "music", "puppet", "pottery",
    ),
}

_DEFAULT_DAILY_PER_PERSON = {
    BudgetTierPref.BUDGET: 1500,
    BudgetTierPref.MID: 3500,
    BudgetTierPref.LUXURY: 9000,
}


def _word_or_int(token: str) -> int:
    if token.isdigit():
        return int(token)
    return _NUMBER_WORDS.get(token.lower(), 3)


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    for kw in keywords:
        pattern = r"\b" + re.escape(kw) + r"\b"
        if re.search(pattern, text):
            return True
    return False


def _normalize_text(raw: str) -> str:
    text = raw.lower()
    # Remove commas inside numbers (e.g. 15,000 -> 15000)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    # Expand '1.2 lakh' -> '120000'
    text = _LAKH_RE.sub(lambda m: str(int(float(m.group(1)) * 100_000)), text)
    # Expand '15k' -> '15000'
    text = _THOUSAND_K_RE.sub(lambda m: str(int(float(m.group(1)) * 1_000)), text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


_CITY_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("jaipur", ("jaipur", "pink city", "amer")),
    ("udaipur", ("udaipur", "city of lakes", "pichola")),
    ("jodhpur", ("jodhpur", "blue city", "mehrangarh")),
    ("jaisalmer", ("jaisalmer", "golden city", "sam dunes", "sonar quila")),
    ("pushkar", ("pushkar", "brahma temple")),
)


def _detect_city_id(norm_text: str, default_city: str) -> str:
    """Detect an explicitly mentioned supported Rajasthan city from normalized text."""
    from app.config.city_loader import list_city_ids

    available = set(list_city_ids())
    for cid, phrases in _CITY_ALIASES:
        if cid in available and _contains_any(norm_text, phrases):
            return cid
    return default_city


def parse_profile_rule_based(text: str, city_id: str = "jaipur") -> NLParseResponse:
    """Deterministically extract a validated TripProfileInput from natural language."""
    norm = _normalize_text(text)
    resolved_city_id = _detect_city_id(norm, city_id)
    matched_fields: list[str] = []
    defaulted_fields: list[str] = []
    notes: list[str] = []
    if resolved_city_id != city_id:
        notes.append(f"Detected destination city '{resolved_city_id}' from description.")

    # 1. Duration (days)
    duration_days = 3
    if m_days := _DURATION_DAYS_RE.search(norm):
        duration_days = max(1, min(14, _word_or_int(m_days.group(1))))
        matched_fields.append("duration_days")
    elif m_nights := _DURATION_NIGHTS_RE.search(norm):
        duration_days = max(1, min(14, _word_or_int(m_nights.group(1)) + 1))
        matched_fields.append("duration_days")
        notes.append("Converted night count to N+1 daytime days.")
    elif _contains_any(norm, ("weekend", "short trip")):
        duration_days = 2
        matched_fields.append("duration_days")
    elif _contains_any(norm, ("one week", "a week", "weeklong", "1 week")):
        duration_days = 7
        matched_fields.append("duration_days")
    else:
        defaulted_fields.append("duration_days")

    # 2. Group type, group size & age mix
    has_seniors = _contains_any(norm, ("parents", "parent", "mom", "dad", "elderly", "senior", "seniors", "grandparents", "grandma", "grandpa"))
    has_kids = _contains_any(norm, ("kid", "kids", "child", "children", "toddler", "son", "daughter"))

    explicit_count: int | None = None
    if m_grp := _GROUP_COUNT_RE.search(norm):
        explicit_count = max(1, min(20, _word_or_int(m_grp.group(1))))

    if _contains_any(norm, ("solo", "alone", "by myself", "myself", "backpacker")):
        group_type = TravelGroupType.SOLO
        group_size = 1
        matched_fields.append("group_type")
    elif has_seniors or has_kids or _contains_any(norm, ("family",)):
        group_type = TravelGroupType.FAMILY
        group_size = explicit_count or (4 if (has_seniors and has_kids) else 3)
        matched_fields.append("group_type")
    elif _contains_any(norm, ("couple", "honeymoon", "wife", "husband", "partner", "girlfriend", "boyfriend", "romantic")):
        group_type = TravelGroupType.COUPLE
        group_size = 2
        matched_fields.append("group_type")
    elif _contains_any(norm, ("friends", "group", "squad", "gang", "colleagues", "mates")):
        group_type = TravelGroupType.GROUP
        group_size = explicit_count or 4
        matched_fields.append("group_type")
    elif explicit_count is not None:
        group_size = explicit_count
        if group_size == 1:
            group_type = TravelGroupType.SOLO
        elif group_size == 2:
            group_type = TravelGroupType.COUPLE
        else:
            group_type = TravelGroupType.GROUP
        matched_fields.append("group_type")
    else:
        group_type = TravelGroupType.COUPLE
        group_size = 2
        defaulted_fields.append("group_type")

    # 3. Budget (explicit amount or tier keywords)
    explicit_amount: int | None = None
    if m_amt := _INR_PREFIX_RE.search(norm):
        explicit_amount = int(m_amt.group(1))
    elif m_amt2 := _INR_SUFFIX_RE.search(norm):
        explicit_amount = int(m_amt2.group(1))

    is_per_day = _contains_any(norm, ("per day", "a day", "daily")) or "/day" in norm
    is_per_person = _contains_any(norm, ("per person", "each", "per head"))

    total_budget_inr: int | None = None
    budget_tier = BudgetTierPref.MID
    daily_budget_inr = _DEFAULT_DAILY_PER_PERSON[BudgetTierPref.MID] * group_size

    if explicit_amount is not None and explicit_amount >= 500:
        matched_fields.append("budget")
        if is_per_day:
            daily_budget_inr = explicit_amount * (group_size if is_per_person else 1)
            total_budget_inr = daily_budget_inr * duration_days
        else:
            total_budget_inr = explicit_amount * (group_size if is_per_person else 1)
            daily_budget_inr = max(500, round(total_budget_inr / duration_days))

        per_person_daily = daily_budget_inr / max(1, group_size)
        if per_person_daily < 2500:
            budget_tier = BudgetTierPref.BUDGET
        elif per_person_daily < 6000:
            budget_tier = BudgetTierPref.MID
        else:
            budget_tier = BudgetTierPref.LUXURY
    elif _contains_any(norm, ("luxury", "luxurious", "5 star", "five star", "splurge", "lavish", "palace stay", "royal")):
        budget_tier = BudgetTierPref.LUXURY
        daily_budget_inr = _DEFAULT_DAILY_PER_PERSON[BudgetTierPref.LUXURY] * group_size
        matched_fields.append("budget")
    elif _contains_any(norm, ("mid", "mid-range", "mid budget", "moderate budget", "comfortable", "reasonable")):
        budget_tier = BudgetTierPref.MID
        daily_budget_inr = _DEFAULT_DAILY_PER_PERSON[BudgetTierPref.MID] * group_size
        matched_fields.append("budget")
    elif _contains_any(norm, ("budget", "cheap", "shoestring", "backpack", "backpacking", "low cost", "hostel", "hostels", "affordable", "economical")):
        budget_tier = BudgetTierPref.BUDGET
        daily_budget_inr = _DEFAULT_DAILY_PER_PERSON[BudgetTierPref.BUDGET] * group_size
        matched_fields.append("budget")
    else:
        defaulted_fields.append("budget")

    # 4. Vibes
    vibes: list[VibeTag] = []
    for vibe_tag, keywords in _VIBE_KEYWORDS.items():
        if _contains_any(norm, keywords):
            vibes.append(vibe_tag)
    if vibes:
        matched_fields.append("vibes")
    else:
        vibes = [VibeTag.HERITAGE, VibeTag.FOOD]
        defaulted_fields.append("vibes")

    # 5. Pace
    if _contains_any(norm, ("relaxed", "slow", "chill", "easy", "leisure", "unhurried", "light")):
        pace = TripPace.RELAXED
        matched_fields.append("pace")
    elif _contains_any(norm, ("packed", "fast", "hectic", "whirlwind", "cover everything", "maximize", "tight schedule")):
        pace = TripPace.PACKED
        matched_fields.append("pace")
    elif _contains_any(norm, ("moderate", "balanced")):
        pace = TripPace.MODERATE
        matched_fields.append("pace")
    elif has_seniors:
        pace = TripPace.RELAXED
        matched_fields.append("pace")
        notes.append("Suggested relaxed pace for senior travelers.")
    else:
        pace = TripPace.MODERATE
        defaulted_fields.append("pace")

    # 6. Secondary specifics: mobility, diet, stay_tier, season
    secondary_matched = False

    if _contains_any(norm, ("wheelchair", "accessible", "no stairs", "knee", "limited walking", "easy access", "mobility")) or has_seniors:
        mobility = MobilityNeed.ACCESSIBLE if _contains_any(norm, ("wheelchair", "accessible", "no stairs", "knee", "limited walking")) or has_seniors else MobilityNeed.MODERATE
        if _contains_any(norm, ("wheelchair", "accessible", "no stairs", "knee", "limited walking", "mobility")):
            secondary_matched = True
    elif _contains_any(norm, ("trek", "treks", "hike", "hiking", "steep", "climb", "active", "walking tour")):
        mobility = MobilityNeed.ACTIVE
        secondary_matched = True
    else:
        mobility = MobilityNeed.MODERATE

    if _contains_any(norm, ("jain",)):
        diet = DietPreference.JAIN
        secondary_matched = True
    elif _contains_any(norm, ("vegan",)):
        diet = DietPreference.VEGAN
        secondary_matched = True
    elif _contains_any(norm, ("non-veg", "non veg", "nonveg", "meat", "chicken", "mutton", "laal maas")):
        diet = DietPreference.NON_VEG
        secondary_matched = True
    elif _contains_any(norm, ("pure veg", "vegetarian", "veg")):
        diet = DietPreference.VEG
        secondary_matched = True
    else:
        diet = DietPreference.ANY

    if _contains_any(norm, ("hostel", "hostels")):
        stay_tier = StayTierPref.HOSTEL
        secondary_matched = True
    elif _contains_any(norm, ("haveli", "heritage stay", "heritage hotel")):
        stay_tier = StayTierPref.HERITAGE_HAVELI
        secondary_matched = True
    elif _contains_any(norm, ("luxury hotel", "luxury palace", "5 star", "five star", "resort")):
        stay_tier = StayTierPref.LUXURY
        secondary_matched = True
    elif _contains_any(norm, ("palace stay", "palace")):
        stay_tier = StayTierPref.LUXURY if budget_tier == BudgetTierPref.LUXURY else StayTierPref.HERITAGE_HAVELI
        secondary_matched = True
    elif _contains_any(norm, ("guesthouse", "guest house", "homestay")):
        stay_tier = StayTierPref.BUDGET
        secondary_matched = True
    else:
        if budget_tier == BudgetTierPref.BUDGET:
            stay_tier = StayTierPref.HOSTEL if group_type == TravelGroupType.SOLO else StayTierPref.BUDGET
        elif budget_tier == BudgetTierPref.LUXURY:
            stay_tier = StayTierPref.LUXURY
        else:
            stay_tier = StayTierPref.MID

    if _contains_any(norm, ("winter", "december", "dec", "january", "jan", "february", "feb")):
        season = SeasonPref.WINTER
        secondary_matched = True
    elif _contains_any(norm, ("summer", "april", "apr", "may", "june", "jun")):
        season = SeasonPref.SUMMER
        secondary_matched = True
    elif _contains_any(norm, ("monsoon", "rainy", "july", "jul", "august", "aug", "september", "sep")):
        season = SeasonPref.MONSOON
        secondary_matched = True
    elif _contains_any(norm, ("october", "oct", "november", "nov", "march", "mar", "diwali", "post-monsoon", "autumn")):
        season = SeasonPref.POST_MONSOON
        secondary_matched = True
    else:
        season = SeasonPref.ANY

    if secondary_matched:
        matched_fields.append("preferences")
    else:
        defaulted_fields.append("preferences")

    parse_confidence = round(len(matched_fields) / 6.0, 2)

    profile = TripProfileInput(
        city_id=resolved_city_id,
        duration_days=duration_days,
        group_type=group_type,
        group_size=group_size,
        has_seniors=has_seniors,
        has_kids=has_kids,
        budget_tier=budget_tier,
        total_budget_inr=total_budget_inr,
        daily_budget_inr=daily_budget_inr,
        vibes=vibes,
        pace=pace,
        mobility=mobility,
        diet=diet,
        stay_tier=stay_tier,
        season=season,
        source_text=text.strip(),
        parser_mode=ParserMode.RULE_BASED,
    )

    return NLParseResponse(
        profile=profile,
        parser_mode=ParserMode.RULE_BASED,
        matched_fields=matched_fields,
        defaulted_fields=defaulted_fields,
        parse_confidence=parse_confidence,
        notes=notes,
    )


def _parse_profile_with_llm(
    text: str, city_id: str, settings: Settings
) -> NLParseResponse:
    """Optional OpenAI-compatible JSON slot extractor; caller falls back on any error."""
    system_prompt = (
        "You extract travel preferences into strict JSON matching this schema. "
        "Respond with JSON only, no markdown.\n"
        "Fields: duration_days (int 1..14), group_type (solo|couple|family|group), "
        "group_size (int 1..20), has_seniors (bool), has_kids (bool), "
        "budget_tier (budget|mid|luxury), total_budget_inr (int or null), "
        "daily_budget_inr (int >= 500), vibes (non-empty list from: "
        "heritage, spiritual, food, shopping, nature, nightlife, photography, art_culture), "
        "pace (relaxed|moderate|packed), mobility (accessible|moderate|active), "
        "diet (any|veg|vegan|jain|non_veg), "
        "stay_tier (hostel|budget|mid|heritage_haveli|luxury), "
        "season (any|winter|summer|monsoon|post_monsoon)."
    )
    payload: dict[str, Any] = {
        "model": settings.llm_model,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"City: {city_id}\nRequest: {text}"},
        ],
    }
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    with httpx.Client(timeout=12.0) as client:
        resp = client.post(
            url,
            headers={
                "Authorization": f"Bearer {settings.llm_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        parsed_dict = json.loads(content)

    parsed_dict["city_id"] = city_id
    parsed_dict["source_text"] = text.strip()
    parsed_dict["parser_mode"] = ParserMode.LLM
    profile = TripProfileInput.model_validate(parsed_dict)

    return NLParseResponse(
        profile=profile,
        parser_mode=ParserMode.LLM,
        matched_fields=["duration_days", "group_type", "budget", "vibes", "pace", "preferences"],
        defaulted_fields=[],
        parse_confidence=0.95,
        notes=["Parsed using configured LLM and validated against schema."],
    )


def parse_natural_language_profile(
    text: str,
    city_id: str = "jaipur",
    settings: Settings | None = None,
) -> NLParseResponse:
    """Parse natural language using optional LLM with guaranteed rule-based fallback."""
    cfg = settings or get_settings()
    if cfg.llm_configured:
        try:
            return _parse_profile_with_llm(text, city_id=city_id, settings=cfg)
        except Exception:
            fallback = parse_profile_rule_based(text, city_id=city_id)
            fallback.notes.append("LLM unavailable or returned invalid JSON; used rule-based fallback.")
            return fallback
    return parse_profile_rule_based(text, city_id=city_id)
