from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from finma import ledger
from finma.importers import findependent, postfinance

CAMT_V08 = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">
 <BkToCstmrStmt><Stmt>
  <Ntry>
   <Amt Ccy="CHF">42.80</Amt><CdtDbtInd>DBIT</CdtDbtInd>
   <Sts><Cd>BOOK</Cd></Sts>
   <BookgDt><Dt>2026-01-15</Dt></BookgDt>
   <AcctSvcrRef>PF-1</AcctSvcrRef>
   <NtryDtls><TxDtls>
    <RltdPties><Cdtr><Pty><Nm>Coop Supermarkt</Nm></Pty></Cdtr></RltdPties>
    <RmtInf><Ustrd>Einkauf Zürich</Ustrd><Ustrd>Bahnhofbrücke</Ustrd></RmtInf>
   </TxDtls></NtryDtls>
  </Ntry>
  <Ntry>
   <Amt Ccy="CHF">5200.00</Amt><CdtDbtInd>CRDT</CdtDbtInd>
   <Sts><Cd>BOOK</Cd></Sts>
   <BookgDt><Dt>2026-01-25</Dt></BookgDt>
   <NtryDtls><TxDtls>
    <Refs><EndToEndId>NOTPROVIDED</EndToEndId></Refs>
    <RltdPties><Dbtr><Pty><Nm>ACME AG</Nm></Pty></Dbtr></RltdPties>
    <RmtInf><Ustrd>Lohn Januar</Ustrd></RmtInf>
   </TxDtls></NtryDtls>
  </Ntry>
  <Ntry>
   <Amt Ccy="CHF">9.00</Amt><CdtDbtInd>DBIT</CdtDbtInd>
   <Sts><Cd>PDNG</Cd></Sts>
   <BookgDt><Dt>2026-01-26</Dt></BookgDt>
  </Ntry>
 </Stmt></BkToCstmrStmt>
</Document>"""

CAMT_V04_BATCH = """<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.04">
 <BkToCstmrStmt><Stmt><Ntry>
  <Amt Ccy="CHF">30.00</Amt><CdtDbtInd>DBIT</CdtDbtInd><Sts>BOOK</Sts>
  <BookgDt><Dt>2026-01-20</Dt></BookgDt>
  <NtryDtls>
   <TxDtls><Refs><AcctSvcrRef>B-1</AcctSvcrRef></Refs>
    <AmtDtls><TxAmt><Amt Ccy="CHF">10.00</Amt></TxAmt></AmtDtls>
    <RltdPties><Cdtr><Nm>SBB CFF FFS</Nm></Cdtr></RltdPties></TxDtls>
   <TxDtls><Refs><AcctSvcrRef>B-2</AcctSvcrRef></Refs>
    <AmtDtls><TxAmt><Amt Ccy="CHF">20.00</Amt></TxAmt></AmtDtls>
    <RltdPties><Cdtr><Nm>Swisscom</Nm></Cdtr></RltdPties></TxDtls>
  </NtryDtls>
 </Ntry></Stmt></BkToCstmrStmt>
</Document>"""

# The layout of the e-finance export: metadata, header, bookings, disclaimer.
CSV = """﻿Datum von:;="2026-01-01"
Datum bis:;="2026-01-31"
Konto:;="CH0000000000000000000"

Datum;Bewegungstyp;Avisierungstext;Gutschrift in CHF;Lastschrift in CHF;Label;Kategorie
15.01.2026;Debit;KAUF/DIENSTLEISTUNG VOM 14.01.2026 COOP-1234 ZUERICH;;-42.80;;
25.01.2026;Gutschrift;GUTSCHRIFT LOHN ACME AG;5'200.00;;;

Disclaimer:
Der Dokumentinhalt wurde durch Filtereinstellungen generiert.
"""

CONFIRMATION = """Findependent AG
ETF-Kauf
Für deine Anlagelösung wurde folgende ETF-Transaktion getätigt:
ETF-Name Vanguard FTSE All World ETF
ISIN IE00B3RBWM25
Valuta 12.01.2026
Anzahl Anteile 7
Preis pro Anteil CHF 100.165
Kaufpreis CHF CHF 701.16
Börsenabgaben CHF 0.05
Stempelabgaben CHF 1.05
Verrechneter Betrag CHF 702.26
ETF-Verkauf
ETF-Name Vanguard FTSE All World ETF
ISIN IE00B3RBWM25
Valuta 20.01.2026
Anzahl Anteile 10
Preis pro Anteil CHF 110.00
Verkaufspreis CHF CHF 1'100.00
Börsenabgaben CHF -0.10
Stempelabgaben CHF -1.65
Gutgeschriebener Betrag CHF 1'098.25
"""


def amounts(tx: ledger.Transaction) -> list[tuple[str, Decimal | None]]:
    return [(p.account, p.units) for p in tx.postings]


def test_categorize():
    assert postfinance.categorize("COOP-5384 ZUERICH") == "Expenses:Groceries:Coop"
    assert postfinance.categorize("SBB CFF FFS MOBILE") == "Expenses:Transport:SBB"
    assert postfinance.categorize("RANDOM 123") == "Expenses:Uncategorized"
    assert postfinance.categorize("Lohn Januar", credit=True) == "Income:Salary"
    assert postfinance.categorize("Rückzahlung", credit=True) == "Income:Other"


def test_camt053_v08():
    debit, credit = postfinance.parse_camt053(CAMT_V08)  # the pending entry is skipped
    assert (debit.date, debit.payee, debit.flag) == (date(2026, 1, 15), "Coop Supermarkt", "!")
    assert debit.narration == "Einkauf Zürich Bahnhofbrücke"
    assert debit.meta == {"ref": "PF-1"}
    assert amounts(debit) == [
        ("Assets:CH:PostFinance:Giro", Decimal("-42.80")),
        ("Expenses:Groceries:Coop", Decimal("42.80")),
    ]
    assert credit.payee == "ACME AG"
    assert credit.meta == {}
    assert amounts(credit)[1] == ("Income:Salary", Decimal("-5200.00"))


def test_camt053_splits_a_batch():
    txs = postfinance.parse_camt053(CAMT_V04_BATCH)
    assert [(t.payee, t.postings[1].units, t.meta["ref"]) for t in txs] == [
        ("SBB CFF FFS", Decimal("10.00"), "B-1"),
        ("Swisscom", Decimal("20.00"), "B-2"),
    ]


def test_camt053_rejects_a_bad_amount():
    with pytest.raises(ValueError):
        postfinance.parse_camt053(CAMT_V08.replace("42.80", "4x"))


def test_csv():
    debit, credit = postfinance.parse_csv(CSV)
    assert debit.date == date(2026, 1, 15)
    assert amounts(debit)[1] == ("Expenses:Groceries:Coop", Decimal("42.80"))
    assert amounts(credit) == [
        ("Assets:CH:PostFinance:Giro", Decimal("5200.00")),
        ("Income:Salary", Decimal("-5200.00")),
    ]


def test_csv_rejects_a_bad_row():
    with pytest.raises(ValueError, match="CSV line 6"):
        postfinance.parse_csv(CSV.replace("15.01.2026", "15/01/2026"))
    with pytest.raises(ValueError, match="header"):
        postfinance.parse_csv("a;b\n1;2\n")


def test_findependent():
    buy, sell = findependent.parse(CONFIRMATION)
    assert buy.postings[0] == ledger.Posting(
        "Assets:CH:Findependent:VWRL", Decimal(7), "VWRL", "{{701.16 CHF}}"
    )
    assert amounts(buy)[1:] == [
        ("Expenses:Financial:ExchangeFees", Decimal("0.05")),
        ("Expenses:Financial:StampDuty", Decimal("1.05")),
        ("Assets:CH:Findependent:Cash", Decimal("-702.26")),
    ]
    assert sell.postings[0].annotation == "{} @@ 1100.00 CHF"
    assert amounts(sell)[-2:] == [
        ("Assets:CH:Findependent:Cash", Decimal("1098.25")),
        ("Income:Investments:CapitalGains", None),
    ]


def test_findependent_checks_the_total():
    with pytest.raises(ValueError, match=r"702\.27"):
        findependent.parse(CONFIRMATION.replace("702.26", "702.27"))


def test_all_imports_give_a_ledger_without_errors(ledger_path: Path):
    txs = [
        *postfinance.parse_camt053(CAMT_V08),
        *postfinance.parse_camt053(CAMT_V04_BATCH),
        *postfinance.parse_csv(CSV),
        *findependent.parse(CONFIRMATION),
    ]
    staged = ledger.stage(ledger_path, txs, write=True)
    assert (staged.added, staged.skipped) == (8, 0)
    _, errors, _ = ledger.load(ledger_path)
    assert errors == []


def test_a_transfer_is_not_income():
    assert postfinance.categorize("Findependent AG", credit=True) == "Assets:CH:Findependent:Cash"
    assert postfinance.categorize("Findependent AG") == "Assets:CH:Findependent:Cash"


def test_camt053_does_not_split_a_batch_that_misses_the_total():
    (tx,) = postfinance.parse_camt053(CAMT_V04_BATCH.replace(">20.00<", ">19.00<"))
    assert tx.postings[1].units == Decimal("30.00")


def test_camt053_standing_orders_with_one_end_to_end_id(ledger_path: Path):
    def month(day: str) -> str:
        return (
            "<Document><Ntry><Amt Ccy='CHF'>5.00</Amt><CdtDbtInd>DBIT</CdtDbtInd>"
            f"<BookgDt><Dt>{day}</Dt></BookgDt><NtryDtls><TxDtls><Refs>"
            "<EndToEndId>RENT</EndToEndId></Refs></TxDtls></NtryDtls></Ntry></Document>"
        )

    for day in ("2026-01-01", "2026-02-01"):
        txs = postfinance.parse_camt053(month(day))
        assert ledger.stage(ledger_path, txs, write=True).added == 1
