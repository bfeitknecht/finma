"""The HTTP service: the finma API under /api and Fava on every other path.

Run it with `finma serve`. The API needs the bearer token FINMA_API_TOKEN; with
no token set it refuses every API call. Fava has no login of its own: put it
behind the authentik forward auth (infra/README.md).
"""

import datetime as dt
import hmac
import os
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from a2wsgi import WSGIMiddleware
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fava.application import create_app as create_fava
from pydantic import BaseModel, Field

from finma import ledger
from finma.importers import IMPORTERS

ZONE = ZoneInfo("Europe/Zurich")
ACCOUNT = ledger.ACCOUNT.pattern
CURRENCY = ledger.CURRENCY.pattern


def today() -> dt.date:
    return dt.datetime.now(ZONE).date()


bearer = HTTPBearer(auto_error=False)


def authorize(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    token: str = request.app.state.token
    if not token:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "FINMA_API_TOKEN is not set")
    given = credentials.credentials if credentials else ""
    if not hmac.compare_digest(given.encode(), token.encode()):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "invalid or missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )


class TransactionIn(BaseModel):
    """One expense: `amount` goes from `source` to `account`."""

    date: dt.date | None = Field(None, description="Default: today in Europe/Zurich")
    payee: str = Field(min_length=1, max_length=200, examples=["Coop"])
    narration: str = Field("", max_length=200, examples=["Groceries"])
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=4, examples=["24.50"])
    currency: str = Field("CHF", pattern=f"^{CURRENCY}$")
    account: str = Field(pattern=f"^{ACCOUNT}$", examples=["Expenses:Groceries:Coop"])
    source: str = Field(pattern=f"^{ACCOUNT}$", examples=["Assets:CH:PostFinance:Giro"])


class ImportIn(BaseModel):
    kind: Literal["camt053", "postfinance-csv", "findependent"]
    content: str = Field(max_length=5_000_000, description="The file content as text")
    dry_run: bool = Field(False, description="Return the entries, write nothing")


class Staged(BaseModel):
    added: int
    skipped: int = Field(description="Entries already in the ledger (same ref)")
    text: str = Field(description="The Beancount text of the added entries")


class Summary(BaseModel):
    currency: str
    as_of: dt.date
    net_worth: float
    month_spend: float
    month_income: float
    balances: dict[str, float] = Field(description="Assets and liabilities per institution")
    unpriced: list[str] = Field(description="Commodities without a price; not in the totals")
    errors: int = Field(description="Ledger errors; Fava shows them")


api = APIRouter(prefix="/api/v1", dependencies=[Depends(authorize)])


@api.get("/summary")
def get_summary(request: Request) -> Summary:
    """Net worth and this month's flows, for the iPhone widget and bots."""
    return Summary.model_validate(ledger.summary(request.app.state.ledger, today()))


@api.post("/transactions", status_code=status.HTTP_201_CREATED)
def post_transaction(request: Request, body: TransactionIn) -> Staged:
    """Append one expense to the inbox (Apple Shortcuts, bots)."""
    tx = ledger.Transaction(
        date=body.date or today(),
        payee=body.payee,
        narration=body.narration,
        postings=(
            ledger.Posting(body.account, body.amount, body.currency),
            ledger.Posting(body.source, -body.amount, body.currency),
        ),
    )
    # Two equal purchases on one day are two entries: no dedupe.
    staged = ledger.stage(request.app.state.ledger, [tx], write=True, dedupe=False)
    return Staged(added=staged.added, skipped=staged.skipped, text=staged.text)


@api.post("/import")
def post_import(request: Request, body: ImportIn) -> Staged:
    """Parse a statement and append the new entries to the inbox."""
    try:
        txs = IMPORTERS[body.kind](body.content)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"{body.kind}: {e}") from None
    staged = ledger.stage(request.app.state.ledger, txs, write=not body.dry_run)
    return Staged(added=staged.added, skipped=staged.skipped, text=staged.text)


def create_app(path: Path | None = None, token: str | None = None) -> FastAPI:
    """Build the service. Defaults: FINMA_LEDGER and FINMA_API_TOKEN."""
    path = path or Path(os.environ.get("FINMA_LEDGER", ""))
    ledger.load(path)  # Fail at start, not at the first request.

    app = FastAPI(
        title="finma",
        version=version("finma"),
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.state.ledger = path
    app.state.token = token if token is not None else os.environ.get("FINMA_API_TOKEN", "")

    @app.exception_handler(ledger.LedgerError)
    def invalid(_: Request, e: Exception) -> JSONResponse:
        # For example an account that is not open: the input is wrong, not the server.
        return JSONResponse({"detail": str(e)}, status.HTTP_422_UNPROCESSABLE_CONTENT)

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(api)
    # Last: Fava gets every path that no route above matches.
    # The WSGI type hints of Flask, a2wsgi and Starlette disagree; the calls work.
    fava = WSGIMiddleware(create_fava([path]))  # ty: ignore[invalid-argument-type]
    app.mount("/", fava)  # ty: ignore[invalid-argument-type]
    return app
