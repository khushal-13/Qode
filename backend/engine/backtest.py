"""
Core backtest engine.

Flow at each rebalance date:
  1. Filter investable universe (no future data leakage).
  2. Rank stocks by chosen metrics.
  3. Select top-N.
  4. Size positions.
  5. Compute portfolio return until next rebalance date using price data.
  6. Compound capital.
  7. Collect equity curve and portfolio logs.
"""
import logging
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from backend.database.models import StockPrice, Company, Ratio, Fundamental
from backend.engine.filters import get_filtered_universe
from backend.engine.ranking import rank_universe
from backend.engine.sizing import compute_weights
from backend.engine.metrics import compute_all_metrics, compute_drawdown_series

logger = logging.getLogger(__name__)


def get_data_coverage(db: Session) -> dict:
    """Return available date ranges for the core backtest datasets."""
    price_count, price_min, price_max = (
        db.query(func.count(StockPrice.date), func.min(StockPrice.date), func.max(StockPrice.date)).one()
    )
    ratio_count, ratio_min, ratio_max = (
        db.query(func.count(Ratio.date), func.min(Ratio.date), func.max(Ratio.date)).one()
    )
    fundamental_count, fundamental_min, fundamental_max = (
        db.query(
            func.count(Fundamental.fiscal_year_end),
            func.min(Fundamental.fiscal_year_end),
            func.max(Fundamental.fiscal_year_end),
        ).one()
    )

    return {
        "prices": {
            "count": price_count,
            "min_date": price_min.isoformat() if price_min else None,
            "max_date": price_max.isoformat() if price_max else None,
        },
        "ratios": {
            "count": ratio_count,
            "min_date": ratio_min.isoformat() if ratio_min else None,
            "max_date": ratio_max.isoformat() if ratio_max else None,
        },
        "fundamentals": {
            "count": fundamental_count,
            "min_date": fundamental_min.isoformat() if fundamental_min else None,
            "max_date": fundamental_max.isoformat() if fundamental_max else None,
        },
    }


# ── Rebalance date generation ──────────────────────────────────────────────

def generate_rebalance_dates(
    start: date,
    end: date,
    frequency: str,
) -> list[date]:
    """
    Generate a list of rebalance dates between start and end (inclusive).

    frequency: "monthly" | "quarterly" | "semi-annual" | "yearly"
    """
    freq_map = {
        "monthly": 1,
        "quarterly": 3,
        "semi-annual": 6,
        "yearly": 12,
    }
    months_step = freq_map.get(frequency, 3)

    dates = []
    current = start
    while current <= end:
        dates.append(current)
        # advance by months_step months
        month = current.month - 1 + months_step
        year = current.year + month // 12
        month = month % 12 + 1
        day = min(current.day, [31,
            29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
            31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
        current = date(year, month, day)

    return dates


# ── Price helpers ──────────────────────────────────────────────────────────

def get_prices_on_or_before(
    db: Session,
    symbol: str,
    as_of: date,
) -> Optional[float]:
    """Return the most recent adj_close (or close) for a symbol up to as_of."""
    row = (
        db.query(StockPrice.adj_close, StockPrice.close, StockPrice.date)
        .join(Company, Company.id == StockPrice.company_id)
        .filter(Company.symbol == symbol, StockPrice.date <= as_of)
        .order_by(StockPrice.date.desc())
        .first()
    )
    if row is None:
        return None
    return float(row.adj_close or row.close)


def get_price_series(
    db: Session,
    symbols: list[str],
    start: date,
    end: date,
) -> pd.DataFrame:
    """
    Returns a wide DataFrame of adj_close prices indexed by date,
    columns = symbols. Missing values filled forward then backward.
    """
    rows = (
        db.query(
            StockPrice.date,
            Company.symbol,
            StockPrice.adj_close,
            StockPrice.close,
        )
        .join(Company, Company.id == StockPrice.company_id)
        .filter(
            Company.symbol.in_(symbols),
            StockPrice.date >= start,
            StockPrice.date <= end,
        )
        .order_by(StockPrice.date)
        .all()
    )

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows, columns=["date", "symbol", "adj_close", "close"])
    df["price"] = df["adj_close"].fillna(df["close"])
    pivot = df.pivot(index="date", columns="symbol", values="price")
    pivot = pivot.ffill().bfill()
    return pivot


# ── Core backtest ──────────────────────────────────────────────────────────

def run_backtest(
    db: Session,
    start_date: date,
    end_date: date,
    frequency: str = "quarterly",
    portfolio_size: int = 20,
    sizing_method: str = "equal",
    sizing_metric: Optional[str] = None,
    ranking_criteria: Optional[list[dict]] = None,
    # Filters
    min_market_cap_cr: Optional[float] = None,
    max_market_cap_cr: Optional[float] = None,
    min_roce: Optional[float] = None,
    min_roe: Optional[float] = None,
    require_positive_pat: bool = True,
    initial_capital: float = 1_000_000.0,
) -> dict:
    """
    Run a full backtest and return results.

    Returns
    -------
    {
        "equity_curve": [{"date": ..., "value": ...}, ...],
        "drawdown_series": [...],
        "portfolio_logs": [{"date": ..., "holdings": {...}, "period_return": ...}, ...],
        "metrics": {...},
        "winners": [...],
        "losers": [...],
    }
    """
    if ranking_criteria is None:
        ranking_criteria = [{"metric": "roce", "ascending": False}]

    data_coverage = get_data_coverage(db)
    warnings: list[str] = []

    ratio_min = data_coverage["ratios"]["min_date"]
    ratio_max = data_coverage["ratios"]["max_date"]
    if ratio_min is None:
        warnings.append("No ratio snapshots are available. Run data ingestion before backtesting.")
    elif date.fromisoformat(ratio_min) > end_date:
        warnings.append(
            f"No ratio snapshots are available on or before the selected end date. "
            f"Available ratio data starts on {ratio_min}; selected range ends on {end_date.isoformat()}."
        )
    elif date.fromisoformat(ratio_max) < start_date:
        warnings.append(
            f"No ratio snapshots are available during the selected range. "
            f"Available ratio data ends on {ratio_max}; selected range starts on {start_date.isoformat()}."
        )

    rebalance_dates = generate_rebalance_dates(start_date, end_date, frequency)

    capital = initial_capital
    equity_curve: list[dict] = [{"date": start_date.isoformat(), "value": capital}]
    portfolio_logs: list[dict] = []
    all_holdings: dict[str, float] = {}  # symbol -> cumulative return

    for i, rb_date in enumerate(rebalance_dates):
        if rb_date > end_date:
            break

        # ── 1. Filter universe ────────────────────────────────────────
        universe = get_filtered_universe(
            db,
            as_of=rb_date,
            min_market_cap_cr=min_market_cap_cr,
            max_market_cap_cr=max_market_cap_cr,
            min_roce=min_roce,
            min_roe=min_roe,
            require_positive_pat=require_positive_pat,
        )

        if not universe:
            logger.warning(f"Empty universe at {rb_date}, skipping rebalance.")
            continue

        # ── 2. Rank ───────────────────────────────────────────────────
        ranked = rank_universe(universe, ranking_criteria)

        # ── 3. Select top N ───────────────────────────────────────────
        selected = ranked[:portfolio_size]
        symbols = [s["symbol"] for s in selected]

        # ── 4. Size positions ─────────────────────────────────────────
        weights = compute_weights(selected, sizing_method, metric=sizing_metric)

        # ── 5. Determine period end date ──────────────────────────────
        next_date = rebalance_dates[i + 1] if (i + 1) < len(rebalance_dates) else end_date
        period_end = min(next_date - timedelta(days=1), end_date)

        # ── 6. Compute period return ──────────────────────────────────
        prices = get_price_series(db, symbols, rb_date, period_end)

        stock_returns: dict[str, float] = {}
        if not prices.empty:
            first_prices = prices.iloc[0]
            last_prices = prices.iloc[-1]
            for sym in symbols:
                if sym in first_prices and sym in last_prices:
                    p0 = float(first_prices[sym])
                    p1 = float(last_prices[sym])
                    if p0 > 0:
                        stock_returns[sym] = (p1 - p0) / p0
                    else:
                        stock_returns[sym] = 0.0
                else:
                    stock_returns[sym] = 0.0

        # Weighted portfolio return for this period
        portfolio_return = sum(
            weights.get(sym, 0) * stock_returns.get(sym, 0)
            for sym in symbols
        )

        # ── 7. Compound capital ───────────────────────────────────────
        capital *= (1 + portfolio_return)

        # Accumulate all_holdings returns
        for sym, ret in stock_returns.items():
            all_holdings[sym] = all_holdings.get(sym, 0) + ret

        # Record log entry
        portfolio_logs.append({
            "date": rb_date.isoformat(),
            "end_date": period_end.isoformat(),
            "holdings": {
                sym: {
                    "weight": round(weights.get(sym, 0), 4),
                    "return": round(stock_returns.get(sym, 0) * 100, 2),
                    "sector": next((s["sector"] for s in selected if s["symbol"] == sym), ""),
                }
                for sym in symbols
            },
            "period_return": round(portfolio_return * 100, 4),
            "portfolio_value": round(capital, 2),
        })

        equity_curve.append({
            "date": period_end.isoformat(),
            "value": round(capital, 2),
        })

        logger.info(
            f"[{rb_date}] Portfolio: {len(symbols)} stocks | "
            f"Period return: {portfolio_return*100:.2f}% | Capital: ₹{capital:,.0f}"
        )

    # ── 8. Performance metrics ────────────────────────────────────────────
    ec_values = [p["value"] for p in equity_curve]
    ec_dates_str = [p["date"] for p in equity_curve]
    ec_dates = [date.fromisoformat(d) for d in ec_dates_str]

    ec_for_metrics = [{"date": d, "value": v} for d, v in zip(ec_dates, ec_values)]

    periods_map = {"monthly": 12, "quarterly": 4, "semi-annual": 2, "yearly": 1}
    periods_per_year = periods_map.get(frequency, 4)

    metrics = compute_all_metrics(ec_for_metrics, initial_capital, periods_per_year)

    drawdown = compute_drawdown_series(ec_values)
    drawdown_series = [
        {"date": ec_dates_str[i], "drawdown": round(d * 100, 2)}
        for i, d in enumerate(drawdown)
    ]

    # ── 9. Winners & losers ───────────────────────────────────────────────
    sorted_holdings = sorted(all_holdings.items(), key=lambda x: x[1], reverse=True)
    winners = [{"symbol": sym, "total_return": round(ret * 100, 2)} for sym, ret in sorted_holdings[:10]]
    losers = [{"symbol": sym, "total_return": round(ret * 100, 2)} for sym, ret in sorted_holdings[-10:][::-1]]

    if not portfolio_logs:
        warnings.append(
            "No holdings were selected on any rebalance date. The portfolio stayed at the initial capital."
        )

    return {
        "equity_curve": equity_curve,
        "drawdown_series": drawdown_series,
        "portfolio_logs": portfolio_logs,
        "metrics": metrics,
        "winners": winners,
        "losers": losers,
        "warnings": warnings,
        "data_coverage": data_coverage,
    }


# ── Prebuilt strategies ────────────────────────────────────────────────────

PREBUILT_STRATEGIES = [
    {
        "id": "quality_momentum",
        "name": "Quality Momentum",
        "description": "High ROCE & ROE companies, sorted by ROCE descending.",
        "config": {
            "frequency": "quarterly",
            "portfolio_size": 20,
            "sizing_method": "equal",
            "ranking_criteria": [
                {"metric": "roce", "ascending": False},
                {"metric": "roe", "ascending": False},
            ],
            "min_roce": 0.15,
            "require_positive_pat": True,
        },
    },
    {
        "id": "value_screen",
        "name": "Value Screen",
        "description": "Low P/E + Low P/B stocks with positive PAT.",
        "config": {
            "frequency": "quarterly",
            "portfolio_size": 20,
            "sizing_method": "equal",
            "ranking_criteria": [
                {"metric": "pe_ratio", "ascending": True},
                {"metric": "pb_ratio", "ascending": True},
            ],
            "require_positive_pat": True,
        },
    },
    {
        "id": "large_cap_quality",
        "name": "Large Cap Quality",
        "description": "Top market cap companies filtered for profitability, equal-weighted.",
        "config": {
            "frequency": "yearly",
            "portfolio_size": 15,
            "sizing_method": "market_cap",
            "ranking_criteria": [
                {"metric": "roe", "ascending": False},
            ],
            "min_market_cap_cr": 10000,
            "require_positive_pat": True,
        },
    },
]
