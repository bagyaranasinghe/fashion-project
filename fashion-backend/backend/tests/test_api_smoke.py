import importlib
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.schemas import (
    DebugProductRecommendationResponse,
    DebugRecommendationItem,
    DebugUserRecommendationResponse,
    ProductRecommendationResponse,
    ProductSummary,
    RecommendationItem,
    RecommendationResponse,
)


KNOWN_USER = "known-user"
UNKNOWN_USER = "unknown-user"
KNOWN_PRODUCT = "prod-a"
UNKNOWN_PRODUCT = "prod-z"


def _summary(product_id: str, name: str) -> ProductSummary:
    return ProductSummary(
        id=product_id,
        name=name,
        slug=product_id,
        short_description="",
        price=10.0,
        compare_at_price=None,
        images=[],
        is_featured=False,
        is_active=True,
        inventory_quantity=10,
        category_id="cat",
        tags=[],
        created_at=None,
        updated_at=None,
    )


class DummyStore:
    def __init__(self, settings=None):
        self.settings = settings
        self.recommender = None
        self.trending_product_ids = ["prod-fallback-1", "prod-fallback-2", "prod-fallback-3"]
        self._products = {
            "prod-a": _summary("prod-a", "Alpha"),
            "prod-b": _summary("prod-b", "Beta"),
            "prod-fallback-1": _summary("prod-fallback-1", "Trend One"),
            "prod-fallback-2": _summary("prod-fallback-2", "Trend Two"),
            "prod-fallback-3": _summary("prod-fallback-3", "Trend Three"),
        }

    def refresh(self):
        return None

    def set_recommender(self, recommender):
        self.recommender = recommender

    def _items_for_user(self, profile_id: str) -> list[RecommendationItem]:
        if profile_id == KNOWN_USER:
            return [
                RecommendationItem(product=self._products["prod-a"], score=0.9, reason="model"),
                RecommendationItem(product=self._products["prod-b"], score=0.5, reason="model"),
            ]
        return [
            RecommendationItem(product=self._products[pid], score=None, reason="fallback")
            for pid in self.trending_product_ids
        ]

    def get_user_recommendations(self, profile_id: str, limit: int = 12) -> RecommendationResponse:
        return RecommendationResponse(user_id=profile_id, items=self._items_for_user(profile_id)[:limit])

    def debug_user_recommendations(
        self, profile_id: str, limit: int = 20
    ) -> DebugUserRecommendationResponse:
        items = []
        for rec in self._items_for_user(profile_id)[:limit]:
            source = "model" if rec.reason == "model" else "fallback"
            items.append(
                DebugRecommendationItem(
                    product_id=rec.product.id,
                    score=rec.score,
                    reason=rec.reason,
                    source=source,
                )
            )
        return DebugUserRecommendationResponse(user_id=profile_id, items=items)

    def _items_for_product(self, product_id: str) -> list[RecommendationItem]:
        if product_id == KNOWN_PRODUCT:
            return [
                RecommendationItem(product=self._products["prod-b"], score=0.8, reason="model"),
                RecommendationItem(product=self._products["prod-fallback-1"], score=0.2, reason="fallback"),
            ]
        return [
            RecommendationItem(product=self._products[pid], score=None, reason="fallback")
            for pid in self.trending_product_ids
        ]

    def get_product_recommendations(self, product_id: str, limit: int = 12) -> ProductRecommendationResponse:
        if product_id not in self._products:
            raise KeyError(product_id)
        return ProductRecommendationResponse(product_id=product_id, items=self._items_for_product(product_id)[:limit])

    def debug_product_recommendations(
        self, product_id: str, limit: int = 20
    ) -> DebugProductRecommendationResponse:
        if product_id not in self._products:
            raise KeyError(product_id)
        items = []
        for rec in self._items_for_product(product_id)[:limit]:
            source = "model" if rec.reason == "model" else "fallback"
            items.append(
                DebugRecommendationItem(
                    product_id=rec.product.id,
                    score=rec.score,
                    reason=rec.reason,
                    source=source,
                )
            )
        return DebugProductRecommendationResponse(product_id=product_id, items=items)


class DummyRecommender:
    def __init__(self, *args, **kwargs):
        pass


@pytest.fixture()
def api_client(monkeypatch):
    monkeypatch.setenv("FASHION_BACKEND_AUTOINIT", "0")
    monkeypatch.setenv("SEED_INFERENCE_RUN_ENABLED", "0")
    if "app.main" in sys.modules:
        del sys.modules["app.main"]
    import app.main as main

    monkeypatch.setattr(main, "DataStore", DummyStore)
    monkeypatch.setattr(main, "HybridRecommender", DummyRecommender)
    app = main.create_app()
    return TestClient(app)


def test_user_recommendations_known(api_client: TestClient):
    response = api_client.get(f"/profiles/{KNOWN_USER}/recommendations", params={"limit": 2})
    assert response.status_code == 200
    payload = response.json()
    assert payload["user_id"] == KNOWN_USER
    assert len(payload["items"]) == 2
    assert payload["items"][0]["reason"] == "model"


def test_user_recommendations_unknown(api_client: TestClient):
    response = api_client.get(f"/profiles/{UNKNOWN_USER}/recommendations", params={"limit": 3})
    assert response.status_code == 200
    payload = response.json()
    assert payload["user_id"] == UNKNOWN_USER
    assert len(payload["items"]) == 3
    assert all(item["reason"] == "fallback" for item in payload["items"])


def test_product_recommendations_known(api_client: TestClient):
    response = api_client.get(f"/products/{KNOWN_PRODUCT}/recommendations")
    assert response.status_code == 200
    payload = response.json()
    assert payload["product_id"] == KNOWN_PRODUCT
    assert payload["items"][0]["reason"] == "model"
    assert payload["items"][1]["reason"] == "fallback"


def test_debug_endpoints(api_client: TestClient):
    user_debug = api_client.get(f"/debug/users/{KNOWN_USER}")
    assert user_debug.status_code == 200
    user_items = user_debug.json()["items"]
    assert any(item["source"] == "model" for item in user_items)

    prod_debug = api_client.get(f"/debug/products/{KNOWN_PRODUCT}")
    assert prod_debug.status_code == 200
    prod_items = prod_debug.json()["items"]
    assert any(item["source"] == "model" for item in prod_items)
