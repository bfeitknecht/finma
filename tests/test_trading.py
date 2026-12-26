import itertools
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from finma.__main__ import main
from finma.strategies import sma_cross
from finma.trading import Bar, backtest, load_strategy, parse_chart, save_bars

START = datetime(2026, 1, 5, 9, 0)


def bars(closes: list[float], step: timedelta = timedelta(days=1)) -> list[Bar]:
    """Bars that open at the previous close: no gaps."""
    opens = [closes[0], *closes[:-1]]
    return [
        Bar(START + i * step, o, max(o, c), min(o, c), c, 1000.0)
        for i, (o, c) in enumerate(zip(opens, closes, strict=True))
    ]


class Always:
    def __init__(self, target: float) -> None:
        self.target = target

    def on_bar(self, bar: Bar) -> float:
        return self.target


class Prophet:
    """Goes long on the bar before a rise, if it could see the future."""

    def __init__(self, data: list[Bar]) -> None:
        self.next = {a.time: b.close > a.close for a, b in itertools.pairwise(data)}

    def on_bar(self, bar: Bar) -> float:
        return 1.0 if self.next.get(bar.time) else 0.0


def test_long_fills_at_the_next_open():
    result = backtest(Always(1), bars([100, 110, 121]))
    # The signal of bar 0 fills at the open of bar 1 (100): 121 / 100.
    assert result.total_return == pytest.approx(0.21)
    assert result.trades == 1


def test_a_signal_cannot_use_the_bar_it_fills_on():
    data = bars([100, 110, 99])
    assert backtest(Prophet(data), data).total_return == pytest.approx(0.1)


def test_costs_and_clamping():
    result = backtest(Always(5), bars([100, 100]), cost_bps=10)
    assert result.total_return == pytest.approx(-0.001)


def test_drawdown():
    result = backtest(Always(1), bars([100, 100, 50, 100]))
    assert result.max_drawdown == pytest.approx(0.5)


def test_flat_overnight_avoids_the_gap():
    day = [
        Bar(START, 100, 100, 100, 100, 1),
        Bar(START + timedelta(hours=1), 100, 110, 100, 110, 1),
        Bar(START + timedelta(days=1), 50, 50, 50, 50, 1),  # gap down overnight
    ]
    assert backtest(Always(1), day).total_return == pytest.approx(-0.5)
    held = backtest(Always(1), day, flat_overnight=True)
    assert held.total_return == pytest.approx(0.1)


def test_bars_must_be_in_order():
    with pytest.raises(ValueError):
        backtest(Always(1), list(reversed(bars([1, 2]))))


def test_sma_cross():
    strategy = load_strategy("sma_cross", {"fast": 2, "slow": 3})
    assert isinstance(strategy, sma_cross.Strategy)
    signals = [strategy.on_bar(b) for b in bars([3, 2, 1, 2, 3])]
    assert signals == [0, 0, 0, 0, 1]
    with pytest.raises(ValueError):
        sma_cross.Strategy(fast=3, slow=3)


def test_cli_backtest(tmp_path: Path, capsys):
    csv = tmp_path / "bars.csv"
    rows = [
        f"{b.time.isoformat()},{b.open},{b.high},{b.low},{b.close},{b.volume}"
        for b in bars([100.0 + i % 7 for i in range(60)])
    ]
    csv.write_text("time,open,high,low,close,volume\n" + "\n".join(rows) + "\n")
    assert main(["backtest", "sma_cross", str(csv), "-p", "fast=3", "-p", "slow=8"]) == 0
    assert '"bars": 60' in capsys.readouterr().out


def test_nan_target_is_an_error():
    with pytest.raises(ValueError, match="NaN"):
        backtest(Always(float("nan")), bars([1, 2]))


def test_a_short_position_cannot_lose_more_than_everything():
    result = backtest(Always(-1), bars([100, 300, 100, 50]))
    assert result.total_return == -1
    assert result.max_drawdown == 1


def test_report_has_the_benchmark_and_the_next_target():
    report = backtest(Always(1), bars([100, 110, 121])).report()
    assert report["hold_return"] == pytest.approx(0.21)
    assert report["next_target"] == 1


def test_parse_chart_adjusts_and_skips_empty_days():
    quote = {k: [10.0, None] for k in ("open", "high", "low", "close", "volume")}
    indicators = {"quote": [quote], "adjclose": [{"adjclose": [5.0, None]}]}
    chart = {
        "chart": {"result": [{"timestamp": [1767623400, 1767709800], "indicators": indicators}]}
    }
    assert parse_chart(chart) == [Bar(datetime(2026, 1, 5), 5, 5, 5, 5, 10)]


def test_cli_reports_a_wrong_strategy_parameter(tmp_path: Path, capsys):
    csv = tmp_path / "bars.csv"
    save_bars(csv, bars([1, 2]))
    assert main(["backtest", "sma_cross", str(csv), "-p", "nope=1"]) == 1
    assert main(["backtest", "nope", str(csv)]) == 1
    assert "strategy nope" in capsys.readouterr().err
