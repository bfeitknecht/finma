# System Architecture

## 1. Overview
Finma is a personal financial tracking system. The system runs on a private Kubernetes cluster. The system uses plain text accounting and web dashboards. The user is the only person who uses this system.

## 2. Design Rules
- Store all financial records in plain text Beancount files.
- Keep all financial data on your private infrastructure. Do not send data to public cloud services.
- Connect to Swiss financial institutions:
  - PostFinance: Read daily CAMT.053 XML and CSV statement files.
  - Findependent: Read transaction PDF files. Record ETF units, exchange fees, and Swiss stamp tax (*Stempelabgaben*).
- Support mobile devices through Tailscale VPN:
  - iOS Scriptable widgets for quick status.
  - Apple Shortcuts for quick transaction capture.
  - Responsive web dashboards.
- Record investments and options with double-entry accounting.
- Do not build custom tools when open-source tools already exist.

## 3. High-Level Diagram

```
+-------------------------------------------------------------+
| iPhone (Tailscale Mesh Network: 100.64.0.0/10)              |
| - iOS Scriptable Widget (Home Screen and Lock Screen)       |
| - Apple Shortcuts (Quick Transaction Entry)                 |
| - Wealthfolio iOS App and Fava Web Dashboard                |
+------------------------------+------------------------------+
                               | HTTPS
                               v
+-------------------------------------------------------------+
| Talos Linux Kubernetes Cluster (Raspberry Pi 5 / ARM64)     |
|                                                             |
| Ingress: Traefik Gateway API (10.10.20.128)                 |
| Route: finma.internal (internal CA, internal-allowlist)     |
|                                                             |
| Pod: Finma Core Service                                     |
| - Fava Web Interface (Port 5000)                            |
| - Finma API Service (FastAPI, Port 8000)                    |
| - Importer Pipeline (PostFinance, Findependent, IBKR)       |
| - bean-price Market Data Fetcher                            |
|                                                             |
| Storage: Local Path PVC                                     |
| - ledger/ (main.beancount, accounts, commodities, prices)   |
| - documents/ (PDF statements and receipts)                  |
|                                                             |
| External Integrations:                                      |
| - Git Sync to Forgejo (git.0xbf.ch)                         |
| - Scheduled Backups with k8up to Garage S3                  |
| - Local AI Service with Ollama (Razer Blade GPU Node)       |
+-------------------------------------------------------------+
```

## 4. System Components

### 4.1. Core Ledger (Beancount)
- Uses double-entry bookkeeping. Every transaction balances to zero.
- Primary currency is Swiss Francs (`CHF`).
- Tracks foreign currencies (`USD`, `EUR`) and securities (`VWRL`, `CHDVD`, `SPY`).
- File layout:
  - `ledger/main.beancount`: Master file that includes all other files.
  - `ledger/accounts.beancount`: Account declarations.
  - `ledger/commodities.beancount`: Currency and commodity rules.
  - `ledger/prices.beancount`: Historical price quotes.
  - `ledger/inbox.beancount`: Staging file for new entries.
  - `ledger/years/YYYY/`: Transaction records by year.

### 4.2. Web and Desktop Dashboards (Path B)
- **Fava**: Web interface for Beancount. Shows balance sheets, income statements, spending charts, and BQL queries.
- **Wealthfolio**: Application for desktop and iPhone. Shows portfolio performance, time-weighted returns, asset allocation, and options positions.

### 4.3. Data Ingestion Pipeline
- **PostFinance**: Reads CAMT.053 XML files and E-Finance CSV files. Categorizes expenses with regular expression rules.
- **Findependent**: Reads PDF statements from Hypothekarbank Lenzburg. Records ETF purchase prices, share counts, exchange fees, and Swiss stamp taxes.
- **Interactive Brokers (IBKR)**: Reads FlexQuery XML reports. Records stock trades, option trades, dividends, and cash movements.
- **Price Feeds**: Runs `bean-price` each day to fetch closing prices from Yahoo Finance and SIX Swiss Exchange.

### 4.4. Finma API Service (FastAPI)
The API service runs on port 8000 and provides:
- `GET /api/v1/summary`: Returns net worth, monthly spending, cash balance, and investment value.
- `POST /api/v1/transactions`: Appends new transactions to `ledger/inbox.beancount`.
- `POST /api/v1/import`: Ingests uploaded statement files.
- `GET /api/v1/portfolio/analytics`: Returns portfolio weights and drift metrics.

## 5. Security and Privacy
- The system does not accept public internet connections.
- Only the home LAN (`10.10.0.0/16`) and Tailscale network (`100.64.0.0/10`) can access `finma.internal`.
- Traefik terminates TLS with an internal wildcard certificate.
- k8up encrypts and saves backups to Garage S3 each night.
- A git-sync service pushes changes to Forgejo (`git.0xbf.ch`) for version history.
