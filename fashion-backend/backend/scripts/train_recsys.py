#!/usr/bin/env python

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Iterable, Mapping, Sequence

import pandas as pd

# Ensure backend package is importable when running as a script
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.data_store import DataStore
from app.inference_utils import promote_run_to_inference
from app.settings import Settings


def load_dotenv_file(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip()


load_dotenv_file(BACKEND_ROOT / ".env")


DEFAULT_SNAPSHOT_DIR = Path("backend") / "data_snapshot"
DEFAULT_ARTIFACT_DIR = Path("backend") / "artifacts"
DEFAULT_INFERENCE_DIR = Path("backend") / "inference"

# Mapping from snapshot CSV -> location expected by train_pipeline
COPY_MAP: Mapping[str, str] = {
    "products.csv": "collected_data/products_rows.csv",
    "product_variants.csv": "collected_data/product_variants_rows.csv",
    "profiles.csv": "generated_data/profiles.csv",
    "product_interactions.csv": "generated_data/product_interactions.csv",
    "orders.csv": "generated_data/orders.csv",
    "order_items.csv": "generated_data/order_items.csv",
    "cart_items.csv": "generated_data/cart_items.csv",
    "wishlist_items.csv": "generated_data/wishlist_items.csv",
}


def export_dataframe(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if df is None or df.empty:
        df = pd.DataFrame()
    df.to_csv(path, index=False)


def export_records(records: Sequence[Mapping], path: Path) -> None:
    df = pd.DataFrame.from_records(records or [])
    export_dataframe(df, path)


def fetch_supabase_snapshot(store: DataStore, output_dir: Path) -> None:
    if store.supabase is None:
        raise RuntimeError("Supabase credentials missing. Set SUPABASE_URL and SUPABASE_SERVICE_KEY before running.")

    store.refresh()

    export_dataframe(store.products_df, output_dir / "products.csv")
    export_dataframe(store.variants_df, output_dir / "product_variants.csv")
    export_dataframe(store.profiles_df, output_dir / "profiles.csv")
    export_dataframe(store.interactions_df, output_dir / "product_interactions.csv")

    tables: Iterable[tuple[str, str]] = (
        ("orders", "orders.csv"),
        ("order_items", "order_items.csv"),
        ("cart_items", "cart_items.csv"),
        ("wishlist_items", "wishlist_items.csv"),
    )
    for table_name, relative_path in tables:
        try:
            records = store._fetch_table(table_name)  # type: ignore[attr-defined]
        except Exception:
            records = []
        export_records(records, output_dir / relative_path)


def prepare_training_input(snapshot_dir: Path) -> Path:
    temp_dir = Path(tempfile.mkdtemp(prefix="train_input_", dir=str(snapshot_dir.parent)))
    for src_name, dest_rel in COPY_MAP.items():
        src = snapshot_dir / src_name
        if not src.exists():
            continue
        dest = temp_dir / dest_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    return temp_dir


def run_training(data_root: Path, artifact_dir: Path, k: int, extra_args: Sequence[str]) -> Path:
    artifact_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        "-m",
        "app.recsys.train_pipeline",
        "--data-root",
        str(data_root),
        "--k",
        str(k),
        "--artifact-dir",
        str(artifact_dir),
    ]
    if extra_args:
        cmd.extend(extra_args)

    env = os.environ.copy()
    py_paths = [str(BACKEND_ROOT)]
    existing = env.get("PYTHONPATH")
    if existing:
        py_paths.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(py_paths)

    completed = subprocess.run(cmd, check=False, env=env, cwd=str(BACKEND_ROOT))
    if completed.returncode != 0:
        raise RuntimeError(f"Training pipeline failed with exit code {completed.returncode}")

    runs = sorted(
        (p for p in artifact_dir.glob("run_*") if p.is_dir()),
        key=lambda p: p.stat().st_mtime,
    )
    if not runs:
        raise RuntimeError("Training completed but no run_* directory was created.")
    return runs[-1]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch Supabase data, train models, and optionally promote the latest run."
    )
    parser.add_argument(
        "--snapshot-dir",
        default=str(DEFAULT_SNAPSHOT_DIR),
        help="Directory where CSV snapshots will be written.",
    )
    parser.add_argument(
        "--artifact-dir",
        default=str(DEFAULT_ARTIFACT_DIR),
        help="Directory where run_* folders will be created.",
    )
    parser.add_argument(
        "--inference-dir",
        default=str(DEFAULT_INFERENCE_DIR),
        help="Directory to hold the promoted inference bundle.",
    )
    parser.add_argument("--k", type=int, default=20, help="Evaluation cutoff (default: 20).")
    parser.add_argument(
        "--no-promote",
        action="store_true",
        help="Skip copying artifacts into the inference directory.",
    )
    parser.add_argument(
        "--skip-snapshot",
        action="store_true",
        help="Reuse existing snapshot CSVs instead of fetching Supabase.",
    )
    parser.add_argument(
        "--extra-args",
        nargs=argparse.REMAINDER,
        help="Additional arguments forwarded to app.recsys.train_pipeline.",
    )
    args = parser.parse_args()

    snapshot_dir = Path(args.snapshot_dir)
    artifact_dir = Path(args.artifact_dir)
    inference_dir = Path(args.inference_dir)

    settings = Settings()

    if not args.skip_snapshot:
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        store = DataStore(settings=settings, root=snapshot_dir)
        fetch_supabase_snapshot(store, snapshot_dir)

    training_input = prepare_training_input(snapshot_dir)

    try:
        latest_run = run_training(training_input, artifact_dir, args.k, args.extra_args or [])
    finally:
        shutil.rmtree(training_input, ignore_errors=True)

    if not args.no_promote:
        promote_run_to_inference(latest_run, inference_dir)

    print(f"Training complete. Latest run: {latest_run}")
    if not args.no_promote:
        print(f"Inference bundle updated at: {inference_dir}")


if __name__ == "__main__":
    main()

