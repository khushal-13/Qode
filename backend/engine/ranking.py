"""
Ranking system: sorts and scores stocks based on one or more metrics.
Supports composite ranking by averaging individual metric ranks.
"""
from typing import Any


SUPPORTED_METRICS = {
    "roe": {"label": "ROE", "default_ascending": False},
    "roce": {"label": "ROCE", "default_ascending": False},
    "pe_ratio": {"label": "P/E Ratio", "default_ascending": True},
    "pb_ratio": {"label": "P/B Ratio", "default_ascending": True},
    "ev_ebitda": {"label": "EV/EBITDA", "default_ascending": True},
    "market_cap": {"label": "Market Cap", "default_ascending": False},
    "pat": {"label": "PAT (Net Income)", "default_ascending": False},
    "revenue": {"label": "Revenue", "default_ascending": False},
    "roa": {"label": "ROA", "default_ascending": False},
    "debt_to_equity": {"label": "Debt/Equity", "default_ascending": True},
}


def rank_universe(
    universe: list[dict],
    ranking_criteria: list[dict],
) -> list[dict]:
    """
    Rank stocks in the universe and return them sorted by composite rank (ascending).

    Parameters
    ----------
    universe         : list of stock dicts from filters.get_filtered_universe()
    ranking_criteria : list of dicts, each with:
                        - metric: str (e.g. "roce")
                        - ascending: bool (True = lower value is better rank 1)
                       Example: [{"metric": "roe", "ascending": False},
                                 {"metric": "pe_ratio", "ascending": True}]

    Returns
    -------
    List of stock dicts with added keys:
        - individual_ranks: dict mapping metric -> rank
        - composite_rank: average of individual ranks (lower = better)
    Sorted by composite_rank ascending.
    """
    if not universe or not ranking_criteria:
        return universe

    stocks = [s.copy() for s in universe]

    rank_columns: list[str] = []
    for criterion in ranking_criteria:
        metric = criterion["metric"]
        ascending = criterion.get("ascending", SUPPORTED_METRICS.get(metric, {}).get("default_ascending", True))

        if metric not in SUPPORTED_METRICS:
            continue

        # Separate stocks with valid data from those missing it
        valid = [(i, s) for i, s in enumerate(stocks) if s.get(metric) is not None]
        invalid_indices = [i for i, s in enumerate(stocks) if s.get(metric) is None]

        # Sort valid stocks by metric
        valid_sorted = sorted(valid, key=lambda x: x[1][metric], reverse=(not ascending))

        # Assign rank 1..N to valid, rest get worst rank (N+1)
        rank_key = f"_rank_{metric}"
        rank_columns.append(rank_key)
        worst_rank = len(stocks)

        for rank_pos, (orig_idx, _) in enumerate(valid_sorted, start=1):
            stocks[orig_idx][rank_key] = rank_pos

        for orig_idx in invalid_indices:
            stocks[orig_idx][rank_key] = worst_rank + 1  # penalise missing data

    # Compute composite rank
    for s in stocks:
        if rank_columns:
            s["composite_rank"] = sum(s.get(col, len(stocks) + 1) for col in rank_columns) / len(rank_columns)
        else:
            s["composite_rank"] = 0

        s["individual_ranks"] = {
            col.replace("_rank_", ""): s.pop(col)
            for col in rank_columns if col in s
        }

    stocks.sort(key=lambda x: x["composite_rank"])
    return stocks
