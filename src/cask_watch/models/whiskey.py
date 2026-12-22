"""Core data models for cask-watch."""

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, model_validator


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class WhiskyCategory(str, Enum):
    SINGLE_MALT = "Single Malt"
    BLENDED = "Blended"
    BLENDED_MALT = "Blended Malt"
    BOURBON = "Bourbon"
    RYE = "Rye"
    IRISH = "Irish"
    JAPANESE = "Japanese"
    CANADIAN = "Canadian"


class Provider(str, Enum):
    LCBO = "lcbo"
    CN_MARKET = "cn_market"
    JD = "jd"
    TAOBAO = "taobao"
    SMZDM = "smzdm"
    WHISKY_EXCHANGE = "whisky_exchange"
    MASTER_OF_MALT = "master_of_malt"
    FINEDRAMS = "finedrams"


class Currency(str, Enum):
    CAD = "CAD"
    CNY = "CNY"
    GBP = "GBP"
    EUR = "EUR"
    USD = "USD"


class WhiskyProduct(BaseModel):
    """A specific whisky product, anchored to an LCBO SKU."""

    sku: str
    brand: str
    name: str
    name_cn: Optional[str] = None
    cn_query: Optional[str] = None
    cn_fallback_queries: list[str] = Field(default_factory=list)
    cn_must: list[list[str]] = Field(default_factory=list)
    cn_exclude: list[str] = Field(default_factory=list)
    cn_ref_cny: Optional[int] = None
    cn_ref_range_cny: Optional[ tuple[int, int] ] = None
    category: WhiskyCategory
    tags: list[str] = Field(default_factory=list)
    age_years: Optional[int] = None
    volume_ml: int = 750
    abv: Optional[float] = None
    image_url: Optional[str] = None
    lcbo_url: Optional[str] = None
    buzz_sources: list[str] = Field(default_factory=list)
    buzz_notes: Optional[str] = None
    tasting_notes: Optional[str] = None
    community_reviews: list[str] = Field(default_factory=list)
    tier: str = "core"
    lcbo_on_sale: bool = False
    lcbo_regular_price_cad: Optional[Decimal] = None
    lcbo_sell_rank_monthly: Optional[int] = None
    lcbo_rating: Optional[float] = None
    lcbo_review_count: Optional[int] = None
    discovery_source: Optional[str] = None

    @model_validator(mode="after")
    def _ensure_tags(self) -> "WhiskyProduct":
        if not self.tags:
            self.tags = [self.category.value]
        else:
            seen: set[str] = set()
            deduped: list[str] = []
            for t in self.tags:
                clean = str(t).strip()
                if clean and clean not in seen:
                    seen.add(clean)
                    deduped.append(clean)
            self.tags = deduped or [self.category.value]
        return self


class DealSample(BaseModel):
    """One verified domestic deal / transaction record."""

    title: str
    price_cny: Decimal
    volume_ml: int = 700
    quantity: int = 1
    price_cny_per_700ml: Decimal
    mall: str = ""
    published_at: str = ""
    url: str = ""


class PricePoint(BaseModel):
    """A price entry (single retail quote or aggregated market median) from one provider."""

    provider: Provider
    product_name: str
    product_url: str
    price_local: Decimal
    currency: Currency
    volume_ml: Optional[int] = None
    price_cad_per_750ml: Optional[Decimal] = None
    in_stock: bool = True
    thumbnail_url: Optional[str] = None
    regular_price_local: Optional[Decimal] = None
    is_on_sale: bool = False
    rating: Optional[float] = None
    review_count: Optional[int] = None
    sell_rank_monthly: Optional[int] = None

    # Optional market range & sample metadata (for aggregated deal providers)
    price_low_local: Optional[Decimal] = None
    price_high_local: Optional[Decimal] = None
    sample_count: Optional[int] = None
    source_note: Optional[str] = None
    samples: list[DealSample] = Field(default_factory=list)

    retrieved_at: datetime = Field(default_factory=_utc_now)


class ComparisonRow(BaseModel):
    """One row in the comparison result: one product across all providers."""

    product: WhiskyProduct
    prices: dict[Provider, PricePoint] = Field(default_factory=dict)
    search_urls: dict[Provider, str] = Field(default_factory=dict)
    errors: dict[Provider, str] = Field(default_factory=dict)

    @property
    def valid_prices(self) -> list[PricePoint]:
        """Return all price points that have a normalized CAD/750ml value."""
        return [
            p for p in self.prices.values()
            if p is not None and p.price_cad_per_750ml is not None
        ]

    @property
    def cheapest(self) -> Optional[PricePoint]:
        """Return the cheapest price across all providers (normalized CAD per 750ml)."""
        candidates = self.valid_prices
        if not candidates:
            return None
        return min(candidates, key=lambda p: p.price_cad_per_750ml)  # type: ignore[arg-type,return-value]

    @property
    def price_spread_pct(self) -> Optional[float]:
        """Price spread between cheapest and most expensive, as a percentage of cheapest."""
        vals = [p.price_cad_per_750ml for p in self.valid_prices if p.price_cad_per_750ml is not None]
        if len(vals) < 2:
            return None
        lo, hi = min(vals), max(vals)
        if lo <= 0:
            return None
        return float((hi - lo) / lo * 100)

    @property
    def cn_vs_lcbo_savings_pct(self) -> Optional[float]:
        """How much cheaper CN market is vs LCBO (normalized CAD/750ml).

        Positive => CN is cheaper by X% compared to LCBO.
        Negative => CN is more expensive than LCBO.
        """
        lcbo = self.prices.get(Provider.LCBO)
        cn = self.prices.get(Provider.CN_MARKET)
        if not lcbo or not cn or not lcbo.price_cad_per_750ml or not cn.price_cad_per_750ml:
            return None
        if lcbo.price_cad_per_750ml <= 0:
            return None
        return float((lcbo.price_cad_per_750ml - cn.price_cad_per_750ml) / lcbo.price_cad_per_750ml * 100)

    @property
    def thumbnail_url(self) -> Optional[str]:
        """Best available bottle thumbnail URL."""
        if self.product.image_url:
            return self.product.image_url
        for p in self.prices.values():
            if p.thumbnail_url:
                return p.thumbnail_url
        return None


class ComparisonResult(BaseModel):
    """Top-level result for a compare run."""

    rows: list[ComparisonRow]
    generated_at: datetime = Field(default_factory=_utc_now)
    rate_cny_to_cad: float = 0.19
    rate_gbp_to_cad: float = 1.72
    rate_eur_to_cad: float = 1.47
