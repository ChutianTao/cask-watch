"""Core data models for whiskycompare."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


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
    JD = "jd"
    TAOBAO = "taobao"
    WHISKY_EXCHANGE = "whisky_exchange"
    MASTER_OF_MALT = "master_of_malt"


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
    category: WhiskyCategory
    age_years: Optional[int] = None
    volume_ml: int = 750
    abv: Optional[float] = None
    image_url: Optional[str] = None
    lcbo_url: Optional[str] = None
    buzz_sources: list[str] = Field(default_factory=list)
    buzz_notes: Optional[str] = None


class PricePoint(BaseModel):
    """A single price entry from one provider."""

    provider: Provider
    product_name: str
    product_url: str
    price_local: Decimal
    currency: Currency
    volume_ml: Optional[int] = None
    price_cad_per_750ml: Optional[Decimal] = None
    in_stock: bool = True
    retrieved_at: datetime = Field(default_factory=datetime.utcnow)


class ComparisonRow(BaseModel):
    """One row in the comparison table: one product across all providers."""

    product: WhiskyProduct
    lcbo_price: Optional[PricePoint] = None
    jd_best: Optional[PricePoint] = None
    taobao_best: Optional[PricePoint] = None
    whisky_exchange: Optional[PricePoint] = None
    master_of_malt: Optional[PricePoint] = None

    # Search URLs for each provider (shown when price lookup fails)
    lcbo_url: Optional[str] = None
    jd_url: Optional[str] = None
    taobao_url: Optional[str] = None
    tw_url: Optional[str] = None
    mom_url: Optional[str] = None

    @property
    def cheapest(self) -> Optional[PricePoint]:
        """Return the cheapest price across all providers."""
        prices = [
            p
            for p in [
                self.lcbo_price,
                self.jd_best,
                self.taobao_best,
                self.whisky_exchange,
                self.master_of_malt,
            ]
            if p is not None and p.price_cad_per_750ml is not None
        ]
        if not prices:
            return None
        return min(prices, key=lambda p: p.price_cad_per_750ml)

    @property
    def price_spread_pct(self) -> Optional[float]:
        """Price spread between cheapest and most expensive, as a percentage."""
        prices = [
            p.price_cad_per_750ml
            for p in [
                self.lcbo_price,
                self.jd_best,
                self.taobao_best,
                self.whisky_exchange,
                self.master_of_malt,
            ]
            if p is not None and p.price_cad_per_750ml is not None
        ]
        if len(prices) < 2:
            return None
        lo, hi = min(prices), max(prices)
        if lo == 0:
            return None
        return float((hi - lo) / lo * 100)


class ComparisonResult(BaseModel):
    """Top-level result for a compare run."""

    rows: list[ComparisonRow]
    generated_at: datetime = Field(default_factory=datetime.utcnow)
