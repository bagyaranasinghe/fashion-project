from __future__ import annotations

import logging
import os

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .settings import get_settings
from .data_store import DataStore, ProductQuery
from .inference_utils import promote_run_to_inference
from .recommender import HybridRecommender
from .schemas import (
    DebugProductRecommendationResponse,
    DebugUserRecommendationResponse,
    HealthResponse,
    ProductDetail,
    ProductListResponse,
    Profile,
    ProfileListResponse,
    ProductRecommendationResponse,
    RecommendationResponse,
)

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()

    inference_dir: Path = settings.artifacts_run_dir
    if settings.seed_inference_run_enabled and settings.seed_inference_run:
        try:
            promote_run_to_inference(settings.seed_inference_run, inference_dir)
            logger.info("Seeded inference bundle from %s", settings.seed_inference_run)
        except Exception as exc:  # pragma: no cover - defensive logging
            logger.error("Failed to seed inference bundle from %s: %s", settings.seed_inference_run, exc)
    elif settings.seed_inference_run_enabled:
        logger.debug("SEED_INFERENCE_RUN enabled but no path provided; skipping seeding.")

    store = DataStore(settings=settings)
    recommender = HybridRecommender(inference_dir, store)
    store.set_recommender(recommender)

    app = FastAPI(title="Fashion Backend", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    async def _startup() -> None:
        store.refresh()

    def get_store() -> DataStore:
        return store

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    @app.get("/profiles/{profile_id}/recommendations", response_model=RecommendationResponse)
    def get_user_recommendations(
        profile_id: str,
        limit: int = Query(12, ge=1, le=100),
        store: DataStore = Depends(get_store),
    ) -> RecommendationResponse:
        return store.get_user_recommendations(profile_id, limit=limit)

    @app.get("/debug/users/{profile_id}", response_model=DebugUserRecommendationResponse, tags=["debug"])
    def debug_user_recommendations(
        profile_id: str,
        limit: int = Query(20, ge=1, le=200),
        store: DataStore = Depends(get_store),
    ) -> DebugUserRecommendationResponse:
        return store.debug_user_recommendations(profile_id, limit=limit)

    @app.get("/products/{product_id}/recommendations", response_model=ProductRecommendationResponse)
    def get_product_recommendations(
        product_id: str,
        limit: int = Query(12, ge=1, le=100),
        store: DataStore = Depends(get_store),
    ) -> ProductRecommendationResponse:
        try:
            return store.get_product_recommendations(product_id, limit=limit)
        except KeyError:
            raise HTTPException(status_code=404, detail="Product not found") from None

    @app.get("/debug/products/{product_id}", response_model=DebugProductRecommendationResponse, tags=["debug"])
    def debug_product_recommendations(
        product_id: str,
        limit: int = Query(20, ge=1, le=200),
        store: DataStore = Depends(get_store),
    ) -> DebugProductRecommendationResponse:
        try:
            return store.debug_product_recommendations(product_id, limit=limit)
        except KeyError:
            raise HTTPException(status_code=404, detail="Product not found") from None

    @app.post("/cache/refresh", response_model=HealthResponse)
    def refresh_cache(store: DataStore = Depends(get_store)) -> HealthResponse:
        store.refresh()
        return HealthResponse(status="refreshed")

    return app


if os.getenv("FASHION_BACKEND_AUTOINIT", "1") == "1":
    app = create_app()
else:
    app = FastAPI(title="Fashion Backend", version="0.1.0")



