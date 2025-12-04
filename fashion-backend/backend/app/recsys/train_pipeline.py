from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import joblib
import numpy as np
import pandas as pd
from scipy import sparse
import matplotlib.pyplot as plt

from .cb_text import (
    build_item_text,
    build_user_profiles,
    build_field_weighted_tfidf,
    build_phrase_tfidf,
    fit_hashing,
    fit_tfidf,
    recommend_by_profile,
    recommend_with_scores as cb_recommend_with_scores,
    transform_field_weighted_tfidf,
    transform_phrase_tfidf,
)
from .cb_text_bm25 import build_bm25_index, bm25_recommend_with_scores
from .cf_als import recommend_users as als_recommend, recommend_with_scores as als_recommend_with_scores, train_als
from .cf_bpr import (
    recommend_users as bpr_recommend,
    recommend_with_scores as bpr_recommend_with_scores,
    train_bpr,
)
from .data import (
    add_weights_and_recency,
    build_id_maps,
    build_interaction_matrix,
    load_frames,
    preprocess_items,
    temporal_split,
)
from .hybrid import blend_scores, mmr_rerank
from .metrics import mrr_at_k, ndcg_at_k, recall_at_k


@dataclass
class RecommendationResult:
    name: str
    recommendations: Dict[str, List[str]]
    scores: Dict[str, Dict[str, float]] | None


def _prepare_datasets(root: Path) -> dict:
    frames = load_frames(str(root))
    products = preprocess_items(frames["products"])
    interactions = add_weights_and_recency(frames["interactions"])
    interactions = interactions[interactions["product_id"].isin(products["id"])]
    interactions = interactions.dropna(subset=["user_id", "product_id"])

    train_df, val_df, test_df = temporal_split(interactions, 0.7, 0.1)

    uid2i, iid2i, user_ids, item_ids = build_id_maps(train_df["user_id"], train_df["product_id"])
    train_mat = build_interaction_matrix(train_df, uid2i, iid2i)

    if train_mat.shape[0] != len(user_ids) or train_mat.shape[1] != len(item_ids):
        raise ValueError("Mismatch between interaction matrix shape and ID lists")

    train_user_items = (
        train_df.groupby("user_id")["product_id"].apply(lambda s: s.unique().tolist()).to_dict()
    )
    exclude = {u: set(items) for u, items in train_user_items.items()}

    val_last = val_df.sort_values(["user_id", "created_at"]).groupby("user_id").tail(1)
    ground_truth = {
        u: [pid]
        for u, pid in zip(val_last["user_id"], val_last["product_id"])
        if u in set(user_ids)
    }

    item_index = {pid: idx for idx, pid in enumerate(item_ids)}

    products_ordered = products.set_index("id").reindex(item_ids)
    corpus = build_item_text(products_ordered.fillna(""))
    tfidf_vec, tfidf_X = fit_tfidf(corpus)
    hash_vec, hash_X = fit_hashing(corpus)
    fw_tfidf_matrix, fw_transformers, fw_svd = build_field_weighted_tfidf(products_ordered, include_phrases=True)
    phrase_vec, phrase_svd, phrase_matrix = build_phrase_tfidf(products_ordered, use_svd=True, svd_dim=128)
    bm25_index = build_bm25_index(products_ordered)

    popularity = train_df.groupby("product_id")["weight"].sum().to_dict()

    return {
        "products": products_ordered,
        "train_df": train_df,
        "val_df": val_df,
        "test_df": test_df,
        "train_mat": train_mat,
        "user_ids": user_ids,
        "item_ids": item_ids,
        "item_index": item_index,
        "ground_truth": ground_truth,
        "exclude": exclude,
        "popularity": popularity,
        "tfidf_vec": tfidf_vec,
        "tfidf_X": tfidf_X.tocsr(),
        "hash_vec": hash_vec,
        "hash_X": hash_X.tocsr(),
        "fw_transformers": fw_transformers,
        "fw_matrix": fw_tfidf_matrix if isinstance(fw_tfidf_matrix, np.ndarray) else fw_tfidf_matrix.tocsr(),
        "fw_svd": fw_svd,
        "phrase_vec": phrase_vec,
        "phrase_svd": phrase_svd,
        "phrase_matrix": phrase_matrix,
        "bm25_index": bm25_index,
    }


def _metrics_for(recommended: Dict[str, List[str]], ground_truth: Dict[str, List[str]], k: int) -> Dict[str, float]:
    return {
        f"ndcg@{k}": ndcg_at_k(recommended, ground_truth, k),
        f"recall@{k}": recall_at_k(recommended, ground_truth, k),
        f"mrr@{k}": mrr_at_k(recommended, ground_truth, k),
        "coverage": len(set(recommended.keys()) & set(ground_truth.keys())) / max(len(ground_truth), 1),
    }


def _top_k_from_scores(scores: Dict[str, Dict[str, float]], k: int) -> Dict[str, List[str]]:
    recs: Dict[str, List[str]] = {}
    for u, score_map in scores.items():
        if not score_map:
            continue
        top = sorted(score_map.items(), key=lambda kv: kv[1], reverse=True)[:k]
        recs[u] = [item for item, _ in top]
    return recs


def train_and_evaluate(
    root: Path,
    k: int = 20,
    hybrid_weight_grid: Iterable[Tuple[float, float, float]] | None = None,
    mmr_lambdas: Iterable[float] | None = None,
) -> Dict:
    hybrid_weight_grid = list(hybrid_weight_grid or [(0.6, 0.4, 0.0), (0.6, 0.3, 0.1), (0.5, 0.4, 0.1)])
    mmr_lambdas = list(mmr_lambdas or [0.2, 0.3])

    data = _prepare_datasets(root)
    user_ids = data["user_ids"]
    item_ids = data["item_ids"]
    train_mat = data["train_mat"]
    ground_truth = data["ground_truth"]
    exclude = data["exclude"]
    popularity = data["popularity"]
    item_index = data["item_index"]
    tfidf_vec = data["tfidf_vec"]
    tfidf_X = data["tfidf_X"]
    hash_vec = data["hash_vec"]
    hash_X = data["hash_X"]
    fw_transformers = data["fw_transformers"]
    fw_svd = data["fw_svd"]
    fw_matrix = data["fw_matrix"] if sparse.issparse(data["fw_matrix"]) else sparse.csr_matrix(data["fw_matrix"])
    phrase_vec = data["phrase_vec"]
    phrase_svd = data["phrase_svd"]
    phrase_matrix = data["phrase_matrix"] if sparse.issparse(data["phrase_matrix"]) else sparse.csr_matrix(data["phrase_matrix"])
    bm25_index = data["bm25_index"]

    report = {
        "data": {
            "root": str(root),
            "num_users_train": len(user_ids),
            "num_items_train": len(item_ids),
            "num_interactions_train": int(data["train_df"].shape[0]),
            "num_users_eval": len(ground_truth),
        },
        "metrics": {
            "cf": {},
            "cb": {},
            "hybrid": {"blend": {}, "blend_mmr": {}},
        },
    }

    # Collaborative filtering models
    als_model = train_als(train_mat, factors=64, reg=0.05, alpha=20.0, iterations=20)
    als_scores = als_recommend_with_scores(als_model, train_mat, user_ids, item_ids, N=max(k * 3, 100))
    als_recs = _top_k_from_scores(als_scores, k)
    report["metrics"]["cf"]["ALS"] = _metrics_for(als_recs, ground_truth, k)

    bpr_model = train_bpr(train_mat, factors=64, reg=1e-3, learning_rate=0.05, epochs=50)
    bpr_scores = bpr_recommend_with_scores(bpr_model, train_mat, user_ids, item_ids, N=max(k * 3, 100))
    bpr_recs = _top_k_from_scores(bpr_scores, k)
    report["metrics"]["cf"]["BPR"] = _metrics_for(bpr_recs, ground_truth, k)

    # Content-based models
    user_history = {u: data["train_df"][data["train_df"]["user_id"] == u]["product_id"].unique().tolist() for u in user_ids}

    tfidf_profiles = build_user_profiles(user_history, item_index, tfidf_X)
    tfidf_scores = cb_recommend_with_scores(tfidf_profiles, tfidf_X, item_ids, exclude=exclude, N=max(k * 3, 100))
    tfidf_recs = _top_k_from_scores(tfidf_scores, k)
    report["metrics"]["cb"]["TFIDF"] = _metrics_for(tfidf_recs, ground_truth, k)

    hash_profiles = build_user_profiles(user_history, item_index, hash_X)
    hash_scores = cb_recommend_with_scores(hash_profiles, hash_X, item_ids, exclude=exclude, N=max(k * 3, 100))
    hash_recs = _top_k_from_scores(hash_scores, k)
    report["metrics"]["cb"]["Hashing"] = _metrics_for(hash_recs, ground_truth, k)

    fw_profiles = build_user_profiles(user_history, item_index, fw_matrix)
    fw_scores = cb_recommend_with_scores(fw_profiles, fw_matrix, item_ids, exclude=exclude, N=max(k * 3, 100))
    fw_recs = _top_k_from_scores(fw_scores, k)
    report["metrics"]["cb"]["TFIDF_Weighted"] = _metrics_for(fw_recs, ground_truth, k)

    phrase_profiles = build_user_profiles(user_history, item_index, phrase_matrix)
    phrase_scores = cb_recommend_with_scores(phrase_profiles, phrase_matrix, item_ids, exclude=exclude, N=max(k * 3, 100))
    phrase_recs = _top_k_from_scores(phrase_scores, k)
    report["metrics"]["cb"]["TFIDF_Phrase"] = _metrics_for(phrase_recs, ground_truth, k)

    bm25_scores = bm25_recommend_with_scores(bm25_index, user_history, item_ids, exclude=exclude, N=max(k * 3, 100))
    bm25_recs = _top_k_from_scores(bm25_scores, k)
    report["metrics"]["cb"]["BM25"] = _metrics_for(bm25_recs, ground_truth, k)

    # Select best CF and CB models based on NDCG then Recall
    def _best_model(metric_block: Dict[str, Dict[str, float]]):
        return max(
            metric_block.items(),
            key=lambda kv: (kv[1][f"ndcg@{k}"], kv[1][f"recall@{k}"], kv[1][f"mrr@{k}"] if f"mrr@{k}" in kv[1] else 0.0),
        )

    best_cf_name, _ = _best_model(report["metrics"]["cf"])
    best_cb_name, _ = _best_model(report["metrics"]["cb"])

    best_cf_scores = als_scores if best_cf_name == "ALS" else bpr_scores
    cb_score_map = {
        "TFIDF": tfidf_scores,
        "Hashing": hash_scores,
        "TFIDF_Weighted": fw_scores,
        "TFIDF_Phrase": phrase_scores,
        "BM25": bm25_scores,
    }
    best_cb_scores = cb_score_map.get(best_cb_name, tfidf_scores)

    candidate_k = max(k * 3, 60)

    for w_cf, w_cb, w_pop in hybrid_weight_grid:
        blend_all = blend_scores(best_cf_scores, best_cb_scores, popularity, w_cf=w_cf, w_cb=w_cb, w_pop=w_pop, top_k=candidate_k)
        blend_recs = {u: recs[:k] for u, recs in blend_all.items()}
        key = f"cf={w_cf:.2f}|cb={w_cb:.2f}|pop={w_pop:.2f}"
        report["metrics"]["hybrid"]["blend"][key] = _metrics_for(blend_recs, ground_truth, k)

        for lam in mmr_lambdas:
            mmr_recs: Dict[str, List[str]] = {}
            for u, recs in blend_all.items():
                if not recs:
                    continue
                idxs = [item_index.get(pid) for pid in recs if pid in item_index]
                if not idxs:
                    continue
                item_vectors = tfidf_X[idxs].toarray()
                reranked = mmr_rerank(recs, item_vectors, lambda_div=lam, k=k)
                mmr_recs[u] = reranked
            mmr_key = f"{key}|mmr={lam:.2f}"
            report["metrics"]["hybrid"]["blend_mmr"][mmr_key] = _metrics_for(mmr_recs, ground_truth, k)

    best_hybrid_blend = _best_model(report["metrics"]["hybrid"]["blend"]) if report["metrics"]["hybrid"]["blend"] else (None, {})
    best_hybrid_mmr = _best_model(report["metrics"]["hybrid"]["blend_mmr"]) if report["metrics"]["hybrid"]["blend_mmr"] else (None, {})

    report["best_models"] = {
        "cf": best_cf_name,
        "cb": best_cb_name,
        "hybrid_blend": best_hybrid_blend[0],
        "hybrid_blend_metrics": best_hybrid_blend[1],
        "hybrid_mmr": best_hybrid_mmr[0],
        "hybrid_mmr_metrics": best_hybrid_mmr[1],
    }

    artifacts = {
        "als_model": als_model,
        "bpr_model": bpr_model,
        "tfidf_vec": tfidf_vec,
        "tfidf_matrix": tfidf_X,
        "hash_vec": hash_vec,
        "hash_matrix": hash_X,
        "fw_transformers": fw_transformers,
        "fw_svd": fw_svd,
        "fw_matrix": fw_matrix,
        "phrase_vec": phrase_vec,
        "phrase_svd": phrase_svd,
        "phrase_matrix": phrase_matrix,
        "bm25_index": bm25_index,
        "item_ids": item_ids,
        "user_ids": user_ids,
    }

    return report, artifacts


def _flatten_metrics(report: Dict) -> pd.DataFrame:
    rows: List[Dict] = []

    def walk(family: str, name: str, value):
        if isinstance(value, dict) and all(isinstance(v, (int, float)) for v in value.values()):
            row = {"family": family, "model": name}
            row.update(value)
            rows.append(row)
            return
        if isinstance(value, dict):
            for subkey, subval in value.items():
                subname = f"{name}:{subkey}" if name else subkey
                walk(family, subname, subval)

    for family, metrics in report.get("metrics", {}).items():
        for name, values in metrics.items():
            walk(family, name, values)

    return pd.DataFrame(rows)


def _to_python_scalar(value):
    if isinstance(value, np.generic):
        return value.item()
    return value


def _sanitize(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _save_artifacts(artifact_root: Path, report: Dict, artifacts: Dict):
    artifact_root.mkdir(parents=True, exist_ok=True)

    existing_runs = sorted(
        [p for p in artifact_root.iterdir() if p.is_dir() and p.name.startswith("run_")],
        key=lambda p: int(p.name.split("_")[-1]) if p.name.split("_")[-1].isdigit() else -1,
    )
    run_index = int(existing_runs[-1].name.split("_")[-1]) + 1 if existing_runs else 0
    run_dir = artifact_root / f"run_{run_index}"
    run_dir.mkdir(parents=True, exist_ok=True)

    overview_dir = run_dir / "overview"
    overview_dir.mkdir(exist_ok=True)

    metrics_path = overview_dir / "metrics.json"
    metrics_path.write_text(json.dumps(report, indent=2))

    best_models_path = overview_dir / "best_models.json"
    best_models_path.write_text(json.dumps(report.get("best_models", {}), indent=2))

    df = _flatten_metrics(report)
    df.to_csv(overview_dir / "metrics.csv", index=False)

    plots_dir = overview_dir / "plots"
    plots_dir.mkdir(exist_ok=True)

    def _plot_bar(sub_df: pd.DataFrame, title: str, filename: str):
        if sub_df.empty:
            return
        plt.figure(figsize=(10, 6))
        plt.bar(sub_df["model"], sub_df["ndcg@20"], color="steelblue")
        plt.title(title)
        plt.ylabel("NDCG@20")
        plt.xticks(rotation=45, ha="right")
        plt.tight_layout()
        plt.savefig(plots_dir / filename, dpi=150)
        plt.close()

    _plot_bar(df[df["family"] == "cf"], "CF Models NDCG@20", "cf_ndcg.png")
    _plot_bar(df[df["family"] == "cb"], "CB Models NDCG@20", "cb_ndcg.png")
    _plot_bar(df[df["family"] == "hybrid"], "Hybrid Models NDCG@20", "hybrid_ndcg.png")

    summary_lines = [
        "# Recommendation Benchmark Report",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Dataset",
    ]
    for key, value in report.get("data", {}).items():
        summary_lines.append(f"- **{key}**: {value}")
    summary_lines.append("")

    summary_lines.append("## Best Models")
    for key, value in report.get("best_models", {}).items():
        summary_lines.append(f"- **{key}**: {value}")
    summary_lines.append("")

    summary_lines.append("## Metrics (excerpt)")
    summary_lines.append(df.round(4).to_markdown())

    (overview_dir / "report.md").write_text("\n".join(summary_lines))

    logs_lines = [
        "Best CF: " + str(report.get("best_models", {}).get("cf")),
        "Best CB: " + str(report.get("best_models", {}).get("cb")),
        "Best Hybrid: " + str(report.get("best_models", {}).get("hybrid_blend")),
        "Best Hybrid (MMR): " + str(report.get("best_models", {}).get("hybrid_mmr")),
    ]
    (overview_dir / "logs.txt").write_text("\n".join(logs_lines))

    def save_model_metrics(sub_df: pd.DataFrame, base_dir: Path, prefix: str) -> Dict[str, Path]:
        mapping: Dict[str, Path] = {}
        for _, row in sub_df.iterrows():
            name = str(row["model"])
            sanitized = _sanitize(name)
            model_dir = base_dir / f"{prefix}_{sanitized}"
            model_dir.mkdir(exist_ok=True)
            metrics = {
                k: _to_python_scalar(v)
                for k, v in row.items()
                if k not in {"family", "model"}
            }
            (model_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))

            plt.figure(figsize=(4, 3))
            keys = [k for k in metrics.keys() if k.endswith("@20")]
            values = [metrics[k] for k in keys]
            plt.bar(keys, values, color="steelblue")
            plt.ylim(0, max(values + [0.001]) * 1.1)
            plt.title(name)
            plt.tight_layout()
            plt.savefig(model_dir / "metrics.png", dpi=120)
            plt.close()

            (model_dir / "notes.txt").write_text(f"Model: {name}\nSaved on {datetime.now(timezone.utc).isoformat()}\n")

            mapping[name] = model_dir
        return mapping

    cf_base = run_dir / "cf"
    cf_base.mkdir(exist_ok=True)
    cf_rows = df[df["family"] == "cf"]
    cf_dirs = save_model_metrics(cf_rows, cf_base, "cf")

    if "BPR" in cf_dirs:
        bpr_dir = cf_dirs["BPR"]
        bpr = artifacts["bpr_model"]
        np.savez_compressed(
            bpr_dir / "model.npz",
            user_factors=bpr.user_factors,
            item_factors=bpr.item_factors,
            user_ids=np.array(artifacts["user_ids"]),
            item_ids=np.array(artifacts["item_ids"]),
        )
    if "ALS" in cf_dirs:
        als_dir = cf_dirs["ALS"]
        als = artifacts["als_model"]
        np.savez_compressed(
            als_dir / "model.npz",
            user_factors=als.user_factors,
            item_factors=als.item_factors,
            user_ids=np.array(artifacts["user_ids"]),
            item_ids=np.array(artifacts["item_ids"]),
        )

    cb_base = run_dir / "cb"
    cb_base.mkdir(exist_ok=True)
    cb_rows = df[df["family"] == "cb"]
    cb_dirs = save_model_metrics(cb_rows, cb_base, "cb")

    if "TFIDF" in cb_dirs:
        joblib.dump({"vectorizer": artifacts["tfidf_vec"], "item_ids": artifacts["item_ids"]}, cb_dirs["TFIDF"] / "model.joblib")
    if "TFIDF_Weighted" in cb_dirs:
        joblib.dump({"transformers": artifacts["fw_transformers"], "svd": artifacts["fw_svd"], "item_ids": artifacts["item_ids"]}, cb_dirs["TFIDF_Weighted"] / "model.joblib")
    if "TFIDF_Phrase" in cb_dirs:
        joblib.dump({"vectorizer": artifacts["phrase_vec"], "svd": artifacts["phrase_svd"], "item_ids": artifacts["item_ids"]}, cb_dirs["TFIDF_Phrase"] / "model.joblib")
    if "BM25" in cb_dirs:
        joblib.dump({"bm25_index": artifacts["bm25_index"], "item_ids": artifacts["item_ids"]}, cb_dirs["BM25"] / "model.joblib")
    if "Hashing" in cb_dirs:
        (cb_dirs["Hashing"] / "model_meta.json").write_text(json.dumps({"n_features": artifacts["hash_vec"].n_features}, indent=2))

    best_cb = report.get("best_models", {}).get("cb")
    cb_overview_meta = {"type": best_cb}
    if best_cb == "Hashing":
        cb_overview_meta["n_features"] = artifacts["hash_vec"].n_features
    (overview_dir / "cb_meta.json").write_text(json.dumps(cb_overview_meta, indent=2))
    if best_cb and best_cb in cb_dirs:
        (cb_dirs[best_cb] / "best_flag.txt").write_text("Selected as best CB model")

    hybrid_base = run_dir / "hybrid"
    hybrid_base.mkdir(exist_ok=True)
    hybrid_rows = df[df["family"] == "hybrid"]
    if not hybrid_rows.empty:
        hybrid_rows.to_csv(hybrid_base / "metrics.csv", index=False)
        save_model_metrics(hybrid_rows, hybrid_base, "hybrid")

    print(f"Artifacts saved to {run_dir}")


def main():
    parser = argparse.ArgumentParser(description="Train and evaluate CF/CB/Hybrid recommenders")
    parser.add_argument(
        "--data-root",
        default=str(Path(__file__).resolve().parents[2]),
        help="Project root containing generated_data/ and collected_data/",
    )
    parser.add_argument("--k", type=int, default=20, help="Evaluation cutoff")
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Optional path to write JSON report",
    )
    parser.add_argument(
        "--artifact-dir",
        type=str,
        default=None,
        help="Directory to save metrics, plots, and model artifacts",
    )
    args = parser.parse_args()

    root = Path(args.data_root).resolve()
    report, artifacts = train_and_evaluate(root, k=args.k)
    print(json.dumps(report, indent=2))
    if args.output:
        Path(args.output).write_text(json.dumps(report, indent=2))
    if args.artifact_dir:
        artifact_dir = Path(args.artifact_dir)
        _save_artifacts(artifact_dir, report, artifacts)


if __name__ == "__main__":
    main()
