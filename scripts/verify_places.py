"""CLI: Mark verified place datasets across cities with owner confirmation date and regenerate VERIFY_ME checklists."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config.city_loader import list_city_ids, load_city_config
from app.models.place import Place
from app.services.overpass_pipeline import generate_verify_markdown, write_places_csv


def _target_cities(city_arg: str) -> list[str]:
    if city_arg.lower() == "all":
        return list_city_ids(repo_root=REPO_ROOT)
    return [city_arg.lower()]


def _mark_tips_verified(tips_path: Path, verified_date: str) -> int:
    if not tips_path.exists():
        return 0
    payload = json.loads(tips_path.read_text(encoding="utf-8"))
    tips = payload.get("tips", [])
    updated = 0
    for item in tips:
        item["verified"] = True
        item["last_verified_date"] = verified_date
        updated += 1
    meta = payload.setdefault("meta", {})
    meta["last_verified_date"] = verified_date
    tips_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return updated


def verify_city(city_id: str, verified_date: str, include_tips: bool = True) -> tuple[int, int]:
    """Validate and mark all places in a city CSV (and optional tips JSON) verified."""
    cfg = load_city_config(city_id, repo_root=REPO_ROOT)
    csv_path = cfg.resolve_path(cfg.places_csv, repo_root=REPO_ROOT)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found for city '{city_id}': {csv_path}")

    verified_places: list[Place] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            row["verified"] = "true"
            row["verification_status"] = "verified"
            row["last_verified_date"] = verified_date
            verified_places.append(Place.from_csv_row(row))

    write_places_csv(verified_places, csv_path)
    verify_md_path = cfg.resolve_path(cfg.verify_md, repo_root=REPO_ROOT)
    generate_verify_markdown(verified_places, cfg, verify_md_path)

    tips_count = 0
    if include_tips and cfg.curated_tips_json:
        tips_path = cfg.resolve_path(cfg.curated_tips_json, repo_root=REPO_ROOT)
        tips_count = _mark_tips_verified(tips_path, verified_date)

    return len(verified_places), tips_count


def main() -> int:
    parser = argparse.ArgumentParser(description="Mark owner-verified place records cleanly.")
    parser.add_argument("--city", default="all", help="City ID or 'all' (default: all)")
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Verification ISO date YYYY-MM-DD (default: today)",
    )
    parser.add_argument(
        "--skip-tips",
        action="store_true",
        help="Skip marking data/curated/*_tips.json items verified",
    )
    args = parser.parse_args()

    # Validate ISO date format
    verified_iso = date.fromisoformat(args.date).isoformat()

    for city_id in _target_cities(args.city):
        csv_count, tips_count = verify_city(
            city_id=city_id,
            verified_date=verified_iso,
            include_tips=not args.skip_tips,
        )
        print(
            f"Verified {city_id}: {csv_count} CSV places + {tips_count} curated tips (date={verified_iso})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
