# Architecture

## Principles

- All records are plain-text Beancount files. Git or a backup can restore every state.
- The data stays on private infrastructure. No service is on the public internet.
- Use the standard tools (Beancount, Fava). Write code only for the gaps: the phone API, Swiss importers, research.

## Overview

```
iPhone (tailnet)                 Pots / agents (devil)
  Scriptable widget  ─┐            bot, opencode  ─┐
  Shortcuts           ├─ HTTPS ─────────────────────┤
  Safari (Fava)      ─┘                             │
                                                    v
Traefik  finma.internal  (internal-allowlist; authentik for every path except /api)
  │
  v
Pod finma (one process, uvicorn :8000)
  /api/v1/*   FastAPI: bearer token, summary, transactions, import
  /healthz    probe
  /*          Fava (WSGI, mounted in the same app)
  │
  v
PVC finma-data: /data/ledger/main.beancount, inbox.beancount, years/ ...
k8up: daily restic backup to Garage
```

## Components

| Part          | File                    | Role                                                   |
| ------------- | ----------------------- | ------------------------------------------------------ |
| Ledger access | `src/finma/ledger.py`   | load, render with checks, stage to the inbox, summary  |
| HTTP service  | `src/finma/api.py`      | API, auth, Fava mount                                  |
| Command       | `src/finma/__main__.py` | `finma serve`, `init`, `summary`, `import`, `backtest` |
| Importers     | `src/finma/importers/`  | PostFinance camt.053 and CSV, Findependent             |
| Backtester    | `src/finma/trading/`    | strategy interface and simulation                      |

## Ledger layout

```
main.beancount        options and includes; must include "inbox.beancount"
inbox.beancount       new entries from the API and imports; review, then move
accounts.beancount    open directives
commodities.beancount
prices.beancount
years/YYYY/...
```

## Security

- Network: only the LAN, the tailnet and pods reach `finma.internal` (`internal-allowlist`). A Cilium policy lets only Traefik reach the pod.
- Fava has no login. authentik forward auth guards it.
- The API checks a bearer token (constant-time compare). No token set: the API refuses every call.
- The container runs as user 1000 with a read-only root file system. It writes only to `/data` and `/tmp`.
- Writes go to the inbox only, through checked rendering (README, "How writes stay safe").
