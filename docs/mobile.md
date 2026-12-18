# Phone: widget and Shortcuts

The iPhone reaches `https://finma.internal` through Tailscale (on demand). The device must trust the internal CA.

## Widget (Scriptable)

1. Install [Scriptable](https://scriptable.app).
2. Make a new script `finma`. Paste `ios/FinmaWidget.js`.
3. Run the script once in the app. It asks for the API token and keeps it in the iOS Keychain.
4. Add a medium Scriptable widget to the Home Screen and select the script.

The widget shows net worth, the three largest balances and this month's spend. It shows the number of ledger errors if there are any.

## Shortcut: log an expense

1. Ask for the amount and the payee.
2. "Get contents of URL": `POST https://finma.internal/api/v1/transactions`, header `Authorization: Bearer <token>`, JSON body:

   ```json
   {
     "payee": "Coop",
     "narration": "Groceries",
     "amount": "24.50",
     "currency": "CHF",
     "account": "Expenses:Groceries:Coop",
     "source": "Assets:CH:PostFinance:Giro"
   }
   ```

3. `date` is optional (default: today, Europe/Zurich). Both accounts must be open.

A reply 201 has the new entry in `text`. A reply 422 names the problem, for example an account that is not open.

## Fava

Open `https://finma.internal` in Safari, sign in with authentik, then "Add to Home Screen".
