"""
One-off script to backfill historical ratios after you've already run the
regular data fetch (so `fundamentals` and `stock_prices` are populated).

Usage (from the project's `backend/` parent directory, i.e. Qode-main/):
    python -m backend.scripts.backfill_ratios
    python -m backend.scripts.backfill_ratios --symbol RELIANCE.NS
"""
import argparse
import logging

from backend.database.connection import SessionLocal
from backend.data.ratio_backfill import backfill_historical_ratios

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


def main():
    parser = argparse.ArgumentParser(description="Backfill historical ratio snapshots.")
    parser.add_argument(
        "--symbol",
        default=None,
        help="Only backfill this one ticker symbol (e.g. RELIANCE.NS). Omit to backfill all companies.",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        summary = backfill_historical_ratios(db, symbol=args.symbol)
        print(summary)
    finally:
        db.close()


if __name__ == "__main__":
    main()
