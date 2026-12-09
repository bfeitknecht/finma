"""Findependent Statement Parser (Hypothekarbank Lenzburg confirmation notes)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

# Known ISIN to Commodity mapping
ISIN_MAP: Dict[str, str] = {
    "IE00B3RBWM25": "VWRL",  # Vanguard FTSE All-World UCITS ETF
    "CH0130595124": "CHDVD",  # iShares Swiss Dividend ETF (CH)
    "IE00B53SZB19": "CNDX",  # iShares NASDAQ 100 ETF
    "IE00B4L5Y983": "IWDA",  # iShares Core MSCI World
}


@dataclass
class FindependentOrder:
    order_type: str  # "ETF-Kauf" or "ETF-Verkauf"
    etf_name: str
    isin: str
    commodity: str
    valuta_date: str
    shares: float
    price_per_share: float
    price_currency: str
    subtotal_chf: float
    exchange_fees_chf: float
    stamp_duty_chf: float
    total_chf: float


def parse_findependent_text(text: str) -> List[FindependentOrder]:
    """Parse raw text extracted from Findependent / Hypothekarbank Lenzburg confirmation notes."""
    orders: List[FindependentOrder] = []

    # Split into sections by ETF-Kauf / ETF-Verkauf
    sections = re.split(r"(ETF-Kauf|ETF-Verkauf)", text)
    if len(sections) < 3:
        return orders

    for i in range(1, len(sections), 2):
        order_type = sections[i].strip()
        body = sections[i + 1]

        etf_match = re.search(r"ETF-Name\s+([^\n]+)", body)
        isin_match = re.search(r"ISIN\s+([A-Z0-9]{12})", body)
        valuta_match = re.search(r"Valuta\s+(\d{1,2}\.\d{1,2}\.\d{4})", body)
        shares_match = re.search(r"Anzahl Anteile\s+([\d\.\,\']+)", body)
        price_match = re.search(r"Preis pro Anteil\s+(CHF|USD|EUR)?\s*([\d\.\,\']+)", body)
        subtotal_match = re.search(r"(?:Kaufpreis|Verkaufspreis)\s+CHF\s+CHF\s*([\d\.\,\']+)", body)
        exchange_fees_match = re.search(r"Börsenabgaben\s+CHF\s*([\d\.\,\'\-]+)", body)
        stamp_duty_match = re.search(r"Stempelabgaben\s+CHF\s*([\d\.\,\'\-]+)", body)
        total_pattern = r"(?:Verrechneter|Gutgeschriebener)\s+Betrag\s+CHF\s*([\d\.\,\']+)"
        total_match = re.search(total_pattern, body)

        if not (isin_match and valuta_match and shares_match and price_match and total_match):
            continue

        isin = isin_match.group(1).strip()
        commodity = ISIN_MAP.get(isin, isin)
        etf_name = etf_match.group(1).strip() if etf_match else commodity

        raw_valuta = valuta_match.group(1).strip()
        dt = datetime.strptime(raw_valuta, "%d.%m.%Y")
        valuta_date = dt.strftime("%Y-%m-%d")

        def _clean_float(val: Optional[str]) -> float:
            if not val:
                return 0.0
            return float(val.replace("'", "").replace(" ", "").replace(",", "."))

        shares = _clean_float(shares_match.group(1))
        price_curr = price_match.group(1) or "CHF"
        price = _clean_float(price_match.group(2))
        subtotal = _clean_float(subtotal_match.group(1)) if subtotal_match else (shares * price)
        raw_fee = exchange_fees_match.group(1) if exchange_fees_match else None
        exchange_fees = abs(_clean_float(raw_fee))
        raw_stamp = stamp_duty_match.group(1) if stamp_duty_match else None
        stamp_duty = abs(_clean_float(raw_stamp))
        total = _clean_float(total_match.group(1))

        orders.append(
            FindependentOrder(
                order_type=order_type,
                etf_name=etf_name,
                isin=isin,
                commodity=commodity,
                valuta_date=valuta_date,
                shares=shares,
                price_per_share=price,
                price_currency=price_curr,
                subtotal_chf=subtotal,
                exchange_fees_chf=exchange_fees,
                stamp_duty_chf=stamp_duty,
                total_chf=total,
            )
        )

    return orders


def to_beancount_order(order: FindependentOrder) -> str:
    """Format Findependent order as Beancount transaction."""
    header = f'{order.valuta_date} * "Findependent" "{order.order_type}: {order.etf_name}"'
    lines = [header]

    comm = order.commodity
    pr_curr = order.price_currency
    if order.order_type == "ETF-Kauf":
        lot_str = f"{{{order.price_per_share:.2f} {pr_curr}}}"
        lines.append(f"  Assets:CH:Findependent:{comm:<12} {order.shares:g} {comm} {lot_str}")
        if order.exchange_fees_chf > 0:
            lines.append(f"  Expenses:Financial:ExchangeFees  {order.exchange_fees_chf:.2f} CHF")
        if order.stamp_duty_chf > 0:
            lines.append(f"  Expenses:Financial:StampDuty     {order.stamp_duty_chf:.2f} CHF")
        lines.append(f"  Assets:CH:Findependent:Cash    -{order.total_chf:.2f} CHF")
    else:  # ETF-Verkauf
        price_str = f"{{}} @ {order.price_per_share:.2f} {pr_curr}"
        lines.append(f"  Assets:CH:Findependent:{comm:<12} -{order.shares:g} {comm} {price_str}")
        if order.exchange_fees_chf > 0:
            lines.append(f"  Expenses:Financial:ExchangeFees  {order.exchange_fees_chf:.2f} CHF")
        if order.stamp_duty_chf > 0:
            lines.append(f"  Expenses:Financial:StampDuty     {order.stamp_duty_chf:.2f} CHF")
        lines.append(f"  Assets:CH:Findependent:Cash     {order.total_chf:.2f} CHF")
        lines.append("  Income:Investments:CapitalGains")

    return "\n".join(lines)
