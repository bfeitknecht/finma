# Roadmap and Implementation Plan

## 1. Overview
This document defines the implementation steps for Finma. The plan follows Path B:
- Core ledger: Beancount in private Git repository.
- Web dashboard: Fava on `finma.internal`.
- Mobile and desktop analytics: Wealthfolio application.
- Banking importers: `beancount-tools-collection` and custom Swiss parsers.

## 2. Implementation Phases

| Phase | Milestone | Deliverables | Status |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Plain Text Ledger Core | Beancount directory structure, chart of accounts, and Dockerfile | Current |
| **Phase 2** | Swiss Bank Importers | PostFinance CAMT.053 XML and CSV parsers, Findependent PDF parser | Current |
| **Phase 3** | Options and IBKR Sync | Interactive Brokers FlexQuery importer, OCC symbols, and screener | Next |
| **Phase 4** | Mobile API and Widgets | FastAPI service, Scriptable widget, and Apple Shortcut endpoints | Next |
| **Phase 5** | Cluster Deployment | Talos Kubernetes manifests for `bfeitknecht/infra` | Next |

## 3. Phase 1: Plain Text Ledger Core
- Initialize Python project with `pyproject.toml`.
- Create `ledger/` directory layout:
  - `main.beancount`: Root file that includes all sub-ledgers.
  - `accounts.beancount`: Chart of accounts for PostFinance, Findependent, and IBKR.
  - `commodities.beancount`: Currency and asset declarations.
  - `prices.beancount`: Price feed history.
  - `inbox.beancount`: Staging ledger for mobile inputs.
- Validate ledger syntax with `bean-check`.

## 4. Phase 2: Ingestion Pipeline
- Implement PostFinance parser for CAMT.053 XML and CSV files.
- Implement Findependent PDF statement extractor for ETF orders and fees.
- Add merchant categorization rules for Coop, Migros, SBB, and Digitec.

## 5. Phase 3: Options and IBKR Sync
- Configure `beancount-tools-collection` for Interactive Brokers FlexQuery data.
- Add OCC option symbol templates for Cash-Secured Puts and Covered Calls.
- Implement option screening script using `yfinance`.

## 6. Phase 4: Mobile API and Widgets
- Create FastAPI service with `/api/v1/summary` and `/api/v1/transactions`.
- Provide `FinmaWidget.js` for Scriptable on iOS.

## 7. Phase 5: Cluster Deployment
- Create Kubernetes manifests in `deploy/k8s/` for inclusion in `bfeitknecht/infra`:
  - `kustomization.yaml`, `namespace.yaml`, `pvc.yaml`, `deployment.yaml`, `service.yaml`, `httproute.yaml`, `middleware.yaml`, `backup-schedule.yaml`.
- Build multi-arch container image (`linux/arm64` and `linux/amd64`).
