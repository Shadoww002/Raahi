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


def main() -> int:
    parser = argparse.ArgumentParser(description="Raahi project task runner")
    parser.add_argument(
        "command",
        choices=["setup", "seed", "clean", "validate", "test", "dev", "start", "all"],
        help="Task to execute",
    )
    parser.add_argument("--city", default="jaipur", help="City ID (default: jaipur)")
    args = parser.parse_args()

    py = sys.executable
    npm = _npm_exe()

    if args.command == "setup":
        rc = _run([py, "-m", "pip", "install", "-r", "backend/requirements.txt"])
        if rc != 0:
            return rc
        return _run([npm, "install"], cwd=REPO_ROOT / "frontend")
    if args.command == "seed":
        return _run([py, "scripts/seed_overpass.py", "--city", args.city])
    if args.command == "clean":
        return _run([py, "scripts/clean_places.py", "--city", args.city])
    if args.command == "validate":
        return _run([py, "scripts/validate_places.py", "--city", args.city])
    if args.command == "test":
        rc = _run([py, "-m", "pytest"])
        if rc != 0:
            return rc
        return _run([npm, "test"], cwd=REPO_ROOT / "frontend")
    if args.command == "dev":
        return _run_dev(production=False)
    if args.command == "start":
        build_rc = _run([npm, "run", "build"], cwd=REPO_ROOT / "frontend")
        if build_rc != 0:
            return build_rc
        return _run_dev(production=True)
    if args.command == "all":
        for cmd, cwd in (
            ([py, "scripts/clean_places.py", "--city", args.city], REPO_ROOT),
            ([py, "scripts/validate_places.py", "--city", args.city], REPO_ROOT),
            ([py, "-m", "pytest"], REPO_ROOT),
            ([npm, "test"], REPO_ROOT / "frontend"),
        ):
            rc = _run(cmd, cwd=cwd)
            if rc != 0:
                return rc
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
