"""Quantitative Options Screener (Benjamin / Theta Gang Style)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List


@dataclass
class OptionCandidate:
    ticker: str
    expiration: str
    dte: int
    strike: float
    bid: float
    ask: float
    premium: float
    annual_return_pct: float
    open_interest: int


def calculate_annualized_return(premium: float, strike: float, dte: int) -> float:
    """Calculate annualized return on collateral: (Premium / Strike) * (365 / DTE) * 100."""
    if strike <= 0 or dte <= 0:
        return 0.0
    return (premium / strike) * (365.0 / dte) * 100.0


def screen_simulated_puts(
    ticker: str,
    current_price: float,
    dte_targets: List[int] = [30, 45],
    strike_discounts: List[float] = [0.05, 0.08, 0.10],
) -> List[OptionCandidate]:
    """Generate simulated option candidates for testing and offline analysis."""
    candidates = []
    today = datetime.now()

    for dte in dte_targets:
        exp_date = (today + timedelta(days=dte)).strftime("%Y-%m-%d")
        for disc in strike_discounts:
            strike = round(current_price * (1.0 - disc), 2)
            # Estimate premium based on typical 25-delta put (~0.8% to 1.5% of strike for 30-45 dte)
            est_premium = round(strike * (0.012 * (dte / 30.0)), 2)
            bid = round(est_premium * 0.98, 2)
            ask = round(est_premium * 1.02, 2)
            mid = round((bid + ask) / 2.0, 2)
            annual_ret = round(calculate_annualized_return(mid, strike, dte), 2)

            candidates.append(
                OptionCandidate(
                    ticker=ticker,
                    expiration=exp_date,
                    dte=dte,
                    strike=strike,
                    bid=bid,
                    ask=ask,
                    premium=mid,
                    annual_return_pct=annual_ret,
                    open_interest=250,
                )
            )

    return candidates
