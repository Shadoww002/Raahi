"""CLI: Clean raw Overpass JSON into data/places.csv and generate data/VERIFY_ME.md."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config.city_loader import load_city_config
from app.services.overpass_pipeline import (
    clean_overpass_payload,
    generate_verify_markdown,
    write_places_csv,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean raw Overpass snapshot into places.csv and VERIFY_ME.md.")
    parser.add_argument("--city", default="jaipur", help="City ID under data/cities/<city>.json")
    args = parser.parse_args()

    city_cfg = load_city_config(args.city, repo_root=REPO_ROOT)
    raw_path = city_cfg.resolve_path(city_cfg.raw_overpass_json, repo_root=REPO_ROOT)
    if not raw_path.exists():
        print(f"ERROR: Raw Overpass file not found: {raw_path}. Run scripts/seed_overpass.py first.")
        return 1

    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    places = clean_overpass_payload(payload, city_cfg, repo_root=REPO_ROOT)

    csv_path = city_cfg.resolve_path(city_cfg.places_csv, repo_root=REPO_ROOT)
    verify_path = city_cfg.resolve_path(city_cfg.verify_md, repo_root=REPO_ROOT)

    write_places_csv(places, csv_path)
    verify_count = generate_verify_markdown(places, city_cfg, verify_path)

    counts = Counter(p.category.value for p in places)
    print(f"Cleaned {len(places)} unique places -> {csv_path}")
    print(f"Category breakdown: {dict(counts)}")
    print(f"Generated verification checklist ({verify_count} places) -> {verify_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
