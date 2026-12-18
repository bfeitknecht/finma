# Agents and Pots

Pots is the agent hub (design: omni `docs/pots.md`). Milestone 1 runs tasks from an inbox with opencode automations on `ai@devil` and reports to Discord `#pots`. ntfy is gone (2026-12-18). This page lists what finma gives an agent, and the limits.

## What an agent can use

| Surface         | For                                             | Access                                                      |
| --------------- | ----------------------------------------------- | ----------------------------------------------------------- |
| This repository | code tasks: importers, strategies, fixes        | a clone; `just check`; a branch `pots/<slug>`, never `main` |
| `finma` command | read a ledger, preview imports, backtests       | JSON on stdout; `--ledger` selects the file                 |
| HTTP API        | a bot that reads the summary or logs an expense | `https://finma.internal/api/v1`, bearer token               |

All write paths end in `inbox.beancount` with checked rendering. An agent cannot change `years/` or add a directive through the API. The owner reviews the inbox in Fava.

## Bot ideas (Pots software, later)

- Evening recap in `#pots`: `GET /api/v1/summary`, then spend this month and the largest balances.
- Alerts: cash below a limit, an expense above a limit, `errors` > 0 in the summary.
- Quick entry from chat: "14.50 Coop lunch" becomes `POST /api/v1/transactions`. The bot replies with the `text` of the new entry.
- Statement import: the owner drops a camt.053 file into the chat. The bot calls `POST /api/v1/import` with `dry_run: true`, shows the entries, and writes after "yes".

## Task ideas (opencode automations)

- Write a new importer from an invented sample (IBKR Flex Query, a credit card).
- Write or tune a strategy and report backtest results (`docs/trading.md`). Results only; no live trading.
- Keep the dependencies and the docs current.

## Limits

- Discord stores what a bot posts. Post totals and names only. Never post statements, account numbers or tokens.
- One token can read and write today. Before a bot gets a token, decide: one token per client, and a read-only scope for bots that only report.
- The real ledger is on the volume, not in git. An agent cannot propose ledger changes as a PR. If you want that, keep the ledger in a private repository on the knot (decision below).
- No agent gets broker credentials.

## Open decisions

1. Tokens: one per client with a read-only scope (recommended before the first bot); or one shared token.
2. Real ledger: volume only (now); or a private git repository on the knot that the pod clones and pushes (history, PR review for agents).
3. Inbox review by an agent: the agent proposes categories for `!` entries in a report (recommended); or it writes them.
