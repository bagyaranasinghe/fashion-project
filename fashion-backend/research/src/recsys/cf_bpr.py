from typing import Dict, List
import numpy as np
from implicit.bpr import BayesianPersonalizedRanking


def _safe_recommend(model: BayesianPersonalizedRanking, u_idx: int, user_row, N: int):
    n = int(N)
    while n > 0:
        try:
            return model.recommend(u_idx, user_row, N=n, filter_already_liked_items=True)
        except IndexError:
            n -= 1
    return np.array([], dtype=int), np.array([], dtype=float)


def train_bpr(user_items_csr, factors=128, reg=1e-3, learning_rate=0.05, epochs=100, random_state=42):
    model = BayesianPersonalizedRanking(
        factors=factors,
        regularization=reg,
        learning_rate=learning_rate,
        iterations=epochs,
        random_state=random_state,
    )
    model.fit(user_items_csr)
    return model


def recommend_users(model: BayesianPersonalizedRanking, user_items_csr, user_ids: List[str], item_ids: List[str], N=200):
    recs: Dict[str, List[str]] = {}
    num_users = getattr(model.user_factors, "shape", (len(user_ids),))[0]
    for u_idx, u_id in enumerate(user_ids):
        if u_idx >= num_users:
            continue
        user_row = user_items_csr[u_idx]
        ids, scores = _safe_recommend(model, u_idx, user_row, N)
        recs[u_id] = [item_ids[i] for i in ids]
    return recs


def recommend_with_scores(model: BayesianPersonalizedRanking, user_items_csr, user_ids: List[str], item_ids: List[str], N=200) -> Dict[str, Dict[str, float]]:
    out: Dict[str, Dict[str, float]] = {}
    max_idx = len(item_ids)
    num_users = getattr(model.user_factors, "shape", (len(user_ids),))[0]
    for u_idx, u_id in enumerate(user_ids):
        if u_idx >= num_users:
            continue
        user_row = user_items_csr[u_idx]
        ids, scores = _safe_recommend(model, u_idx, user_row, N)
        mapped = {}
        for i, s in zip(ids, scores):
            if 0 <= i < max_idx:
                mapped[item_ids[i]] = float(s)
        if mapped:
            out[u_id] = mapped
    return out


