# Options Trading Guide

## 1. Overview
This document specifies how to record option trades in Beancount and manage tax rules in Switzerland.

## 2. Option Symbols in Beancount
Beancount tracks options using Options Clearing Corporation (OCC) symbols:
$$\text{ROOT} + \text{YYMMDD} + \text{P/C} + \text{STRIKE (8 digits)}$$

Example:
- `SPY260220P00550000`: SPY Put, expires 20 February 2026, strike 550.00 USD.

## 3. Double-Entry Accounting for the Wheel Strategy

### 3.1. Sell a Cash-Secured Put (Open Position)
Sell 1 SPY Put contract at strike 550 USD for 2.80 USD premium (280 USD total):

```beancount
2026-01-15 * "Interactive Brokers" "STO 1 SPY Feb 20 2026 550 Put @ 2.80"
  Assets:CH:IBKR:Cash                          279.35 USD
  Expenses:Financial:BrokerFees                  0.65 USD
  Liabilities:CH:IBKR:ShortOptions                -1 SPY260220P00550000 {280.00 USD}
```

### 3.2. Option Expires Out of the Money (Worthless)
The option expires with zero value. Close the liability and record income:

```beancount
2026-02-20 * "Interactive Brokers" "Option Expired: SPY260220P00550000"
  Liabilities:CH:IBKR:ShortOptions                1 SPY260220P00550000 {}
  Income:Investments:Trading:OptionsPremiums   -280.00 USD
```

### 3.3. Option Assignment
If assigned, your cash buys 100 shares of stock at the strike price:

```beancount
2026-02-20 * "Interactive Brokers" "Assignment: 100 SPY @ 550.00 USD"
  Liabilities:CH:IBKR:ShortOptions                1 SPY260220P00550000 {}
  Assets:CH:IBKR:SPY                            100 SPY {550.00 USD}
  Assets:CH:IBKR:Cash                        -55000.00 USD
  Income:Investments:Trading:OptionsPremiums   -280.00 USD
```

## 4. Swiss Tax Rules
- Capital gains on private investments are tax-free in Switzerland (DBG Article 16 paragraph 3).
- Safe harbor criteria to avoid classification as a professional securities dealer:
  1. Transaction volume should remain moderate (total purchases < 5x initial portfolio assets).
  2. Capital gains must not be your main source of income.
  3. Use options for covered yield (Cash-Secured Puts, Covered Calls) or hedging, not high-frequency leveraged day-trading.
