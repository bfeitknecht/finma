"""Daily price quote updater using Yahoo Finance."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

# Ticker to commodity mapping
DEFAULT_TICKERS: Dict[str, str] = {
    "VWRL.SW": "VWRL",  # Vanguard FTSE All-World (SIX Swiss)
    "CHDVD.SW": "CHDVD",  # iShares Swiss Dividend (SIX Swiss)
    "SPY": "SPY",  # SPDR S&P 500 ETF (USD)
    "USDCHF=X": "USD",  # USD to CHF exchange rate
    "EURCHF=X": "EUR",  # EUR to CHF exchange rate
}


def format_price_directive(
    date_str: str,
    commodity: str,
    price: float,
    currency: str,
) -> str:
    """Format single Beancount price directive."""
    return f"{date_str} price {commodity} {price:.4f} {currency}"


def append_price_quotes(
    quotes: Dict[str, tuple[float, str]],
    prices_path: Path,
    date_str: Optional[str] = None,
) -> int:
    """Append closing price quotes to prices.beancount file."""
    if not date_str:
        date_str = datetime.now().strftime("%Y-%m-%d")

    lines = []
    for commodity, (price, currency) in quotes.items():
        lines.append(format_price_directive(date_str, commodity, price, currency))

    if lines:
        prices_path.parent.mkdir(parents=True, exist_ok=True)
        with open(prices_path, "a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(lines) + "\n")

    return len(lines)
