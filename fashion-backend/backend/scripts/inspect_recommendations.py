#!/usr/bin/env python

from __future__ import annotations

import csv
import argparse
import sys
from pathlib import Path
from typing import Iterable, Tuple

# Ensure project root is on sys.path when running as a script.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib.pyplot as plt
from tabulate import tabulate

from app.settings import Settings
from app.data_store import DataStore
from app.recommender import HybridRecommender


def _coerce_score(score):
    return float(score) if score is not None else 0.0


def _extract_rows(store: DataStore, entries: Iterable, title: str) -> Tuple[list, list]:
    rows = []
    labels = []
    scores = []
    for entry in entries:
        product = store.product_map.get(entry.product_id, {})
        name = product.get("name", "<unknown>")
        rows.append(
            [
                entry.product_id,
                name,
                entry.source,
                entry.reason or "",
                entry.score if entry.score is not None else "",
            ]
        )
        labels.append(f"{name}\n({entry.product_id[:6]})")
        scores.append(_coerce_score(entry.score))
    return rows, (labels, scores, title)


def _plot_scores(labels: list[str], scores: list[float], title: str, output: Path) -> None:
    if not scores:
        return
    plt.figure(figsize=(max(6, len(scores) * 1.1), 4))
    bars = plt.bar(range(len(scores)), scores, color="steelblue")
    plt.xticks(range(len(scores)), labels, rotation=45, ha="right")
    plt.ylabel("Score (zero for fallback)")
    plt.title(title)

    for bar, score in zip(bars, scores):
        plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{score:.2f}", ha="center", va="bottom")

    plt.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output, dpi=150)
    plt.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect recommendations for a user or product.")
    parser.add_argument("--user-id", help="Profile ID to inspect")
    parser.add_argument("--product-id", help="Product ID to inspect")
    parser.add_argument("--limit", type=int, default=12, help="Number of recommendations to show")
    parser.add_argument("--data-root", type=str, default="research", help="Data root (defaults to research/)")
    parser.add_argument("--artifacts-dir", type=str, help="Override artifacts run directory")
    parser.add_argument("--plot", type=str, help="Optional path to save a bar chart of scores")
    parser.add_argument("--csv", type=str, help="Optional path to save the table as CSV")
    parser.add_argument(
        "--skip-supabase",
        action="store_true",
        help="Skip connecting to Supabase (use local CSV data only)",
    )

    args = parser.parse_args()
    if not args.user_id and not args.product_id:
        parser.error("Please provide --user-id or --product-id")

    settings = Settings()
    if args.skip_supabase:
        settings.supabase_url = ""
        settings.supabase_service_key = ""
    if args.artifacts_dir:
        settings.artifacts_run_dir = args.artifacts_dir

    store = DataStore(settings=settings, root=Path(args.data_root))
    recommender = HybridRecommender(Path(settings.artifacts_run_dir), store)
    store.set_recommender(recommender)

    if args.user_id:
        debug = store.debug_user_recommendations(args.user_id, limit=args.limit)
        rows, plot_meta = _extract_rows(store, debug.items, f"User {args.user_id}")
    else:
        debug = store.debug_product_recommendations(args.product_id, limit=args.limit)
        rows, plot_meta = _extract_rows(store, debug.items, f"Product {args.product_id}")

    if not rows:
        print("No recommendations available.", file=sys.stderr)
        sys.exit(1)

    headers = ["Product ID", "Name", "Source", "Reason", "Score"]
    print(tabulate(rows, headers=headers, tablefmt="grid"))

    if args.csv:
        csv_path = Path(args.csv)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(headers + ["RawScore"])
            for entry in debug.items:
                product = store.product_map.get(entry.product_id, {})
                name = product.get("name", "<unknown>")
                reason = entry.reason or ""
                score = entry.score if entry.score is not None else ""
                writer.writerow([
                    entry.product_id,
                    name,
                    entry.source,
                    reason,
                    score if score != "" else "",
                    entry.score,
                ])
        print(f"\nSaved table to: {csv_path}")

    if args.plot:
        labels, scores, title = plot_meta
        _plot_scores(labels, scores, title, Path(args.plot))
        print(f"\nSaved plot to: {args.plot}")


if __name__ == "__main__":
    main()

