from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from supabase import Client, create_client

from .settings import Settings
from .schemas import (
    Address,
    DebugProductRecommendationResponse,
    DebugRecommendationItem,
    DebugUserRecommendationResponse,
    Persona,
    ProductDetail,
    ProductSummary,
    ProductVariant,
    Profile,
    ProductRecommendationResponse,
    RecommendationItem,
    RecommendationResponse,
)

logger = logging.getLogger(__name__)

EVENT_WEIGHTS = {
    "view": 1.0,
    "search_click": 1.5,
    "wishlist_add": 3.0,
    "add_to_cart": 4.0,
    "remove_from_cart": 1.0,
    "checkout_start": 4.5,
    "abandon_cart": 2.0,
    "purchase": 6.0,
}

HALF_LIFE_DAYS = 28


@dataclass
class ProductQuery:
    search: Optional[str] = None
    category_id: Optional[str] = None
    tag: Optional[str] = None
    is_featured: Optional[bool] = None
    is_active: Optional[bool] = True
    sort: str = "name"
    limit: int = 20
    offset: int = 0


class DataStore:
    """In-memory cache of catalog data backed by Supabase with CSV fallback."""

    def __init__(self, settings: Settings, root: Optional[Path] = None):
        self.settings = settings
        if root is not None:
            self.root = Path(root)
        else:
            self.root = settings.data_root

        self.supabase: Optional[Client] = None
        if settings.supabase_url and settings.supabase_service_key:
            try:
                self.supabase = create_client(settings.supabase_url, settings.supabase_service_key)
            except Exception as exc:  # pragma: no cover
                logger.error("Failed to initialize Supabase client: %s", exc)
                self.supabase = None

        self.products_df: pd.DataFrame = pd.DataFrame()
        self.variants_df: pd.DataFrame = pd.DataFrame()
        self.profiles_df: pd.DataFrame = pd.DataFrame()
        self.interactions_df: pd.DataFrame = pd.DataFrame()
        self.product_map: Dict[str, Dict] = {}
        self.product_variants: Dict[str, List[ProductVariant]] = {}
        self.profile_map: Dict[str, Dict] = {}
        self.trending_product_ids: List[str] = []
        self.recommender = None

        self.refresh()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self.products_df = self._load_products()
        if "id" in self.products_df.columns:
            product_records = self.products_df.set_index("id").to_dict(orient="index")
            self.product_map = {pid: {**record, "id": pid} for pid, record in product_records.items()}
        else:
            self.product_map = {}

        self.variants_df = self._load_variants()
        self.product_variants = {}
        if not self.variants_df.empty and {"product_id", "id"}.issubset(self.variants_df.columns):
            for product_id, group in self.variants_df.groupby("product_id"):
                self.product_variants[product_id] = [
                    self._variant_from_row(row) for _, row in group.iterrows()
                ]

        self.profiles_df = self._load_profiles()
        if "id" in self.profiles_df.columns:
            profile_records = self.profiles_df.set_index("id").to_dict(orient="index")
            self.profile_map = {pid: {**record, "id": pid} for pid, record in profile_records.items()}
        else:
            self.profile_map = {}

        self.interactions_df = self._load_interactions()
        self.trending_product_ids = self._compute_trending_product_ids()

    def list_products(self, query: ProductQuery) -> Tuple[int, List[ProductSummary]]:
        df = self.products_df
        if query.is_active is not None and "is_active" in df.columns:
            df = df[df["is_active"] == query.is_active]
        if query.is_featured is not None and "is_featured" in df.columns:
            df = df[df["is_featured"] == query.is_featured]
        if query.category_id and "category_id" in df.columns:
            df = df[df["category_id"] == query.category_id]
        if query.tag and "tags" in df.columns:
            tag_lower = query.tag.lower()
            df = df[df["tags"].apply(lambda tags: any(tag_lower == t.lower() for t in tags))]
        if query.search and "search_blob" in df.columns:
            needle = query.search.lower()
            df = df[df["search_blob"].str.contains(needle, na=False)]

        df = self._sort_products(df, query.sort)
        total = int(df.shape[0])
        sliced = df.iloc[query.offset : query.offset + query.limit]
        items = [self._product_summary_from_row(row) for _, row in sliced.iterrows()]
        return total, items

    def get_product(self, product_id: str) -> Optional[ProductDetail]:
        data = self.product_map.get(product_id)
        if not data:
            return None
        detail = self._product_detail_from_dict(data)
        detail.variants = self.product_variants.get(product_id, [])
        return detail

    def get_product_variants(self, product_id: str) -> List[ProductVariant]:
        return self.product_variants.get(product_id, [])

    def list_profiles(
        self,
        *,
        style: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[int, List[Profile]]:
        df = self.profiles_df
        if style and "styles" in df.columns:
            style_lower = style.lower()
            df = df[df["styles"].apply(lambda styles: any(style_lower == s.lower() for s in styles))]
        total = int(df.shape[0])
        sliced = df.iloc[offset : offset + limit]
        items = [self._profile_from_row(row) for _, row in sliced.iterrows()]
        return total, items

    def get_profile(self, profile_id: str) -> Optional[Profile]:
        data = self.profile_map.get(profile_id)
        if not data:
            return None
        enriched = {**data, "id": profile_id}
        return self._profile_from_dict(enriched)

    def get_user_recommendations(self, profile_id: str, limit: int = 12) -> RecommendationResponse:
        entries = self._user_recommendation_entries(profile_id, limit=limit)
        items = [
            RecommendationItem(
                product=self._product_summary_from_dict(self.product_map[entry["product_id"]]),
                score=entry.get("score"),
                reason=entry.get("reason"),
            )
            for entry in entries
            if entry["product_id"] in self.product_map
        ]
        return RecommendationResponse(user_id=profile_id, items=items)

    def debug_user_recommendations(
        self, profile_id: str, limit: int = 20
    ) -> DebugUserRecommendationResponse:
        entries = self._user_recommendation_entries(profile_id, limit=limit)
        debug_items = [
            DebugRecommendationItem(
                product_id=entry["product_id"],
                score=entry.get("score"),
                reason=entry.get("reason"),
                source=entry.get("source", "unknown"),
            )
            for entry in entries
        ]
        return DebugUserRecommendationResponse(user_id=profile_id, items=debug_items)

    def _user_recommendation_entries(self, profile_id: str, limit: int) -> List[Dict[str, Any]]:
        entries: List[Dict[str, Any]] = []
        used_ids: set[str] = set()

        def add_entry(pid: Optional[str], reason: Optional[str], source: str, score: Optional[float] = None) -> bool:
            if not pid or pid in used_ids:
                return False
            product_data = self.product_map.get(pid)
            if not product_data:
                return False
            entries.append({"product_id": pid, "reason": reason, "score": score, "source": source})
            used_ids.add(pid)
            return len(entries) >= limit

        if self.recommender:
            recs = self.recommender.recommend_for_user(profile_id, limit=limit)
            for rec in recs:
                if add_entry(rec.product_id, rec.reason, rec.source, rec.score):
                    return entries

        profile = self.get_profile(profile_id)

        if self.interactions_df.empty or profile is None:
            user_interactions = pd.DataFrame(columns=self.interactions_df.columns)
        else:
            user_interactions = self.interactions_df[self.interactions_df["user_id"] == profile_id]
        if "created_at" in user_interactions.columns:
            user_interactions = user_interactions.sort_values("created_at", ascending=False)
        else:
            user_interactions = user_interactions.copy()
        seen: set[str] = set(user_interactions["product_id"].tolist()) if not user_interactions.empty else set()

        if not user_interactions.empty:
            latest_product_id = user_interactions.iloc[0]["product_id"]
            latest_product_name = self.product_map.get(latest_product_id, {}).get("name")

            joined = user_interactions.merge(
                self.products_df[["id", "category_id"]],
                left_on="product_id",
                right_on="id",
                how="left",
            )
            category_scores = (
                joined.groupby("category_id")["weight"].sum().sort_values(ascending=False)
            )
            for category_id in category_scores.index:
                if pd.isna(category_id):
                    continue
                candidates = [
                    pid
                    for pid in self.trending_product_ids
                    if self.product_map.get(pid, {}).get("category_id") == category_id
                ]
                for pid in candidates:
                    if pid in seen:
                        continue
                    reason = (
                        f"Because you engaged with {latest_product_name}"
                        if latest_product_name
                        else "Based on your interest"
                    )
                    if add_entry(pid, reason, "fallback"):
                        return entries

        for pid in self.trending_product_ids:
            if pid in seen:
                continue
            if add_entry(pid, "Popular with other shoppers", "fallback"):
                break

        return entries[:limit]

    def get_product_recommendations(
        self, product_id: str, limit: int = 12
    ) -> ProductRecommendationResponse:
        entries = self._product_recommendation_entries(product_id, limit=limit)
        items = [
            RecommendationItem(
                product=self._product_summary_from_dict(self.product_map[entry["product_id"]]),
                score=entry.get("score"),
                reason=entry.get("reason"),
            )
            for entry in entries
            if entry["product_id"] in self.product_map and entry["product_id"] != product_id
        ]
        return ProductRecommendationResponse(product_id=product_id, items=items)

    def debug_product_recommendations(
        self, product_id: str, limit: int = 20
    ) -> DebugProductRecommendationResponse:
        entries = self._product_recommendation_entries(product_id, limit=limit)
        debug_items = [
            DebugRecommendationItem(
                product_id=entry["product_id"],
                score=entry.get("score"),
                reason=entry.get("reason"),
                source=entry.get("source", "unknown"),
            )
            for entry in entries
            if entry["product_id"] != product_id
        ]
        return DebugProductRecommendationResponse(product_id=product_id, items=debug_items)

    def _product_recommendation_entries(self, product_id: str, limit: int) -> List[Dict[str, Any]]:
        product = self.product_map.get(product_id)
        if not product:
            raise KeyError(product_id)

        entries: List[Dict[str, Any]] = []
        used_ids: set[str] = {product_id}

        def add_entry(pid: Optional[str], reason: Optional[str], source: str, score: Optional[float] = None) -> bool:
            if not pid or pid in used_ids:
                return False
            pdata = self.product_map.get(pid)
            if not pdata:
                return False
            entries.append({"product_id": pid, "reason": reason, "score": score, "source": source})
            used_ids.add(pid)
            return len(entries) >= limit

        if self.recommender:
            recs = self.recommender.recommend_for_product(product_id, limit=limit)
            for rec in recs:
                if add_entry(rec.product_id, rec.reason, rec.source, rec.score):
                    return entries

        product_name = product.get("name")

        if (
            not self.interactions_df.empty
            and "product_id" in self.interactions_df.columns
            and "user_id" in self.interactions_df.columns
        ):
            related_users = (
                self.interactions_df[self.interactions_df["product_id"] == product_id]["user_id"]
                .dropna()
                .unique()
            )
            if related_users.size > 0:
                related = self.interactions_df[
                    self.interactions_df["user_id"].isin(related_users)
                ]
                related = related[related["product_id"] != product_id]

                metric_column = "weight" if "weight" in related.columns else None
                if not metric_column and "event_weight" in related.columns:
                    metric_column = "event_weight"

                if metric_column:
                    scores = (
                        related.groupby("product_id")[metric_column]
                        .sum()
                        .sort_values(ascending=False)
                    )
                else:
                    scores = related.groupby("product_id").size().sort_values(ascending=False)

                for pid in scores.index:
                    reason = (
                        f"Shoppers who engaged with {product_name} also liked this"
                        if product_name
                        else "Frequently co-viewed"
                    )
                    if add_entry(pid, reason, "fallback"):
                        return entries

        for pid in self.trending_product_ids:
            if add_entry(pid, "Popular with other shoppers", "fallback"):
                break

        return entries[:limit]

    # ------------------------------------------------------------------
    # Loading helpers
    # ------------------------------------------------------------------
    def _load_products(self) -> pd.DataFrame:
        if self.supabase:
            records = self._fetch_table("products")
            df = pd.DataFrame.from_records(records)
        else:
            df = self._read_csv_candidates("products.csv", "collected_data/products_rows.csv")

        if df.empty:
            return df

        list_columns = ["images", "tags", "search_keywords"]
        for column in list_columns:
            if column not in df.columns:
                df[column] = [[] for _ in range(len(df))]
            else:
                df[column] = df[column].apply(self._parse_json_list)

        bool_columns = ["is_featured", "is_active"]
        for column in bool_columns:
            if column in df.columns:
                df[column] = (
                    df[column].astype(str).str.lower().isin(["true", "1", "yes", "t", "y"])
                    if df[column].dtype != bool
                    else df[column].fillna(False)
                )

        float_columns = ["price", "compare_at_price", "cost_price", "weight"]
        for column in float_columns:
            if column in df.columns:
                df[column] = pd.to_numeric(df[column], errors="coerce")

        if "inventory_quantity" in df.columns:
            df["inventory_quantity"] = (
                pd.to_numeric(df["inventory_quantity"], errors="coerce").fillna(0).astype(int)
            )
        else:
            df["inventory_quantity"] = 0

        for column in ["created_at", "updated_at"]:
            if column in df.columns:
                df[column] = pd.to_datetime(df[column], utc=True, errors="coerce")

        for column in ["short_description", "description"]:
            if column not in df.columns:
                df[column] = ""

        df["search_blob"] = (
            df.get("name", pd.Series(dtype=str)).fillna("")
            + " "
            + df.get("short_description", pd.Series(dtype=str)).fillna("")
            + " "
            + df.get("description", pd.Series(dtype=str)).fillna("")
            + " "
            + df["tags"].apply(lambda values: " ".join(values))
            + " "
            + df["search_keywords"].apply(lambda values: " ".join(values))
        ).str.lower()

        return df

    def _load_variants(self) -> pd.DataFrame:
        if self.supabase:
            records = self._fetch_table("product_variants")
            df = pd.DataFrame.from_records(records)
        else:
            df = self._read_csv_candidates("product_variants.csv", "collected_data/product_variants_rows.csv")

        if df.empty:
            return df

        for column in ["price_adjustment"]:
            if column in df.columns:
                df[column] = pd.to_numeric(df[column], errors="coerce")
        if "inventory_quantity" in df.columns:
            df["inventory_quantity"] = (
                pd.to_numeric(df["inventory_quantity"], errors="coerce").fillna(0).astype(int)
            )
        else:
            df["inventory_quantity"] = 0
        if "created_at" in df.columns:
            df["created_at"] = pd.to_datetime(df["created_at"], utc=True, errors="coerce")

        return df

    def _load_profiles(self) -> pd.DataFrame:
        if self.supabase:
            records = self._fetch_table("profiles")
            df = pd.DataFrame.from_records(records)
        else:
            df = self._read_csv_candidates("profiles.csv", "generated_data/profiles.csv")

        if df.empty:
            return df

        if "shipping_address" in df.columns:
            df["shipping_address"] = df["shipping_address"].apply(self._parse_json_dict)
        if "billing_address" in df.columns:
            df["billing_address"] = df["billing_address"].apply(self._parse_json_dict)

        if "styles" in df.columns:
            df["styles"] = df["styles"].apply(self._parse_json_list)
        else:
            df["styles"] = df.get("shipping_address", pd.Series(dtype=object)).apply(self._extract_styles)

        for column in ["created_at", "updated_at"]:
            if column in df.columns:
                df[column] = pd.to_datetime(df[column], utc=True, errors="coerce")

        return df

    def _load_interactions(self) -> pd.DataFrame:
        if self.supabase:
            records = self._fetch_table("product_interactions")
            df = pd.DataFrame.from_records(records)
        else:
            df = self._read_csv_candidates("product_interactions.csv", "generated_data/product_interactions.csv")

        if df.empty:
            return df

        df["created_at"] = pd.to_datetime(df.get("created_at"), utc=True, errors="coerce")
        df = df.dropna(subset=["created_at", "product_id", "user_id"], how="any")
        if "metadata" in df.columns:
            df["metadata"] = df["metadata"].apply(self._parse_json_dict)
        df["event_weight"] = df.get("interaction_type", pd.Series(dtype=str)).map(EVENT_WEIGHTS).fillna(0.5)
        max_ts = df["created_at"].max()
        if pd.isna(max_ts):
            df["weight"] = df["event_weight"]
            return df
        delta_days = (max_ts - df["created_at"]).dt.total_seconds() / (60 * 60 * 24)
        decay = np.exp(-np.log(2.0) * delta_days / float(HALF_LIFE_DAYS))
        df["weight"] = df["event_weight"] * decay
        return df

    # ------------------------------------------------------------------
    # Utility conversion helpers
    # ------------------------------------------------------------------
    def _fetch_table(self, table: str, chunk_size: int = 1000) -> List[Dict]:
        if not self.supabase:
            return []
        results: List[Dict] = []
        start = 0
        while True:
            end = start + chunk_size - 1
            response = self.supabase.table(table).select("*").range(start, end).execute()
            if getattr(response, "error", None):
                raise RuntimeError(f"Supabase error fetching {table}: {response.error}")
            data = response.data or []
            results.extend(data)
            if len(data) < chunk_size:
                break
            start += chunk_size
        return results

    def _sort_products(self, df: pd.DataFrame, sort: str) -> pd.DataFrame:
        if df.empty:
            return df
        sort_key = (sort or "").lower()
        sort_map = {
            "name": ("name", True),
            "price": ("price", True),
            "price_asc": ("price", True),
            "price_desc": ("price", False),
            "newest": ("created_at", False),
            "inventory": ("inventory_quantity", False),
        }
        column, ascending = sort_map.get(sort_key, sort_map["name"])
        if column not in df.columns:
            return df
        return df.sort_values(column, ascending=ascending, na_position="last")

    def _product_summary_from_row(self, row: pd.Series) -> ProductSummary:
        data = row.to_dict()
        return self._product_summary_from_dict(data)

    def _product_summary_from_dict(self, data: Dict) -> ProductSummary:
        return ProductSummary(
            id=self._clean_str(data.get("id")) or "",
            name=self._clean_str(data.get("name")) or "",
            slug=self._clean_str(data.get("slug")) or "",
            short_description=self._clean_str(data.get("short_description")),
            price=self._to_float(data.get("price")),
            compare_at_price=self._to_float(data.get("compare_at_price")),
            images=self._parse_json_list(data.get("images")),
            is_featured=bool(data.get("is_featured")),
            is_active=bool(data.get("is_active", True)),
            inventory_quantity=int(data.get("inventory_quantity", 0)),
            category_id=self._clean_str(data.get("category_id")),
            tags=self._parse_json_list(data.get("tags")),
            created_at=self._to_datetime(data.get("created_at")),
            updated_at=self._to_datetime(data.get("updated_at")),
        )

    def _product_detail_from_dict(self, data: Dict) -> ProductDetail:
        summary = self._product_summary_from_dict(data)
        return ProductDetail(
            **summary.dict(),
            description=self._clean_str(data.get("description")),
            cost_price=self._to_float(data.get("cost_price")),
            weight=self._to_float(data.get("weight")),
            search_keywords=self._parse_json_list(data.get("search_keywords")),
        )

    def _variant_from_row(self, row: pd.Series) -> ProductVariant:
        return ProductVariant(
            id=self._clean_str(row.get("id")) or "",
            product_id=self._clean_str(row.get("product_id")) or "",
            name=self._clean_str(row.get("name")),
            value=self._clean_str(row.get("value")),
            price_adjustment=self._to_float(row.get("price_adjustment")),
            inventory_quantity=int(row.get("inventory_quantity", 0)),
            sku=self._clean_str(row.get("sku")),
            created_at=self._to_datetime(row.get("created_at")),
        )

    def _profile_from_row(self, row: pd.Series) -> Profile:
        return self._profile_from_dict(row.to_dict())

    def _profile_from_dict(self, data: Dict) -> Profile:
        shipping_address = self._address_from_dict(data.get("shipping_address"))
        billing_address = self._address_from_dict(data.get("billing_address"))
        styles = self._parse_json_list(data.get("styles"))
        return Profile(
            id=data.get("id"),
            display_name=data.get("display_name"),
            avatar_url=self._clean_str(data.get("avatar_url")),
            phone=self._clean_str(data.get("phone")),
            shipping_address=shipping_address,
            billing_address=billing_address,
            styles=styles,
            created_at=self._to_datetime(data.get("created_at")),
            updated_at=self._to_datetime(data.get("updated_at")),
        )

    def _address_from_dict(self, data: Optional[Dict]) -> Optional[Address]:
        if not data:
            return None
        persona = self._persona_from_dict(data.get("persona") if isinstance(data, dict) else None)
        return Address(
            name=data.get("name"),
            line1=data.get("line1"),
            line2=data.get("line2"),
            city=data.get("city"),
            state=data.get("state"),
            postal_code=data.get("postal_code"),
            country=data.get("country"),
            persona=persona,
        )

    def _persona_from_dict(self, data: Optional[Dict]) -> Optional[Persona]:
        if not data:
            return None
        return Persona(
            age=self._to_int(data.get("age")),
            gender=self._clean_str(data.get("gender")),
            styles=self._parse_json_list(data.get("styles")),
        )

    def _compute_trending_product_ids(self) -> List[str]:
        if self.products_df.empty:
            return []

        active_ids_series: Optional[pd.Series]
        if "is_active" in self.products_df.columns:
            mask = self.products_df["is_active"].fillna(False)
            active_df = self.products_df[mask]
            active_ids_series = active_df.get("id")
        else:
            active_df = self.products_df
            active_ids_series = active_df.get("id")

        active_ids = active_ids_series.dropna().astype(str).tolist() if active_ids_series is not None else []
        if not active_ids:
            return []

        if (
            self.interactions_df.empty
            or "product_id" not in self.interactions_df.columns
            or "weight" not in self.interactions_df.columns
        ):
            return active_ids

        weights = (
            self.interactions_df.groupby("product_id")["weight"].sum().sort_values(ascending=False)
        )
        ranked = [pid for pid in weights.index if pid in active_ids]
        for pid in active_ids:
            if pid not in ranked:
                ranked.append(pid)
        return ranked

    def _read_csv_candidates(self, *relative_paths: str) -> pd.DataFrame:
        for rel in relative_paths:
            path = self.root / rel
            if path.exists():
                return self._safe_read_csv(path)
        logger.warning("Data file missing from candidates: %s", ", ".join(relative_paths))
        return pd.DataFrame()

    def _safe_read_csv(self, path: Path) -> pd.DataFrame:
        if not path.exists():
            logger.warning("Data file missing: %s", path)
            return pd.DataFrame()
        try:
            return pd.read_csv(path)
        except Exception as exc:  # pragma: no cover
            logger.error("Failed to read %s: %s", path, exc)
            return pd.DataFrame()

    @staticmethod
    def _parse_json_list(value) -> List:
        if isinstance(value, list):
            return value
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return []
        value_str = str(value).strip()
        if not value_str:
            return []
        try:
            parsed = json.loads(value_str)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass
        return [value_str]

    @staticmethod
    def _parse_json_dict(value) -> Optional[Dict]:
        if isinstance(value, dict):
            return value
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return None
        value_str = str(value).strip()
        if not value_str:
            return None
        try:
            parsed = json.loads(value_str)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
        return None

    @staticmethod
    def _extract_styles(address: Optional[Dict]) -> List[str]:
        if not address or not isinstance(address, dict):
            return []
        persona = address.get("persona")
        if not persona:
            return []
        styles = persona.get("styles")
        if isinstance(styles, list):
            return styles
        return []

    @staticmethod
    def _to_float(value) -> Optional[float]:
        try:
            if value is None or (isinstance(value, float) and np.isnan(value)):
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_int(value) -> Optional[int]:
        try:
            if value is None or (isinstance(value, float) and np.isnan(value)):
                return None
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _to_datetime(value) -> Optional[datetime]:
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return None
        if isinstance(value, datetime):
            return value
        try:
            return pd.to_datetime(value, utc=True, errors="coerce")
        except Exception:
            return None

    @staticmethod
    def _clean_str(value) -> Optional[str]:
        if value is None:
            return None
        value_str = str(value).strip()
        return value_str or None

    # ------------------------------------------------------------------
    # External helpers
    # ------------------------------------------------------------------
    def set_recommender(self, recommender) -> None:
        self.recommender = recommender

    def get_seen_products(self, user_id: str) -> set[str]:
        if self.interactions_df.empty:
            return set()
        user_interactions = self.interactions_df[self.interactions_df["user_id"] == user_id]
        return set(user_interactions["product_id"].astype(str).tolist())


