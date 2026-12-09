"""Finma FastAPI Backend for Mobile Widgets, Apple Shortcuts, and Ingestion."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from beancount import loader
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from finma.importers.findependent import parse_findependent_text, to_beancount_order
from finma.importers.postfinance import parse_camt053, parse_csv, to_beancount_entry
from finma.importers.wealthfolio_bridge import export_activities_to_wealthfolio_csv

app = FastAPI(
    title="Finma Core API",
    description="Personal finance tracking and wealth API for Beancount & Wealthfolio",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

LEDGER_PATH = Path(os.environ.get("FINMA_LEDGER_PATH", "ledger/main.beancount"))
INBOX_PATH = Path(os.environ.get("FINMA_INBOX_PATH", "ledger/inbox.beancount"))
API_TOKEN = os.environ.get("FINMA_API_TOKEN")


def verify_token(authorization: Optional[str] = Header(None)) -> None:
    """Verify optional Bearer token if FINMA_API_TOKEN environment variable is set."""
    if not API_TOKEN:
        return
    expected = f"Bearer {API_TOKEN}"
    if not authorization or authorization.strip() != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API authorization token",
        )


class TransactionRequest(BaseModel):
    date: Optional[str] = Field(None, description="Date in YYYY-MM-DD format (defaults to today)")
    payee: str = Field(..., description="Payee / Merchant name (e.g. Coop, Migros)")
    narration: str = Field("", description="Transaction description or note")
    amount: float = Field(..., gt=0, description="Amount in specified currency")
    currency: str = Field("CHF", description="Currency code (e.g. CHF, USD)")
    category: str = Field("Expenses:Uncategorized", description="Target expense account")
    source_account: str = Field("Assets:CH:PostFinance:Giro", description="Source asset account")


class ImportRequest(BaseModel):
    file_type: str = Field(..., description="One of: camt053, postfinance_csv, findependent_text")
    content: str = Field(..., description="Raw text content of the statement or document")


@app.get("/healthz", status_code=status.HTTP_200_OK)
def health_check() -> Dict[str, str]:
    """Kubernetes liveness and readiness probe."""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.get("/api/v1/summary", dependencies=[Depends(verify_token)])
def get_financial_summary() -> Dict[str, Any]:
    """Return aggregated financial summary for iOS Scriptable widget and dashboards."""
    if not LEDGER_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ledger file not found at {LEDGER_PATH}",
        )

    entries, errors, options_map = loader.load_file(str(LEDGER_PATH))

    # Basic price map defaults
    price_map = {
        "CHF": 1.0,
        "USD": 0.88,
        "EUR": 0.935,
        "VWRL": 105.0,
        "CHDVD": 138.0,
        "SPY": 580.0 * 0.88,  # SPY in USD -> CHF
    }

    # Aggregate latest price directives from ledger
    for entry in entries:
        if getattr(entry, "__class__", None) and entry.__class__.__name__ == "Price":
            curr = entry.currency
            rate = float(entry.amount.number)
            target = entry.amount.currency
            if target == "CHF":
                price_map[curr] = rate

    net_worth = 0.0
    postfinance_cash = 0.0
    findependent_portfolio = 0.0
    ibkr_portfolio = 0.0
    month_spend = 0.0

    current_month_prefix = datetime.now().strftime("%Y-%m")

    for entry in entries:
        if getattr(entry, "__class__", None) and entry.__class__.__name__ == "Transaction":
            entry_date_str = str(entry.date)
            is_current_month = entry_date_str.startswith(current_month_prefix)

            for posting in entry.postings:
                acc = posting.account
                units = posting.units
                if not units:
                    continue

                num = float(units.number)
                curr = units.currency
                rate = price_map.get(curr, 1.0)
                val_chf = num * rate

                # Net worth: Assets minus Liabilities
                if acc.startswith("Assets:"):
                    net_worth += val_chf
                elif acc.startswith("Liabilities:"):
                    net_worth += val_chf  # Liabilities postings are usually negative

                # Specific account balances
                if acc.startswith("Assets:CH:PostFinance:Giro"):
                    postfinance_cash += val_chf
                elif acc.startswith("Assets:CH:Findependent:"):
                    findependent_portfolio += val_chf
                elif acc.startswith("Assets:CH:IBKR:"):
                    ibkr_portfolio += val_chf

                # Spending in current month
                if is_current_month and acc.startswith("Expenses:"):
                    month_spend += val_chf

    return {
        "net_worth": round(net_worth, 2),
        "currency": "CHF",
        "postfinance_cash": round(postfinance_cash, 2),
        "findependent_portfolio": round(findependent_portfolio, 2),
        "ibkr_portfolio": round(ibkr_portfolio, 2),
        "month_spend": round(month_spend, 2),
        "month_budget": 3000.0,
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


@app.post(
    "/api/v1/transactions",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_token)],
)
def record_transaction(req: TransactionRequest) -> Dict[str, Any]:
    """Append a new transaction directly to inbox.beancount from Apple Shortcuts."""
    tx_date = req.date or datetime.now().strftime("%Y-%m-%d")

    entry_text = (
        f'\n{tx_date} * "{req.payee}" "{req.narration}"\n'
        f"  {req.category:<40}  {req.amount:.2f} {req.currency}\n"
        f"  {req.source_account:<40} -{req.amount:.2f} {req.currency}\n"
    )

    INBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(INBOX_PATH, "a", encoding="utf-8") as f:
        f.write(entry_text)

    return {
        "status": "success",
        "message": f"Recorded {req.amount:.2f} {req.currency} for {req.payee} in inbox.",
    }


@app.post("/api/v1/import", dependencies=[Depends(verify_token)])
def import_statement(req: ImportRequest) -> Dict[str, Any]:
    """Parse and stage uploaded statement into inbox.beancount."""
    entries_generated = []

    if req.file_type == "camt053":
        txs = parse_camt053(req.content)
        for tx in txs:
            entries_generated.append(to_beancount_entry(tx))
    elif req.file_type == "postfinance_csv":
        txs = parse_csv(req.content)
        for tx in txs:
            entries_generated.append(to_beancount_entry(tx))
    elif req.file_type == "findependent_text":
        orders = parse_findependent_text(req.content)
        for order in orders:
            entries_generated.append(to_beancount_order(order))
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file_type: {req.file_type}",
        )

    if entries_generated:
        INBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(INBOX_PATH, "a", encoding="utf-8") as f:
            f.write("\n" + "\n\n".join(entries_generated) + "\n")

    return {
        "status": "success",
        "imported_count": len(entries_generated),
        "message": f"Successfully parsed and staged {len(entries_generated)} entries into inbox.",
    }


@app.get(
    "/api/v1/wealthfolio/export",
    response_class=PlainTextResponse,
    dependencies=[Depends(verify_token)],
)
def export_to_wealthfolio() -> str:
    """Export Beancount ledger activities in Wealthfolio CSV format."""
    if not LEDGER_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ledger file not found at {LEDGER_PATH}",
        )

    entries, errors, options_map = loader.load_file(str(LEDGER_PATH))
    return export_activities_to_wealthfolio_csv(entries)
