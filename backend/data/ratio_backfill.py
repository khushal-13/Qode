"""
Backfills the `ratios` table with one row PER FISCAL YEAR per company,
instead of the single "as of today" snapshot that `compute_ratios_from_info`
produces.

Why this exists
----------------
`fetcher.compute_ratios_from_info()` pulls ratios from `ticker.info`, which
Yahoo Finance only exposes as a LIVE snapshot (today's P/E, today's ROE, ...).
That means the `ratios` table only ever gets one row per company, dated
`date.today()`. Any backtest whose date range ends before that fetch date
finds zero qualifying ratio rows (`date <= as_of` never matches), so the
filter always returns an empty universe.

`fundamentals` (P&L / balance sheet per fiscal_year_end) and `stock_prices`
(daily OHLCV) are both ALREADY historical. This module combines the two to
derive a ratio snapshot for every fiscal year-end you have fundamentals for,
so `filters.py`'s existing `date <= as_of` logic works for real historical
backtests with zero changes to the engine.

Run standalone with: python -m backend.scripts.backfill_ratios
"""
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from backend.database.models import Company, Fundamental, StockPrice, Ratio

logger = logging.getLogger(__name__)

# How many days before/after a fiscal year-end we'll accept a price match.
# Fiscal year-ends sometimes fall on non-trading days (e.g. 31 March is
# often a holiday/weekend), so we search a small window rather than
# requiring an exact date match.
PRICE_SEARCH_WINDOW_DAYS = 10


def _to_float(value) -> float | None:
    """Safely convert a Numeric/Decimal/None DB value to float."""
    if value is None:
        return None
    try:
        return float(value)
    except (InvalidOperation, TypeError, ValueError):
        return None


def _safe_div(numerator, denominator) -> float | None:
    if numerator is None or denominator is None:
        return None
    if denominator == 0:
        return None
    return numerator / denominator


def _find_price_on_or_before(db: Session, company_id: int, target_date):
    """
    Find the closest StockPrice row to `target_date`, searching backward
    first (preferred, since it's the price *as of* that date), then
    forward within the window as a fallback for early listing gaps.
    """
    window_start = target_date - timedelta(days=PRICE_SEARCH_WINDOW_DAYS)
    window_end = target_date + timedelta(days=PRICE_SEARCH_WINDOW_DAYS)

    row = (
        db.query(StockPrice)
        .filter(
            StockPrice.company_id == company_id,
            StockPrice.date <= target_date,
            StockPrice.date >= window_start,
        )
        .order_by(StockPrice.date.desc())
        .first()
    )
    if row:
        return row

    row = (
        db.query(StockPrice)
        .filter(
            StockPrice.company_id == company_id,
            StockPrice.date > target_date,
            StockPrice.date <= window_end,
        )
        .order_by(StockPrice.date.asc())
        .first()
    )
    return row


def _derive_ratio_for_fundamental(db: Session, company_id: int, fund: Fundamental) -> dict | None:
    """
    Compute one ratio snapshot for a single fiscal year-end, using that
    year's fundamentals plus the nearest historical price.
    """
    price_row = _find_price_on_or_before(db, company_id, fund.fiscal_year_end)
    if price_row is None:
        logger.warning(
            f"  No price within {PRICE_SEARCH_WINDOW_DAYS}d of "
            f"{fund.fiscal_year_end} for company_id={company_id}; skipping year."
        )
        return None

    price = _to_float(price_row.adj_close) or _to_float(price_row.close)
    shares = _to_float(fund.shares_outstanding)
    net_income = _to_float(fund.net_income)
    total_equity = _to_float(fund.total_equity)
    total_assets = _to_float(fund.total_assets)
    current_liabilities = _to_float(fund.current_liabilities)
    ebit = _to_float(fund.ebit)
    ebitda = _to_float(fund.ebitda)
    long_term_debt = _to_float(fund.long_term_debt)

    market_cap = None
    pe_ratio = None
    pb_ratio = None
    ev_ebitda = None

    if price is not None and shares:
        market_cap = price * shares
        eps = _safe_div(net_income, shares)
        pe_ratio = _safe_div(price, eps) if eps and eps > 0 else None

        book_value_per_share = _safe_div(total_equity, shares)
        pb_ratio = _safe_div(price, book_value_per_share) if book_value_per_share and book_value_per_share > 0 else None

        if market_cap is not None and long_term_debt is not None:
            # Note: EV approximated as market_cap + long_term_debt, since
            # `fundamentals` doesn't store a cash/cash-equivalents field.
            # A more precise EV would subtract cash & equivalents here.
            enterprise_value = market_cap + long_term_debt
            ev_ebitda = _safe_div(enterprise_value, ebitda) if ebitda and ebitda > 0 else None

    roe = _safe_div(net_income, total_equity)
    roa = _safe_div(net_income, total_assets)
    roce = None
    if total_assets is not None and current_liabilities is not None:
        capital_employed = total_assets - current_liabilities
        roce = _safe_div(ebit, capital_employed) if capital_employed and capital_employed > 0 else None

    debt_to_equity = _safe_div(long_term_debt, total_equity)

    return {
        "date": fund.fiscal_year_end,
        "market_cap": market_cap,
        "pe_ratio": pe_ratio,
        "pb_ratio": pb_ratio,
        "ev_ebitda": ev_ebitda,
        "roe": roe,
        "roce": roce,
        "roa": roa,
        "debt_to_equity": debt_to_equity,
        "current_ratio": None,  # not derivable: `fundamentals` has no current_assets field
        "pat": net_income,
    }


def _upsert_ratio_row(db: Session, company_id: int, ratio_dict: dict):
    stmt = pg_insert(Ratio).values(
        company_id=company_id,
        date=ratio_dict["date"],
        market_cap=ratio_dict.get("market_cap"),
        pe_ratio=ratio_dict.get("pe_ratio"),
        pb_ratio=ratio_dict.get("pb_ratio"),
        ev_ebitda=ratio_dict.get("ev_ebitda"),
        roe=ratio_dict.get("roe"),
        roce=ratio_dict.get("roce"),
        roa=ratio_dict.get("roa"),
        debt_to_equity=ratio_dict.get("debt_to_equity"),
        current_ratio=ratio_dict.get("current_ratio"),
        pat=ratio_dict.get("pat"),
    ).on_conflict_do_update(
        constraint="uq_ratio_company_date",
        set_={k: ratio_dict.get(k) for k in [
            "market_cap", "pe_ratio", "pb_ratio", "ev_ebitda",
            "roe", "roce", "roa", "debt_to_equity", "current_ratio", "pat",
        ]}
    )
    db.execute(stmt)


def backfill_historical_ratios(db: Session, symbol: str | None = None) -> dict:
    """
    Main entry point. For every company (or just `symbol` if given), walk
    every fiscal year in `fundamentals` and insert/update a matching
    historical row in `ratios`.

    Returns a summary dict: {"companies": int, "ratio_rows": int, "skipped": int, "errors": [...]}
    """
    query = db.query(Company)
    if symbol:
        query = query.filter(Company.symbol == symbol)
    companies = query.all()

    summary = {"companies": 0, "ratio_rows": 0, "skipped": 0, "errors": []}

    for company in companies:
        try:
            fundamentals = (
                db.query(Fundamental)
                .filter(Fundamental.company_id == company.id)
                .order_by(Fundamental.fiscal_year_end.asc())
                .all()
            )
            if not fundamentals:
                logger.info(f"  {company.symbol}: no fundamentals rows, skipping.")
                continue

            rows_written = 0
            for fund in fundamentals:
                ratio_dict = _derive_ratio_for_fundamental(db, company.id, fund)
                if ratio_dict is None:
                    summary["skipped"] += 1
                    continue
                _upsert_ratio_row(db, company.id, ratio_dict)
                rows_written += 1

            db.commit()
            summary["companies"] += 1
            summary["ratio_rows"] += rows_written
            logger.info(f"  {company.symbol}: wrote {rows_written} historical ratio rows.")

        except Exception as e:
            db.rollback()
            logger.error(f"  ERROR backfilling {company.symbol}: {e}")
            summary["errors"].append({"symbol": company.symbol, "error": str(e)})

    logger.info(f"Historical ratio backfill complete: {summary}")
    return summary
