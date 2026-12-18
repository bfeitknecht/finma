from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from finma import ledger
from finma.api import create_app

TOKEN = "test-token"  # noqa: S105
AUTH = {"Authorization": f"Bearer {TOKEN}"}
EXPENSE = {
    "date": "2026-01-20",
    "payee": "Migros",
    "narration": "Snacks",
    "amount": "15.50",
    "account": "Expenses:Groceries:Migros",
    "source": "Assets:CH:PostFinance:Giro",
}


@pytest.fixture
def client(ledger_path: Path) -> TestClient:
    return TestClient(create_app(ledger_path, TOKEN))


def test_healthz_needs_no_token(client: TestClient):
    assert client.get("/healthz").json() == {"status": "ok"}


@pytest.mark.parametrize(
    "headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}]
)
def test_api_rejects_a_missing_or_wrong_token(client: TestClient, headers):
    assert client.get("/api/v1/summary", headers=headers).status_code == 401


def test_api_is_closed_without_a_configured_token(ledger_path: Path):
    client = TestClient(create_app(ledger_path, ""))
    assert client.get("/api/v1/summary", headers=AUTH).status_code == 503


def test_create_app_fails_without_a_ledger(tmp_path: Path):
    with pytest.raises(ledger.LedgerError):
        create_app(tmp_path / "missing.beancount", TOKEN)


def test_summary(client: TestClient):
    body = client.get("/api/v1/summary", headers=AUTH).json()
    assert body["currency"] == "CHF"
    assert body["balances"]["Assets:CH:PostFinance"] == 4335.70


def test_transaction_is_appended(client: TestClient, ledger_path: Path):
    res = client.post("/api/v1/transactions", json=EXPENSE, headers=AUTH)
    assert res.status_code == 201
    assert res.json()["added"] == 1
    assert '2026-01-20 * "Migros" "Snacks"' in ledger.inbox_path(ledger_path).read_text()
    _, errors, _ = ledger.load(ledger_path)
    assert errors == []


def test_two_equal_transactions_are_two_entries(client: TestClient):
    for _ in range(2):
        res = client.post("/api/v1/transactions", json=EXPENSE, headers=AUTH)
        assert res.json()["added"] == 1


def test_transaction_cannot_inject_directives(client: TestClient, ledger_path: Path):
    evil = {**EXPENSE, "payee": 'x"\n2026-01-01 open Assets:Evil CHF\n'}
    assert client.post("/api/v1/transactions", json=evil, headers=AUTH).status_code == 201
    entries, errors, _ = ledger.load(ledger_path)
    assert errors == []
    assert "Assets:Evil" not in {getattr(e, "account", None) for e in entries}


@pytest.mark.parametrize(
    ("field", "value"),
    [("account", "Expenses:Nope"), ("account", "bad"), ("amount", "-1"), ("currency", "chf")],
)
def test_transaction_rejects_invalid_input(client: TestClient, ledger_path: Path, field, value):
    inbox = ledger.inbox_path(ledger_path).read_text()
    res = client.post("/api/v1/transactions", json={**EXPENSE, field: value}, headers=AUTH)
    assert res.status_code == 422
    assert ledger.inbox_path(ledger_path).read_text() == inbox


def test_import_dry_run_and_write(client: TestClient, ledger_path: Path):
    csv = "Datum;Avisierungstext;Gutschrift in CHF;Lastschrift in CHF\n15.01.2026;COOP;;-4.20\n"
    body = {"kind": "postfinance-csv", "content": csv, "dry_run": True}
    res = client.post("/api/v1/import", json=body, headers=AUTH).json()
    assert res["added"] == 1
    assert "Expenses:Groceries:Coop" in res["text"]
    assert "COOP" not in ledger.inbox_path(ledger_path).read_text()

    res = client.post("/api/v1/import", json={**body, "dry_run": False}, headers=AUTH).json()
    assert res["added"] == 1
    res = client.post("/api/v1/import", json={**body, "dry_run": False}, headers=AUTH).json()
    assert (res["added"], res["skipped"]) == (0, 1)


def test_import_reports_a_parse_error(client: TestClient):
    body = {"kind": "camt053", "content": "<Document><Ntry/></Document>"}
    assert client.post("/api/v1/import", json=body, headers=AUTH).status_code == 422


def test_fava_serves_every_other_path(client: TestClient):
    res = client.get("/", follow_redirects=True)
    assert res.status_code == 200
    assert "finma example" in res.text
