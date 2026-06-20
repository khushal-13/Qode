"""Pydantic request/response schemas."""
from datetime import date
from typing import Optional, Any
from pydantic import BaseModel, Field, field_validator


class RankingCriterion(BaseModel):
    metric: str = Field(..., description="e.g. 'roce', 'roe', 'pe_ratio'")
    ascending: bool = Field(
        True,
        description="True = lower value ranks first (e.g. PE), False = higher first (e.g. ROCE)"
    )


class BacktestRequest(BaseModel):
    start_date: date = Field(..., description="Backtest start date")
    end_date: date = Field(..., description="Backtest end date")
    frequency: str = Field("quarterly", description="Rebalance frequency: monthly | quarterly | semi-annual | yearly")
    portfolio_size: int = Field(20, ge=1, le=100)
    sizing_method: str = Field("equal", description="'equal' | 'market_cap' | 'metric'")
    sizing_metric: Optional[str] = Field(None, description="Metric to use when sizing_method='metric'")
    ranking_criteria: list[RankingCriterion] = Field(
        default_factory=lambda: [RankingCriterion(metric="roce", ascending=False)]
    )
    # Filters
    min_market_cap_cr: Optional[float] = Field(None, description="Min market cap in INR Crores")
    max_market_cap_cr: Optional[float] = Field(None, description="Max market cap in INR Crores")
    min_roce: Optional[float] = Field(None, description="Min ROCE (0.15 = 15%)")
    min_roe: Optional[float] = Field(None, description="Min ROE")
    require_positive_pat: bool = Field(True, description="Exclude companies with PAT <= 0")
    initial_capital: float = Field(1_000_000.0, gt=0, description="Starting capital in INR")

    @field_validator("frequency")
    @classmethod
    def validate_frequency(cls, v):
        allowed = {"monthly", "quarterly", "semi-annual", "yearly"}
        if v not in allowed:
            raise ValueError(f"frequency must be one of {allowed}")
        return v

    @field_validator("sizing_method")
    @classmethod
    def validate_sizing_method(cls, v):
        allowed = {"equal", "market_cap", "metric"}
        if v not in allowed:
            raise ValueError(f"sizing_method must be one of {allowed}")
        return v

    @field_validator("end_date")
    @classmethod
    def validate_dates(cls, v, info):
        if "start_date" in info.data and v <= info.data["start_date"]:
            raise ValueError("end_date must be after start_date")
        return v


class BacktestResponse(BaseModel):
    equity_curve: list[dict]
    drawdown_series: list[dict]
    portfolio_logs: list[dict]
    metrics: dict[str, Any]
    winners: list[dict]
    losers: list[dict]
    warnings: list[str] = Field(default_factory=list)
    data_coverage: dict[str, Any] = Field(default_factory=dict)


class DataFetchRequest(BaseModel):
    start_date: str = Field("2015-01-01", description="Historical data start date (YYYY-MM-DD)")


class StockInfo(BaseModel):
    symbol: str
    name: Optional[str]
    sector: Optional[str]
    market_cap: Optional[float]
    pe_ratio: Optional[float]
    roe: Optional[float]
    roce: Optional[float]


class PrebuiltStrategy(BaseModel):
    id: str
    name: str
    description: str
    config: dict
