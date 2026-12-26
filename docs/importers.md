# Importers

An importer reads a statement and returns transactions with the flag `!`. `finma import` and `POST /api/v1/import` stage them into `inbox.beancount`. You review them in Fava.

| Kind              | Source                                  | Module                      |
| ----------------- | --------------------------------------- | --------------------------- |
| `camt053`         | PostFinance ISO 20022 camt.053 XML      | `importers/postfinance.py`  |
| `postfinance-csv` | PostFinance e-finance CSV export        | `importers/postfinance.py`  |
| `findependent`    | Findependent confirmation (PDF as text) | `importers/findependent.py` |

## Rules for all importers

- Input that the importer does not understand is an error (`ValueError`, HTTP 422). The importer never drops a booking silently.
- Amounts are `Decimal`. No rounding.
- Each entry gets a `ref`: the bank reference, or a hash of its fields. A second import of the same statement adds nothing. Two bookings with the same `ref` in one file are both kept (`#2`).
- Import one account in one format only. The same booking has a different `ref` in the CSV and in the camt.053 file.
- All accounts must be open. If an account is missing, the import stops and names it. Open it, then import again.

## PostFinance camt.053

- Reads every camt.053 version: it ignores the XML namespace. Counterparty names in version 04 (`Cdtr/Nm`) and version 08 (`Cdtr/Pty/Nm`).
- Only booked entries (`Sts` = `BOOK`). It skips pending entries.
- A batch entry with one `TxDtls` and an amount per payment becomes one transaction per payment, if the amounts give the total. Else it stays one transaction.
- `ref`: `AcctSvcrRef`, else `EndToEndId` with date and amount (a standing order uses the same ID each month), else a hash.
- Text: the `Ustrd` lines, else `AddtlNtryInf` (card payments have their text there).

## PostFinance CSV

- Finds the header row (first cell `Datum`) below the metadata rows. Finds the columns by name: text (`Avisierungstext`, `Buchungsdetails`, `Buchungstext`), credit (`Gutschrift`), debit (`Lastschrift`). The currency comes from the header (`in CHF`).
- Debit values can be negative. Each row needs exactly one of credit or debit.
- It skips the disclaimer rows at the end (fewer cells than the header).

## Categories

`TRANSFER_RULES` (own accounts, both directions), `EXPENSE_RULES` and `INCOME_RULES` in `postfinance.py` map booking text to accounts with regular expressions. The first match wins. No match: `Expenses:Uncategorized` or `Income:Other`. Edit the lists to suit your accounts.

## Findependent

Copy the text of the confirmation PDF. One text can hold more than one order (`ETF-Kauf`, `ETF-Verkauf`).

- Buy: `N VWRL {{subtotal CHF}}` (total cost), fees, cash.
- Sale: `-N VWRL {} @@ subtotal CHF`. FIFO picks the lots. The gain goes to `Income:Investments:CapitalGains`.
- The importer checks that subtotal and fees give the total. A difference is an error.
- `COMMODITIES` maps an ISIN to a commodity. An unknown ISIN becomes the commodity name; open its account first.
