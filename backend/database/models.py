from sqlalchemy import (
    Column, Integer, String, Numeric, BigInteger, Date,
    DateTime, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from backend.database.connection import Base


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(30), unique=True, nullable=False, index=True)
    name = Column(String(200))
    sector = Column(String(100))
    industry = Column(String(150))
    exchange = Column(String(20), default="NSE")
    created_at = Column(DateTime, server_default=func.now())

    prices = relationship("StockPrice", back_populates="company", cascade="all, delete-orphan")
    fundamentals = relationship("Fundamental", back_populates="company", cascade="all, delete-orphan")
    ratios = relationship("Ratio", back_populates="company", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Company {self.symbol}>"


class StockPrice(Base):
    __tablename__ = "stock_prices"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, nullable=False)
    open = Column(Numeric(14, 4))
    high = Column(Numeric(14, 4))
    low = Column(Numeric(14, 4))
    close = Column(Numeric(14, 4))
    adj_close = Column(Numeric(14, 4))
    volume = Column(BigInteger)

    company = relationship("Company", back_populates="prices")

    __table_args__ = (
        UniqueConstraint("company_id", "date", name="uq_price_company_date"),
        Index("ix_stock_prices_date", "date"),
        Index("ix_stock_prices_company_date", "company_id", "date"),
    )


class Fundamental(Base):
    """Annual financial statement data (P&L, Balance Sheet, Cash Flow)."""
    __tablename__ = "fundamentals"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    fiscal_year_end = Column(Date, nullable=False)   # e.g. 2023-03-31

    # P&L
    revenue = Column(Numeric(22, 2))
    gross_profit = Column(Numeric(22, 2))
    ebitda = Column(Numeric(22, 2))
    ebit = Column(Numeric(22, 2))
    net_income = Column(Numeric(22, 2))              # PAT

    # Balance Sheet
    total_assets = Column(Numeric(22, 2))
    total_liabilities = Column(Numeric(22, 2))
    total_equity = Column(Numeric(22, 2))
    current_liabilities = Column(Numeric(22, 2))
    long_term_debt = Column(Numeric(22, 2))
    shares_outstanding = Column(BigInteger)

    # Cash Flow
    operating_cash_flow = Column(Numeric(22, 2))
    capex = Column(Numeric(22, 2))
    free_cash_flow = Column(Numeric(22, 2))

    company = relationship("Company", back_populates="fundamentals")

    __table_args__ = (
        UniqueConstraint("company_id", "fiscal_year_end", name="uq_fundamental_company_year"),
        Index("ix_fundamentals_fiscal_year_end", "fiscal_year_end"),
    )


class Ratio(Base):
    """Computed valuation & performance ratios stored per date snapshot."""
    __tablename__ = "ratios"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, nullable=False)

    market_cap = Column(Numeric(22, 2))          # INR crores
    pe_ratio = Column(Numeric(14, 4))
    pb_ratio = Column(Numeric(14, 4))
    ev_ebitda = Column(Numeric(14, 4))
    roe = Column(Numeric(14, 6))                 # Return on Equity
    roce = Column(Numeric(14, 6))                # Return on Capital Employed
    roa = Column(Numeric(14, 6))                 # Return on Assets
    debt_to_equity = Column(Numeric(14, 4))
    current_ratio = Column(Numeric(14, 4))
    pat = Column(Numeric(22, 2))                 # Profit After Tax (latest annual)

    company = relationship("Company", back_populates="ratios")

    __table_args__ = (
        UniqueConstraint("company_id", "date", name="uq_ratio_company_date"),
        Index("ix_ratios_date", "date"),
        Index("ix_ratios_company_date", "company_id", "date"),
    )
