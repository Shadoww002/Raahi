"""CLI: Fetch raw OpenStreetMap places for a configured city via Overpass API."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config.city_loader import load_city_config
from app.services.overpass_pipeline import fetch_overpass_elements


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed raw Overpass JSON for a city.")
    parser.add_argument("--city", default="jaipur", help="City ID under data/cities/<city>.json")
    parser.add_argument("--timeout", type=float, default=60.0, help="HTTP timeout per mirror (seconds)")
    args = parser.parse_args()

    city_cfg = load_city_config(args.city, repo_root=REPO_ROOT)
    out_path = city_cfg.resolve_path(city_cfg.raw_overpass_json, repo_root=REPO_ROOT)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Querying Overpass for '{city_cfg.display_name}' bbox={city_cfg.bbox.to_overpass_str()}...")
    payload = fetch_overpass_elements(city_cfg, timeout_s=args.timeout)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Saved {payload['element_count']} raw OSM elements from {payload['endpoint_used']} -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
