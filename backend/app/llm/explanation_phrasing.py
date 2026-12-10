"""Explanation generator translating computed score factors into clear "why this" lines.

Per architecture rules, an LLM (if configured via RAAHI_LLM_API_KEY) is ONLY
used to phrase already-computed score factors. When no key is configured or
if any error occurs, deterministic templates produce grounded explanations.
"""

from __future__ import annotations

import httpx

from app.config.settings import Settings
from app.core.logging import get_logger
from app.models.place import Place, PlaceCategory
from app.models.profile import TripProfileInput
from app.models.recommendation import ScoreFactorContribution

logger = get_logger("llm.explanation")


def build_template_why_this(
    place: Place,
    profile: TripProfileInput,
    factors: list[ScoreFactorContribution],
    distance_km: float,
    demo_mode: bool = False,
) -> str:
    """Create a concise, factual 1-sentence 'why this' line from top real factors."""
    sorted_factors = sorted(
        factors, key=lambda f: (-f.contribution, -f.raw_score, f.key)
    )
    top_reasons = [f for f in sorted_factors if f.contribution >= 2.0][:2]

    if not top_reasons:
        base = f"Located in {place.area} ({distance_km:.1f} km away)."
    else:
        clauses = [f.detail.rstrip(".") for f in top_reasons]
        joined = " · ".join(clauses)
        has_loc = any(f.key == "location_proximity" for f in top_reasons)
        if place.category in {PlaceCategory.STAY, PlaceCategory.FOOD} and not has_loc:
            base = f"{joined} · {distance_km:.1f} km away in {place.area}."
        else:
            base = f"{joined} in {place.area}."

    if demo_mode and not place.verified:
        return f"{base} (Unverified hours/pricing — confirm locally.)"
    return base


def phrase_why_this(
    place: Place,
    profile: TripProfileInput,
    factors: list[ScoreFactorContribution],
    distance_km: float,
    demo_mode: bool = False,
    settings: Settings | None = None,
    allow_llm: bool = False,
) -> tuple[str, str]:
    """Return (why_this, explanation_mode) citing computed score factors."""
    fallback = build_template_why_this(
        place=place,
        profile=profile,
        factors=factors,
        distance_km=distance_km,
        demo_mode=demo_mode,
    )

    if not allow_llm or settings is None or not settings.llm_configured:
        return fallback, "template"

    factor_summary = [
        {"factor": f.label, "points": f.contribution, "detail": f.detail}
        for f in sorted(factors, key=lambda item: -item.contribution)[:3]
    ]
    prompt = (
        f"Write ONE short, warm sentence (max 24 words) explaining why '{place.name}' "
        f"({place.category.value} in {place.area}) fits this traveler using ONLY these facts: "
        f"{factor_summary}. Distance: {distance_km:.1f} km. Do not invent any numbers or facts."
    )
    try:
        url = settings.llm_base_url.rstrip("/") + "/chat/completions"
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.llm_model,
                    "temperature": 0.2,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip()
        if text and len(text) <= 240:
            if demo_mode and not place.verified and "unverified" not in text.lower():
                text = f"{text} (Unverified — verify before visit.)"
            return text, "llm"
    except Exception as exc:
        logger.warning(
            "LLM explanation phrasing fallback to template for place=%s (%s)",
            place.place_id,
            type(exc).__name__,
        )

    return fallback, "template"
