"""
Performance metrics: CAGR, Sharpe Ratio, Max Drawdown, Volatility, Sortino, Calmar.
"""
import math
from typing import Optional
import numpy as np


RISK_FREE_RATE_ANNUAL = 0.065  # ~6.5% (India 10-year G-sec proxy)


def compute_cagr(initial: float, final: float, years: float) -> Optional[float]:
    """Compound Annual Growth Rate."""
    if initial <= 0 or years <= 0:
        return None
    return (final / initial) ** (1.0 / years) - 1.0


def compute_max_drawdown(equity_values: list[float]) -> float:
    """
    Maximum peak-to-trough drawdown as a positive fraction.
    e.g. 0.30 means 30% drawdown.
    """
    if not equity_values:
        return 0.0
    peak = equity_values[0]
    max_dd = 0.0
    for val in equity_values:
        if val > peak:
            peak = val
        drawdown = (peak - val) / peak if peak > 0 else 0.0
        max_dd = max(max_dd, drawdown)
    return max_dd


def compute_drawdown_series(equity_values: list[float]) -> list[float]:
    """Returns the drawdown at each point in time (as fraction, e.g. -0.15)."""
    if not equity_values:
        return []
    peak = equity_values[0]
    result = []
    for val in equity_values:
        if val > peak:
            peak = val
        dd = -(peak - val) / peak if peak > 0 else 0.0
        result.append(dd)
    return result


def compute_sharpe(
    period_returns: list[float],
    periods_per_year: int = 12,
    risk_free_annual: float = RISK_FREE_RATE_ANNUAL,
) -> Optional[float]:
    """Annualised Sharpe Ratio."""
    if len(period_returns) < 2:
        return None
    arr = np.array(period_returns)
    rf_per_period = risk_free_annual / periods_per_year
    excess = arr - rf_per_period
    std = np.std(excess, ddof=1)
    if std == 0:
        return None
    return float(np.mean(excess) / std * math.sqrt(periods_per_year))


def compute_sortino(
    period_returns: list[float],
    periods_per_year: int = 12,
    risk_free_annual: float = RISK_FREE_RATE_ANNUAL,
) -> Optional[float]:
    """Annualised Sortino Ratio (uses downside deviation)."""
    if len(period_returns) < 2:
        return None
    arr = np.array(period_returns)
    rf_per_period = risk_free_annual / periods_per_year
    excess = arr - rf_per_period
    downside = excess[excess < 0]
    if len(downside) == 0:
        return None
    downside_std = np.sqrt(np.mean(downside**2))
    if downside_std == 0:
        return None
    return float(np.mean(excess) / downside_std * math.sqrt(periods_per_year))


def compute_calmar(cagr: Optional[float], max_drawdown: float) -> Optional[float]:
    """Calmar Ratio = CAGR / Max Drawdown."""
    if cagr is None or max_drawdown == 0:
        return None
    return cagr / max_drawdown


def compute_annualised_volatility(
    period_returns: list[float],
    periods_per_year: int = 12,
) -> Optional[float]:
    if len(period_returns) < 2:
        return None
    arr = np.array(period_returns)
    return float(np.std(arr, ddof=1) * math.sqrt(periods_per_year))


def compute_all_metrics(
    equity_curve: list[dict],
    initial_capital: float,
    periods_per_year: int = 12,
) -> dict:
    """
    Given a list of {'date': date, 'value': float} dicts (chronological),
    compute all performance metrics.
    """
    if len(equity_curve) < 2:
        final_value = equity_curve[-1]["value"] if equity_curve else initial_capital
        return {
            "cagr": None,
            "total_return": round((final_value / initial_capital - 1) * 100, 2),
            "max_drawdown": 0.0,
            "sharpe_ratio": None,
            "sortino_ratio": None,
            "calmar_ratio": None,
            "annualised_volatility": None,
            "final_value": round(final_value, 2),
            "initial_capital": round(initial_capital, 2),
        }

    values = [p["value"] for p in equity_curve]
    dates = [p["date"] for p in equity_curve]

    # Period returns
    period_returns = [
        (values[i] - values[i - 1]) / values[i - 1]
        for i in range(1, len(values))
    ]

    years = (dates[-1] - dates[0]).days / 365.25 if hasattr(dates[-1], 'days') else (
        (dates[-1] - dates[0]).days / 365.25
    )

    cagr = compute_cagr(initial_capital, values[-1], years)
    max_dd = compute_max_drawdown(values)

    return {
        "cagr": round(cagr * 100, 2) if cagr is not None else None,          # as %
        "total_return": round((values[-1] / initial_capital - 1) * 100, 2),  # as %
        "max_drawdown": round(max_dd * 100, 2),                               # as %
        "sharpe_ratio": round(compute_sharpe(period_returns, periods_per_year) or 0, 3),
        "sortino_ratio": round(compute_sortino(period_returns, periods_per_year) or 0, 3),
        "calmar_ratio": round(compute_calmar(cagr, max_dd) or 0, 3),
        "annualised_volatility": round(
            (compute_annualised_volatility(period_returns, periods_per_year) or 0) * 100, 2
        ),  # as %
        "final_value": round(values[-1], 2),
        "initial_capital": round(initial_capital, 2),
    }
