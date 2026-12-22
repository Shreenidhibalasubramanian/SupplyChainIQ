"""Response models. Currency is BRL, delivery percentages use 0–100, WAPE uses 0–1+."""

from datetime import date, datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, field_validator

StockStatus = Literal["critical", "reorder_soon", "healthy", "excess", "insufficient_data"]
Item = TypeVar("Item")


class Metadata(BaseModel):
    source: Literal["olist", "demo"]
    as_of: date
    loaded_at: datetime
    service_z: float
    horizon: int

    @field_validator("loaded_at", mode="before")
    @classmethod
    def parse_pg_timestamp(cls, value: str | datetime) -> datetime:
        """Accept PostgreSQL text offsets like +00 as well as native psycopg datetimes."""
        return datetime.fromisoformat(value) if isinstance(value, str) else value


class Result(BaseModel):
    meta: Metadata


class Health(Result):
    status: Literal["ok"] = "ok"
    database: Literal["connected"] = "connected"


class Page(Result, Generic[Item]):
    total: int
    limit: int
    offset: int
    items: list[Item]


class Product(BaseModel):
    product_id: str
    category_id: str
    category_name: str
    weight_g: float | None


class Sales(BaseModel):
    units: int
    revenue: float
    orders: int


class CategorySales(Sales):
    category_name: str


class ProductSales(CategorySales):
    product_id: str


class SellerSales(Sales):
    seller_id: str


class RegionSales(Sales):
    state: str


class Overview(Sales, Result):
    average_order_value: float | None
    avg_delivery_days: float | None
    late_pct: float | None
    categories: list[CategorySales]
    sellers: list[SellerSales]
    regions: list[RegionSales]


class SalesPeriod(Sales):
    period: date


class HistoryPoint(BaseModel):
    demand_date: date
    units: int


class ForecastPoint(BaseModel):
    forecast_date: date
    model: str
    split: Literal["validation", "test", "future"]
    predicted_units: float
    actual_units: int | None
    is_selected: bool


class Evaluation(BaseModel):
    model: str
    split: Literal["validation", "test"]
    observations: int
    mae: float
    rmse: float
    wape: float | None


class ProductForecast(Result):
    product: Product
    history: list[HistoryPoint]
    forecasts: list[ForecastPoint]
    metrics: list[Evaluation]


class Inventory(BaseModel):
    product_id: str
    category_name: str
    snapshot_date: date
    supplier_id: str
    on_hand: int
    on_order: int
    backorders: int
    inventory_position: int
    observed_days: int
    avg_daily_demand: float | None
    demand_std: float | None
    forecast_units: float | None
    lead_time_days: int | None
    safety_stock: float | None
    reorder_point: float | None
    days_remaining: float | None
    reorder_quantity: int | None
    stock_status: StockStatus
    is_simulated: Literal[True]


class StockPage(Page[Inventory]):
    status_counts: dict[StockStatus, int]
    total_reorder_units: int


class Supplier(BaseModel):
    supplier_id: str
    supplier_name: str
    lead_time_days: int | None
    deliveries: int
    avg_lead_days: float | None
    late_pct: float | None
    is_simulated: Literal[True]
