# Existing Tools and Ecosystem

## 1. Overview
This document evaluates existing open-source tools and community software. Use existing software when possible. Do not write custom software when standard tools are available.

## 2. Cross-Platform Applications

| Tool | Supported Systems | Ledger Engine | Options Support | Core Function |
| :--- | :--- | :--- | :--- | :--- |
| **Wealthfolio** (`wealthfolio/wealthfolio`) | macOS, Windows, Linux, iOS, Android, Web (Docker) | SQLite, CSV, API | Yes (Options, Greeks, Short Positions) | Open-source investment tracker. Tracks performance, rebalancing, and options. Has native desktop and mobile applications. |
| **Beancount.io** (`bex-co/beancount-io`) | iOS, Android, Web, Terminal | Native Beancount | Yes (Agent skills) | Plain text accounting workspace. Has an Expo iOS application and TanStack web dashboard. |
| **Fava** (`beancount/fava`) | Web (Docker, Mobile Browser) | Native Beancount | Full lot tracking | Standard web dashboard for Beancount. Shows balance sheets, income statements, and BQL queries. |
| **Paisa** (`ananthakumaran/paisa`) | Web (Docker, Mobile Browser) | Ledger, Beancount | Generic assets | Web dashboard that reads Beancount files directly from disk without an external database. |
| **Portfolio Performance** | macOS, Windows, Linux, Mobile Viewer | XML, JSON | Yes | Standard European desktop investment tracker. Has built-in parsers for Swiss PDF statements. |

## 3. Existing Importers and Libraries

### 3.1. beancount-tools-collection (PyPI)
A Python package maintained by the Swiss community. The package includes:
- **Interactive Brokers (IBKR)**: Reads FlexQuery XML files. Imports stock trades, option trades, dividends, and fees.
- **Viseca Credit Card**: Reads CSV statements. Maps Swiss stores (Coop, Migros, SBB).
- **Finpension and VIAC**: Reads Swiss Pillar 3a transaction statements.
- **Yuh**: Reads Swiss neobank account statements.

### 3.2. drnuke-bean
A Python repository containing:
- PostFinance Giro CSV importer.
- Zürcher Kantonalbank (ZKB) CAMT.053 XML statement importer.

### 3.3. rustledger/beancount-options
A Beancount plugin that validates option trades:
- Validates Options Clearing Corporation (OCC) symbols (`TICKER_YYMMDD_P/C_STRIKE`).
- Warns when an expired contract has open units in your accounts.
- Verifies option assignment calculations.

## 4. Community Creator Tools

### 4.1. Losing Loonies Toolkits
Losing Loonies publishes Python finance repositories on GitHub and Patreon:
- **Intrinsic Value Monitor**: Calculates Discounted Cash Flow (DCF) and Graham valuation numbers.
- **Best-MACD-Trading-Validation**: Tests MACD strategies with 200-day trend filters and stop-loss rules.
- **Recession-Investing-Experiment**: Compares dollar-cost averaging to Sahm Rule recession indicators.
- Sponsoring Losing Loonies ($10 to $25 per month) gives access to these Python codebases. Run these scripts directly in your Python environment.

### 4.2. Benjamin Options Strategies
Benjamin produces videos on quantitative trading and options mechanics:
- **The Wheel Strategy**: Sells Cash-Secured Puts on quality stocks, collects option premium, and sells Covered Calls if assigned.
- **Theta Decay**: Targets 30 to 45 days to expiration (DTE) with 0.20 to 0.30 Delta.
- **Interactive Brokers**: Uses IBKR for low execution fees and FlexQuery API data access.

## 5. Selected Architecture (Path B)
- Use **Beancount** for the master ledger in your private Git repository.
- Use **Fava** for web viewing and data queries.
- Use **Wealthfolio** for cross-platform desktop, iOS portfolio tracking, and options analytics.
- Use **beancount-tools-collection** and **drnuke-bean** for bank and broker data imports.
