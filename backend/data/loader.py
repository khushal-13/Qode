"""
Loads fetched data into the PostgreSQL database via SQLAlchemy.
Handles upserts to be idempotent.
"""
import logging
from datetime import date

from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert  # works with psycopg3 via postgresql+psycopg dialect

from backend.database.models import Company, StockPrice, Fundamental, Ratio
from backend.data.fetcher import fetch_all_stocks, fetch_benchmark_prices, INDIAN_STOCKS

logger = logging.getLogger(__name__)


def upsert_company(db: Session, symbol: str, name: str, sector: str) -> Company:
    company = db.query(Company).filter(Company.symbol == symbol).first()
    if not company:
        company = Company(symbol=symbol, name=name, sector=sector)
        db.add(company)
        db.flush()
    else:
        company.name = name
        company.sector = sector
    return company


def bulk_upsert_prices(db: Session, company_id: int, price_rows: list[dict]):
    if not price_rows:
        return
    for row in price_rows:
        stmt = pg_insert(StockPrice).values(
            company_id=company_id,
            date=row["date"],
            open=row.get("open"),
            high=row.get("high"),
            low=row.get("low"),
            close=row.get("close"),
            adj_close=row.get("adj_close"),
            volume=row.get("volume"),
        ).on_conflict_do_update(
            constraint="uq_price_company_date",
            set_={
                "open": row.get("open"),
                "high": row.get("high"),
                "low": row.get("low"),
                "close": row.get("close"),
                "adj_close": row.get("adj_close"),
                "volume": row.get("volume"),
            }
        )
        db.execute(stmt)


def bulk_upsert_fundamentals(db: Session, company_id: int, records: list[dict]):
    for rec in records:
        stmt = pg_insert(Fundamental).values(
            company_id=company_id,
            fiscal_year_end=rec["fiscal_year_end"],
            revenue=rec.get("revenue"),
            gross_profit=rec.get("gross_profit"),
            ebitda=rec.get("ebitda"),
            ebit=rec.get("ebit"),
            net_income=rec.get("net_income"),
            total_assets=rec.get("total_assets"),
            total_liabilities=rec.get("total_liabilities"),
            total_equity=rec.get("total_equity"),
            current_liabilities=rec.get("current_liabilities"),
            long_term_debt=rec.get("long_term_debt"),
            shares_outstanding=rec.get("shares_outstanding"),
            operating_cash_flow=rec.get("operating_cash_flow"),
            capex=rec.get("capex"),
            free_cash_flow=rec.get("free_cash_flow"),
        ).on_conflict_do_update(
            constraint="uq_fundamental_company_year",
            set_={k: rec.get(k) for k in [
                "revenue", "gross_profit", "ebitda", "ebit", "net_income",
                "total_assets", "total_liabilities", "total_equity",
                "current_liabilities", "long_term_debt", "shares_outstanding",
                "operating_cash_flow", "capex", "free_cash_flow",
            ]}
        )
        db.execute(stmt)


def upsert_ratio_snapshot(db: Session, company_id: int, ratio_dict: dict):
    snap_date = ratio_dict.get("date", date.today())
    stmt = pg_insert(Ratio).values(
        company_id=company_id,
        date=snap_date,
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
            "roe", "roce", "roa", "debt_to_equity", "current_ratio", "pat"
        ]}
    )
    db.execute(stmt)


def load_all_data(db: Session, start: str = "2015-01-01") -> dict:
    """
    Master function: fetches all stock data and persists to DB.
    Returns summary dict with counts.
    """
    logger.info("Starting full data load ...")
    stock_data_list = fetch_all_stocks(start=start)

    loaded = {"companies": 0, "price_rows": 0, "fundamental_rows": 0, "errors": []}

    for item in stock_data_list:
        symbol = item["symbol"]
        try:
            company = upsert_company(db, symbol, item["name"], item["sector"])
            db.flush()

            price_df = item["prices"]
            if not price_df.empty:
                price_rows = price_df.to_dict("records")
                bulk_upsert_prices(db, company.id, price_rows)
                loaded["price_rows"] += len(price_rows)

            fundamentals = item["fundamentals"]
            if fundamentals:
                bulk_upsert_fundamentals(db, company.id, fundamentals)
                loaded["fundamental_rows"] += len(fundamentals)

            ratios = item["ratios"]
            if ratios:
                upsert_ratio_snapshot(db, company.id, ratios)

            loaded["companies"] += 1
            db.commit()
            logger.info(f"  Loaded {symbol}: {len(price_df)} price rows, {len(fundamentals)} fundamental rows")

        except Exception as e:
            db.rollback()
            logger.error(f"  ERROR loading {symbol}: {e}")
            loaded["errors"].append({"symbol": symbol, "error": str(e)})

    logger.info(f"Data load complete: {loaded}")
    return loaded
