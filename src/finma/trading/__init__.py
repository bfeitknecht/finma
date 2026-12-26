"""Backtest trading strategies on price bars. Research only: nothing here places orders.

A strategy is a class named `Strategy` in a module. finma calls `on_bar` once
per bar, in time order, and passes only the bars up to now. The return value
is the target exposure: 1 is all equity long, 0 is flat, -1 is all equity short.
The backtest fills the target at the open of the next bar, so a strategy cannot
trade on a price that it has not seen yet.
"""

import csv
import importlib
import itertools
import json
import math
import urllib.parse
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

FIELDS = ("open", "high", "low", "close", "volume")


@dataclass(frozen=True, slots=True)
class Bar:
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


class Strategy(Protocol):
    def on_bar(self, bar: Bar) -> float:
        """Return the target exposure after this bar closes, from -1 to 1."""
        ...


@dataclass(frozen=True)
class Result:
    trades: int
    total_return: float
    max_drawdown: float
    exposure: float  # the part of the bars with an open position
    hold_return: float  # buy at the second open, never sell, no costs
    target: float  # what the strategy wants at the next open
    equity: list[tuple[datetime, float]]

    def report(self) -> dict[str, Any]:
        return {
            "bars": len(self.equity),
            "trades": self.trades,
            "total_return": round(self.total_return, 6),
            "max_drawdown": round(self.max_drawdown, 6),
            "exposure": round(self.exposure, 4),
            "hold_return": round(self.hold_return, 6),
            "last_bar": self.equity[-1][0].isoformat() if self.equity else None,
            "next_target": self.target,
        }


def load_bars(path: Path) -> list[Bar]:
    """Read a CSV with the columns time,open,high,low,close,volume (ISO 8601 time)."""
    with path.open(newline="", encoding="utf-8") as f:
        rows = csv.DictReader(f)
        missing = {"time", *FIELDS} - set(rows.fieldnames or ())
        if missing:
            raise ValueError(f"{path}: columns not found: {', '.join(sorted(missing))}")
        return [
            Bar(datetime.fromisoformat(row["time"]), *(float(row[k]) for k in FIELDS))
            for row in rows
        ]


def fetch_bars(symbol: str, start: datetime) -> list[Bar]:
    """Get daily bars from Yahoo Finance, adjusted for splits and dividends.

    This is an unofficial source for research. Check a price before you trade on it.
    """
    query = {"period1": int(start.timestamp()), "period2": int(datetime.now(UTC).timestamp())}
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe='')}"
        f"?interval=1d&{urllib.parse.urlencode(query)}"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        return parse_chart(json.load(response))


def parse_chart(chart: dict[str, Any]) -> list[Bar]:
    """Return the bars of a Yahoo chart reply. Skip days without a price."""
    result = chart["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    adjusted = result["indicators"].get("adjclose", [{}])[0].get("adjclose") or quote["close"]
    columns = (result["timestamp"], *(quote[k] for k in FIELDS), adjusted)
    bars = []
    for stamp, open_, high, low, close, volume, adj in zip(*columns, strict=True):
        if None in (open_, high, low, close, adj):
            continue
        k = adj / close
        day = datetime.fromtimestamp(stamp, UTC).replace(hour=0, minute=0, second=0, tzinfo=None)
        bars.append(Bar(day, open_ * k, high * k, low * k, close * k, volume or 0))
    return bars


def save_bars(path: Path, bars: Sequence[Bar]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(("time", *FIELDS))
        writer.writerows((b.time.isoformat(), *(getattr(b, k) for k in FIELDS)) for b in bars)


def load_strategy(name: str, params: dict[str, Any]) -> Strategy:
    """Return `Strategy(**params)` from `finma.strategies.<name>`, or from module `name`."""
    try:
        module = importlib.import_module(name if "." in name else f"finma.strategies.{name}")
        return module.Strategy(**params)
    except (ImportError, AttributeError, TypeError) as e:
        raise ValueError(f"strategy {name}: {e}") from e


def backtest(
    strategy: Strategy,
    bars: Sequence[Bar],
    *,
    cost_bps: float = 0.0,
    flat_overnight: bool = False,
) -> Result:
    """Simulate the strategy on the bars.

    `cost_bps` is the cost per unit of exposure traded (fees and slippage), in
    basis points. With `flat_overnight`, the position closes at the last bar of
    each day (day trading). The strategy can open a new one the next day.
    """
    if any(b.time <= a.time for a, b in itertools.pairwise(bars)):
        raise ValueError("bars are not in strictly increasing time order")
    if any(not (0 < p < math.inf) for b in bars for p in (b.open, b.close)):
        raise ValueError("a price is not a positive number")
    cost = cost_bps / 10_000
    equity, peak, max_drawdown = 1.0, 1.0, 0.0
    position = target = 0.0
    trades = exposed = 0
    curve: list[tuple[datetime, float]] = []

    def trade(new: float) -> None:
        nonlocal equity, position, trades
        if new != position:
            equity *= 1 - abs(new - position) * cost
            position = new
            trades += 1

    for i, bar in enumerate(bars):
        if i:
            equity *= 1 + position * (bar.open / bars[i - 1].close - 1)  # the gap
            trade(target)  # at the open
            equity *= 1 + position * (bar.close / bar.open - 1)
            # A short position can lose more than everything. Then the account is empty.
            if equity <= 0:
                equity = position = 0.0
        exposed += position != 0
        target = float(strategy.on_bar(bar))
        if math.isnan(target):
            raise ValueError(f"{bar.time}: the strategy returned NaN")
        target = max(-1.0, min(1.0, target)) if equity else 0.0
        last_of_day = i + 1 == len(bars) or bars[i + 1].time.date() != bar.time.date()
        if flat_overnight and last_of_day:
            trade(0.0)  # at the close
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, 1 - equity / peak)
        curve.append((bar.time, equity))

    return Result(
        trades=trades,
        total_return=equity - 1,
        max_drawdown=max_drawdown,
        exposure=exposed / len(bars) if bars else 0.0,
        hold_return=bars[-1].close / bars[1].open - 1 if len(bars) > 1 else 0.0,
        target=target,
        equity=curve,
    )
