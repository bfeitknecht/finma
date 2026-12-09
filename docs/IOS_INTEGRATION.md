# iPhone Integration and Widgets

## 1. Overview
This document describes how to monitor finances on your iPhone using Tailscale, widgets, and shortcuts.

## 2. Remote Connection
1. Install the Tailscale app on your iPhone.
2. Join your iPhone to your Tailscale network.
3. Configure Tailscale on iOS with on-demand connection.
4. Your iPhone reaches `https://finma.internal` on home WiFi and mobile cellular data.

## 3. iOS Scriptable Widget

Install the [Scriptable](https://scriptable.app) app from the iOS App Store. Create a new script named `FinmaWidget.js`.

```javascript
// Scriptable Widget for Finma
const API_URL = "https://finma.internal/api/v1/summary";
const API_TOKEN = "YOUR_TOKEN";

async function fetchSummary() {
  const req = new Request(API_URL);
  req.headers = {
    "Authorization": `Bearer ${API_TOKEN}`,
    "Accept": "application/json"
  };
  try {
    return await req.loadJSON();
  } catch (err) {
    return null;
  }
}

async function createWidget() {
  const data = await fetchSummary();
  const widget = new ListWidget();
  widget.backgroundColor = new Color("#1c1c1e");
  widget.setPadding(14, 14, 14, 14);

  if (!data) {
    const errText = widget.addText("Finma: Connect Tailscale");
    errText.textColor = Color.gray();
    errText.font = Font.mediumSystemFont(12);
    return widget;
  }

  const title = widget.addText("NET WORTH");
  title.textColor = new Color("#8e8e93");
  title.font = Font.semiboldSystemFont(10);
  widget.addSpacer(2);

  const netWorth = widget.addText(`CHF ${data.net_worth.toLocaleString("de-CH", { minimumFractionDigits: 2 })}`);
  netWorth.textColor = Color.white();
  netWorth.font = Font.boldSystemFont(18);
  widget.addSpacer(10);

  const row = widget.addStack();
  row.layoutHorizontally();

  const cashStack = row.addStack();
  cashStack.layoutVertically();
  const cashLabel = cashStack.addText("PostFinance");
  cashLabel.textColor = new Color("#8e8e93");
  cashLabel.font = Font.systemFont(10);
  const cashVal = cashStack.addText(`CHF ${Math.round(data.postfinance_cash).toLocaleString("de-CH")}`);
  cashVal.textColor = new Color("#30d158");
  cashVal.font = Font.mediumSystemFont(13);

  row.addSpacer(16);

  const invStack = row.addStack();
  invStack.layoutVertically();
  const invLabel = invStack.addText("Findependent");
  invLabel.textColor = new Color("#8e8e93");
  invLabel.font = Font.systemFont(10);
  const invVal = invStack.addText(`CHF ${Math.round(data.findependent_portfolio).toLocaleString("de-CH")}`);
  invVal.textColor = new Color("#0a84ff");
  invVal.font = Font.mediumSystemFont(13);

  widget.addSpacer(10);

  const spend = widget.addText(`Spend: CHF ${Math.round(data.month_spend).toLocaleString("de-CH")} / ${Math.round(data.month_budget).toLocaleString("de-CH")}`);
  spend.textColor = new Color("#ff9f0a");
  spend.font = Font.systemFont(11);

  return widget;
}

const widget = await createWidget();
if (config.runsInWidget) {
  Script.setWidget(widget);
} else {
  widget.presentMedium();
}
Script.complete();
```

## 4. Apple Shortcuts: Quick Expense Capture

Configure an Apple Shortcut named "Log Expense" on your iPhone:
1. Prompt for transaction amount in CHF.
2. Prompt for merchant name (Coop, Migros, SBB, Dining).
3. Optionally capture a photo of the paper receipt.
4. Send an HTTP POST request to `https://finma.internal/api/v1/transactions`:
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
5. Finma appends the entry to `ledger/inbox.beancount`.

## 5. Web App Installation (PWA)
1. Open Safari on your iPhone.
2. Navigate to `https://finma.internal`.
3. Tap the Share button.
4. Select "Add to Home Screen".
5. Safari opens the dashboard in standalone full-screen mode.
