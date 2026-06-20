"""FastAPI route definitions."""
import logging
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import Company, Ratio
from backend.engine.backtest import run_backtest, PREBUILT_STRATEGIES
from backend.engine.ranking import SUPPORTED_METRICS
from backend.data.loader import load_all_data
from backend.data.fetcher import fetch_benchmark_prices
from backend.api.schemas import (
    BacktestRequest, BacktestResponse,
    DataFetchRequest, StockInfo, PrebuiltStrategy,
)

router = APIRouter()
logger = logging.getLogger(__name__)

# ── Data ingestion ─────────────────────────────────────────────────────────

_fetch_status = {"running": False, "last_result": None}


@router.post("/data/fetch", summary="Trigger data ingestion from Yahoo Finance")
def trigger_data_fetch(
    req: DataFetchRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    if _fetch_status["running"]:
        raise HTTPException(status_code=409, detail="Data fetch already in progress.")

    def _run():
        _fetch_status["running"] = True
        try:
            result = load_all_data(db, start=req.start_date)
            _fetch_status["last_result"] = result
        finally:
            _fetch_status["running"] = False

    background_tasks.add_task(_run)
    return {"message": "Data fetch started in background.", "status": "running"}


@router.get("/data/fetch/status", summary="Check data ingestion status")
def get_fetch_status():
    return _fetch_status


# ── Stocks ─────────────────────────────────────────────────────────────────

@router.get("/stocks", summary="List all stocks with latest ratios", response_model=list[StockInfo])
def list_stocks(
    sector: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    from sqlalchemy import func
    from backend.database.models import Ratio

    latest_sq = (
        db.query(
            Ratio.company_id,
            func.max(Ratio.date).label("max_date"),
        )
        .group_by(Ratio.company_id)
        .subquery()
    )

    query = (
        db.query(Company, Ratio)
        .outerjoin(latest_sq, latest_sq.c.company_id == Company.id)
        .outerjoin(Ratio, (Ratio.company_id == Company.id) & (Ratio.date == latest_sq.c.max_date))
    )
    if sector:
        query = query.filter(Company.sector == sector)

    rows = query.all()

    result = []
    for company, ratio in rows:
        result.append(StockInfo(
            symbol=company.symbol,
            name=company.name,
            sector=company.sector,
            market_cap=float(ratio.market_cap) if ratio and ratio.market_cap else None,
            pe_ratio=float(ratio.pe_ratio) if ratio and ratio.pe_ratio else None,
            roe=float(ratio.roe) if ratio and ratio.roe else None,
            roce=float(ratio.roce) if ratio and ratio.roce else None,
        ))
    return result


# ── Backtest ───────────────────────────────────────────────────────────────

@router.post("/backtest", summary="Run a backtest", response_model=BacktestResponse)
def run_backtest_endpoint(
    req: BacktestRequest,
    db: Session = Depends(get_db),
):
    try:
        results = run_backtest(
            db=db,
            start_date=req.start_date,
            end_date=req.end_date,
            frequency=req.frequency,
            portfolio_size=req.portfolio_size,
            sizing_method=req.sizing_method,
            sizing_metric=req.sizing_metric,
            ranking_criteria=[c.model_dump() for c in req.ranking_criteria],
            min_market_cap_cr=req.min_market_cap_cr,
            max_market_cap_cr=req.max_market_cap_cr,
            min_roce=req.min_roce,
            min_roe=req.min_roe,
            require_positive_pat=req.require_positive_pat,
            initial_capital=req.initial_capital,
        )
        return BacktestResponse(**results)
    except Exception as e:
        logger.exception("Backtest failed")
        raise HTTPException(status_code=500, detail=str(e))


# ── Prebuilt strategies ────────────────────────────────────────────────────

@router.get("/prebuilt-strategies", summary="Get list of prebuilt strategies",
            response_model=list[PrebuiltStrategy])
def get_prebuilt_strategies():
    return PREBUILT_STRATEGIES


@router.post("/prebuilt-strategies/{strategy_id}/run",
             summary="Run a prebuilt strategy backtest")
def run_prebuilt_strategy(
    strategy_id: str,
    start_date: date = Query(...),
    end_date: date = Query(...),
    initial_capital: float = Query(1_000_000.0),
    db: Session = Depends(get_db),
):
    strategy = next((s for s in PREBUILT_STRATEGIES if s["id"] == strategy_id), None)
    if not strategy:
        raise HTTPException(status_code=404, detail=f"Strategy '{strategy_id}' not found.")

    cfg = strategy["config"].copy()
    cfg.pop("ranking_criteria", None)
    ranking_criteria = strategy["config"].get("ranking_criteria", [{"metric": "roce", "ascending": False}])

    try:
        results = run_backtest(
            db=db,
            start_date=start_date,
            end_date=end_date,
            ranking_criteria=ranking_criteria,
            initial_capital=initial_capital,
            **cfg,
        )
        return {**results, "strategy_name": strategy["name"]}
    except Exception as e:
        logger.exception("Prebuilt strategy backtest failed")
        raise HTTPException(status_code=500, detail=str(e))


# ── Benchmark ──────────────────────────────────────────────────────────────

@router.get("/benchmark", summary="Fetch Nifty 50 benchmark prices")
def get_benchmark(
    start: str = Query("2015-01-01"),
    end: Optional[str] = Query(None),
):
    df = fetch_benchmark_prices(start=start, end=end)
    if df.empty:
        raise HTTPException(status_code=404, detail="No benchmark data found.")
    df = df.reset_index()
    df.columns = [c.lower() for c in df.columns]
    return df[["date", "close", "adj_close"]].to_dict("records")


# ── Metadata ───────────────────────────────────────────────────────────────

@router.get("/metrics/supported", summary="List supported ranking metrics")
def get_supported_metrics():
    return [{"metric": k, **v} for k, v in SUPPORTED_METRICS.items()]


@router.get("/sectors", summary="List all sectors in DB")
def get_sectors(db: Session = Depends(get_db)):
    rows = db.query(Company.sector).distinct().filter(Company.sector.isnot(None)).all()
    return [r.sector for r in rows]
