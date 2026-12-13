# Mobile Integration Guide

## 1. Overview
This document describes how to monitor finances on your iPhone using Tailscale, widgets, and shortcuts.

## 2. Remote Connection
1. Install the Tailscale app on your iPhone.
2. Join your iPhone to your Tailscale network.
3. Configure Tailscale on iOS with on-demand connection.
4. Your iPhone reaches `https://finma.internal` on home WiFi and mobile cellular data.

## 3. iOS Scriptable Widget
1. Install the [Scriptable](https://scriptable.app) app from the iOS App Store.
2. Create a new script named `FinmaWidget.js`.
3. Paste the contents of `ios/FinmaWidget.js` into the script.
4. Set `API_TOKEN` to match your secret.
5. Add the widget to your iPhone Home Screen.

## 4. Apple Shortcuts: Quick Entry
Configure an Apple Shortcut named "Log Expense":
1. Prompt for amount in CHF.
2. Prompt for merchant name (Coop, Migros, SBB).
3. Send an HTTP POST request to `https://finma.internal/api/v1/transactions`:
   ```json
   {
     "date": "2026-11-11",
     "payee": "Coop",
     "narration": "Groceries",
     "amount": 24.50,
     "currency": "CHF",
     "category": "Expenses:Groceries:Coop",
     "source_account": "Assets:CH:PostFinance:Giro"
   }
   ```
4. Finma appends the entry to `ledger/inbox.beancount`.

## 5. Fava Web Application (PWA)
1. Open Safari on your iPhone.
2. Navigate to `https://finma.internal`.
3. Tap the Share button and select "Add to Home Screen".
4. Safari opens the dashboard in standalone full-screen mode.
