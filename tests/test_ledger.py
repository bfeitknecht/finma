from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from beancount.core import data
from beancount.parser import parser

from finma import ledger
from finma.ledger import LedgerError, Posting, Transaction


def expense(payee: str = "Coop", account: str = "Expenses:Groceries:Coop", **kw) -> Transaction:
    return Transaction(
        date=date(2026, 2, 1),
        payee=payee,
        narration=kw.pop("narration", "Groceries"),
        postings=(
            Posting(account, Decimal("12.30"), kw.pop("currency", "CHF")),
            Posting("Assets:CH:PostFinance:Giro", Decimal("-12.30"), "CHF"),
        ),
        **kw,
    )


def test_render_quotes_an_injection_attempt():
    evil = 'x" "y"\n2026-01-01 open Assets:Evil CHF\nplugin "os" ;\\'
    text = ledger.render(expense(payee=evil, narration=evil))
    entries, errors, _ = parser.parse_string(text)
    assert not errors
    assert len(entries) == 1
    assert isinstance(entries[0], data.Transaction)
    assert entries[0].payee == ledger.clean(evil)


@pytest.mark.parametrize(
    "bad",
    [
        {"account": "Expenses:groceries"},
        {"account": "Expenses:Coop\n2026-01-01 open Assets:X"},
        {"currency": "chf"},
        {"currency": "CHF\nplugin"},
        {"flag": "P"},
        {"meta": {"Bad Key": "x"}},
    ],
)
def test_render_rejects_invalid_fields(bad):
    with pytest.raises(LedgerError):
        ledger.render(expense(**bad))


def test_render_rejects_an_injected_annotation():
    tx = Transaction(
        date=date(2026, 2, 1),
        payee="p",
        narration="n",
        postings=(Posting("Assets:A", Decimal(1), "CHF", '{1 CHF} "x"'), Posting("Assets:B")),
    )
    with pytest.raises(LedgerError):
        ledger.render(tx)


def test_stage_writes_once_and_skips_duplicates(ledger_path: Path):
    first = ledger.stage(ledger_path, [expense(), expense()], write=True)
    assert (first.added, first.skipped) == (2, 0)  # the same purchase twice in one statement
    again = ledger.stage(ledger_path, [expense(), expense()], write=True)
    assert (again.added, again.skipped) == (0, 2)
    entries, errors, _ = ledger.load(ledger_path)
    assert not errors
    assert sum(1 for e in entries if isinstance(e, data.Transaction) and e.flag == "*") == 8


def test_stage_dry_run_writes_nothing(ledger_path: Path):
    inbox = ledger.inbox_path(ledger_path)
    before = inbox.read_text()
    assert ledger.stage(ledger_path, [expense()], write=False).added == 1
    assert inbox.read_text() == before


def test_stage_rejects_accounts_that_are_not_open(ledger_path: Path):
    with pytest.raises(LedgerError, match="Expenses:Nope"):
        ledger.stage(ledger_path, [expense(account="Expenses:Nope")], write=True)


def test_load_needs_the_inbox_include(ledger_path: Path):
    main = ledger_path.read_text().replace('include "inbox.beancount"', "")
    ledger_path.write_text(main)
    with pytest.raises(LedgerError, match="include"):
        ledger.load(ledger_path)


def test_init_writes_a_valid_ledger_and_never_overwrites(tmp_path: Path):
    main = ledger.init(tmp_path / "new")
    _, errors, _ = ledger.load(main)
    assert not errors
    with pytest.raises(FileExistsError):
        ledger.init(tmp_path / "new")


def test_summary_of_the_example(ledger_path: Path):
    s = ledger.summary(ledger_path, date(2026, 1, 31))
    assert s["balances"] == {
        "Assets:CH:Findependent": Decimal("8260.00"),  # 250 + 50 * 105 + 20 * 138
        "Assets:CH:IBKR": Decimal("2885.83"),  # 3279.35 USD * 0.88
        "Assets:CH:PostFinance": Decimal("4335.70"),
        "Liabilities:CH:IBKR": Decimal("-246.40"),  # the short put at cost, 280 USD
    }
    assert s["net_worth"] == Decimal("15235.13")
    assert s["month_spend"] == Decimal("164.87")  # 64.30 + 100 + 0.65 USD
    assert (s["unpriced"], s["errors"]) == ([], 0)


def test_summary_ignores_future_entries(ledger_path: Path):
    assert ledger.summary(ledger_path, date(2025, 12, 31))["net_worth"] == 0


def test_stage_keeps_different_bookings_with_the_same_ref(ledger_path: Path):
    txs = [expense(meta={"ref": "X"}), expense(payee="Migros", meta={"ref": "X"})]
    assert ledger.stage(ledger_path, txs, write=True).added == 2
    assert ledger.stage(ledger_path, txs, write=True).skipped == 2


def test_stage_ref_does_not_depend_on_the_category(ledger_path: Path):
    def tx(category: str) -> Transaction:
        bank = Posting("Assets:CH:PostFinance:Giro", Decimal("-5"), "CHF")
        return Transaction(date(2026, 2, 1), "p", "n", (bank, Posting(category, Decimal(5), "CHF")))

    assert ledger.stage(ledger_path, [tx("Expenses:Uncategorized")], write=True).added == 1
    assert ledger.stage(ledger_path, [tx("Expenses:Groceries:Coop")], write=True).skipped == 1


def test_summary_ignores_future_prices(ledger_path: Path):
    before = ledger.summary(ledger_path, date(2026, 1, 31))
    with (ledger_path.parent / "prices.beancount").open("a") as f:
        f.write("2026-06-01 price VWRL 999.00 CHF\n")
    assert ledger.summary(ledger_path, date(2026, 1, 31)) == before
