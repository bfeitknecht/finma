"""Unit tests for Finma importers, Wealthfolio bridge, and API endpoints."""

from fastapi.testclient import TestClient

from finma.api import app
from finma.importers.findependent import parse_findependent_text, to_beancount_order
from finma.importers.postfinance import (
    categorize_transaction,
    parse_camt053,
    parse_csv,
    to_beancount_entry,
)
from finma.quant.options_screener import calculate_annualized_return, screen_simulated_puts

client = TestClient(app)


def test_healthz():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_categorization():
    assert categorize_transaction("COOP-5384 ZUERICH BAHNHOF") == "Expenses:Groceries:Coop"
    assert categorize_transaction("MIGROS ZUERICH OERLIKON") == "Expenses:Groceries:Migros"
    assert categorize_transaction("SBB CFF FFS MOBILE TICKET") == "Expenses:Transport:SBB"
    assert categorize_transaction("DIGITEC GALAXUS AG ZUERICH") == "Expenses:Shopping:Electronics"
    assert categorize_transaction("FINDEPENDENT AG EINZAHLUNG") == "Assets:CH:Findependent:Cash"
    assert categorize_transaction("RANDOM MERCHANT 123") == "Expenses:Uncategorized"


def test_parse_camt053_xml():
    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">
  <BkToCstmrStmt>
    <Stmt>
      <Ntry>
        <Amt Ccy="CHF">42.80</Amt>
        <CdtDbtInd>DBIT</CdtDbtInd>
        <BookgDt>
          <Dt>2026-10-15</Dt>
        </BookgDt>
        <NtryDtls>
          <TxDtls>
            <Refs>
              <EndToEndId>PF-20261015-001</EndToEndId>
            </Refs>
            <RltdPties>
              <Cdtr>
                <Nm>Coop Supermarkt</Nm>
              </Cdtr>
            </RltdPties>
            <RmtInf>
              <Ustrd>Einkauf Zürich Bahnhofbrücke</Ustrd>
            </RmtInf>
          </TxDtls>
        </NtryDtls>
      </Ntry>
    </Stmt>
  </BkToCstmrStmt>
</Document>"""
    txs = parse_camt053(sample_xml)
    assert len(txs) == 1
    tx = txs[0]
    assert tx.date == "2026-10-15"
    assert tx.amount == 42.80
    assert tx.currency == "CHF"
    assert not tx.is_credit
    assert tx.category == "Expenses:Groceries:Coop"

    bean_str = to_beancount_entry(tx)
    assert "Expenses:Groceries:Coop" in bean_str
    assert "42.80 CHF" in bean_str


def test_parse_postfinance_csv():
    sample_csv = """Datum;Buchungstext;Gutschrift in CHF;Lastschrift in CHF;Saldo in CHF
15.10.2026;Coop Supermarkt;;42.80;4457.20
16.10.2026;Lohnzahlung Arbeitgeber;4500.00;;8957.20
"""
    txs = parse_csv(sample_csv)
    assert len(txs) == 2

    # Expense
    assert txs[0].date == "2026-10-15"
    assert txs[0].amount == 42.80
    assert not txs[0].is_credit
    assert txs[0].category == "Expenses:Groceries:Coop"

    # Income
    assert txs[1].date == "2026-10-16"
    assert txs[1].amount == 4500.00
    assert txs[1].is_credit


def test_parse_findependent_text():
    sample_text = """Findependent AG
Bannhaldenweg 11
5600 Lenzburg
ETF-Kauf
Für deine Anlagelösung wurde folgende ETF-Transaktion getätigt:
ETF-Name Vanguard FTSE All World ETF
ISIN IE00B3RBWM25
Valuta 12.12.2023
Anzahl Anteile 7
Preis pro Anteil CHF 100.160
Kaufpreis CHF CHF 701.12
Börsenabgaben CHF 0.05
Stempelabgaben CHF 1.05
Verrechneter Betrag CHF 702.22
"""
    orders = parse_findependent_text(sample_text)
    assert len(orders) == 1
    order = orders[0]
    assert order.order_type == "ETF-Kauf"
    assert order.commodity == "VWRL"
    assert order.shares == 7.0
    assert order.price_per_share == 100.16
    assert order.exchange_fees_chf == 0.05
    assert order.stamp_duty_chf == 1.05
    assert order.total_chf == 702.22

    bean_order = to_beancount_order(order)
    assert "Assets:CH:Findependent:VWRL" in bean_order
    assert "7 VWRL {100.16 CHF}" in bean_order
    assert "Expenses:Financial:StampDuty" in bean_order


def test_options_screener_math():
    # Premium $2.50 on Strike $500 with 30 DTE
    # (2.50 / 500) * (365 / 30) * 100 = 0.005 * 12.1667 * 100 = 6.08%
    ret = calculate_annualized_return(2.50, 500.0, 30)
    assert round(ret, 2) == 6.08

    sim_candidates = screen_simulated_puts("SPY", 580.0)
    assert len(sim_candidates) > 0
    assert sim_candidates[0].annual_return_pct > 0


def test_api_summary_and_transactions(tmp_path, monkeypatch):
    from finma import api

    test_inbox = tmp_path / "inbox.beancount"
    monkeypatch.setattr(api, "INBOX_PATH", test_inbox)

    # Test GET /api/v1/summary
    res = client.get("/api/v1/summary")
    assert res.status_code == 200
    data = res.json()
    assert "net_worth" in data
    assert "postfinance_cash" in data
    assert "findependent_portfolio" in data
    assert data["net_worth"] > 0
    assert data["postfinance_cash"] > 0

    # Test POST /api/v1/transactions
    tx_payload = {
        "payee": "Migros Oerlikon",
        "narration": "Snacks",
        "amount": 15.50,
        "currency": "CHF",
        "category": "Expenses:Groceries:Migros",
    }
    tx_res = client.post("/api/v1/transactions", json=tx_payload)
    assert tx_res.status_code == 201
    assert tx_res.json()["status"] == "success"
    assert test_inbox.exists()
    assert "Migros Oerlikon" in test_inbox.read_text(encoding="utf-8")

    # Test Wealthfolio export endpoint
    export_res = client.get("/api/v1/wealthfolio/export")
    assert export_res.status_code == 200
    assert "Date,Type,Symbol,Quantity" in export_res.text


def test_api_token_auth(monkeypatch):
    from finma import api

    monkeypatch.setattr(api, "API_TOKEN", "secret-test-token")

    # Unauthorized request
    unauth_res = client.get("/api/v1/summary")
    assert unauth_res.status_code == 401

    # Authorized request
    auth_res = client.get("/api/v1/summary", headers={"Authorization": "Bearer secret-test-token"})
    assert auth_res.status_code == 200
