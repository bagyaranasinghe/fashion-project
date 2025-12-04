from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi

from .cb_text import build_field_weighted_text, _clean_tokens, _clean_text, _coerce_list

@dataclass
class BM25Index:
    bm25: BM25Okapi
    item_ids: List[str]
    item_tokens: Dict[str, List[str]]


def _build_item_tokens(products: pd.DataFrame) -> Dict[str, List[str]]:
    field_texts = build_field_weighted_text(products)
    item_tokens: Dict[str, List[str]] = {}
    for idx in products.index:
        tokens: List[str] = []
        for field in field_texts:
            tokens.extend(field_texts[field][list(products.index).index(idx)].split())
        item_tokens[idx] = tokens
    return item_tokens


def build_bm25_index(products: pd.DataFrame) -> BM25Index:
    item_tokens = _build_item_tokens(products)
    token_list = list(item_tokens.values())
    bm25 = BM25Okapi(token_list)
    return BM25Index(bm25=bm25, item_ids=list(products.index), item_tokens=item_tokens)


def bm25_recommend_with_scores(
    index: BM25Index,
    user_history: Dict[str, List[str]],
    item_ids: List[str],
    exclude: Dict[str, set] | None = None,
    N: int = 200,
) -> Dict[str, Dict[str, float]]:
    results: Dict[str, Dict[str, float]] = {}
    exclude = exclude or {}
    item_id_set = set(index.item_ids)

    for user_id, items in user_history.items():
        tokens: List[str] = []
        for pid in items:
            tokens.extend(index.item_tokens.get(pid, []))
        if not tokens:
            continue
        scores = index.bm25.get_scores(tokens)
        score_map: Dict[str, float] = {}
        for pid, score in zip(index.item_ids, scores):
            if pid not in item_id_set:
                continue
            if pid in exclude.get(user_id, set()):
                continue
            if score <= 0:
                continue
            score_map[pid] = float(score)
        if not score_map:
            continue
        top = sorted(score_map.items(), key=lambda kv: kv[1], reverse=True)[:N]
        results[user_id] = dict(top)
    return results
