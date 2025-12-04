from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize

from app.recsys.cb_text import build_item_text
from app.recsys.hybrid import mmr_rerank


@dataclass
class Recommendation:
    product_id: str
    score: float
    reason: str
    source: str = "model"


def _sanitize(name: str) -> str:
    return "_".join(filter(None, "".join(ch if ch.isalnum() else " " for ch in name.lower()).split()))


class HybridRecommender:
    """Load CF/CB artifacts from the training pipeline and serve recommendations."""

    def __init__(self, artifact_dir: Path, datastore):
        self.artifact_dir = artifact_dir
        self.datastore = datastore

        overview = artifact_dir / "overview"
        best_models_path = overview / "best_models.json"
        if not best_models_path.exists():
            raise FileNotFoundError(f"Missing best_models.json in {overview}")
        self.best_models = json.loads(best_models_path.read_text())

        self.user_factors: Optional[np.ndarray] = None
        self.item_factors: Optional[np.ndarray] = None
        self.user_index: Dict[str, int] = {}
        self.item_index: Dict[str, int] = {}
        self._item_ids_list: List[str] = []

        self.cb_vectorizer: Optional[HashingVectorizer] = None
        self.cb_item_matrix: Optional[sparse.csr_matrix] = None
        self.cb_item_matrix_norm: Optional[sparse.csr_matrix] = None
        self.cb_item_ids: List[str] = []
        self.cb_item_index: Dict[str, int] = {}

        self.popularity: Dict[str, float] = {}
        self.w_cf: float = 1.0
        self.w_cb: float = 0.0
        self.w_pop: float = 0.0
        self.mmr_lambda: float = 0.0
        self.candidate_pool: int = 60

        self._parse_hybrid_config()
        self._load_cf_model()
        self._load_cb_model()
        self._compute_popularity()

    def _load_cf_model(self) -> None:
        cf_model = self.best_models.get("cf")
        if not cf_model:
            return
        sanitized = _sanitize(f"cf_{cf_model}")
        model_path = self.artifact_dir / "cf" / sanitized / "model.npz"
        if not model_path.exists():
            return
        data = np.load(model_path, allow_pickle=True)
        self.user_factors = data["user_factors"].astype(np.float32)
        self.item_factors = data["item_factors"].astype(np.float32)
        user_ids = data["user_ids"].astype(str)
        item_ids = data["item_ids"].astype(str)
        self.user_index = {uid: idx for idx, uid in enumerate(user_ids)}
        self.item_index = {pid: idx for idx, pid in enumerate(item_ids)}
        self._item_ids_list = list(item_ids)

    def _parse_hybrid_config(self) -> None:
        blend = self.best_models.get("hybrid_blend", "")
        weights: Dict[str, float] = {}
        for part in blend.split("|"):
            if "=" not in part:
                continue
            key, val = part.split("=", 1)
            try:
                weights[key.strip()] = float(val)
            except ValueError:
                continue
        self.w_cf = weights.get("cf", 1.0)
        self.w_cb = weights.get("cb", 0.0)
        self.w_pop = weights.get("pop", weights.get("popularity", 0.0))
        total = self.w_cf + self.w_cb + self.w_pop
        if total > 0:
            self.w_cf /= total
            self.w_cb /= total
            self.w_pop /= total

        mmr = self.best_models.get("hybrid_mmr", "")
        lambda_val: Optional[float] = None
        for part in mmr.split("|"):
            if part.strip().startswith("mmr="):
                try:
                    lambda_val = float(part.split("=", 1)[1])
                except ValueError:
                    lambda_val = None
        if lambda_val is not None:
            self.mmr_lambda = max(0.0, min(1.0, lambda_val))

    def _load_cb_model(self) -> None:
        cb_model = self.best_models.get("cb")
        if cb_model != "Hashing":
            return

        n_features = self._load_cb_n_features(default=2**18)
        self.cb_vectorizer = HashingVectorizer(
            n_features=n_features,
            alternate_sign=False,
            analyzer="word",
            ngram_range=(1, 2),
        )
        self._build_cb_item_matrix()

    def _load_cb_n_features(self, default: int = 2**18) -> int:
        meta_paths = [
            self.artifact_dir / "overview" / "cb_meta.json",
            self.artifact_dir / "cb" / _sanitize(f"cb_{self.best_models.get('cb', '')}") / "model_meta.json",
        ]
        for path in meta_paths:
            if path.exists():
                try:
                    data = json.loads(path.read_text())
                    return int(data.get("n_features", default))
                except (ValueError, TypeError, json.JSONDecodeError):
                    continue
        return default

    def _build_cb_item_matrix(self) -> None:
        if self.cb_vectorizer is None:
            return
        products_df = getattr(self.datastore, "products_df", None)
        if products_df is None or products_df.empty:
            return

        df = products_df.copy()
        if "id" in df.columns:
            df = df.set_index("id", drop=False)
        df.index = df.index.astype(str)

        ordered_ids: List[str] = []
        if self._item_ids_list:
            ordered_ids.extend(pid for pid in self._item_ids_list if pid in df.index)
        additional_ids = [pid for pid in df.index if pid not in ordered_ids]
        all_ids = ordered_ids + additional_ids
        if not all_ids:
            return

        subset = df.loc[all_ids]
        corpus = build_item_text(subset)
        matrix = self.cb_vectorizer.transform(corpus)
        matrix = normalize(matrix, norm="l2")
        self.cb_item_matrix = matrix.tocsr()
        self.cb_item_matrix_norm = self.cb_item_matrix
        self.cb_item_ids = list(subset.index)
        self.cb_item_index = {pid: idx for idx, pid in enumerate(self.cb_item_ids)}

    def _compute_popularity(self) -> None:
        interactions = getattr(self.datastore, "interactions_df", None)
        if interactions is None or interactions.empty or "product_id" not in interactions.columns:
            self.popularity = {}
            return
        if "weight" in interactions.columns:
            series = interactions.groupby("product_id")["weight"].sum()
        else:
            series = interactions.groupby("product_id").size()
        self.popularity = series.astype(float).to_dict()

    # ------------------------------------------------------------------
    # Recommendation helpers
    # ------------------------------------------------------------------
    def recommend_for_user(self, user_id: str, limit: int = 20) -> List[Recommendation]:
        candidate_pool = max(limit * 3, self.candidate_pool)
        cf_scores = self._cf_scores_for_user(user_id, candidate_pool)
        cb_scores = self._cb_scores_for_user(user_id, candidate_pool)

        candidate_items: Set[str] = {pid for pid in cf_scores.keys() if pid}
        candidate_items.update(pid for pid in cb_scores.keys() if pid)

        trending = getattr(self.datastore, "trending_product_ids", []) or []
        for pid in trending:
            if len(candidate_items) >= candidate_pool:
                break
            candidate_items.add(pid)

        if not candidate_items:
            recommendations = self._popular_recommendations(limit)
            return recommendations[:limit]

        blended_scores = self._blend_candidate_scores(candidate_items, cf_scores, cb_scores)
        ranked = [pid for pid, _ in sorted(blended_scores.items(), key=lambda kv: kv[1], reverse=True)]
        ranked = [pid for pid in ranked if pid in self.datastore.product_map]

        final_items = self._apply_mmr_if_needed(ranked, limit)

        seen_products = self.datastore.get_seen_products(user_id)
        recommendations: List[Recommendation] = []
        for pid in final_items:
            if pid in seen_products:
                continue
            product = self.datastore.product_map.get(pid)
            if not product:
                continue
            if pid in cf_scores and pid in cb_scores:
                reason = "Hybrid blend of collaborative and content signals"
            elif pid in cf_scores:
                reason = "Because similar shoppers liked this"
            elif pid in cb_scores:
                reason = "Matches your style profile"
            else:
                reason = "Popular with other shoppers"
            source = "hybrid" if (pid in cf_scores or pid in cb_scores) else "popular"
            recommendations.append(
                Recommendation(
                    product_id=pid,
                    score=float(blended_scores.get(pid, 0.0)),
                    reason=reason,
                    source=source,
                )
            )
            if len(recommendations) >= limit:
                break

        if len(recommendations) < limit:
            exclusions = {rec.product_id for rec in recommendations}
            recommendations.extend(self._popular_recommendations(limit - len(recommendations), exclude=exclusions))
        return recommendations[:limit]

    def recommend_for_product(self, product_id: str, limit: int = 20) -> List[Recommendation]:
        if self.item_factors is None or product_id not in self.item_index:
            return []

        idx = self.item_index[product_id]
        item_vec = self.item_factors[idx]
        scores = self.item_factors @ item_vec
        scores[idx] = -1e9
        top = self._top_indices(scores, limit)
        recommendations: List[Recommendation] = []
        for tidx in top:
            pid = self._product_id_from_index(tidx)
            if not pid:
                continue
            recommendations.append(
                Recommendation(
                    product_id=pid,
                    score=float(scores[tidx]),
                    reason="Customers who bought this also liked",
                    source="cf",
                )
            )
        if len(recommendations) < limit:
            exclusions = {product_id}.union({rec.product_id for rec in recommendations})
            recommendations.extend(self._popular_recommendations(limit - len(recommendations), exclude=exclusions))
        return recommendations[:limit]

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------
    def _popular_recommendations(
        self,
        limit: int,
        reason: str = "Popular with other shoppers",
        exclude: Optional[Sequence[str]] = None,
    ) -> List[Recommendation]:
        exclude_set = set(exclude or [])
        recs: List[Recommendation] = []
        for pid in self.datastore.trending_product_ids:
            if pid in exclude_set:
                continue
            recs.append(Recommendation(product_id=pid, score=0.0, reason=reason, source="popular"))
            if len(recs) >= limit:
                break
        return recs

    def _top_indices(self, scores: np.ndarray, limit: int) -> np.ndarray:
        limit = min(limit, scores.shape[0])
        if limit <= 0:
            return np.array([], dtype=int)
        top = np.argpartition(scores, -limit)[-limit:]
        top = top[np.argsort(scores[top])[::-1]]
        return top

    def _product_id_from_index(self, idx: int) -> Optional[str]:
        if idx < 0 or idx >= len(self._item_ids_list):
            return None
        return self._item_ids_list[idx]

    def _cf_scores_for_user(self, user_id: str, top_n: int) -> Dict[str, float]:
        if self.user_factors is None or user_id not in self.user_index:
            return {}
        scores = self.user_factors[self.user_index[user_id]] @ self.item_factors.T
        seen = self.datastore.get_seen_products(user_id)
        for pid in seen:
            idx = self.item_index.get(pid)
            if idx is not None:
                scores[idx] = -1e9
        n_top = min(top_n, scores.shape[0])
        if n_top <= 0:
            return {}
        top = self._top_indices(scores, n_top)
        out: Dict[str, float] = {}
        for idx in top:
            pid = self._product_id_from_index(idx)
            if pid:
                out[pid] = float(scores[idx])
        return out

    def _cb_scores_for_user(self, user_id: str, top_n: int) -> Dict[str, float]:
        if (
            self.cb_item_matrix_norm is None
            or self.cb_item_matrix_norm.shape[0] == 0
            or self.cb_item_matrix_norm.shape[1] == 0
        ):
            return {}
        interactions = getattr(self.datastore, "interactions_df", None)
        if interactions is None or interactions.empty:
            return {}
        user_rows = interactions[interactions["user_id"] == user_id]
        if user_rows.empty:
            return {}
        idxs = [self.cb_item_index.get(str(pid)) for pid in user_rows["product_id"].astype(str)]
        idxs = [idx for idx in idxs if idx is not None]
        if not idxs:
            return {}
        mat = self.cb_item_matrix_norm[idxs]
        weights = user_rows.get("weight")
        if weights is not None and not weights.isna().all():
            w = weights.to_numpy(dtype=float)
            total = float(np.sum(w))
            if total > 0:
                w = (w / total).reshape(-1, 1)
                profile = mat.multiply(w).sum(axis=0)
            else:
                profile = mat.mean(axis=0)
        else:
            profile = mat.mean(axis=0)
        profile_vector = np.asarray(profile).ravel()
        norm = np.linalg.norm(profile_vector)
        if norm <= 0:
            return {}
        profile_vector = profile_vector / norm
        scores = self.cb_item_matrix_norm @ profile_vector
        scores = np.asarray(scores).ravel()
        for pid in user_rows["product_id"].astype(str):
            idx = self.cb_item_index.get(pid)
            if idx is not None:
                scores[idx] = -1e9
        n_top = min(top_n, scores.shape[0])
        if n_top <= 0:
            return {}
        top = np.argpartition(scores, -n_top)[-n_top:]
        top = top[np.argsort(scores[top])[::-1]]
        result: Dict[str, float] = {}
        for idx in top:
            pid = self.cb_item_ids[idx]
            score = float(scores[idx])
            if score > -1e8:
                result[pid] = score
        return result

    def _blend_candidate_scores(
        self,
        candidate_items: Set[str],
        cf_scores: Dict[str, float],
        cb_scores: Dict[str, float],
    ) -> Dict[str, float]:
        items = [pid for pid in candidate_items if pid in self.datastore.product_map]
        if not items:
            return {}
        cf_vec = np.array([cf_scores.get(pid, np.nan) for pid in items], dtype=float)
        cb_vec = np.array([cb_scores.get(pid, np.nan) for pid in items], dtype=float)
        pop_vec = np.array([self.popularity.get(pid, 0.0) for pid in items], dtype=float)
        pop_vec = np.log1p(pop_vec)

        cf_norm = self._safe_zscore(cf_vec)
        cb_norm = self._safe_zscore(cb_vec)
        pop_norm = self._safe_zscore(pop_vec)

        blended = self.w_cf * cf_norm + self.w_cb * cb_norm + self.w_pop * pop_norm
        return {pid: float(score) for pid, score in zip(items, blended)}

    def _safe_zscore(self, values: np.ndarray) -> np.ndarray:
        if values.size == 0:
            return values
        finite = np.isfinite(values)
        if not finite.any():
            return np.zeros_like(values, dtype=float)
        subset = values[finite]
        mu = float(np.mean(subset))
        sigma = float(np.std(subset)) + 1e-8
        normalized = (values - mu) / sigma
        normalized = np.where(finite, normalized, 0.0)
        return normalized

    def _apply_mmr_if_needed(self, ranked_items: List[str], limit: int) -> List[str]:
        if self.mmr_lambda <= 0 or self.cb_item_matrix_norm is None:
            return ranked_items[:limit]
        vectors = []
        items_with_vectors = []
        for pid in ranked_items:
            idx = self.cb_item_index.get(pid)
            if idx is None:
                continue
            vec = self.cb_item_matrix_norm[idx]
            dense = np.asarray(vec.todense()).ravel()
            vectors.append(dense)
            items_with_vectors.append(pid)
        if len(items_with_vectors) < 2:
            return ranked_items[:limit]
        matrix = np.vstack(vectors)
        reranked = mmr_rerank(items_with_vectors, matrix, lambda_div=self.mmr_lambda, k=limit)
        remaining = [pid for pid in ranked_items if pid not in reranked]
        combined = reranked + remaining
        return combined[:limit]

