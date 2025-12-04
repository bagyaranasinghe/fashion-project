#!/usr/bin/env python

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def run_training():
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(BACKEND_ROOT) if not existing else f"{BACKEND_ROOT}{os.pathsep}{existing}"
    cmd = [sys.executable, str(BACKEND_ROOT / "scripts" / "train_recsys.py"), "--k", "20"]
    subprocess.check_call(cmd, env=env, cwd=str(BACKEND_ROOT.parents[1]))


def main():
    try:
        run_training()
    except subprocess.CalledProcessError as exc:
        print(f"[schedule_training] Training failed with exit code {exc.returncode}", file=sys.stderr)
        sys.exit(exc.returncode)


if __name__ == "__main__":
    main()

