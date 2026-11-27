"""Fetch license-safe Wikimedia Commons thumbnails for places with OSM wikidata_id tags.

Queries Wikidata's official API for P18 (image) claims and resolves each filename via
Wikimedia Commons imageinfo API to store thumburl + exact author & license attribution
into the city's curated media manifest (e.g. data/curated/jaipur_media.json).

Never invents image URLs or attributions: records are strictly copied from official API responses.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config.city_loader import load_city_config
from app.services.place_loader import load_places

USER_AGENT = (
    "RaahiTravelApp/1.0 (B.E. Student Minor Project; "
    "mailto:raahi.student.project@example.org) httpx"
)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean_html(text: str) -> str:
    unescaped = html.unescape(text or "")
    stripped = _TAG_RE.sub("", unescaped)
    return " ".join(stripped.split()).strip()


def fetch_media_for_wikidata_ids(wikidata_ids: list[str]) -> dict[str, dict[str, str]]:
    """Fetch Wikimedia Commons thumbnail URLs & attributions keyed by Wikidata Q-ID."""
    if not wikidata_ids:
        return {}

    unique_ids = sorted(set(wikidata_ids))
    headers = {"User-Agent": USER_AGENT}
    qid_to_file: dict[str, str] = {}

    with httpx.Client(timeout=20.0, headers=headers) as client:
        for i in range(0, len(unique_ids), 40):
            batch = unique_ids[i : i + 40]
            resp = client.get(
                "https://www.wikidata.org/w/api.php",
                params={
                    "action": "wbgetentities",
                    "ids": "|".join(batch),
                    "props": "claims",
                    "format": "json",
                },
            )
            resp.raise_for_status()
            entities = resp.json().get("entities", {})
            for qid, ent in entities.items():
                p18 = ent.get("claims", {}).get("P18", [])
                if p18:
                    filename = (
                        p18[0]
                        .get("mainsnak", {})
                        .get("datavalue", {})
                        .get("value", "")
                    )
                    if isinstance(filename, str) and filename.strip():
                        qid_to_file[qid] = filename.strip()

        results: dict[str, dict[str, str]] = {}
        for qid, filename in sorted(qid_to_file.items()):
            title = filename if filename.startswith("File:") else f"File:{filename}"
            c_resp = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "titles": title,
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata",
                    "iiurlwidth": "640",
                    "format": "json",
                },
            )
            c_resp.raise_for_status()
            pages = c_resp.json().get("query", {}).get("pages", {})
            if not pages:
                continue
            page = next(iter(pages.values()))
            info_list = page.get("imageinfo", [])
            if not info_list:
                continue
            ii = info_list[0]
            thumb_url = ii.get("thumburl") or ii.get("url") or ""
            if not thumb_url:
                continue

            ext = ii.get("extmetadata", {})
            license_name = _clean_html(ext.get("LicenseShortName", {}).get("value", ""))
            artist = _clean_html(ext.get("Artist", {}).get("value", ""))
            if len(artist) > 60:
                artist = artist[:57].rstrip() + "..."

            attr_parts = ["Wikimedia Commons"]
            if artist:
                attr_parts.append(f"Photo: {artist}")
            if license_name:
                attr_parts.append(license_name)

            results[qid] = {
                "filename": filename,
                "thumb_url": thumb_url,
                "description_url": ii.get("descriptionurl", ""),
                "license": license_name or "Verify on Commons",
                "artist": artist,
                "attribution": " · ".join(attr_parts),
            }
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch license-safe Wikimedia Commons thumbnails.")
    parser.add_argument("--city", default="jaipur", help="City ID under data/cities/<city>.json")
    args = parser.parse_args()

    cfg = load_city_config(args.city, repo_root=REPO_ROOT)
    if not cfg.curated_media_json:
        print(f"ERROR: city manifest {args.city} missing curated_media_json path.")
        return 1

    places = load_places(args.city, repo_root=REPO_ROOT)
    qids = [p.wikidata_id for p in places if p.wikidata_id]
    print(f"Found {len(qids)} Wikidata references in {cfg.places_csv}...")

    by_wikidata = fetch_media_for_wikidata_ids(qids)
    out_path = cfg.resolve_path(cfg.curated_media_json, repo_root=REPO_ROOT)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "city_id": cfg.city_id,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "wikidata:P18 + commons.wikimedia.org",
        "by_wikidata_id": by_wikidata,
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {len(by_wikidata)} verified Commons thumbnails -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
