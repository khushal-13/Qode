"""
Filtering logic: produces the investable universe for a given rebalance date.
All filters use only data available ON OR BEFORE the rebalance date to avoid
look-ahead bias.
"""
from datetime import date
from typing import Optional

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from backend.database.models import Company, Fundamental, Ratio, StockPrice


def _latest_ratio_subquery(db: Session, as_of: date):
    """Returns a subquery of the most recent ratio row per company up to as_of."""
    return (
        db.query(
            Ratio.company_id,
            func.max(Ratio.date).label("max_date"),
        )
        .filter(Ratio.date <= as_of)
        .group_by(Ratio.company_id)
        .subquery()
    )


def _latest_fundamental_subquery(db: Session, as_of: date):
    """Returns a subquery of the most recent fundamental row per company up to as_of."""
    return (
        db.query(
            Fundamental.company_id,
            func.max(Fundamental.fiscal_year_end).label("max_year"),
        )
        .filter(Fundamental.fiscal_year_end <= as_of)
        .group_by(Fundamental.company_id)
        .subquery()
    )


def get_filtered_universe(
    db: Session,
    as_of: date,
    min_market_cap_cr: Optional[float] = None,
    max_market_cap_cr: Optional[float] = None,
    min_roce: Optional[float] = None,
    require_positive_pat: bool = True,
    min_roe: Optional[float] = None,
) -> list[dict]:
    """
    Returns list of company dicts in the investable universe at `as_of` date.
    Each dict has: company_id, symbol, name, sector + latest ratio & fundamental data.

    Parameters
    ----------
    as_of               : rebalance date; only data up to this date is used.
    min_market_cap_cr   : minimum market cap in INR Crores.
    max_market_cap_cr   : maximum market cap in INR Crores.
    min_roce            : minimum ROCE (e.g. 0.15 for 15%).
    require_positive_pat: if True, exclude companies with PAT <= 0.
    min_roe             : minimum ROE.
    """
    latest_ratio_sq = _latest_ratio_subquery(db, as_of)
    latest_fund_sq = _latest_fundamental_subquery(db, as_of)

    query = (
        db.query(
            Company.id.label("company_id"),
            Company.symbol,
            Company.name,
            Company.sector,
            Ratio.market_cap,
            Ratio.pe_ratio,
            Ratio.pb_ratio,
            Ratio.ev_ebitda,
            Ratio.roe,
            Ratio.roce,
            Ratio.roa,
            Ratio.debt_to_equity,
            Ratio.pat,
            Fundamental.net_income,
            Fundamental.ebit,
            Fundamental.total_assets,
            Fundamental.current_liabilities,
            Fundamental.revenue,
        )
        .select_from(Company)
        .join(latest_ratio_sq, latest_ratio_sq.c.company_id == Company.id)
        .join(Ratio, and_(
            Ratio.company_id == Company.id,
            Ratio.date == latest_ratio_sq.c.max_date,
        ))
        .outerjoin(latest_fund_sq, latest_fund_sq.c.company_id == Company.id)
        .outerjoin(Fundamental, and_(
            Fundamental.company_id == latest_fund_sq.c.company_id,
            Fundamental.fiscal_year_end == latest_fund_sq.c.max_year,
        ))
    )

    # Apply filters
    if min_market_cap_cr is not None:
        query = query.filter(Ratio.market_cap >= min_market_cap_cr)
    if max_market_cap_cr is not None:
        query = query.filter(Ratio.market_cap <= max_market_cap_cr)
    if min_roce is not None:
        query = query.filter(Ratio.roce >= min_roce)
    if min_roe is not None:
        query = query.filter(Ratio.roe >= min_roe)
    if require_positive_pat:
        query = query.filter(
            (Ratio.pat > 0) | (Fundamental.net_income > 0)
        )

    rows = query.all()

    result = []
    for row in rows:
        # Recompute ROCE from fundamentals if ratio is missing
        roce = row.roce
        if roce is None and row.ebit and row.total_assets and row.current_liabilities:
            capital_employed = float(row.total_assets) - float(row.current_liabilities)
            if capital_employed > 0:
                roce = float(row.ebit) / capital_employed

        result.append({
            "company_id": row.company_id,
            "symbol": row.symbol,
            "name": row.name,
            "sector": row.sector,
            "market_cap": float(row.market_cap) if row.market_cap else None,
            "pe_ratio": float(row.pe_ratio) if row.pe_ratio else None,
            "pb_ratio": float(row.pb_ratio) if row.pb_ratio else None,
            "ev_ebitda": float(row.ev_ebitda) if row.ev_ebitda else None,
            "roe": float(row.roe) if row.roe else None,
            "roce": roce,
            "roa": float(row.roa) if row.roa else None,
            "debt_to_equity": float(row.debt_to_equity) if row.debt_to_equity else None,
            "pat": float(row.pat or row.net_income or 0),
            "revenue": float(row.revenue) if row.revenue else None,
        })

    return result
