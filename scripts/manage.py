"""Cross-platform one-command task runner (Windows + Unix mirror of Makefile)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: list[str]) -> int:
    print(f"> {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=REPO_ROOT)


def main() -> int:
    parser = argparse.ArgumentParser(description="Raahi project task runner")
    parser.add_argument(
        "command",
        choices=["setup", "seed", "clean", "validate", "test", "all"],
        help="Task to execute",
    )
    parser.add_argument("--city", default="jaipur", help="City ID (default: jaipur)")
    args = parser.parse_args()

    py = sys.executable
    if args.command == "setup":
        return _run([py, "-m", "pip", "install", "-r", "backend/requirements.txt"])
    if args.command == "seed":
        return _run([py, "scripts/seed_overpass.py", "--city", args.city])
    if args.command == "clean":
        return _run([py, "scripts/clean_places.py", "--city", args.city])
    if args.command == "validate":
        return _run([py, "scripts/validate_places.py", "--city", args.city])
    if args.command == "test":
        return _run([py, "-m", "pytest"])
    if args.command == "all":
        for step in (
            [py, "scripts/clean_places.py", "--city", args.city],
            [py, "scripts/validate_places.py", "--city", args.city],
            [py, "-m", "pytest"],
        ):
            rc = _run(step)
            if rc != 0:
                return rc
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
