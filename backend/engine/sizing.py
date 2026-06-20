"""
Position sizing methods:
  1. Equal-weighted
  2. Market cap-weighted
  3. Metric-weighted (e.g., weighted by ROCE)
"""
from typing import Optional


def equal_weighted(stocks: list[dict]) -> dict[str, float]:
    """Each stock gets 1/N of the portfolio."""
    n = len(stocks)
    if n == 0:
        return {}
    w = 1.0 / n
    return {s["symbol"]: w for s in stocks}


def market_cap_weighted(stocks: list[dict]) -> dict[str, float]:
    """Weight proportional to market cap."""
    caps = {s["symbol"]: (s.get("market_cap") or 0.0) for s in stocks}
    total = sum(caps.values())
    if total == 0:
        return equal_weighted(stocks)
    return {sym: cap / total for sym, cap in caps.items()}


def metric_weighted(stocks: list[dict], metric: str = "roce") -> dict[str, float]:
    """
    Weight proportional to a chosen metric (e.g., ROCE).
    Negative or None values are floored to 0 so they receive no weight.
    Falls back to equal-weighted if all values are zero or missing.
    """
    values = {s["symbol"]: max(s.get(metric) or 0.0, 0.0) for s in stocks}
    total = sum(values.values())
    if total == 0:
        return equal_weighted(stocks)
    return {sym: val / total for sym, val in values.items()}


def compute_weights(
    stocks: list[dict],
    method: str,
    metric: Optional[str] = None,
) -> dict[str, float]:
    """
    Dispatch to the correct sizing method.

    Parameters
    ----------
    stocks  : list of stock dicts (already filtered and ranked)
    method  : "equal" | "market_cap" | "metric"
    metric  : required when method == "metric" (e.g. "roce")
    """
    if method == "equal":
        return equal_weighted(stocks)
    elif method == "market_cap":
        return market_cap_weighted(stocks)
    elif method == "metric":
        return metric_weighted(stocks, metric=metric or "roce")
    else:
        raise ValueError(f"Unknown sizing method: {method!r}. "
                         f"Choose from 'equal', 'market_cap', 'metric'.")
