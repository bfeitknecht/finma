# AGENTS.md

Read this before you change the repository.

## What this is

finma: a Beancount ledger, Fava, a FastAPI service, importers and a backtester. Python 3.14, uv, tools from `flake.nix`. See `README.md`.

## Rules

- This repository is **public**. Never commit real financial data: no statements, no real ledger, no account numbers, no balances. Test data is invented. `data/` and `.private/` are gitignored.
- Write to a ledger only through `finma.ledger.stage` (the API and `finma import --write` use it). Do not edit ledger files with string concatenation.
- Never weaken a check at a trust boundary: the bearer token, the `render` round trip, the account and currency patterns, the size limit on imports.
- Money is `Decimal`, never `float`. The backtester may use `float`: it does not touch the ledger.
- The trading code is research only. Do not add code that places orders or that holds broker credentials. A live connection needs a design that the owner approves first (`docs/trading.md`).
- An importer raises `ValueError` on input it does not understand. It never skips a booking without a word.

## Commands

| Task           | Command                                                         |
| -------------- | --------------------------------------------------------------- |
| All checks     | `just check` (CI runs the same)                                 |
| Tests only     | `just test`                                                     |
| Format         | `just fmt`                                                      |
| Run locally    | `just serve` (uses `data/`)                                     |
| Use the ledger | `uv run finma summary`, `uv run finma import ...` (JSON output) |

Run `just check` before every commit. Run `just release` only on request. Write commit messages and docs in ASD-STE100.

## Layout

```
src/finma/ledger.py        render, stage (inbox writes), summary
src/finma/api.py           FastAPI app; mounts Fava on every other path
src/finma/__main__.py      the `finma` command
src/finma/importers/       postfinance.py (camt.053, CSV), findependent.py
src/finma/trading/         Bar, Strategy, backtest
src/finma/strategies/      one module per strategy, class `Strategy`
example/                   example ledger (invented numbers), used by the tests
infra/                     manifests to copy into the infra repository
ios/                       Scriptable widget
```

## Add an importer

1. Add a module in `src/finma/importers/` that returns `list[Transaction]`, flag `!`.
2. Register it in `IMPORTERS` (`importers/__init__.py`) and in `ImportIn.kind` (`api.py`).
3. Test it with an invented sample in `tests/test_importers.py`, and stage it into the example ledger with no errors.

## Add a strategy

1. Add `src/finma/strategies/<name>.py` with a class `Strategy` and `on_bar(bar) -> float`.
2. Add a test in `tests/test_trading.py`.
3. Private strategies stay out of this repository: `finma backtest my.module bars.csv`.
