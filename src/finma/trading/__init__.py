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
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol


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
    equity: list[tuple[datetime, float]]

    def report(self) -> dict[str, Any]:
        return {
            "bars": len(self.equity),
            "trades": self.trades,
            "total_return": round(self.total_return, 6),
            "max_drawdown": round(self.max_drawdown, 6),
            "exposure": round(self.exposure, 4),
        }


def load_bars(path: Path) -> list[Bar]:
    """Read a CSV with the columns time,open,high,low,close,volume (ISO 8601 time)."""
    with path.open(newline="", encoding="utf-8") as f:
        bars = [
            Bar(
                time=datetime.fromisoformat(row["time"]),
                **{k: float(row[k]) for k in ("open", "high", "low", "close", "volume")},
            )
            for row in csv.DictReader(f)
        ]
    return bars


def load_strategy(name: str, params: dict[str, Any]) -> Strategy:
    """Return `Strategy(**params)` from `finma.strategies.<name>`, or from module `name`."""
    module = importlib.import_module(name if "." in name else f"finma.strategies.{name}")
    return module.Strategy(**params)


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
        exposed += position != 0
        target = max(-1.0, min(1.0, float(strategy.on_bar(bar))))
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
        equity=curve,
    )
