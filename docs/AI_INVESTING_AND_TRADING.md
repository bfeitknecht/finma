# Artificial Intelligence and Trading Integration

## 1. Overview
This document describes how artificial intelligence and algorithmic trading connect to Finma.

## 2. Core Rules
- The Beancount plain text ledger is the single source of truth.
- Analysis algorithms run automatically.
- Live trade orders require human approval on your iPhone before execution.
- Use your local cluster GPU node with Ollama when possible. Do not send private financial data to public cloud models.

## 3. Architecture Layers

```
+--------------------------------------------------------------+
| Layer 4: Order Execution and Risk Controls                   |
| - Safety limits: maximum trade size and maximum daily loss   |
| - Human approval: iPhone alert or Telegram prompt            |
| - Broker API: Interactive Brokers Client Portal API          |
+------------------------------^-------------------------------+
                               | Approved Orders
+------------------------------+-------------------------------+
| Layer 3: Strategy and Rebalancing Engine                     |
| - Allocation drift calculation                               |
| - Quantitative signals (Trend filters, valuation models)     |
| - Local LLM Copilot (Ollama on Razer Blade GPU)              |
+------------------------------^-------------------------------+
                               | Data Features
+------------------------------+-------------------------------+
| Layer 2: Market Data Feeds                                   |
| - Historical price series (Yahoo Finance, SIX Swiss)         |
| - Macro indicators (Interest rates, Swiss inflation)         |
+------------------------------^-------------------------------+
                               | Portfolio Data
+------------------------------+-------------------------------+
| Layer 1: Beancount Core Engine                               |
| - Account balances and asset lots                            |
| - Cost basis and realized gains                              |
+--------------------------------------------------------------+
```

## 4. Swiss Tax Rules
- Capital gains on private investments are tax-free in Switzerland (DBG Article 16 paragraph 3).
- Dividends and interest payments count as taxable income.
- The system checks safe-harbor limits:
  - Total trade volume must remain less than five times the initial portfolio value.
  - Capital gains must not be your primary income source.
  - Options must generate covered yield (Cash-Secured Puts and Covered Calls) or hedge existing positions.

## 5. Local LLM Assistant
When your cluster GPU node is active, Ollama provides:
- Portfolio drift analysis: Compares current asset weights to target weights.
- Spending questions: Queries historical expenses using natural language.
- Structured trade suggestions: Outputs proposed orders in JSON format for review.

## 6. Safety Guardrails
- Test all new strategies in paper trading mode first.
- Limit single active trades to five percent of total portfolio value.
- Halt trading if the daily loss exceeds two percent.
- Require an approval tap on your iPhone before sending orders to the broker.
