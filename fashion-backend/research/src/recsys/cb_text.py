from typing import Dict, List, Tuple
import re
import ast

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sklearn.preprocessing import normalize
from dataclasses import dataclass
from typing import Optional

from sklearn.decomposition import TruncatedSVD
from sklearn.pipeline import Pipeline
from sklearn.base import TransformerMixin, BaseEstimator
from sklearn.preprocessing import normalize


_CLEAN_RE = re.compile(r"[^\w\s]")


DEFAULT_STOPWORDS = {
    "premium",
    "luxury",
    "designer",
    "exclusive",
    "collection",
    "elegant",
    "women",
    "mens",
    "womens",
    "women's",
    "men's",
    "kids",
    "fashion",
    "style",
    "styles",
    "classic",
    "occasion",
    "everyday",
    "summer",
    "winter",
    "fall",
    "spring",
    "season",
    "collection",
    "comfortable",
}


def _coerce_list(value) -> List[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return []
        if value.startswith("[") and value.endswith("]"):
            try:
                parsed = ast.literal_eval(value)
                if isinstance(parsed, list):
                    return [str(v) for v in parsed]
            except (ValueError, SyntaxError):
                pass
        return [v.strip() for v in value.split(",") if v.strip()]
    return []


def _clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.lower()
    text = _CLEAN_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _clean_tokens(tokens: List[str], stopwords: Optional[set[str]] = None) -> List[str]:
    stopwords = stopwords or DEFAULT_STOPWORDS
    return [tok for tok in tokens if tok and tok not in stopwords]


def build_field_weighted_text(products: pd.DataFrame) -> Dict[str, List[str]]:
    fields = {
        "title": (products.get("name", ""), 3),
        "short_desc": (products.get("short_description", ""), 2),
        "description": (products.get("description", ""), 1.5),
        "tags": (products.get("tags", "").apply(_coerce_list), 2),
        "keywords": (products.get("search_keywords", "").apply(_coerce_list), 2),
    }

    output: Dict[str, List[str]] = {key: [] for key in fields.keys()}
    indices = list(products.index)

    for idx in indices:
        for field, (series, weight) in fields.items():
            if isinstance(series, pd.Series):
                value = series.loc[idx]
                if isinstance(value, list):
                    text = " ".join(filter(None, value))
                else:
                    text = value
            else:
                text = ""
            if not text:
                output[field].append("")
                continue
            tokens = [_clean_text(tok) for tok in text.split()]
            tokens = _clean_tokens(tokens)
            repeat = max(int(round(weight)), 1)
            output[field].append(" ".join(tokens * repeat))
    return output


def build_item_text(products: pd.DataFrame) -> pd.Series:
    name_w = 3
    short_desc_w = 2
    desc_w = 1
    tag_w = 2
    keyword_w = 2

    records: List[str] = []
    for _, row in products.iterrows():
        parts: List[str] = []
        name = _clean_text(str(row.get("name", "")))
        short_desc = _clean_text(str(row.get("short_description", "")))
        description = _clean_text(str(row.get("description", "")))
        tags = " ".join(_clean_text(tok) for tok in _coerce_list(row.get("tags")))
        keywords = " ".join(_clean_text(tok) for tok in _coerce_list(row.get("search_keywords")))

        if name:
            parts.extend([name] * name_w)
        if short_desc:
            parts.extend([short_desc] * short_desc_w)
        if description:
            parts.extend([description] * desc_w)
        if tags:
            parts.extend([tags] * tag_w)
        if keywords:
            parts.extend([keywords] * keyword_w)

        if not parts:
            parts.append(name or short_desc or description)

        records.append(" ".join(filter(None, parts)))

    return pd.Series(records, index=products.index)


class DenseTransformer(TransformerMixin, BaseEstimator):
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return X.toarray() if sparse.issparse(X) else X


def build_field_weighted_tfidf(
    products: pd.DataFrame,
    use_svd: bool = False,
    svd_dim: int = 200,
    include_phrases: bool = True,
):
    texts = build_field_weighted_text(products)

    transformers = []
    field_weights = {
        "title": 3.0,
        "short_desc": 2.0,
        "description": 1.5,
        "tags": 2.0,
        "keywords": 2.0,
    }

    for field, weight in field_weights.items():
        vectorizer = TfidfVectorizer(
            min_df=1,
            max_df=0.9,
            ngram_range=(1, 3 if include_phrases else 2),
            analyzer="word",
            lowercase=True,
            strip_accents="unicode",
            sublinear_tf=True,
            smooth_idf=True,
            stop_words=list(DEFAULT_STOPWORDS),
        )
        pipeline = Pipeline([
            ("tfidf", vectorizer),
            ("scale", TransformerMultiplier(weight)),
        ])
        pipeline.fit(texts[field])
        transformers.append((field, pipeline, texts[field]))

    matrices = []
    for field, pipeline, corpus in transformers:
        matrices.append(pipeline.transform(corpus))

    combined = sparse.hstack(matrices).tocsr()

    if use_svd:
        svd = TruncatedSVD(n_components=min(svd_dim, combined.shape[1] - 1), random_state=42)
        combined = svd.fit_transform(combined)
        combined = normalize(combined)
        return combined, transformers, svd

    combined = normalize(combined, norm="l2")
    return combined, transformers, None


class TransformerMultiplier(TransformerMixin, BaseEstimator):
    def __init__(self, weight: float):
        self.weight = weight

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        if sparse.issparse(X):
            return X * self.weight
        return X * self.weight


def transform_field_weighted_tfidf(transformers, svd, products: pd.DataFrame):
    texts = build_field_weighted_text(products)
    matrices = []
    for field, pipeline, _ in transformers:
        matrices.append(pipeline.transform(texts[field]))
    combined = sparse.hstack(matrices).tocsr()
    if svd is not None:
        combined = svd.transform(combined)
        return normalize(combined)
    return normalize(combined, norm="l2")


def fit_tfidf(corpus: pd.Series):
    vec = TfidfVectorizer(
        max_features=60000,
        min_df=1,
        max_df=0.95,
        ngram_range=(1, 2),
        analyzer="word",
        lowercase=True,
        strip_accents="unicode",
        sublinear_tf=True,
        smooth_idf=True,
    )
    X = vec.fit_transform(corpus)
    X = normalize(X, norm="l2")
    return vec, X


def transform_tfidf(vec: TfidfVectorizer, corpus: pd.Series):
    X = vec.transform(corpus)
    return normalize(X, norm="l2")


def fit_hashing(corpus: pd.Series):
    vec = HashingVectorizer(n_features=2**18, alternate_sign=False, analyzer="word", ngram_range=(1, 2))
    X = vec.transform(corpus)
    X = normalize(X, norm="l2")
    return vec, X


def build_user_profiles(
    user_items: Dict[str, List[str]],
    item_index: Dict[str, int],
    item_matrix: sparse.csr_matrix,
    item_weights: Dict[str, float] | None = None,
) -> Dict[str, np.ndarray]:
    profiles: Dict[str, np.ndarray] = {}
    for u, items in user_items.items():
        idxs = [item_index[i] for i in items if i in item_index]
        if not idxs:
            continue
        mat = item_matrix[idxs]
        if item_weights:
            ws = np.array([item_weights.get(i, 1.0) for i in items if i in item_index])[:, None]
            vec = (mat.multiply(ws)).mean(axis=0)
        else:
            vec = mat.mean(axis=0)
        profiles[u] = np.asarray(vec).ravel()
    return profiles


def recommend_by_profile(
    user_profiles: Dict[str, np.ndarray],
    item_matrix: sparse.csr_matrix,
    item_ids: List[str],
    exclude: Dict[str, set] | None = None,
    N: int = 200,
):
    recs: Dict[str, List[str]] = {}
    item_norm = normalize(item_matrix, norm="l2")
    item_norm = item_norm.tocsr()
    num_items = len(item_ids)
    if num_items == 0:
        return recs
    for u, p in user_profiles.items():
        if p is None or np.linalg.norm(p) == 0:
            continue
        scores = item_norm @ p
        scores = np.asarray(scores).ravel()
        if exclude and u in exclude:
            # mask seen
            for seen in exclude[u]:
                # best-effort index lookup
                try:
                    idx = item_ids.index(seen)
                    scores[idx] = -1e9
                except ValueError:
                    pass
        n_top = min(N, num_items)
        if n_top <= 0:
            continue
        top = np.argpartition(scores, -n_top)[-n_top:]
        top = top[np.argsort(scores[top])[::-1]]
        recs[u] = [item_ids[i] for i in top]
    return recs


def recommend_with_scores(
    user_profiles: Dict[str, np.ndarray],
    item_matrix: sparse.csr_matrix,
    item_ids: List[str],
    exclude: Dict[str, set] | None = None,
    N: int = 200,
):
    recs: Dict[str, Dict[str, float]] = {}
    item_norm = normalize(item_matrix, norm="l2")
    item_norm = item_norm.tocsr()
    num_items = len(item_ids)
    if num_items == 0:
        return recs
    for u, p in user_profiles.items():
        if p is None or np.linalg.norm(p) == 0:
            continue
        scores = item_norm @ p
        scores = np.asarray(scores).ravel()
        if exclude and u in exclude:
            for seen in exclude[u]:
                try:
                    idx = item_ids.index(seen)
                    scores[idx] = -1e9
                except ValueError:
                    pass
        n_top = min(N, num_items)
        if n_top <= 0:
            continue
        top = np.argpartition(scores, -n_top)[-n_top:]
        top = top[np.argsort(scores[top])[::-1]]
        recs[u] = {item_ids[i]: float(scores[i]) for i in top}
    return recs


def build_phrase_tfidf(products: pd.DataFrame, use_svd: bool = True, svd_dim: int = 128):
    field_texts = build_field_weighted_text(products)
    indices = list(products.index)
    corpus = []
    for pos, idx in enumerate(indices):
        pieces = [field_texts[field][pos] for field in field_texts]
        corpus.append(" ".join(pieces))

    vectorizer = TfidfVectorizer(
        min_df=1,
        max_df=0.95,
        ngram_range=(1, 3),
        analyzer="word",
        lowercase=True,
        strip_accents="unicode",
        sublinear_tf=True,
        smooth_idf=True,
        stop_words=list(DEFAULT_STOPWORDS),
    )
    X = vectorizer.fit_transform(corpus)
    if use_svd:
        svd = TruncatedSVD(n_components=min(svd_dim, max(X.shape[1] - 1, 1)), random_state=42)
        X = svd.fit_transform(X)
        X = normalize(X)
        return vectorizer, svd, X
    return vectorizer, None, normalize(X, norm="l2")


def transform_phrase_tfidf(vec, svd, products: pd.DataFrame):
    field_texts = build_field_weighted_text(products)
    indices = list(products.index)
    corpus = []
    for pos, idx in enumerate(indices):
        pieces = [field_texts[field][pos] for field in field_texts]
        corpus.append(" ".join(pieces))
    X = vec.transform(corpus)
    if svd is not None:
        X = svd.transform(X)
        return normalize(X)
    return normalize(X, norm="l2")


