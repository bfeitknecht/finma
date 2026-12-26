"""Read the ledger, write new entries to the inbox, and summarize balances.

Every write goes through `render`. It quotes all strings, checks all account
names and currencies, and parses its own output again. Text from a bank file
or an API request can therefore never add a directive to the ledger.
"""

import fcntl
import hashlib
import os
import re
from collections import Counter
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from beancount import loader
from beancount.core import convert, data, prices
from beancount.core.inventory import Inventory
from beancount.parser import parser

INBOX = "inbox.beancount"
SKELETON = """option "title" "finma"
option "operating_currency" "CHF"

; Open accounts here or in files you include.
2020-01-01 open Assets:Cash CHF
2020-01-01 open Expenses:Uncategorized CHF
2020-01-01 open Equity:Opening-Balances

; The API and `finma import --write` append new entries here. Review them.
include "inbox.beancount"
"""

ACCOUNT = re.compile(r"(Assets|Liabilities|Equity|Income|Expenses)(:[A-Z0-9][A-Za-z0-9-]*)+")
CURRENCY = re.compile(r"[A-Z]([A-Z0-9'._-]{0,22}[A-Z0-9])?")
META_KEY = re.compile(r"[a-z][a-zA-Z0-9_-]*")
# A cost or price annotation, for example `{{701.12 CHF}}` or `{} @@ 701.12 CHF`.
ANNOTATION = re.compile(r"[{}@0-9A-Z .'_-]*")
CONTROL = re.compile(r"[\x00-\x1f\x7f]+")


class LedgerError(ValueError):
    """The ledger or a new entry is not valid."""


@dataclass(frozen=True)
class Posting:
    account: str
    units: Decimal | None = None  # None: Beancount fills in the balance.
    currency: str = ""
    annotation: str = ""


@dataclass(frozen=True)
class Transaction:
    date: date
    payee: str
    narration: str
    postings: tuple[Posting, ...]
    flag: str = "*"
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def accounts(self) -> set[str]:
        return {p.account for p in self.postings}


def clean(text: str, limit: int = 200) -> str:
    """Return `text` on one line, without control characters, at most `limit` long."""
    return " ".join(CONTROL.sub(" ", text).split())[:limit]


def quote(text: str) -> str:
    """Return `text` as one Beancount string literal."""
    return '"' + clean(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def render(tx: Transaction) -> str:
    """Return the entry as Beancount text. Raise LedgerError if it is not valid."""
    if tx.flag not in ("*", "!"):
        raise LedgerError(f"flag {tx.flag!r} is not * or !")
    lines = [f"{tx.date.isoformat()} {tx.flag} {quote(tx.payee)} {quote(tx.narration)}"]
    for key, value in tx.meta.items():
        if not META_KEY.fullmatch(key):
            raise LedgerError(f"metadata key {key!r} is not valid")
        lines.append(f"  {key}: {quote(value)}")
    for p in tx.postings:
        if not ACCOUNT.fullmatch(p.account):
            raise LedgerError(f"account {p.account!r} is not valid")
        if p.units is None:
            lines.append(f"  {p.account}")
            continue
        if not CURRENCY.fullmatch(p.currency):
            raise LedgerError(f"currency {p.currency!r} is not valid")
        if not p.units.is_finite():
            raise LedgerError(f"amount {p.units} is not a number")
        if not ANNOTATION.fullmatch(p.annotation):
            raise LedgerError(f"annotation {p.annotation!r} is not valid")
        line = f"  {p.account:<40} {p.units:>12f} {p.currency}"
        lines.append(f"{line} {p.annotation}" if p.annotation else line)
    text = "\n".join(lines) + "\n"

    # The final check: the text must parse to exactly this one transaction.
    entries, errors, _ = parser.parse_string(text)
    if errors or len(entries) != 1 or not isinstance(entries[0], data.Transaction):
        raise LedgerError(f"entry does not parse: {errors or entries}")
    parsed = entries[0]
    if (parsed.payee, parsed.narration, len(parsed.postings)) != (
        clean(tx.payee),
        clean(tx.narration),
        len(tx.postings),
    ):
        raise LedgerError("entry changed in the round trip")
    return text


def inbox_path(ledger: Path) -> Path:
    return ledger.parent / INBOX


def init(directory: Path) -> Path:
    """Write a new, empty ledger. Never overwrite a file."""
    directory.mkdir(parents=True, exist_ok=True)
    main = directory / "main.beancount"
    with main.open("x", encoding="utf-8") as f:
        f.write(SKELETON)
    inbox_path(main).touch()
    return main


def load(ledger: Path) -> tuple[list[data.Directive], list[Any], dict[str, Any]]:
    if not ledger.is_file():
        raise LedgerError(f"no ledger at {ledger}; run `finma init {ledger.parent}`")
    entries, errors, options = loader.load_file(ledger)
    included = {Path(p).resolve() for p in options["include"]}
    if inbox_path(ledger).resolve() not in included:
        raise LedgerError(f'{ledger} must contain: include "{INBOX}"')
    return entries, errors, options


@contextmanager
def _locked(directory: Path) -> Generator[None]:
    """Hold the ledger lock: the API and `finma import` can run at the same time."""
    fd = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _ref(tx: Transaction) -> str:
    """Return a stable ID for an entry without a bank reference."""
    # The first posting is the bank account. The category can change with the rules.
    bank = tx.postings[0]
    key = repr((tx.date, tx.payee, tx.narration, bank.account, bank.units, bank.currency))
    return "h:" + hashlib.sha256(key.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Staged:
    text: str
    added: int
    skipped: int


def stage(ledger: Path, txs: list[Transaction], *, write: bool, dedupe: bool = True) -> Staged:
    """Render new entries and append them to the inbox if `write` is true.

    With `dedupe`, every entry gets a `ref` (the bank reference, or a hash),
    and an entry whose `ref` is already in the ledger is skipped: you can
    import a statement twice. Equal refs in one call are different bookings:
    the second one gets the suffix `#2`. All accounts must be open: open new
    accounts first.
    """
    if not ledger.is_file():
        raise LedgerError(f"no ledger at {ledger}")
    with _locked(ledger.parent):
        return _stage(ledger, txs, write=write, dedupe=dedupe)


def _stage(ledger: Path, txs: list[Transaction], *, write: bool, dedupe: bool) -> Staged:
    entries, _, _ = load(ledger)
    open_accounts = {e.account for e in entries if isinstance(e, data.Open)}
    seen = {e.meta.get("ref") for e in entries if isinstance(e, data.Transaction)}

    counts: Counter[str] = Counter()
    texts: list[str] = []
    for tx in txs:
        if dedupe:
            ref = clean(tx.meta.get("ref") or _ref(tx))
            counts[ref] += 1
            if counts[ref] > 1:
                ref = f"{ref}#{counts[ref]}"
            if ref in seen:
                continue
            tx = replace(tx, meta={**tx.meta, "ref": ref})
        missing = tx.accounts - open_accounts
        if missing:
            raise LedgerError(f"accounts are not open: {', '.join(sorted(missing))}")
        texts.append(render(tx))

    text = "\n".join(texts)
    if write and texts:
        inbox = inbox_path(ledger)
        old = inbox.read_text(encoding="utf-8") if inbox.exists() else ""
        prefix = "" if not old or old.endswith("\n\n") else "\n" if old.endswith("\n") else "\n\n"
        # One write call in append mode: another writer cannot split the entries.
        with inbox.open("a", encoding="utf-8") as f:
            f.write(prefix + text)
    return Staged(text=text, added=len(texts), skipped=len(txs) - len(texts))


def _value(position: Any, currency: str, price_map: Any, on: date | None = None) -> Decimal | None:
    """Market value in `currency`; cost value if there is no price; None if neither."""
    amount = convert.convert_position(position, currency, price_map, on)
    if amount.currency != currency and position.cost is not None:
        amount = convert.convert_amount(convert.get_cost(position), currency, price_map, on)
    return amount.number if amount.currency == currency else None


def summary(ledger: Path, today: date) -> dict[str, Any]:
    """Return net worth, balances per institution and this month's flows."""
    entries, errors, options = load(ledger)
    currency = (options["operating_currency"] or ["CHF"])[0]
    price_map = prices.build_price_map(entries)
    month = today.replace(day=1)

    groups: dict[str, Inventory] = {}
    spend = income = Decimal(0)
    unpriced: set[str] = set()
    for entry in entries:
        if not isinstance(entry, data.Transaction) or entry.date > today:
            continue
        for posting in entry.postings:
            if posting.units is None:
                continue
            root = posting.account.split(":", 1)[0]
            if root in ("Assets", "Liabilities"):
                group = ":".join(posting.account.split(":")[:3])
                groups.setdefault(group, Inventory()).add_position(posting)
            elif entry.date >= month and root in ("Expenses", "Income"):
                value = _value(posting, currency, price_map, entry.date)
                if value is None:
                    unpriced.add(posting.units.currency)
                elif root == "Expenses":
                    spend += value
                else:
                    income -= value

    balances: dict[str, Decimal] = {}
    for group, inventory in groups.items():
        total = Decimal(0)
        for position in inventory:
            value = _value(position, currency, price_map, today)
            if value is None:
                unpriced.add(position.units.currency)
            else:
                total += value
        if total:
            balances[group] = total

    cent = Decimal("0.01")
    return {
        "currency": currency,
        "as_of": today.isoformat(),
        "net_worth": sum(balances.values(), Decimal(0)).quantize(cent),
        "month_spend": spend.quantize(cent),
        "month_income": income.quantize(cent),
        "balances": {k: v.quantize(cent) for k, v in sorted(balances.items())},
        "unpriced": sorted(unpriced),
        "errors": len(errors),
    }
