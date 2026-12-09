# Options Trading and Quantitative Algorithms

## 1. Overview
This document specifies how Finma records option trades and runs quantitative screening scripts.

## 2. Option Symbols in Beancount
Beancount records options using Options Clearing Corporation (OCC) symbols:
$$\text{ROOT} + \text{YYMMDD} + \text{P/C} + \text{STRIKE (8 digits)}$$

Examples:
- `AAPL261218P00200000`: Apple Put, expires 18 December 2026, strike 200.00 USD.
- `SPY261218C00550000`: SPY Call, expires 18 December 2026, strike 550.00 USD.

The plugin `rustledger/beancount-options` verifies option expirations and assignment entries.

## 3. Double-Entry Accounting for the Wheel Strategy

### 3.1. Sell a Cash-Secured Put (Open Position)
Sell 1 SPY Put contract at strike 550 USD for 3.50 USD premium:

```beancount
2026-11-15 * "Interactive Brokers" "STO 1 SPY Dec 18 2026 550 Put @ 3.50"
  Assets:CH:IBKR:Cash                         349.35 USD
  Expenses:Financial:BrokerFees                 0.65 USD
  Liabilities:CH:IBKR:ShortOptions               -1 SPY261218P00550000 {3.50 USD} @ 3.50 USD
```

### 3.2. Option Expires Out of the Money (Worthless)
The option expires without exercise. Close the liability and record trading income:

```beancount
2026-12-18 * "Interactive Brokers" "Option Expired Worthless: SPY261218P00550000"
  Liabilities:CH:IBKR:ShortOptions                1 SPY261218P00550000 {}
  Income:Investments:Trading:OptionsPremiums   -350.00 USD
```

### 3.3. Buy to Close Early
Close the position early at 1.00 USD to lock in profit:

```beancount
2026-12-05 * "Interactive Brokers" "BTC 1 SPY Dec 18 2026 550 Put @ 1.00"
  Liabilities:CH:IBKR:ShortOptions                1 SPY261218P00550000 {} @ 1.00 USD
  Expenses:Financial:BrokerFees                 0.65 USD
  Assets:CH:IBKR:Cash                        -100.65 USD
  Income:Investments:Trading:OptionsPremiums   -250.00 USD
```

### 3.4. Option Assignment
When assigned, your cash buys 100 shares of the underlying stock at the strike price:

```beancount
2026-12-18 * "Interactive Brokers" "Assignment: 100 SPY @ 550.00 USD"
  Liabilities:CH:IBKR:ShortOptions                1 SPY261218P00550000 {}
  Assets:CH:IBKR:SPY                            100 SPY {550.00 USD}
  Assets:CH:IBKR:Cash                        -55000.00 USD
  Income:Investments:Trading:OptionsPremiums   -350.00 USD
```

### 3.5. Sell a Covered Call
Sell a Call contract against the 100 shares at strike 570 USD for 4.00 USD premium:

```beancount
2026-12-21 * "Interactive Brokers" "STO 1 SPY Jan 22 2027 570 Call @ 4.00"
  Assets:CH:IBKR:Cash                         399.35 USD
  Expenses:Financial:BrokerFees                 0.65 USD
  Liabilities:CH:IBKR:ShortOptions               -1 SPY270122C00570000 {4.00 USD} @ 4.00 USD
```

## 4. Automated IBKR Sync
- Configure an Activity Flex Query in the Interactive Brokers Client Portal.
- Select Trades, Closed Lots, and Cash Transactions.
- Enable the Flex Web Service to get a Token and Query ID.
- Run `beancount-tools-collection` to import option transactions automatically.

## 5. Quantitative Screening Script
Use this Python script to find candidate Cash-Secured Puts with 30 to 45 days to expiration:

```python
import yfinance as yf
from datetime import datetime


def find_put_candidates(ticker_symbol: str, min_dte: int = 30, max_dte: int = 45):
    ticker = yf.Ticker(ticker_symbol)
    today = datetime.now()
    results = []

    for exp_str in ticker.options:
        exp_date = datetime.strptime(exp_str, "%Y-%m-%d")
        dte = (exp_date - today).days
        if min_dte <= dte <= max_dte:
            chain = ticker.option_chain(exp_str)
            current_price = ticker.fast_info["lastPrice"]
            otm_puts = chain.puts[chain.puts["strike"] < current_price * 0.95]

            for _, put in otm_puts.iterrows():
                strike = put["strike"]
                premium = (put["bid"] + put["ask"]) / 2
                annual_yield = (premium / strike) * (365 / dte) * 100
                if annual_yield > 12.0 and put["openInterest"] > 100:
                    results.append(
                        {
                            "ticker": ticker_symbol,
                            "expiration": exp_str,
                            "dte": dte,
                            "strike": strike,
                            "premium": round(premium, 2),
                            "annual_yield_pct": round(annual_yield, 2),
                        }
                    )
    return results
```
