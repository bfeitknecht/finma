# finma

A personal finance ledger in plain text. finma is:

- a [Beancount](https://beancount.github.io/) ledger and the [Fava](https://beancount.github.io/fava/) web interface;
- an HTTP API for the iPhone (widget, Shortcuts) and for bots;
- importers for PostFinance (camt.053, CSV) and Findependent confirmations;
- a backtester for trading strategies (research only, it places no orders).

One process serves all of it on one port: the API under `/api`, Fava on every other path.

This repository is public. It holds code and an [example ledger](example/) with invented numbers. Your real ledger lives on the server volume (`/data/ledger`), or in `data/` (gitignored) on your machine.

## Develop

The tools come from the flake. Enter the directory with direnv, or run `nix develop`.

| Command                | What it does                                                                |
| ---------------------- | --------------------------------------------------------------------------- |
| `just serve`           | Fava and the API on 127.0.0.1:8080. First run copies `example/` to `data/`. |
| `just check`           | Everything CI runs: format check, lint (ruff, ty), tests, `bean-check`.     |
| `just fmt`             | Format every file (treefmt).                                                |
| `just build`           | Build the container image. `--run` also starts it with the example.         |
| `just release --patch` | Tag the next version (or `--minor`, `--major`). CI publishes the image.     |

## The finma command

Every command except `serve` prints JSON. The ledger comes from `--ledger` or `$FINMA_LEDGER`.

```sh
uv run finma init data/ledger                 # a new, empty ledger
uv run finma summary                          # net worth, balances, month flows
uv run finma import camt053 statement.xml     # show the new entries
uv run finma import camt053 statement.xml --write   # append them to the inbox
uv run finma bars DHT bars.csv                # daily prices from Yahoo Finance
uv run finma backtest sma_cross bars.csv -p fast=10 -p slow=30 --flat-overnight
```

## API

All `/api/v1` calls need `Authorization: Bearer $FINMA_API_TOKEN`. Without a token set, the API refuses every call. The schema is at `/api/docs`.

| Call                        | What it does                                                    |
| --------------------------- | --------------------------------------------------------------- |
| `GET /api/v1/summary`       | Net worth, balances per institution, this month's spend.        |
| `POST /api/v1/transactions` | Append one expense to the inbox.                                |
| `POST /api/v1/import`       | Parse a statement and append new entries. `dry_run` shows only. |
| `GET /healthz`              | Liveness. No token.                                             |

## How writes stay safe

- finma writes only to `inbox.beancount`, next to the main ledger. The main ledger must include it. You review the inbox in Fava and move entries to `years/`.
- Every entry is built from checked parts: account names and currencies must match the Beancount syntax. Text is quoted. Then finma parses its own output again. Text from a request or a bank file cannot add a directive.
- All accounts must be open. Imported entries get a `ref`, so a second import of the same statement adds nothing.
- Imported entries have the flag `!`: Fava shows them as "to review".

## Documentation

- [Architecture](docs/architecture.md)
- [Importers](docs/importers.md)
- [Phone: widget and Shortcuts](docs/mobile.md)
- [Deployment in the cluster](docs/infra.md)
- [Agents and Pots](docs/agents.md)
- [Trading strategies and backtests](docs/trading.md)
- [Options in Beancount, Swiss tax](docs/options.md)
- [Rules for coding agents](AGENTS.md)

## License

[MIT](LICENSE).
