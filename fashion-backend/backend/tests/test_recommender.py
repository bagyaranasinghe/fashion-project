import json
import sys
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.settings import Settings
from app.data_store import DataStore
from app.recommender import HybridRecommender


class MockSettings(Settings):
    def __init__(self, artifact_dir: Path):
        super().__init__()
        self.artifacts_run_dir = Path(artifact_dir).resolve()
        self.seed_inference_run_enabled = False


@pytest.fixture()
def mock_datastore(tmp_path: Path):
    # create minimal generated/collected CSVs
    generated = tmp_path / "generated_data"
    collected = tmp_path / "collected_data"
    generated.mkdir(parents=True)
    collected.mkdir(parents=True)

    profiles = pd.DataFrame([
        {"id": "user_1", "display_name": "Test User", "avatar_url": "", "phone": "", "shipping_address": "{}", "billing_address": "{}", "created_at": "2025-01-01", "updated_at": "2025-01-01"}
    ])
    profiles.to_csv(generated / "profiles.csv", index=False)

    interactions = pd.DataFrame([
        {"id": "i1", "user_id": "user_1", "product_id": "prod_a", "interaction_type": "view", "session_id": "s", "metadata": "{}", "created_at": "2025-01-01"}
    ])
    interactions.to_csv(generated / "product_interactions.csv", index=False)

    pd.DataFrame([{"id": "order", "user_id": "user_1", "order_number": "1", "status": "paid", "total_amount": 10, "subtotal": 10, "created_at": "2025-01-01", "updated_at": "2025-01-01"}]).to_csv(generated / "orders.csv", index=False)
    pd.DataFrame([{"id": "oi", "order_id": "order", "product_id": "prod_a", "quantity": 1, "unit_price": 10, "total_price": 10, "created_at": "2025-01-01"}]).to_csv(generated / "order_items.csv", index=False)

    products = pd.DataFrame([
        {"id": "prod_a", "name": "Alpha", "slug": "alpha", "description": "", "short_description": "", "price": 10, "category_id": "cat", "images": "[]", "is_featured": True, "is_active": True, "inventory_quantity": 10, "tags": "[]", "search_keywords": "[]", "created_at": "2025-01-01", "updated_at": "2025-01-01"},
        {"id": "prod_b", "name": "Beta", "slug": "beta", "description": "", "short_description": "", "price": 20, "category_id": "cat", "images": "[]", "is_featured": False, "is_active": True, "inventory_quantity": 5, "tags": "[]", "search_keywords": "[]", "created_at": "2025-01-01", "updated_at": "2025-01-01"}
    ])
    products.to_csv(collected / "products_rows.csv", index=False)

    pd.DataFrame([{ "id": "var_a", "product_id": "prod_a", "name": "Size", "value": "M", "inventory_quantity": 10, "price_adjustment": 0, "sku": "", "created_at": "2025-01-01" }]).to_csv(collected / "product_variants_rows.csv", index=False)

    settings = MockSettings(artifact_dir=Path("backend/inference"))
    datastore = DataStore(settings=settings, root=tmp_path)
    return datastore


@pytest.fixture()
def mock_recommender(mock_datastore: DataStore):
    artifact_dir = Path("backend/inference")
    return HybridRecommender(artifact_dir, mock_datastore)


def test_recommender_loads_artifacts(mock_recommender: HybridRecommender):
    assert mock_recommender.user_factors is not None
    assert mock_recommender.item_factors is not None
    assert mock_recommender.best_models["cf"] in {"BPR", "ALS"}


def test_recommender_user_rec(mock_recommender: HybridRecommender):
    recs = mock_recommender.recommend_for_user("user_1", limit=5)
    assert isinstance(recs, list)
    assert all(isinstance(rec.product_id, str) for rec in recs)
    assert len(recs) <= 5


def test_recommender_product_rec(mock_recommender: HybridRecommender):
    recs = mock_recommender.recommend_for_product("prod_a", limit=5)
    assert isinstance(recs, list)
    assert len(recs) <= 5


def test_datastore_recommender_integration(mock_datastore: DataStore):
    recs = mock_datastore.get_user_recommendations("user_1", limit=3)
    assert recs.user_id == "user_1"
    assert len(recs.items) > 0
    rec_products = {item.product.id for item in recs.items}
    all_products = set(mock_datastore.product_map.keys())
    assert rec_products.issubset(all_products)


def test_fallback_when_no_recommender(mock_datastore: DataStore):
    mock_datastore.recommender = None
    response = mock_datastore.get_user_recommendations("unknown-user", limit=3)
    assert response.user_id == "unknown-user"
    trending = mock_datastore.trending_product_ids[:3]
    returned = [item.product.id for item in response.items]
    assert returned
    assert returned[0] in trending


def test_fallback_when_interactions_empty(mock_datastore: DataStore):
    mock_datastore.interactions_df = pd.DataFrame(columns=["user_id", "product_id"])
    response = mock_datastore.get_user_recommendations("user_2", limit=2)
    assert len(response.items) == 2
    allowed_reasons = {"Popular with other shoppers", "Based on your interest", None}
    assert all(item.reason in allowed_reasons for item in response.items)


def test_debug_endpoints(mock_datastore: DataStore):
    user_debug = mock_datastore.debug_user_recommendations("user_1", limit=5)
    assert user_debug.items
    assert all(item.source in {"cf", "popular", "fallback", "hybrid"} for item in user_debug.items)

    product_id = next(iter(mock_datastore.product_map))
    product_debug = mock_datastore.debug_product_recommendations(product_id, limit=5)
    assert product_debug.items
    assert all(item.source in {"cf", "popular", "fallback"} for item in product_debug.items)
