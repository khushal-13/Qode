"""
Data fetcher: pulls OHLCV + fundamental data from Yahoo Finance using yfinance.
Designed to be idempotent – can be re-run to refresh data.
"""
import logging
import time
from datetime import date, datetime
from typing import Optional

import pandas as pd
import yfinance as yf

from backend.data.stock_list import INDIAN_STOCKS, BENCHMARK_SYMBOL, get_all_symbols

logger = logging.getLogger(__name__)

# INR to Crores conversion (yfinance returns market cap in absolute INR)
INR_TO_CR = 1e7


def fetch_price_history(
    symbol: str,
    start: str = "2015-01-01",
    end: Optional[str] = None,
) -> pd.DataFrame:
    """
    Returns DataFrame with columns: date, open, high, low, close, adj_close, volume.
    Returns empty DataFrame on failure.
    """
    if end is None:
        end = date.today().isoformat()
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(start=start, end=end, auto_adjust=False)
        if df.empty:
            logger.warning(f"No price data for {symbol}")
            return pd.DataFrame()
        df = df.reset_index()
        df.columns = [c.lower().replace(" ", "_") for c in df.columns]
        df = df.rename(columns={"adj_close": "adj_close"})
        df["date"] = pd.to_datetime(df["date"]).dt.date
        df = df[["date", "open", "high", "low", "close", "adj_close", "volume"]].copy()
        df = df.dropna(subset=["close"])
        return df
    except Exception as e:
        logger.error(f"Error fetching prices for {symbol}: {e}")
        return pd.DataFrame()


def fetch_fundamentals(symbol: str) -> dict:
    """
    Returns dict with keys: financials, balance_sheet, cashflow, info.
    Each financial statement is a DataFrame indexed by metric name with
    columns as fiscal year-end dates.
    """
    try:
        ticker = yf.Ticker(symbol)
        return {
            "financials": ticker.financials,      # P&L (annual)
            "balance_sheet": ticker.balance_sheet,
            "cashflow": ticker.cashflow,
            "info": ticker.info or {},
        }
    except Exception as e:
        logger.error(f"Error fetching fundamentals for {symbol}: {e}")
        return {"financials": pd.DataFrame(), "balance_sheet": pd.DataFrame(),
                "cashflow": pd.DataFrame(), "info": {}}


def parse_annual_fundamentals(raw: dict) -> list[dict]:
    """
    Parses raw yfinance fundamental data into a list of annual records.
    Each record corresponds to one fiscal year end.
    """
    records = []
    fin = raw.get("financials", pd.DataFrame())
    bs = raw.get("balance_sheet", pd.DataFrame())
    cf = raw.get("cashflow", pd.DataFrame())

    if fin.empty:
        return records

    for col in fin.columns:
        try:
            fiscal_year_end = col.date() if hasattr(col, "date") else pd.Timestamp(col).date()

            def safe_get(df, *keys):
                for key in keys:
                    if not df.empty and key in df.index:
                        val = df.loc[key, col]
                        if pd.notna(val):
                            return float(val)
                return None

            revenue = safe_get(fin, "Total Revenue")
            gross_profit = safe_get(fin, "Gross Profit")
            ebitda = safe_get(fin, "EBITDA")
            ebit = safe_get(fin, "EBIT", "Operating Income")
            net_income = safe_get(fin, "Net Income")

            total_assets = safe_get(bs, "Total Assets")
            total_liabilities = safe_get(bs, "Total Liabilities Net Minority Interest",
                                         "Total Liabilities")
            total_equity = safe_get(bs, "Total Equity Gross Minority Interest",
                                    "Stockholders Equity")
            current_liabilities = safe_get(bs, "Current Liabilities")
            long_term_debt = safe_get(bs, "Long Term Debt", "Long-Term Debt")
            shares_outstanding = safe_get(bs, "Ordinary Shares Number", "Share Issued")

            op_cf = safe_get(cf, "Operating Cash Flow", "Cash From Operations")
            capex = safe_get(cf, "Capital Expenditure")
            fcf = safe_get(cf, "Free Cash Flow")
            if fcf is None and op_cf is not None and capex is not None:
                fcf = op_cf + capex  # capex is usually negative in yfinance

            records.append({
                "fiscal_year_end": fiscal_year_end,
                "revenue": revenue,
                "gross_profit": gross_profit,
                "ebitda": ebitda,
                "ebit": ebit,
                "net_income": net_income,
                "total_assets": total_assets,
                "total_liabilities": total_liabilities,
                "total_equity": total_equity,
                "current_liabilities": current_liabilities,
                "long_term_debt": long_term_debt,
                "shares_outstanding": int(shares_outstanding) if shares_outstanding else None,
                "operating_cash_flow": op_cf,
                "capex": capex,
                "free_cash_flow": fcf,
            })
        except Exception as e:
            logger.warning(f"Could not parse fundamental for col {col}: {e}")
            continue

    return records


def compute_ratios_from_info(info: dict, as_of_date: date) -> dict:
    """
    Extracts valuation & performance ratios directly from ticker.info.
    Market cap converted from absolute INR to INR Crores.
    """
    market_cap_abs = info.get("marketCap")
    market_cap_cr = float(market_cap_abs) / INR_TO_CR if market_cap_abs else None

    roe = info.get("returnOnEquity")
    roa = info.get("returnOnAssets")

    # ROCE needs to be calculated; use placeholder from info if available
    # ROCE = EBIT / Capital Employed
    roce = None  # Will be computed from fundamentals in loader

    return {
        "date": as_of_date,
        "market_cap": market_cap_cr,
        "pe_ratio": info.get("trailingPE"),
        "pb_ratio": info.get("priceToBook"),
        "ev_ebitda": info.get("enterpriseToEbitda"),
        "roe": float(roe) if roe else None,
        "roa": float(roa) if roa else None,
        "roce": roce,
        "debt_to_equity": info.get("debtToEquity"),
        "current_ratio": info.get("currentRatio"),
        "pat": None,  # filled from fundamentals
    }


def fetch_benchmark_prices(
    start: str = "2015-01-01",
    end: Optional[str] = None,
) -> pd.DataFrame:
    """Fetch Nifty 50 index data for benchmark comparison."""
    return fetch_price_history(BENCHMARK_SYMBOL, start=start, end=end)


def fetch_all_stocks(
    start: str = "2015-01-01",
    end: Optional[str] = None,
    sleep_between: float = 0.5,
) -> dict:
    """
    Generator-style fetch for all stocks.
    Yields dicts: {symbol, info, prices, fundamentals, ratios}
    """
    symbols = get_all_symbols()
    results = []
    for i, symbol in enumerate(symbols):
        logger.info(f"Fetching {symbol} ({i+1}/{len(symbols)}) ...")
        raw = fetch_fundamentals(symbol)
        prices = fetch_price_history(symbol, start=start, end=end)
        fundamentals = parse_annual_fundamentals(raw)
        ratios = compute_ratios_from_info(raw["info"], date.today())

        # Compute ROCE from latest fundamental if available
        if fundamentals:
            latest_f = fundamentals[0]  # Most recent year first
            ebit = latest_f.get("ebit")
            total_assets = latest_f.get("total_assets")
            current_liabilities = latest_f.get("current_liabilities")
            net_income = latest_f.get("net_income")

            if ebit and total_assets and current_liabilities:
                capital_employed = total_assets - current_liabilities
                if capital_employed != 0:
                    ratios["roce"] = ebit / capital_employed

            if net_income is not None:
                ratios["pat"] = net_income

        # Find stock metadata
        stock_meta = next(
            (s for s in INDIAN_STOCKS if s["symbol"] == symbol),
            {"symbol": symbol, "name": symbol, "sector": "Unknown"}
        )

        results.append({
            "symbol": symbol,
            "name": stock_meta.get("name", symbol),
            "sector": stock_meta.get("sector", "Unknown"),
            "prices": prices,
            "fundamentals": fundamentals,
            "ratios": ratios,
            "info": raw.get("info", {}),
        })

        time.sleep(sleep_between)

    return results
