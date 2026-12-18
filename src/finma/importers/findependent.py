"""Findependent order confirmations (text copied from the PDF of Hypothekarbank Lenzburg)."""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

from finma.ledger import Posting, Transaction

BASE = "Assets:CH:Findependent"
GAINS = "Income:Investments:CapitalGains"
EXCHANGE_FEES = "Expenses:Financial:ExchangeFees"
STAMP_DUTY = "Expenses:Financial:StampDuty"

# ISIN to ledger commodity. An unknown ISIN is used as the commodity name.
COMMODITIES: dict[str, str] = {
    "IE00B3RBWM25": "VWRL",  # Vanguard FTSE All-World UCITS ETF
    "CH0237935637": "CHDVD",  # iShares Swiss Dividend ETF (CH)
    "IE00B53SZB19": "CNDX",  # iShares NASDAQ 100 UCITS ETF
    "IE00B4L5Y983": "IWDA",  # iShares Core MSCI World UCITS ETF
}

NUMBER = r"(-?[\d'\u2019]+(?:\.\d+)?)"
FIELDS = {
    "name": r"ETF-Name\s+([^\n]+)",
    "isin": r"ISIN\s+([A-Z]{2}[A-Z0-9]{9}\d)",
    "valuta": r"Valuta\s+(\d{1,2}\.\d{1,2}\.\d{4})",
    "shares": rf"Anzahl Anteile\s+{NUMBER}",
    "subtotal": rf"(?:Kaufpreis|Verkaufspreis)\s+CHF\s+CHF\s*{NUMBER}",
    "exchange_fees": rf"Börsenabgaben\s+CHF\s*{NUMBER}",
    "stamp_duty": rf"Stempelabgaben\s+CHF\s*{NUMBER}",
    "total": rf"(?:Verrechneter|Gutgeschriebener)\s+Betrag\s+CHF\s*{NUMBER}",
}
REQUIRED = ("isin", "valuta", "shares", "subtotal", "total")


def _decimal(text: str) -> Decimal:
    try:
        return abs(Decimal(text.replace("'", "").replace("\u2019", "")))
    except InvalidOperation:
        raise ValueError(f"not a number: {text!r}") from None


def parse(text: str) -> list[Transaction]:
    """Parse one or more confirmations. Raise ValueError if a field is missing."""
    parts = re.split(r"\b(ETF-Kauf|ETF-Verkauf)\b", text)
    txs: list[Transaction] = []
    for kind, body in zip(parts[1::2], parts[2::2], strict=True):
        found = {k: m.group(1).strip() for k, p in FIELDS.items() if (m := re.search(p, body))}
        missing = [k for k in REQUIRED if k not in found]
        if missing:
            raise ValueError(f"{kind}: fields not found: {', '.join(missing)}")

        commodity = COMMODITIES.get(found["isin"], found["isin"])
        shares = _decimal(found["shares"])
        subtotal = _decimal(found["subtotal"])
        exchange_fees = _decimal(found.get("exchange_fees", "0"))
        stamp_duty = _decimal(found.get("stamp_duty", "0"))
        total = _decimal(found["total"])
        fees = exchange_fees + stamp_duty
        buy = kind == "ETF-Kauf"
        if (subtotal + fees if buy else subtotal - fees) != total:
            raise ValueError(f"{kind} {found['isin']}: {subtotal} and fees {fees} != {total}")

        postings = [
            # Total cost on a buy; on a sale FIFO picks the lots and `@@` is the price.
            Posting(f"{BASE}:{commodity}", shares, commodity, f"{{{{{subtotal} CHF}}}}")
            if buy
            else Posting(f"{BASE}:{commodity}", -shares, commodity, f"{{}} @@ {subtotal} CHF"),
        ]
        if exchange_fees:
            postings.append(Posting(EXCHANGE_FEES, exchange_fees, "CHF"))
        if stamp_duty:
            postings.append(Posting(STAMP_DUTY, stamp_duty, "CHF"))
        postings.append(Posting(f"{BASE}:Cash", -total if buy else total, "CHF"))
        if not buy:
            postings.append(Posting(GAINS))

        txs.append(
            Transaction(
                date=datetime.strptime(found["valuta"], "%d.%m.%Y").date(),
                payee="Findependent",
                narration=f"{kind}: {found.get('name', commodity)}",
                flag="!",
                postings=tuple(postings),
            )
        )
    return txs
