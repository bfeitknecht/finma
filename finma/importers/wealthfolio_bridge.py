"""Wealthfolio Bridge: Export Beancount ledger to Wealthfolio Activity CSV format."""

from __future__ import annotations

import csv
import io
from typing import Any, List


def export_activities_to_wealthfolio_csv(entries: List[Any]) -> str:
    """Convert parsed Beancount investment entries into Wealthfolio activity CSV format."""
    output = io.StringIO()
    writer = csv.writer(output)
    # Wealthfolio Activity columns
    writer.writerow(
        [
            "Date",
            "Type",
            "Symbol",
            "Quantity",
            "Unit Price",
            "Currency",
            "Fee",
            "Notes",
        ]
    )

    for entry in entries:
        # Check if entry is a Transaction
        if getattr(entry, "__class__", None) and entry.__class__.__name__ == "Transaction":
            date_str = str(entry.date)
            payee = entry.payee or ""
            narration = entry.narration or ""
            notes = f"{payee}: {narration}".strip(": ")

            fee = 0.0

            # Check for fees
            for posting in entry.postings:
                if "Expenses:Financial" in posting.account and posting.units:
                    fee += abs(float(posting.units.number))

            # Check for investment movements
            for posting in entry.postings:
                acc = posting.account
                if ("Assets:CH:Findependent:" in acc or "Assets:CH:IBKR:" in acc) and posting.units:
                    sym = posting.units.currency
                    if sym in ("CHF", "USD", "EUR"):
                        continue  # Cash leg, not security

                    qty = float(posting.units.number)
                    cost = posting.cost

                    if qty > 0:
                        act_type = "BUY"
                        unit_price = float(cost.number) if cost else 0.0
                        curr = cost.currency if cost else "CHF"
                    else:
                        act_type = "SELL"
                        price_obj = posting.price or cost
                        unit_price = float(price_obj.number) if price_obj else 0.0
                        curr = price_obj.currency if price_obj else "CHF"

                    writer.writerow(
                        [
                            date_str,
                            act_type,
                            sym,
                            abs(qty),
                            unit_price,
                            curr,
                            fee,
                            notes,
                        ]
                    )

    return output.getvalue()
