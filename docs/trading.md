# Trading strategies and backtests

finma can backtest strategies that you or an agent write. It is research only: no code here places orders or holds broker credentials.

## A strategy

A strategy is a module with a class `Strategy`. finma calls `on_bar(bar)` once per bar, in time order. The return value is the target exposure: `1` is all equity long, `0` flat, `-1` all equity short. Values outside this range are clamped.

```python
from finma.trading import Bar


class Strategy:
    def __init__(self, threshold: float = 0.01) -> None:
        self.threshold = threshold
        self.prev: float | None = None

    def on_bar(self, bar: Bar) -> float:
        change = 0.0 if self.prev is None else bar.close / self.prev - 1
        self.prev = bar.close
        return 1.0 if change > self.threshold else 0.0
```

- Public examples go in `src/finma/strategies/<name>.py`. Run: `finma backtest <name> bars.csv`.
- Private strategies stay out of this public repository. Run: `finma backtest my.package.module bars.csv` with the module on `PYTHONPATH`.
- Parameters: `-p key=value` (JSON values: `-p fast=10`).

## The simulation

- The target of bar `t` fills at the open of bar `t+1`. A strategy cannot trade on a price it has not seen.
- The gap between a close and the next open counts at the old position.
- `--cost-bps` (default 10): the cost per unit of exposure that changes, for fees and slippage. A small account pays more: a minimum fee of 1 USD on 1000 USD is 10 bps per side, before the spread.
- `--flat-overnight`: close at the last bar of each day. Use it for day trading. The strategy can open again the next day.
- Output: bars, trades, total return, maximum drawdown, exposure (the part of bars with a position), `hold_return` (buy and hold, no costs) and `next_target` (what the strategy wants at the next open).

## Bars

CSV with a header: `time,open,high,low,close,volume`. `time` is ISO 8601, strictly increasing. Intraday bars work: the date of `time` sets the day.

`finma bars DHT bars.csv --start 2023-05-01` saves daily bars from Yahoo Finance, adjusted for splits and dividends. The source is unofficial: check a price before you trade on it.

## Traps

- Overfitting: tune on one period, test on a later period that you did not look at.
- Survivorship: a list of today's stocks hides the ones that failed.
- Costs: day trading pays the spread many times. Test with realistic `--cost-bps`.
- One run is not proof. Compare with buy and hold on the same bars.

## Swiss tax

Private capital gains are tax-free (DBG Art. 16 Abs. 3). That is not true for a professional securities dealer: then gains are income, with AHV contributions. ESTV Kreisschreiben Nr. 36 (2012) gives five criteria. If all five apply, the tax office does not treat you as a dealer:

1. You hold the securities that you sell for at least 6 months.
2. The volume (all purchases plus all sales) per year is at most 5 times the securities and cash at the start of the year.
3. You do not need the gains to live: as a rule, gains are less than 50 % of net income.
4. The investments are not financed with debt, or their taxable income is larger than the interest.
5. Derivatives (especially options) only hedge your own positions.

Day trading breaks criterion 1. Selling puts for premium breaks criterion 5. If a criterion fails, the tax office looks at the full case. Ask a tax adviser before you trade like this with real money.

## Before any live trading

This needs a separate design that the owner approves. Minimum: a paper account first, a separate service with its own credentials, position and loss limits outside the strategy, a kill switch, every order in a log, and every fill booked to the ledger through the inbox.
