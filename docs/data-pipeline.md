# Data Pipeline

## 1. Overview
This document specifies how Finma records transactions from Swiss institutions.

## 2. Chart of Accounts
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

; Brokerage Assets and Liabilities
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
2020-01-01 open Expenses:Uncategorized              CHF

; Equity Accounts
2020-01-01 open Equity:Opening-Balances             CHF, USD
```

## 3. PostFinance Ingestion

### 3.1. File Types
PostFinance exports two file formats:
- CAMT.053 XML: Swiss Payment Standard ISO 20022 electronic bank statement.
- E-Finance CSV: Export of account movements.

### 3.2. Automatic Categorization Rules
The parser matches merchant names with regular expressions:
- `Coop` -> `Expenses:Groceries:Coop`
- `Migros` -> `Expenses:Groceries:Migros`
- `SBB / CFF / FFS` -> `Expenses:Transport:SBB`
- `Digitec / Galaxus` -> `Expenses:Shopping:Electronics`
- `Findependent` -> `Assets:CH:Findependent:Cash`
- Unknown merchants -> `Expenses:Uncategorized`

## 4. Findependent Ingestion
Findependent executes orders through Hypothekarbank Lenzburg. The parser reads confirmation note text:
- Extracts order type (`ETF-Kauf` or `ETF-Verkauf`).
- Extracts share count, share price, and currency.
- Extracts exchange fees (*Börsenabgaben*) and Swiss stamp tax (*Stempelabgaben*).
- Formats entries with Beancount lot notation.
