# Pi Durable Bots (pots) Integration

## 1. Overview
This document describes how to integrate Finma with Pi Durable Bots (pots).

## 2. Concept
Pi Durable Bots (pots) are long-running automation processes on your cluster. They execute background tasks, monitor data, and send alerts.

## 3. Integration Points

### 3.1. Instant Push Notifications via ntfy
Your cluster runs `ntfy` at `ntfy.internal`. A durable bot can monitor Finma balances and push alerts:
- Daily evening recap: "Today you spent 42.80 CHF at Coop. Month spend: 1,840 CHF."
- Low cash alert: Alert when `Assets:CH:PostFinance:Giro` falls below 1,000 CHF.
- Large transaction alert: Notification when an expense exceeds 200 CHF.

### 3.2. Chat-Based Quick Entry
A chat bot (Telegram, Matrix, or local CLI) running as a durable bot can accept text commands:
1. User sends message: `"14.50 Coop lunch"`.
2. The bot parses amount, merchant, and category.
3. The bot sends an HTTP request to `https://finma.internal/api/v1/transactions`:
   ```json
   {
     "date": "2026-11-11",
     "payee": "Coop",
     "narration": "lunch",
     "amount": 14.50,
     "currency": "CHF",
     "category": "Expenses:Groceries:Coop"
   }
   ```
4. Finma stages the transaction in `ledger/inbox.beancount`.
5. The bot sends a confirmation reply to the user.

### 3.3. Automated Statement Ingestion
A durable bot can watch a drop folder or email inbox for incoming statements:
- When a new CAMT.053 XML file arrives, the bot calls `POST /api/v1/import`.
- When a Findependent confirmation note arrives, the bot extracts the text and stages the order.
- The bot notifies the user through `ntfy` that new entries are ready for review in Fava.
