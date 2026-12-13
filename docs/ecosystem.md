# Ecosystem and Integration Guide

## 1. Overview
This document evaluates existing personal finance tools and external services.

## 2. Cross-Platform Dashboard Options

| Application | Supported Platforms | Ledger Engine | Options Support | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Fava** | Web (Docker, Mobile Browser) | Native Beancount | Full lot tracking | Standard web dashboard for Beancount. Shows balance sheets, income statements, and BQL queries. |
| **Wealthfolio** | macOS, Windows, Linux, iOS, Web | SQLite, CSV | Yes (Options, Greeks) | Open-source investment tracker. Has native desktop and mobile applications. |
| **Beancount.io** | iOS, Android, Web | Native Beancount | Yes (Agent skills) | Plain text workspace with an Expo iOS app and TanStack web dashboard. |
| **Paisa** | Web (Docker, Mobile Browser) | Ledger, Beancount | Generic assets | Web dashboard that reads Beancount files directly from disk without an external database. |

## 3. Recommended Approach
- Use **Beancount** for your master ledger in Git.
- Use **Fava** on `finma.internal` for web viewing.
- If you want native desktop and iPhone portfolio tracking, use **Wealthfolio**. Wealthfolio can import transaction activities through standard CSV or API.

## 4. External Creator Toolkits

### 4.1. Losing Loonies
Losing Loonies publishes Python finance repositories on GitHub and Patreon:
- **Intrinsic Value Monitor**: Discounted Cash Flow (DCF) and Graham valuation models.
- **Strategy Backtesters**: Validates MACD with 200-day trend filters and Sahm Rule macro indicators.
- Sponsoring Losing Loonies ($10 to $25 per month) gives repository access. These tools run as standard Python scripts with `uv`.

### 4.2. Benjamin Options Strategies
Benjamin produces videos on quantitative options mechanics:
- **The Wheel Strategy**: Sells Cash-Secured Puts, collects option premium, and sells Covered Calls if assigned.
- Uses Interactive Brokers for low option execution fees and FlexQuery API access.
