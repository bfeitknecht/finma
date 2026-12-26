"""PostFinance statements: ISO 20022 camt.053 XML and the e-finance CSV export.

The parsers raise ValueError on data they do not understand. They never skip a
booking without a word: a lost booking is worse than a failed import.
"""

import csv
import io
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from finma.ledger import Posting, Transaction

ACCOUNT = "Assets:CH:PostFinance:Giro"
UNCATEGORIZED = "Expenses:Uncategorized"

# The first match wins. Edit the list to suit your ledger; the accounts must be open.
EXPENSE_RULES: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern, re.IGNORECASE), account)
    for pattern, account in (
        (r"\bcoop\b", "Expenses:Groceries:Coop"),
        (r"\bmigros\b", "Expenses:Groceries:Migros"),
        (r"\b(denner|aldi|lidl)\b", "Expenses:Groceries:Other"),
        (r"\b(sbb|cff|ffs)\b", "Expenses:Transport:SBB"),
        (r"\b(zvv|vbz)\b", "Expenses:Transport:ZVV"),
        (r"\b(digitec|galaxus|brack)\b", "Expenses:Shopping:Electronics"),
        (r"\b(swisscom|sunrise|salt|wingo)\b", "Expenses:Telecom:Mobile"),
        (r"\b(restaurant|cafe|bistro|starbucks)\b", "Expenses:Dining:Restaurants"),
        (r"\b(krankenkasse|swica|helsana|sanitas|css)\b", "Expenses:Healthcare:Krankenkasse"),
    )
)
# Money between your own accounts, in both directions: not an expense, not income.
TRANSFER_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\b(findependent|hypothekarbank lenzburg)\b", re.IGNORECASE),
        "Assets:CH:Findependent:Cash",
    ),
)
INCOME_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(lohn|gehalt|salär|salaire)", re.IGNORECASE), "Income:Salary"),
)


def categorize(text: str, *, credit: bool = False) -> str:
    """Return the offset account for a booking text."""
    for pattern, account in (*TRANSFER_RULES, *(INCOME_RULES if credit else EXPENSE_RULES)):
        if pattern.search(text):
            return account
    return "Income:Other" if credit else UNCATEGORIZED


def booking(
    on: date,
    amount: Decimal,
    currency: str,
    *,
    credit: bool,
    payee: str,
    text: str,
    ref: str | None,
    account: str,
) -> Transaction:
    """Return one booking as a transaction flagged `!` (review in the inbox)."""
    if amount <= 0:
        raise ValueError(f"{on}: amount {amount} is not positive")
    other = categorize(f"{payee} {text}", credit=credit)
    signed = amount if credit else -amount
    return Transaction(
        date=on,
        payee=payee or text,
        narration=text,
        flag="!",
        meta={"ref": ref} if ref else {},
        postings=(
            Posting(account, signed, currency),
            Posting(other, -signed, currency),
        ),
    )


def _text(element: ET.Element | None, path: str) -> str:
    found = None if element is None else element.find(path)
    return " ".join("".join(found.itertext()).split()) if found is not None else ""


def _decimal(text: str) -> Decimal:
    try:
        return Decimal(text.strip())
    except InvalidOperation:
        raise ValueError(f"not a number: {text!r}") from None


def _number(cell: str) -> Decimal | None:
    cell = cell.strip().strip('="').replace("'", "").replace("\u2019", "").replace(" ", "")
    return abs(_decimal(cell)) if cell else None


def _detail_amount(detail: ET.Element) -> ET.Element | None:
    amount = detail.find("{*}Amt")
    return detail.find("{*}AmtDtls/{*}TxAmt/{*}Amt") if amount is None else amount


def parse_camt053(xml: str | bytes, account: str = ACCOUNT) -> list[Transaction]:
    """Parse a camt.053 statement (any version). Only booked entries count."""
    root = ET.fromstring(xml)  # noqa: S314 (expat >= 2.4.1 limits entity expansion)
    txs: list[Transaction] = []
    for ntry in root.iterfind(".//{*}Ntry"):
        status = _text(ntry, "{*}Sts")
        if status and status != "BOOK":
            continue
        indicator = _text(ntry, "{*}CdtDbtInd")
        if indicator not in ("CRDT", "DBIT"):
            raise ValueError(f"entry without CdtDbtInd: {indicator!r}")
        credit = indicator == "CRDT"
        day = _text(ntry, "{*}BookgDt/{*}Dt") or _text(ntry, "{*}BookgDt/{*}DtTm")[:10]
        on = date.fromisoformat(day)
        party = "{*}RltdPties/{*}Dbtr" if credit else "{*}RltdPties/{*}Cdtr"

        details = ntry.findall("{*}NtryDtls/{*}TxDtls")
        total = ntry.find("{*}Amt")
        if total is None or not total.text:
            raise ValueError(f"{on}: entry without amount")
        # A batch entry holds one TxDtls per payment, each with its own amount.
        # Split it only if the parts give the total: a part can be in a foreign
        # currency, or a fee can be missing.
        parts = [_detail_amount(d) for d in details]
        split = (
            len(details) > 1
            and all(p is not None and p.get("Ccy") == total.get("Ccy") for p in parts)
            and sum(_decimal(p.text or "") for p in parts if p is not None) == _decimal(total.text)
        )
        pairs = zip(details, parts, strict=True) if split else [(next(iter(details), None), total)]
        for detail, part in pairs:
            amt = total if part is None else part
            # camt.053.001.04 has Cdtr/Nm, camt.053.001.08 has Cdtr/Pty/Nm.
            payee = _text(detail, f"{party}//{{*}}Nm")
            ustrd = [] if detail is None else detail.iterfind("{*}RmtInf/{*}Ustrd")
            text = " ".join(e.text or "" for e in ustrd).strip() or _text(ntry, "{*}AddtlNtryInf")
            # A batch shares the entry reference, so each payment needs its own.
            ref = _text(detail, "{*}Refs/{*}AcctSvcrRef")
            if not ref and not split:
                ref = _text(ntry, "{*}AcctSvcrRef")
            if not ref:
                e2e = _text(detail, "{*}Refs/{*}EndToEndId")
                # The payer sets this ID. A standing order can use it every month.
                ref = "" if e2e in ("", "NOTPROVIDED") else f"{e2e}/{on}/{amt.text}"
            txs.append(
                booking(
                    on,
                    _decimal(amt.text or ""),
                    amt.get("Ccy", "CHF"),
                    credit=credit,
                    payee=payee,
                    text=text or "PostFinance",
                    ref=ref or None,
                    account=account,
                )
            )
    return txs


def _date(cell: str) -> date:
    cell = cell.strip().strip('="')
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(cell, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"not a date: {cell!r}")


def _column(header: list[str], *names: str) -> int | None:
    return next((i for i, h in enumerate(header) if any(n in h for n in names)), None)


def parse_csv(text: str, account: str = ACCOUNT) -> list[Transaction]:
    """Parse the e-finance CSV export. Columns are found by their header names."""
    text = text.lstrip("\ufeff")
    first = next((line for line in text.splitlines() if line.strip()), "")
    rows = csv.reader(io.StringIO(text), delimiter=";" if ";" in first else ",")

    for row in rows:
        header = [c.strip().strip('="').lower() for c in row]
        # Metadata rows above the header ("Datum von:") do not match exactly.
        if header and header[0] in ("datum", "date", "buchungsdatum"):
            break
    else:
        raise ValueError("no header row with a Datum column")

    credit_col = _column(header, "gutschrift", "credit")
    debit_col = _column(header, "lastschrift", "debit")
    text_col = _column(header, "avisierungstext", "buchungsdetails", "buchungstext", "text")
    if credit_col is None or debit_col is None or text_col is None:
        raise ValueError(f"CSV line {rows.line_num}: header needs text, credit and debit: {header}")
    found = re.search(r"\bin ([a-z]{3})\b", " ".join(header))
    currency = found.group(1).upper() if found else "CHF"

    txs: list[Transaction] = []
    for row in rows:
        if len(row) < len(header) or not row[0].strip():
            continue  # the disclaimer below the bookings
        try:
            credit, debit = _number(row[credit_col]), _number(row[debit_col])
            if bool(credit) == bool(debit):
                raise ValueError("need exactly one of credit or debit")
            txs.append(
                booking(
                    _date(row[0]),
                    credit or debit or Decimal(0),
                    currency,
                    credit=bool(credit),
                    payee="",
                    text=row[text_col],
                    ref=None,
                    account=account,
                )
            )
        except ValueError as e:
            raise ValueError(f"CSV line {rows.line_num}: {e}") from None
    return txs
