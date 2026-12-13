# Architecture

## 1. Overview
Finma is a personal financial tracking system. The system runs on your private Kubernetes cluster. The user is the only person who uses this system.

## 2. Design Principles
- Keep all records in plain text Beancount files.
- Store your financial data on private infrastructure only.
- Do not expose services to the public internet.
- Use existing tools where possible. Do not build custom tools when standard tools are available.
- Keep the core system minimal and clear.

## 3. High-Level Diagram

```
+-------------------------------------------------------------+
| iPhone (Tailscale Network: 100.64.0.0/10)                   |
| - iOS Scriptable Widget (Quick Status)                      |
| - Apple Shortcuts (Quick Transaction Entry)                 |
| - Fava Web Interface                                        |
+------------------------------+------------------------------+
                               | HTTPS
                               v
+-------------------------------------------------------------+
| Talos Linux Kubernetes Cluster (Raspberry Pi 5 / ARM64)     |
|                                                             |
| Ingress: Traefik Gateway API (10.10.20.128)                 |
| Route: finma.internal (internal CA, internal-allowlist)     |
|                                                             |
| Pod: Finma Service                                          |
| - Fava Web Interface (Port 5000)                            |
| - Finma Core API (FastAPI, Port 8000)                       |
|                                                             |
| Storage: Local Path PVC                                     |
| - ledger/ (main.beancount, accounts, commodities, prices)   |
| - documents/ (bank statements, receipts)                    |
|                                                             |
| Integrations:                                               |
| - Scheduled Backups with k8up to Garage S3                  |
| - Pi Durable Bots (pots) for automation and notifications   |
| - Git synchronization with Forgejo (git.0xbf.ch)            |
+-------------------------------------------------------------+
```

## 4. Components

### 4.1. Core Ledger (Beancount)
- Double-entry accounting format.
- Operating currency is Swiss Francs (`CHF`).
- Tracks cash accounts, investments, and liabilities.
- File layout:
  - `ledger/main.beancount`: Root file that includes all sub-ledgers.
  - `ledger/accounts.beancount`: Account declarations.
  - `ledger/commodities.beancount`: Currencies and commodities.
  - `ledger/prices.beancount`: Price history.
  - `ledger/inbox.beancount`: Staging ledger for new entries.
  - `ledger/years/YYYY/`: Records partitioned by year.

### 4.2. Web Dashboard (Fava)
- Displays balance sheets, income statements, and spending charts.
- Provides Bean Query Language (BQL) console for custom data queries.
- Runs inside the cluster on port 5000.

### 4.3. API Service (FastAPI)
- `GET /healthz`: Health check probe.
- `GET /api/v1/summary`: Financial summary for iPhone widgets.
- `POST /api/v1/transactions`: Appends transactions to `ledger/inbox.beancount`.
- `POST /api/v1/import`: Ingests CAMT.053 XML and CSV files.
- Optional Bearer token protection via `FINMA_API_TOKEN`.

## 5. Security and Privacy
- The system rejects connections from outside your network.
- Traefik middleware limits access to home LAN (`10.10.0.0/16`) and Tailscale (`100.64.0.0/10`).
- Traefik terminates TLS with your internal wildcard certificate.
- k8up encrypts and saves daily snapshots to Garage S3.
