"""tests/test_dashboard.py — the trimmed dashboard: Home, Money, and their APIs only."""

import pytest
from fastapi.testclient import TestClient

from api import auth
from api.app import create_app
from modules import finance


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(auth, "DASHBOARD_PASSWORD", "secret")
    # Avoid real network calls for the gold/TER ticker.
    monkeypatch.setattr(
        finance, "get_price_ticker", lambda: {"gold": None, "ter": {"usd": None, "inr": None, "btn": None}}
    )
    test_client = TestClient(create_app(), follow_redirects=False)
    test_client.post("/login", data={"password": "secret"})
    return test_client


def test_home_and_money_pages_render(client):
    assert client.get("/").status_code == 200
    assert client.get("/life").status_code == 200


def test_money_api_reports_budget_cycle_spend(client):
    response = client.get("/api/money")
    assert response.status_code == 200
    body = response.json()
    assert body["month_total"] == 0
    assert body["ter"] == {"usd": None, "inr": None, "btn": None}


def test_life_clock_api_still_works(client):
    assert client.get("/api/life-clock").status_code == 200


@pytest.mark.parametrize("path", ["/today", "/week", "/progress", "/inbox", "/api/header", "/api/today", "/api/system"])
def test_removed_pages_and_apis_are_gone(client, path):
    assert client.get(path).status_code == 404


def test_money_api_requires_login():
    unauthenticated = TestClient(create_app(), follow_redirects=False)
    assert unauthenticated.get("/api/money").status_code == 401
