"""CLI: Validate cleaned places CSV against schema, geo bounds, and Milestone 0 gates."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.overpass_pipeline import validate_city_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate places dataset for a city.")
    parser.add_argument("--city", default="jaipur", help="City ID under data/cities/<city>.json")
    args = parser.parse_args()

    report = validate_city_dataset(args.city, repo_root=REPO_ROOT)
    print(f"=== Validation Report ({report.city_id}) ===")
    print(f"Total places:      {report.total_places}")
    print(f"By category:       {report.counts_by_category}")
    print(f"By confidence:     {report.counts_by_confidence}")
    print(f"With OSM hours:    {report.osm_hours_count}")
    print(f"With Wikidata ID:  {report.wikidata_count}")
    print(f"Verified count:    {report.verified_count}")

    if report.errors:
        print("\nVALIDATION FAILED:")
        for err in report.errors:
            print(f"  - {err}")
        return 1

    print("\nVALIDATION PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
