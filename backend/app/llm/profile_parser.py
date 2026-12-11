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
from app.core.logging import get_logger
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
_COMPONENT_ADULT_RE = re.compile(r"\b(\d{1,2}|one|two|three|four|five|six)\s*(?:parents?|adults?|couple)\b")
_COMPONENT_KID_RE = re.compile(r"\b(\d{1,2}|one|two|three|four|five|six)\s*(?:kids?|children|child|toddlers?)\b")
_COMPONENT_SENIOR_RE = re.compile(r"\b(\d{1,2}|one|two|three|four|five|six)\s*(?:grandparents?|seniors?|elderly)\b")
_ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_NEGATION_VIBE_RE = re.compile(
    r"\b(?:no|not|avoid|skip|without|dont want|don't want)\s+(?:any\s+|much\s+)?"
    r"(nightlife|bars?|pubs?|clubs?|party|shopping|bazaars?|temples?|museums?|treks?|street food|food)\b"
)
_DIET_PHRASE_MASK_RE = re.compile(
    r"\b(?:pure\s+veg(?:etarian)?|vegetarian\s+food|vegan\s+food|jain\s+food|veg\s+food|non-?veg\s+food)\b"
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


logger = get_logger("llm.profile_parser")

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

    # 1. Duration & optional dates
    iso_dates = _ISO_DATE_RE.findall(norm)
    start_date = iso_dates[0] if len(iso_dates) >= 1 else ""
    end_date = iso_dates[1] if len(iso_dates) >= 2 else ""

    duration_days = 3
    if start_date and end_date:
        from datetime import date as _date

        try:
            d1, d2 = _date.fromisoformat(start_date), _date.fromisoformat(end_date)
            if d2 >= d1:
                duration_days = max(1, min(14, (d2 - d1).days + 1))
                matched_fields.append("duration_days")
            else:
                end_date = ""
        except ValueError:
            start_date, end_date = "", ""
    elif start_date:
        from datetime import date as _date

        try:
            _date.fromisoformat(start_date)
        except ValueError:
            start_date = ""
    elif end_date:
        from datetime import date as _date

        try:
            _date.fromisoformat(end_date)
        except ValueError:
            end_date = ""

    if "duration_days" not in matched_fields:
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

    # 2. Group type, component counts & age mix
    has_seniors = _contains_any(norm, ("parents", "parent", "mom", "dad", "elderly", "senior", "seniors", "grandparents", "grandma", "grandpa"))
    has_kids = _contains_any(norm, ("kid", "kids", "child", "children", "toddler", "son", "daughter"))

    adults_sum = sum(_word_or_int(m.group(1)) for m in _COMPONENT_ADULT_RE.finditer(norm))
    kids_sum = sum(_word_or_int(m.group(1)) for m in _COMPONENT_KID_RE.finditer(norm))
    seniors_sum = sum(_word_or_int(m.group(1)) for m in _COMPONENT_SENIOR_RE.finditer(norm))
    component_hits = int(adults_sum > 0) + int(kids_sum > 0) + int(seniors_sum > 0)

    explicit_count: int | None = None
    if component_hits >= 2 or (adults_sum + kids_sum + seniors_sum) > 0:
        # e.g. '2 parents, 2 children and 2 grandparents' -> 6 (never default to 4!)
        total_from_parts = adults_sum + kids_sum + seniors_sum
        if total_from_parts >= 1:
            explicit_count = max(1, min(20, total_from_parts))
    if explicit_count is None and (m_grp := _GROUP_COUNT_RE.search(norm)):
        explicit_count = max(1, min(20, _word_or_int(m_grp.group(1))))

    if _contains_any(norm, ("solo", "alone", "by myself", "myself", "backpacker")) and not has_seniors and not has_kids:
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

    is_student = _contains_any(norm, ("student", "college", "university", "scholar"))
    is_foreign = _contains_any(norm, ("foreign", "foreigner", "international", "tourist from abroad", "overseas"))
    visitor_type = "student" if is_student else ("foreign" if is_foreign else "indian")
    safety_priority = _contains_any(
        norm,
        ("safe", "safety", "solo female", "woman", "women", "well lit", "well-lit", "secure", "avoid touts"),
    )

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

        daily_budget_inr = max(500, min(1_000_000, daily_budget_inr))
        if total_budget_inr is not None:
            total_budget_inr = max(500, min(5_000_000, total_budget_inr))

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
    elif is_student or _contains_any(norm, ("budget", "cheap", "shoestring", "backpack", "backpacking", "low cost", "hostel", "hostels", "affordable", "economical")):
        budget_tier = BudgetTierPref.BUDGET
        daily_budget_inr = _DEFAULT_DAILY_PER_PERSON[BudgetTierPref.BUDGET] * group_size
        matched_fields.append("budget")
    else:
        defaulted_fields.append("budget")

    # 4. Vibes (respect negations and avoid letting 'veg food' pollute interests)
    negated_vibes: set[VibeTag] = set()
    vibe_text = norm
    for neg_m in _NEGATION_VIBE_RE.finditer(norm):
        neg_tok = neg_m.group(1)
        for v_tag, kws in _VIBE_KEYWORDS.items():
            if any(neg_tok in kw or kw in neg_tok for kw in kws):
                negated_vibes.add(v_tag)
    vibe_text = _NEGATION_VIBE_RE.sub(" ", vibe_text)
    vibe_text = _DIET_PHRASE_MASK_RE.sub(" ", vibe_text)

    vibes: list[VibeTag] = []
    for vibe_tag, keywords in _VIBE_KEYWORDS.items():
        if vibe_tag in negated_vibes:
            continue
        if _contains_any(vibe_text, keywords):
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

    if secondary_matched or safety_priority or visitor_type != "indian" or start_date:
        matched_fields.append("preferences")
    else:
        defaulted_fields.append("preferences")

    parse_confidence = round(len(matched_fields) / 6.0, 2)

    daily_budget_inr = max(500, min(1_000_000, daily_budget_inr))
    if total_budget_inr is not None:
        total_budget_inr = max(500, min(5_000_000, total_budget_inr))

    adults_out = adults_sum if (adults_sum + kids_sum + seniors_sum) > 0 else max(0, group_size - kids_sum - seniors_sum)

    profile = TripProfileInput(
        city_id=resolved_city_id,
        duration_days=duration_days,
        group_type=group_type,
        group_size=group_size,
        has_seniors=has_seniors,
        has_kids=has_kids,
        adults_count=adults_out,
        children_count=kids_sum,
        seniors_count=seniors_sum,
        budget_tier=budget_tier,
        total_budget_inr=total_budget_inr,
        daily_budget_inr=daily_budget_inr,
        vibes=vibes,
        pace=pace,
        mobility=mobility,
        diet=diet,
        stay_tier=stay_tier,
        season=season,
        start_date=start_date,
        end_date=end_date,
        visitor_type=visitor_type,
        safety_priority=safety_priority,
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
    from app.config.city_loader import list_city_ids

    available_cities = set(list_city_ids())
    system_prompt = (
        "You extract travel preferences into strict JSON matching this schema. "
        "Respond with JSON only, no markdown.\n"
        f"Supported city_id values: {sorted(available_cities)}.\n"
        "Fields: city_id (one of supported cities or default), duration_days (int 1..14), "
        "group_type (solo|couple|family|group), group_size (int 1..20), "
        "has_seniors (bool), has_kids (bool), visitor_type (indian|student|foreign), "
        "safety_priority (bool), budget_tier (budget|mid|luxury), total_budget_inr (int or null), "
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
            {"role": "user", "content": f"Default city: {city_id}\nRequest: {text}"},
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

    # Compute transparent field coverage instead of fake constant 0.95 confidence
    llm_city = str(parsed_dict.get("city_id", "")).strip().lower()
    resolved_city = llm_city if llm_city in available_cities else _detect_city_id(_normalize_text(text), city_id)
    parsed_dict["city_id"] = resolved_city
    parsed_dict["source_text"] = text.strip()[:1200]
    parsed_dict["parser_mode"] = ParserMode.LLM
    if parsed_dict.get("duration_days") is not None:
        parsed_dict["duration_days"] = max(1, min(14, int(parsed_dict["duration_days"])))
    if parsed_dict.get("group_size") is not None:
        parsed_dict["group_size"] = max(1, min(20, int(parsed_dict["group_size"])))
    if parsed_dict.get("daily_budget_inr") is not None:
        parsed_dict["daily_budget_inr"] = max(500, min(1_000_000, int(parsed_dict["daily_budget_inr"])))
    if parsed_dict.get("total_budget_inr") is not None:
        parsed_dict["total_budget_inr"] = max(500, min(5_000_000, int(parsed_dict["total_budget_inr"])))

    rule_ref = parse_profile_rule_based(text, city_id=resolved_city)
    present_core = [
        k for k in ("duration_days", "group_type", "daily_budget_inr", "vibes", "pace")
        if parsed_dict.get(k) not in (None, "", [])
    ]
    matched = sorted(set(rule_ref.matched_fields) | {"llm_validated" if len(present_core) >= 4 else "duration_days"})
    matched_slots = [s for s in ("duration_days", "group_type", "budget", "vibes", "pace", "preferences") if s in rule_ref.matched_fields]
    confidence = round(min(0.98, max(0.35, (len(matched_slots) + len(present_core) * 0.25) / 7.25)), 2)

    profile = TripProfileInput.model_validate(parsed_dict)

    return NLParseResponse(
        profile=profile,
        parser_mode=ParserMode.LLM,
        matched_fields=matched_slots or present_core,
        defaulted_fields=rule_ref.defaulted_fields,
        parse_confidence=confidence,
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
        except Exception as exc:
            logger.warning("LLM profile parsing failed (%s); falling back to rule-based parser", type(exc).__name__)
            fallback = parse_profile_rule_based(text, city_id=city_id)
            fallback.notes.append("LLM unavailable or returned invalid JSON; used rule-based fallback.")
            return fallback
    return parse_profile_rule_based(text, city_id=city_id)
