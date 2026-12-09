# Data Pipeline Specification

## 1. Overview
This document specifies how Finma ingests and records financial transactions from Swiss institutions.

## 2. Chart of Accounts
The system uses the five standard account categories: Assets, Liabilities, Equity, Income, and Expenses.

```beancount
option "operating_currency" "CHF"

; Liquid Assets
2020-01-01 open Assets:CH:PostFinance:Giro          CHF
2020-01-01 open Assets:CH:PostFinance:Savings       CHF
2020-01-01 open Assets:CH:Cash:Wallet               CHF

; Findependent Investment Assets
2020-01-01 open Assets:CH:Findependent:Cash         CHF
2020-01-01 open Assets:CH:Findependent:VWRL         VWRL
2020-01-01 open Assets:CH:Findependent:CHDVD        CHDVD

; Interactive Brokers Assets and Liabilities
2020-01-01 open Assets:CH:IBKR:Cash                 USD, CHF
2020-01-01 open Assets:CH:IBKR:SPY                  SPY
2020-01-01 open Liabilities:CH:IBKR:ShortOptions

; Income Accounts
2020-01-01 open Income:Salary                       CHF
2020-01-01 open Income:Investments:Dividends        CHF, USD
2020-01-01 open Income:Investments:Trading:OptionsPremiums USD

; Expense Accounts
2020-01-01 open Expenses:Groceries:Coop             CHF
2020-01-01 open Expenses:Groceries:Migros           CHF
2020-01-01 open Expenses:Dining:Restaurants         CHF
2020-01-01 open Expenses:Transport:SBB              CHF
2020-01-01 open Expenses:Shopping:Electronics       CHF
2020-01-01 open Expenses:Financial:BankFees         CHF
2020-01-01 open Expenses:Financial:BrokerFees       USD, CHF
2020-01-01 open Expenses:Financial:StampDuty        CHF
2020-01-01 open Expenses:Financial:ExchangeFees     CHF

; Equity Accounts
2020-01-01 open Equity:Opening-Balances             CHF
```

## 3. PostFinance Ingestion

### 3.1. File Types
PostFinance exports two file formats:
- CAMT.053 XML: Swiss Payment Standard ISO 20022 electronic bank statement.
- E-Finance CSV: Comma-separated value export of account movements.

### 3.2. Data Extraction
The importer extracts these fields from each record:
- Booking Date and Value Date
- Transaction Amount and Currency (`CHF`)
- Credit or Debit Indicator
- Counterparty Name and IBAN
- Remittance Information text
- Unique End-to-End Reference ID

### 3.3. Categorization Rules
The importer matches text patterns to assign expense accounts:

```python
CATEGORIZATION_RULES = [
    (r"(?i)\bcoop\b", "Expenses:Groceries:Coop"),
    (r"(?i)\bmigros\b", "Expenses:Groceries:Migros"),
    (r"(?i)\bsbb\b|\bcff\b|\bffs\b", "Expenses:Transport:SBB"),
    (r"(?i)\bdigitec\b|\bgalaxus\b", "Expenses:Shopping:Electronics"),
    (r"(?i)\bfindependent\b", "Assets:CH:Findependent:Cash"),
]
```

## 4. Findependent Ingestion

Findependent executes orders through Hypothekarbank Lenzburg.

### 4.1. PDF Extraction
The parser reads PDF order confirmation notes. The parser extracts:
- Order Type (`ETF-Kauf` or `ETF-Verkauf`)
- Security Name and ISIN
- Share Count and Share Price
- Exchange Fees (*Börsenabgaben*)
- Swiss Stamp Tax (*Stempelabgaben*)
- Total Debited or Credited Amount

### 4.2. Example Transaction Entry
```beancount
2026-10-12 * "Findependent" "ETF-Kauf: Vanguard FTSE All World (IE00B3RBWM25)"
  Assets:CH:Findependent:VWRL                  5 VWRL {108.40 CHF}
  Expenses:Financial:ExchangeFees              0.05 CHF
  Expenses:Financial:StampDuty                 0.81 CHF
  Assets:CH:Findependent:Cash               -542.86 CHF
```

## 5. Daily Price Feeds
- Run `bean-price` each day after European markets close.
- Fetch quotes from Yahoo Finance and SIX Swiss Exchange.
- Append new price lines to `ledger/prices.beancount`.
- Fava and Wealthfolio use these prices to calculate current net worth.
