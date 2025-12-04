from __future__ import annotations

import json
import shutil
from pathlib import Path


def sanitize(name: str) -> str:
    """Convert model identifiers into directory-friendly names."""
    return "_".join(filter(None, "".join(ch if ch.isalnum() else " " for ch in name.lower()).split()))


def promote_run_to_inference(run_dir: Path, inference_dir: Path) -> None:
    """Copy the best models from a training run into the inference bundle."""
    if not run_dir.exists():
        raise RuntimeError(f"Training run not found: {run_dir}")

    overview_dir = run_dir / "overview"
    if not overview_dir.exists():
        raise RuntimeError(f"Overview directory missing in {run_dir}")

    best_models_path = overview_dir / "best_models.json"
    if not best_models_path.exists():
        raise RuntimeError(f"best_models.json not found in {overview_dir}")

    best_models = json.loads(best_models_path.read_text())

    if inference_dir.exists():
        shutil.rmtree(inference_dir)

    (inference_dir / "overview").mkdir(parents=True, exist_ok=True)
    shutil.copy2(best_models_path, inference_dir / "overview" / "best_models.json")

    cb_meta_path = overview_dir / "cb_meta.json"
    if cb_meta_path.exists():
        shutil.copy2(cb_meta_path, inference_dir / "overview" / "cb_meta.json")

    cf_name = best_models.get("cf")
    if cf_name:
        cf_dir = run_dir / "cf" / sanitize(f"cf_{cf_name}")
        if not cf_dir.exists():
            raise RuntimeError(f"Expected CF model directory {cf_dir} missing.")
        dest_cf_dir = inference_dir / "cf" / cf_dir.name
        dest_cf_dir.mkdir(parents=True, exist_ok=True)
        for item in cf_dir.iterdir():
            if item.is_file():
                shutil.copy2(item, dest_cf_dir / item.name)

    cb_name = best_models.get("cb")
    if cb_name:
        cb_dir = run_dir / "cb" / sanitize(f"cb_{cb_name}")
        if cb_dir.exists():
            shutil.copytree(cb_dir, inference_dir / "cb" / cb_dir.name)


