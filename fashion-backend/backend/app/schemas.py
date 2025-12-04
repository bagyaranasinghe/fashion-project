from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ProductVariant(BaseModel):
    id: str
    product_id: str
    name: Optional[str] = None
    value: Optional[str] = None
    price_adjustment: Optional[float] = None
    inventory_quantity: int
    sku: Optional[str] = None
    created_at: Optional[datetime] = None


class ProductSummary(BaseModel):
    id: str
    name: str
    slug: str
    short_description: Optional[str] = None
    price: Optional[float] = None
    compare_at_price: Optional[float] = None
    images: List[str] = Field(default_factory=list)
    is_featured: bool
    is_active: bool
    inventory_quantity: int
    category_id: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ProductDetail(ProductSummary):
    description: Optional[str] = None
    cost_price: Optional[float] = None
    weight: Optional[float] = None
    search_keywords: List[str] = Field(default_factory=list)
    variants: List[ProductVariant] = Field(default_factory=list)


class ProductListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[ProductSummary]


class Persona(BaseModel):
    age: Optional[int] = None
    gender: Optional[str] = None
    styles: List[str] = Field(default_factory=list)


class Address(BaseModel):
    name: Optional[str] = None
    line1: Optional[str] = None
    line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    persona: Optional[Persona] = None


class Profile(BaseModel):
    id: str
    display_name: str
    avatar_url: Optional[str] = None
    phone: Optional[str] = None
    shipping_address: Optional[Address] = None
    billing_address: Optional[Address] = None
    styles: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ProfileListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[Profile]


class RecommendationItem(BaseModel):
    product: ProductSummary
    score: Optional[float] = None
    reason: Optional[str] = None


class RecommendationResponse(BaseModel):
    user_id: str
    items: List[RecommendationItem]


class ProductRecommendationResponse(BaseModel):
    product_id: str
    items: List[RecommendationItem]


class DebugRecommendationItem(BaseModel):
    product_id: str
    score: Optional[float] = None
    reason: Optional[str] = None
    source: str


class DebugUserRecommendationResponse(BaseModel):
    user_id: str
    items: List[DebugRecommendationItem]


class DebugProductRecommendationResponse(BaseModel):
    product_id: str
    items: List[DebugRecommendationItem]


