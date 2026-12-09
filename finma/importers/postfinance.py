"""PostFinance Statement Importer (CAMT.053 XML and E-Finance CSV)."""

from __future__ import annotations

import csv
import io
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

# Swiss Merchant Categorization Rules
CATEGORIZATION_RULES = [
    (r"(?i)\bcoop\b", "Expenses:Groceries:Coop"),
    (r"(?i)\bmigros\b", "Expenses:Groceries:Migros"),
    (r"(?i)\bdenner\b|\baldi\b|\blidl\b", "Expenses:Groceries:Other"),
    (r"(?i)\bsbb\b|\bcff\b|\bffs\b", "Expenses:Transport:SBB"),
    (r"(?i)\bzvv\b|\bvbz\b", "Expenses:Transport:ZVV"),
    (r"(?i)\bdigitec\b|\bgalaxus\b|\bbrack\b", "Expenses:Shopping:Electronics"),
    (r"(?i)\bswisscom\b|\bsunrise\b|\bsalt\b|\bwingo\b", "Expenses:Telecom:Mobile"),
    (
        r"(?i)\brestaurant\b|\bcafe\b|\bcoffee\b|\bbar\b|\bbistro\b|\bstarbucks\b",
        "Expenses:Dining:Restaurants",
    ),
    (r"(?i)\bfindependent\b|\bhypothekarbank lenzburg\b", "Assets:CH:Findependent:Cash"),
    (r"(?i)\bkrankenkasse\b|\bswica\b|\bhelsana\b|\bsanitas\b", "Expenses:Healthcare:Krankenkasse"),
]


@dataclass
class PostFinanceTransaction:
    date: str
    amount: float
    currency: str
    is_credit: bool
    description: str
    counterparty: str
    reference_id: Optional[str] = None
    category: str = "Expenses:Uncategorized"


def categorize_transaction(description: str, counterparty: str = "") -> str:
    """Categorize a transaction based on description and counterparty."""
    combined = f"{description} {counterparty}"
    for pattern, account in CATEGORIZATION_RULES:
        if re.search(pattern, combined):
            return account
    return "Expenses:Uncategorized"


def _clean_tag(elem_tag: str) -> str:
    """Remove XML namespace from tag."""
    if "}" in elem_tag:
        return elem_tag.split("}", 1)[1]
    return elem_tag


def parse_camt053(xml_content: str) -> List[PostFinanceTransaction]:
    """Parse CAMT.053 ISO 20022 XML bank statement."""
    root = ET.fromstring(xml_content)
    transactions: List[PostFinanceTransaction] = []

    # Find all Ntry (entry) elements regardless of namespace
    for ntry in root.iter():
        if _clean_tag(ntry.tag) != "Ntry":
            continue

        amt_elem = None
        bookg_dt = None
        cdt_dbt = None
        remittance = ""
        counterparty = ""
        end_to_end_id = None

        for child in ntry:
            tag = _clean_tag(child.tag)
            if tag == "Amt":
                amt_elem = child
            elif tag == "CdtDbtInd":
                cdt_dbt = (child.text or "").strip()
            elif tag == "BookgDt":
                for dt_child in child:
                    if _clean_tag(dt_child.tag) == "Dt" and dt_child.text:
                        bookg_dt = dt_child.text.strip()
            elif tag == "NtryDtls":
                for tx_dtls in child.iter():
                    tx_tag = _clean_tag(tx_dtls.tag)
                    if tx_tag == "EndToEndId" and tx_dtls.text:
                        end_to_end_id = tx_dtls.text.strip()
                    elif tx_tag == "Ustrd" and tx_dtls.text:
                        remittance = tx_dtls.text.strip()
                    elif tx_tag in ("Cdtr", "Dbtr"):
                        for nm in tx_dtls:
                            if _clean_tag(nm.tag) == "Nm" and nm.text:
                                counterparty = nm.text.strip()

        if amt_elem is not None and bookg_dt:
            try:
                amt = float(amt_elem.text or "0.0")
            except ValueError:
                amt = 0.0

            currency = amt_elem.attrib.get("Ccy", "CHF")
            is_credit = cdt_dbt == "CRDT"
            desc = remittance or counterparty or "PostFinance Booking"
            category = categorize_transaction(desc, counterparty)

            transactions.append(
                PostFinanceTransaction(
                    date=bookg_dt,
                    amount=amt,
                    currency=currency,
                    is_credit=is_credit,
                    description=desc,
                    counterparty=counterparty,
                    reference_id=end_to_end_id,
                    category=category,
                )
            )

    return transactions


def parse_csv(csv_content: str) -> List[PostFinanceTransaction]:
    """Parse PostFinance E-Finance CSV export."""
    transactions: List[PostFinanceTransaction] = []
    # Try semicolon delimiter first (standard Swiss CSV), fallback to comma
    sample = csv_content[:1024]
    delimiter = ";" if ";" in sample else ","

    reader = csv.reader(io.StringIO(csv_content), delimiter=delimiter)
    headers = None

    for row in reader:
        if not row or not any(row):
            continue
        # Find header row
        if headers is None:
            lower_row = [c.lower().strip() for c in row]
            if any("datum" in c or "date" in c for c in lower_row):
                headers = lower_row
            continue

        # Columns: Datum, Buchungstext, Gutschrift, Lastschrift, Saldo
        date_str = row[0].strip()
        desc = row[1].strip() if len(row) > 1 else ""

        # Normalize date YYYY-MM-DD
        norm_date = date_str
        for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
            try:
                dt = datetime.strptime(date_str, fmt)
                norm_date = dt.strftime("%Y-%m-%d")
                break
            except ValueError:
                pass

        # Parse credit / debit
        credit_val = 0.0
        debit_val = 0.0
        if len(row) > 2 and row[2].strip():
            try:
                credit_val = float(row[2].replace("'", "").replace(" ", "").replace(",", "."))
            except ValueError:
                credit_val = 0.0
        if len(row) > 3 and row[3].strip():
            try:
                debit_val = float(row[3].replace("'", "").replace(" ", "").replace(",", "."))
            except ValueError:
                debit_val = 0.0

        is_credit = credit_val > 0
        amt = credit_val if is_credit else debit_val
        if amt <= 0.0:
            continue

        category = categorize_transaction(desc)
        transactions.append(
            PostFinanceTransaction(
                date=norm_date,
                amount=amt,
                currency="CHF",
                is_credit=is_credit,
                description=desc,
                counterparty="",
                category=category,
            )
        )

    return transactions


def to_beancount_entry(
    tx: PostFinanceTransaction, account: str = "Assets:CH:PostFinance:Giro"
) -> str:
    """Format transaction as Beancount entry."""
    lines = []
    lines.append(f'{tx.date} * "{tx.counterparty or tx.description}" "{tx.description}"')
    if tx.reference_id:
        lines.append(f'  meta_ref: "{tx.reference_id}"')

    if tx.is_credit:
        # Incoming funds
        lines.append(f"  {account}                          {tx.amount:.2f} {tx.currency}")
        desc_lower = tx.description.lower()
        is_salary = "lohn" in desc_lower or "gehalt" in desc_lower
        offset_account = "Income:Salary" if is_salary else "Income:Other"
        lines.append(f"  {offset_account}                         -{tx.amount:.2f} {tx.currency}")
    else:
        # Outgoing expenses
        lines.append(f"  {tx.category:<40}  {tx.amount:.2f} {tx.currency}")
        lines.append(f"  {account:<40} -{tx.amount:.2f} {tx.currency}")

    return "\n".join(lines)
