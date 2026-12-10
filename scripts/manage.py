"""Cross-platform one-command task runner (Windows + Unix mirror of Makefile)."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> int:
    print(f"> {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=cwd or REPO_ROOT, env=env)


def _npm_exe() -> str:
    return shutil.which("npm.cmd") or shutil.which("npm") or "npm"


def _run_dev(production: bool = False) -> int:
    backend_env = dict(os.environ)
    existing_pp = backend_env.get("PYTHONPATH", "")
    backend_path = str(REPO_ROOT / "backend")
    backend_env["PYTHONPATH"] = (
        f"{backend_path}{os.pathsep}{existing_pp}" if existing_pp else backend_path
    )

    backend_cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ]
    if not production:
        backend_cmd.append("--reload")

    frontend_cmd = [_npm_exe(), "run", "start" if production else "dev"]

    mode_label = "production" if production else "dev"
    print(f"Starting Raahi ({mode_label}) backend (http://127.0.0.1:8000) and frontend (http://localhost:3000)...")
    print("Press Ctrl+C to stop both servers.")

    p_back = subprocess.Popen(backend_cmd, cwd=REPO_ROOT, env=backend_env)
    p_front = subprocess.Popen(frontend_cmd, cwd=REPO_ROOT / "frontend")

    try:
        while True:
            if p_back.poll() is not None:
                return p_back.returncode or 0
            if p_front.poll() is not None:
                return p_front.returncode or 0
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping Raahi servers...")
    finally:
        for proc in (p_front, p_back):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
    return 0


def _target_cities(city_arg: str) -> list[str]:
    if city_arg.lower() != "all":
        return [city_arg]
    cities_dir = REPO_ROOT / "data" / "cities"
    order = ["jaipur", "udaipur", "jodhpur", "jaisalmer", "pushkar"]
    found = {p.stem for p in cities_dir.glob("*.json")} if cities_dir.exists() else {"jaipur"}
    return [c for c in order if c in found] + sorted(c for c in found if c not in order)


def main() -> int:
    parser = argparse.ArgumentParser(description="Raahi project task runner")
    parser.add_argument(
        "command",
        choices=["setup", "seed", "clean", "verify", "validate", "test", "dev", "start", "all"],
        help="Task to execute",
    )
    parser.add_argument(
        "--city",
        default="all",
        help="City ID (default: all for validate/clean/all, or jaipur/udaipur/jodhpur/jaisalmer/pushkar)",
    )
    args = parser.parse_args()

    py = sys.executable
    npm = _npm_exe()
    npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    cities = _target_cities(args.city)

    if args.command == "setup":
        rc = _run([py, "-m", "pip", "install", "-r", "backend/requirements.txt"])
        if rc != 0:
            return rc
        return _run([npm, "install"], cwd=REPO_ROOT / "frontend")
    if args.command == "seed":
        seed_cities = ["jaipur"] if args.city.lower() == "all" else cities
        for city in seed_cities:
            rc = _run([py, "scripts/seed_overpass.py", "--city", city])
            if rc != 0:
                return rc
        return 0
    if args.command == "clean":
        for city in cities:
            rc = _run([py, "scripts/clean_places.py", "--city", city])
            if rc != 0:
                return rc
        return 0
    if args.command == "verify":
        return _run([py, "scripts/verify_places.py", "--city", args.city])
    if args.command == "validate":
        for city in cities:
            rc = _run([py, "scripts/validate_places.py", "--city", city])
            if rc != 0:
                return rc
        return 0
    if args.command == "test":
        for cmd, cwd in (
            ([py, "-m", "pytest"], REPO_ROOT),
            ([npx, "tsc", "--noEmit"], REPO_ROOT / "frontend"),
            ([npm, "test"], REPO_ROOT / "frontend"),
        ):
            rc = _run(cmd, cwd=cwd)
            if rc != 0:
                return rc
        return 0
    if args.command == "dev":
        return _run_dev(production=False)
    if args.command == "start":
        build_rc = _run([npm, "run", "build"], cwd=REPO_ROOT / "frontend")
        if build_rc != 0:
            return build_rc
        return _run_dev(production=True)
    if args.command == "all":
        cmds: list[tuple[list[str], Path]] = []
        for city in cities:
            cmds.append(([py, "scripts/validate_places.py", "--city", city], REPO_ROOT))
        cmds.extend(
            [
                ([py, "-m", "pytest"], REPO_ROOT),
                ([npx, "tsc", "--noEmit"], REPO_ROOT / "frontend"),
                ([npm, "test"], REPO_ROOT / "frontend"),
            ]
        )
        for cmd, cwd in cmds:
            rc = _run(cmd, cwd=cwd)
            if rc != 0:
                return rc
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
