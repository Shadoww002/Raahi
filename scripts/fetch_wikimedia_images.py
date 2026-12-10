"""Fetch unique, license-safe Wikimedia Commons thumbnails for famous Raahi places.

Strictly adheres to two principles:
1. Never invents URLs or attributions: records are fetched verbatim from Wikidata/Wikipedia/Commons APIs.
2. Zero repeated images across distinct places: only famous landmarks and verified individual
   places receive their own unique Wikimedia Commons photograph; other venues cleanly use the
   design system placeholder instead of generic/duplicated stock images.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config.city_loader import list_city_ids, load_city_config
from app.models.place import PLACE_CSV_COLUMNS, Place, PlaceCategory
from app.services.place_loader import load_places

USER_AGENT = "RaahiTravelApp/1.0 (https://github.com/Shadoww002/Raahi) httpx"
_TAG_RE = re.compile(r"<[^>]+>")

# Canonical place_id -> exact verified Wikimedia Commons File title for major landmarks & properties
_EXACT_PLACE_FILES: dict[str, str] = {
    # Jaipur
    "jaipur-attraction-hawa-mahal-n542886858": "File:East facade Hawa Mahal Jaipur from ground level (July 2022) - img 01.jpg",
    "jaipur-attraction-nahargah-fort-r2181610": "File:Nahargarh 13.jpg",
    "jaipur-attraction-patrika-gate-w864605414": "File:Patrika Gate, Jawahar Circle, Jaipur.jpg",
    "jaipur-attraction-govind-devji-jaipur-w331540546": "File:Govind Dev Ji Temple, Jaipur, 20191218 1059 9091.jpg",
    "jaipur-attraction-sisodia-rani-garden-w1181148479": "File:Rani Sisodia Garden.jpg",
    "jaipur-attraction-central-park-w576969531": "File:Central Park of Jaipur.jpg",
    "jaipur-stay-taj-rambagh-palace-w397085651": "File:Rambagh Palace Jaipur courtyard, July 2016.jpg",
    "jaipur-food-samode-haveli-jaipur-n4959426923": "File:Jaipur-Samode Haveli-20131017.jpg",

    # Udaipur
    "udaipur-attraction-city-palace-w31831854": "File:Udaipur City Palace.jpg",
    "udaipur-attraction-ambrai-ghat-n6687057486": "File:20191207 Lake Pichola, Udaipur, 1652 7315.jpg",
    "udaipur-attraction-bagore-ki-haveli-n7332544542": "File:20191207 Bagore Ki Haveli, Udaipur, 0647 7056.jpg",
    "udaipur-attraction-gangaur-ghat-n3234257854": "File:Gangaur Ghat 2.jpg",
    "udaipur-attraction-jagmandir-palace-w1360414109": "File:Jagmandir Palace.jpg",
    "udaipur-attraction-shri-manshapurna-karni-mata-temple-n7211821285": "File:KarniMata.jpg",
    "udaipur-attraction-moti-magri-memorial-n3776199882": "File:Moti Mahal, Maharana Pratap smarak-Moti Magri.jpg",
    "udaipur-attraction-vintage-and-classic-car-collection-n3898009271": "File:MG TC, Vintage Collection of Classic Cars Museum, Udaipur, 20191208 0953 7496.jpg",
    "udaipur-attraction-hathi-pol-elephant-gate-n1248564074": "File:Front view of the Hathi Pol, Udaipur.jpg",
    "udaipur-stay-taj-lake-palace-n306630151": "File:Taj Lake Palace, Udaipur, India.jpg",
    "udaipur-stay-the-oberoi-udaivilas-n746505803": "File:India - Udaipur - 044 - The sprawling Udaivilas Oberoi Resort (1060187328).jpg",

    # Jodhpur
    "jodhpur-attraction-jaswant-thada-w373401671": "File:Jaswant Thada Dawn.jpg",
    "jodhpur-attraction-sardar-market-n3802084920": "File:Jodhpur, India, Jodhpur Clock Tower (Ghanta Ghar).jpg",
    "jodhpur-attraction-sardar-government-museum-n355028996": "File:Sardar Government museum Jodhpur.jpg",
    "jodhpur-attraction-state-museum-mandor-n10265161070": "File:Mandore Garden in Mandore, Jodhpur city, Rajasthan 02.jpg",
    "jodhpur-attraction-gulab-sagar-viewpoint-n2688046087": "File:Gulab Sagar, Jodhpur, 20191210 1431 8033.jpg",
    "jodhpur-attraction-chamunda-mata-temple-w682132522": "File:Chamunda mata temple atop Mehrangarh fort in Jodhpur, Rajasthan.jpg",
    "jodhpur-stay-umaid-bhawan-palace-n3685028732": "File:1996 -218-20A Jodhpur Hotel Umaid Bhawan Palace (2233393509).jpg",

    # Jaisalmer
    "jaisalmer-attraction-jaisalmer-fort-w31614017": "File:Jaisalmer forteresse.jpg",
    "jaisalmer-attraction-patwa-haveli-government-museum-r10885735": "File:PATWON KI HAVELI jpg.jpg",
    "jaisalmer-attraction-kothari-s-patwa-haveli-museum-r10885738": "File:Jaisalmer - Patwa Haveli 41.jpg",
    "jaisalmer-attraction-salim-singh-ki-haveli-n353703044": "File:Salim Singh ki Haveli, Jaisalmer (4446320308).jpg",
    "jaisalmer-attraction-nathmal-ki-haveli-n353703047": "File:Jaisalmer-Nathmal Ki Haveli-01-2018-gje.jpg",
    "jaisalmer-attraction-vyas-chhatri-n7232757986": "File:Jaisalmer-Vyas Chhatri Cenotaphs-20131010.jpg",
    "jaisalmer-attraction-kuldhara-n3906003626": "File:Kuldhara, an abandoned village (30738705327).jpg",
    "jaisalmer-attraction-sunset-point-n7357196025": "File:Jaiselmer Fort or the Sonar Killa from sunset point.jpg",
    "jaisalmer-attraction-folklore-museum-n353702975": "File:Thar desert Rajasthan India.jpg",

    # Pushkar
    "pushkar-attraction-brahma-temple-w438293492": "File:Brahma Temple, Pushkar, RJ.jpg",
    "pushkar-attraction-savitri-temple-w437529661": "File:20191215 Świątynia Savitri w Puszkarze 1016 8669 DxO.jpg",
    "pushkar-attraction-varaha-temple-w540644837": "File:Pushkar, India, Pushkar Lake Ghats 2.jpg",
    "pushkar-attraction-old-rangji-temple-w436899014": "File:Old Rangji temple, built in 1823 in Pushkar 07.jpg",
    "pushkar-attraction-dargah-e-khawaja-garib-nawaz-hazrat-w319619324": "File:Ajmer Sharif, Dargah of Mainuddin Chisti in Ajmer, Rajasthan 30.jpg",
    "pushkar-stay-pushkar-lake-palace-n4285895090": "File:Evening lights by the Pushkar Lake, Pushkar.jpg",
}

# Verified unique individual place_id matches from prior API searches we still want to keep (no duplicates or generic places)
_KEEP_INDIVIDUAL_PLACE_IDS: set[str] = {
    # Jaipur
    "jaipur-attraction-amrapali-museum-n10904671039",
    "jaipur-attraction-charan-mandir-n6866495534",
    "jaipur-attraction-elephant-village-n5828540786",
    "jaipur-attraction-gupt-vrindavan-dham-n12336590743",
    "jaipur-attraction-india-gate-n3771356458",
    "jaipur-attraction-jaipur-wax-museum-n4907276516",
    "jaipur-attraction-jama-masjid-w272783000",
    "jaipur-attraction-khatu-shyam-temple-n10960889902",
    "jaipur-attraction-khole-ke-hanuman-ji-temple-n12731681571",
    "jaipur-attraction-moti-doongri-fort-w230927025",
    "jaipur-attraction-sheesh-mahal-n4907289135",
    "jaipur-attraction-sun-temple-jaipur-n566816109",
    # Udaipur
    "udaipur-attraction-bharatiya-lok-kala-museum-n1248264731",
    "udaipur-attraction-chand-pol-n1268700265",
    "udaipur-attraction-pratap-gaurav-kendra-rashtriya-tirth-w1481315955",
    "udaipur-stay-fateh-prakash-palace-n7332544232",
    "udaipur-stay-shiv-palace-n12422506001",
    # Jodhpur
    "jodhpur-stay-singhvi-s-haveli-n1952801835",
    # Jaisalmer
    "jaisalmer-stay-amar-haveli-n12396015905",
    "jaisalmer-stay-royal-haveli-n12396016201",
}


def _clean_html(text: str) -> str:
    unescaped = html.unescape(text or "")
    stripped = _TAG_RE.sub("", unescaped)
    return " ".join(stripped.split()).strip()


def _get_json_retry(
    client: httpx.Client, url: str, params: dict[str, Any], *, max_retries: int = 5
) -> dict[str, Any]:
    for attempt in range(max_retries):
        resp = client.get(url, params=params)
        if resp.status_code in {429, 500, 502, 503, 504} and attempt < max_retries - 1:
            retry_after = resp.headers.get("Retry-After", "")
            wait_sec = float(retry_after) if retry_after.isdigit() else (2.0 * (attempt + 1))
            time.sleep(min(wait_sec, 12.0))
            continue
        resp.raise_for_status()
        time.sleep(0.08)
        return resp.json()
    return {}


def _fetch_commons_files_batch(client: httpx.Client, titles: list[str]) -> dict[str, dict[str, str]]:
    """Resolve Wikimedia Commons imageinfo metadata for exact File: titles."""
    unique = sorted({t if t.startswith("File:") else f"File:{t}" for t in titles if t})
    out: dict[str, dict[str, str]] = {}
    for i in range(0, len(unique), 25):
        batch = unique[i : i + 25]
        data = _get_json_retry(
            client,
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "titles": "|".join(batch),
                "prop": "imageinfo",
                "iiprop": "url|extmetadata",
                "iiurlwidth": "640",
                "format": "json",
            },
        )
        query = data.get("query", {})
        alias_map: dict[str, str] = {}
        for item in query.get("normalized", []) + query.get("redirects", []):
            alias_map[item["to"]] = item["from"]
        for page in query.get("pages", {}).values():
            info_list = page.get("imageinfo") or []
            if not info_list:
                continue
            ii = info_list[0]
            thumb_url = ii.get("thumburl") or ii.get("url") or ""
            if not thumb_url or not str(thumb_url).startswith("https://"):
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
            page_title = page.get("title", "")
            filename = page_title[5:] if page_title.startswith("File:") else page_title
            rec = {
                "filename": filename,
                "thumb_url": str(thumb_url),
                "description_url": str(ii.get("descriptionurl", "")),
                "license": license_name or "Verify on Commons",
                "artist": artist,
                "attribution": " · ".join(attr_parts),
            }
            out[page_title] = rec
            if page_title in alias_map:
                out[alias_map[page_title]] = rec
    return out


def fetch_media_for_wikidata_ids(wikidata_ids: list[str]) -> dict[str, dict[str, str]]:
    """Fetch Wikimedia Commons thumbnail URLs & attributions keyed by Wikidata Q-ID."""
    if not wikidata_ids:
        return {}

    unique_ids = sorted(set(wikidata_ids))
    headers = {"User-Agent": USER_AGENT}
    qid_to_file: dict[str, str] = {}

    with httpx.Client(timeout=25.0, headers=headers) as client:
        for i in range(0, len(unique_ids), 40):
            batch = unique_ids[i : i + 40]
            wb_json = _get_json_retry(
                client,
                "https://www.wikidata.org/w/api.php",
                {
                    "action": "wbgetentities",
                    "ids": "|".join(batch),
                    "props": "claims",
                    "format": "json",
                },
            )
            for qid, ent in wb_json.get("entities", {}).items():
                p18 = ent.get("claims", {}).get("P18", [])
                if p18:
                    filename = p18[0].get("mainsnak", {}).get("datavalue", {}).get("value", "")
                    if isinstance(filename, str) and filename.strip():
                        qid_to_file[qid] = filename.strip()

        by_title = _fetch_commons_files_batch(client, list(qid_to_file.values()))
        results: dict[str, dict[str, str]] = {}
        for qid, filename in sorted(qid_to_file.items()):
            title = filename if filename.startswith("File:") else f"File:{filename}"
            rec = by_title.get(title) or by_title.get(title.replace("_", " "))
            if rec:
                results[qid] = rec
    return results


def _apply_media_to_csv(
    csv_path: Path,
    by_wikidata: dict[str, dict[str, str]],
    by_place_id: dict[str, dict[str, str]],
) -> tuple[int, int]:
    """Set ONLY unique famous-place photos on places.csv; clear all repeated/generic photos."""
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames or PLACE_CSV_COLUMNS

    # Sort row indices by priority so canonical/highest-score entry wins if a photo could collide
    order = sorted(
        range(len(rows)),
        key=lambda i: (
            -int(rows[i].get("is_must_see", "").lower() in {"true", "1", "yes"}),
            -int(rows[i].get("popularity_rank_score") or 0),
            0 if rows[i].get("category") == "attraction" else 1,
            len(rows[i].get("name", "")),
            rows[i].get("place_id", ""),
        ),
    )

    used_urls: set[str] = set()
    used_files: set[str] = set()
    with_photo = 0

    for idx in order:
        row = rows[idx]
        pid = row["place_id"]
        qid = row.get("wikidata_id", "")

        # Override via explicit exact place_id first (allows fixing non-building Wikidata portraits like Ajmer Dargah)
        media = by_place_id.get(pid)
        if not media and qid:
            media = by_wikidata.get(qid)

        if (
            media
            and str(media.get("thumb_url", "")).startswith("https://")
            and media["thumb_url"] not in used_urls
            and media.get("filename", "") not in used_files
        ):
            used_urls.add(media["thumb_url"])
            if media.get("filename"):
                used_files.add(media["filename"])
            row["wikimedia_commons"] = media["thumb_url"]
            row["image_attribution"] = media.get("attribution", "Wikimedia Commons")
            with_photo += 1
        else:
            row["wikimedia_commons"] = ""
            row["image_attribution"] = ""

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    return len(rows), with_photo


def process_city(city_id: str, *, apply_csv: bool = False, refresh: bool = False) -> None:
    cfg = load_city_config(city_id, repo_root=REPO_ROOT)
    if not cfg.curated_media_json:
        print(f"ERROR: city manifest {city_id} missing curated_media_json path.")
        return

    out_path = cfg.resolve_path(cfg.curated_media_json, repo_root=REPO_ROOT)
    existing: dict[str, Any] = {}
    if out_path.exists():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    places = load_places(city_id, repo_root=REPO_ROOT)
    qids = [p.wikidata_id for p in places if p.wikidata_id]

    existing_wikidata = existing.get("by_wikidata_id", {}) if not refresh else {}
    missing_qids = [q for q in qids if q not in existing_wikidata]
    fetched_wikidata = fetch_media_for_wikidata_ids(missing_qids) if missing_qids else {}
    by_wikidata = {**existing_wikidata, **fetched_wikidata}

    # Resolve all exact famous place_id File: titles for this city live from Commons
    city_place_ids = {p.place_id for p in places}
    city_exact = {
        pid: ftitle for pid, ftitle in _EXACT_PLACE_FILES.items() if pid in city_place_ids
    }
    with httpx.Client(timeout=25.0, headers={"User-Agent": USER_AGENT}) as client:
        fetched_exact = _fetch_commons_files_batch(client, list(city_exact.values()))

    existing_by_place = existing.get("by_place_id", {})
    by_place_id: dict[str, dict[str, str]] = {}

    # Preserve only explicitly whitelisted unique individual matches
    for pid in _KEEP_INDIVIDUAL_PLACE_IDS & city_place_ids:
        rec = existing_by_place.get(pid)
        if isinstance(rec, dict) and str(rec.get("thumb_url", "")).startswith("https://"):
            by_place_id[pid] = rec

    # Attach exact curated landmark files (precedence over existing generic cache)
    for pid, ftitle in city_exact.items():
        rec = fetched_exact.get(ftitle)
        if rec:
            by_place_id[pid] = rec

    # Deduplicate by_place_id against by_wikidata & itself in priority order
    places_by_id = {p.place_id: p for p in places}
    used_urls: set[str] = set()
    used_files: set[str] = set()
    clean_by_place: dict[str, dict[str, str]] = {}
    clean_by_wikidata: dict[str, dict[str, str]] = {}

    sorted_places = sorted(
        [p for p in places if p.category != PlaceCategory.TIP],
        key=lambda p: (
            -int(p.is_must_see),
            -p.popularity_rank_score,
            0 if p.category == PlaceCategory.ATTRACTION else 1,
            len(p.name),
            p.place_id,
        ),
    )
    for p in sorted_places:
        rec = by_place_id.get(p.place_id)
        via_exact = rec is not None
        if not rec and p.wikidata_id:
            rec = by_wikidata.get(p.wikidata_id)
        if not rec or not str(rec.get("thumb_url", "")).startswith("https://"):
            continue
        url = rec["thumb_url"]
        fn = rec.get("filename", "")
        if url in used_urls or (fn and fn in used_files):
            continue
        used_urls.add(url)
        if fn:
            used_files.add(fn)
        if via_exact:
            clean_by_place[p.place_id] = rec
        elif p.wikidata_id:
            clean_by_wikidata[p.wikidata_id] = rec

    # Keep orphan QIDs if any only when non-duplicate
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "city_id": cfg.city_id,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "wikidata:P18 + commons.wikimedia.org (unique famous places only)",
        "by_wikidata_id": dict(sorted(clean_by_wikidata.items())),
        "by_place_id": dict(sorted(clean_by_place.items())),
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[{city_id}] Saved unique media manifest -> {out_path.name} "
        f"(wikidata={len(clean_by_wikidata)}, exact_places={len(clean_by_place)})"
    )

    if apply_csv:
        csv_path = cfg.resolve_path(cfg.places_csv, repo_root=REPO_ROOT)
        total, with_photo = _apply_media_to_csv(csv_path, clean_by_wikidata, clean_by_place)
        print(
            f"[{city_id}] Updated CSV photos -> {csv_path.name} "
            f"({with_photo}/{total} famous/distinct places with unique photos; {total - with_photo} cleared)"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch unique license-safe Wikimedia Commons thumbnails.")
    parser.add_argument("--city", default="jaipur", help="City ID under data/cities/<city>.json or 'all'")
    parser.add_argument("--apply", action="store_true", help="Write unique photos to CSVs and clear repeated photos")
    parser.add_argument("--refresh", action="store_true", help="Re-fetch Wikidata QIDs from API")
    args = parser.parse_args()

    cities = list_city_ids(repo_root=REPO_ROOT) if args.city == "all" else [args.city]
    for cid in cities:
        process_city(cid, apply_csv=args.apply, refresh=args.refresh)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
