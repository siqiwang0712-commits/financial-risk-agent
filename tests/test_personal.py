"""Real PostgreSQL, authenticated accounts, cross-owner reads, changes and deletion."""

import json
import os
import secrets
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from finrisk.accounts import store
from finrisk.gateway import app


def test_anonymous_and_cross_site():
    with TestClient(app, base_url="https://testserver") as c:
        assert c.post("/api/account", json={"op": "signup"}).status_code == 403
        assert c.post(
            "/api/online", json={}, headers={"Origin": "https://testserver"}
        ).status_code in (401, 503)


@pytest.mark.skipif(
    not os.getenv("DATABASE_URL") and not os.getenv("FINRISK_ACCOUNTS_DATABASE_URL"),
    reason="PostgreSQL",
)
def test_personal_lifecycle(monkeypatch):
    pytest.importorskip("django")
    monkeypatch.setenv("FINRISK_ACCOUNT_SECRET", secrets.token_urlsafe(48))

    def browser():
        return TestClient(
            app, base_url="https://testserver", headers={"origin": "https://testserver"}
        )

    a, b = browser(), browser()

    def call(client, op, **kw):
        return client.post("/api/account", json={"op": op, **kw})

    name = "account_" + secrets.token_hex(6)
    pw = secrets.token_urlsafe(24)
    account = {"username": name, "password": pw, "consent": True}
    first = call(a, "signup", **account)
    assert first.status_code == 200, first.text
    recovery = first.json()["recovery"]
    assert "HttpOnly" in first.headers["set-cookie"]
    assert call(b, "signup", **{**account, "username": name + "b"}).status_code == 200
    assert call(a, "watch", symbol="MSFT").json()["watchlist"] == ["MSFT"]
    assert call(b, "session").json()["watchlist"] == []
    key = a.cookies[store.COOKIE]
    owner = store.principal(key)
    token = "abced123-ffad-4ced-88ef-" + secrets.token_hex(6)
    assert store.start(owner, token, "Apple") == 200
    assert store.start(owner, token, "Apple") == 409
    report = json.loads(Path("frontend/public/examples/apple.json").read_bytes())
    assert store.update(owner, token, "Completed", report)
    row = call(a, "session").json()["jobs"][0]["id"]
    for op in ("get", "cancel", "remove"):
        assert call(b, op, id=row).status_code == 404
    assert call(a, "logout").status_code == 200 and not store.principal(key)
    assert call(a, "login", **account).status_code == 200
    assert "pdf" in call(a, "get", id=row).json()["files"]
    assert call(a, "export").json()["reports"][0]["id"] == report["id"]
    assert call(a, "remove", id=row).json()["jobs"] == []
    assert call(a, "unwatch", symbol="MSFT").json()["watchlist"] == []
    pw2 = secrets.token_urlsafe(24)
    assert call(a, "password", current=pw, password=pw2).status_code == 200
    assert (
        call(a, "recover", username=name, recovery=recovery, password=pw).status_code
        == 200
    )
    assert (
        call(a, "recover", username=name, recovery=recovery, password=pw2).status_code
        == 400
    )
    assert call(a, "login", **account).status_code == 200
    for client in (a, b):
        assert call(client, "delete-account", current=pw).status_code == 200
        assert call(client, "session").status_code == 401
