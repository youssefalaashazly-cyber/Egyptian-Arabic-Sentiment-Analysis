"""Account endpoints + SQLite (no model needed)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import db  # noqa: E402
from auth_api import router  # noqa: E402

USER = {"username": "zeinab_1", "email": "z@example.com", "password": "pass1234"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    db.init_db()
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_register_login_me_logout(client):
    assert client.post("/api/register", json=USER).status_code == 200
    r = client.post("/api/login", json={"identity": "Z@Example.com", "password": USER["password"]})
    assert r.status_code == 200
    token = r.json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/me", headers=h).json()["user"]["username"] == "zeinab_1"
    client.post("/api/logout", headers=h)
    assert client.get("/api/me", headers=h).status_code == 401


def test_duplicates_report_field(client):
    client.post("/api/register", json=USER)
    r = client.post("/api/register", json={**USER, "email": "other@example.com"})
    assert r.status_code == 409 and r.json()["detail"]["field"] == "username"
    r = client.post("/api/register", json={**USER, "username": "other"})
    assert r.status_code == 409 and r.json()["detail"]["field"] == "email"


def test_validation_and_wrong_password(client):
    assert client.post("/api/register", json={**USER, "password": "short"}).status_code == 422
    assert client.post("/api/register", json={**USER, "username": "a$b"}).status_code == 422
    client.post("/api/register", json=USER)
    assert client.post("/api/login", json={"identity": "zeinab_1", "password": "nope12345"}).status_code == 401


def test_password_not_stored_in_plain_text(client):
    client.post("/api/register", json=USER)
    assert USER["password"] not in db.find_user("zeinab_1")["password_hash"]


def test_reset_flow(client):
    client.post("/api/register", json=USER)
    assert client.post("/api/forgot", json={"email": "nobody@example.com"}).status_code == 200
    token = db.create_reset_token(db.find_user("zeinab_1")["id"])
    assert client.post("/api/reset-password", json={"token": token, "password": "newpass99"}).status_code == 200
    assert client.post("/api/reset-password", json={"token": token, "password": "newpass99"}).status_code == 400
    assert client.post("/api/login", json={"identity": "zeinab_1", "password": "newpass99"}).status_code == 200


def test_reset_direct(client, monkeypatch):
    client.post("/api/register", json=USER)
    r = client.post("/api/reset-direct", json={"email": USER["email"], "password": "newpass99"})
    assert r.status_code == 200
    assert client.post("/api/login", json={"identity": "zeinab_1", "password": "newpass99"}).status_code == 200
    assert client.post("/api/reset-direct", json={"email": "no@example.com", "password": "newpass99"}).status_code == 404
    monkeypatch.setenv("ALLOW_DIRECT_RESET", "0")
    assert client.post("/api/reset-direct", json={"email": USER["email"], "password": "newpass99"}).status_code == 403


def test_change_password(client):
    client.post("/api/register", json=USER)
    token = client.post("/api/login", json={"identity": USER["username"], "password": USER["password"]}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    # wrong current password -> 403, nothing changes
    assert client.post("/api/change-password", json={"current": "nope12345", "password": "newpass123"}, headers=h).status_code == 403
    # weak new password -> 422
    assert client.post("/api/change-password", json={"current": USER["password"], "password": "short"}, headers=h).status_code == 422
    # not logged in -> 401
    assert client.post("/api/change-password", json={"current": USER["password"], "password": "newpass123"}).status_code == 401
    # success: gives a fresh token, old one stops working, new password works
    r = client.post("/api/change-password", json={"current": USER["password"], "password": "newpass123"}, headers=h)
    assert r.status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401
    assert client.get("/api/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).status_code == 200
    assert client.post("/api/login", json={"identity": USER["username"], "password": "newpass123"}).status_code == 200


# ---------- profile, settings, history ----------
import base64  # noqa: E402

from auth_api import record_analysis  # noqa: E402

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 20).decode()


def _login(client, user=USER):
    client.post("/api/register", json=user)
    token = client.post("/api/login", json={"identity": user["username"], "password": user["password"]}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_change_username(client):
    h = _login(client)
    client.post("/api/register", json={"username": "taken", "email": "t@example.com", "password": "pass1234"})
    assert client.post("/api/profile", json={"username": "taken"}, headers=h).status_code == 409
    assert client.post("/api/profile", json={"username": "a$b"}, headers=h).status_code == 422
    r = client.post("/api/profile", json={"username": "  New Name  "}, headers=h)
    assert r.status_code == 200 and r.json()["user"]["username"] == "New Name"
    assert client.post("/api/profile", json={"username": "New Name"}, headers=h).status_code == 200  # same name is fine


def test_avatar(client):
    h = _login(client)
    assert client.post("/api/avatar", json={"image": PNG}, headers=h).json()["user"]["avatar"] == PNG
    assert client.get("/api/me", headers=h).json()["user"]["avatar"] == PNG
    bad = "data:image/jpeg;base64," + base64.b64encode(b"not a jpeg").decode()
    assert client.post("/api/avatar", json={"image": bad}, headers=h).status_code == 422
    assert client.post("/api/avatar", json={"image": "data:text/html;base64,AAAA"}, headers=h).status_code == 422
    assert client.delete("/api/avatar", headers=h).json()["user"]["avatar"] is None


def test_history_and_settings(client):
    h = _login(client)
    result = {"label": "Positive", "scores": {"Positive": 0.9, "Neutral": 0.05, "Negative": 0.05}}
    record_analysis(h["Authorization"], "الأكل تحفة", result)
    record_analysis(None, "guest", result)  # guests are never stored
    items = client.get("/api/history", headers=h).json()
    assert [i["text"] for i in items["items"]] == ["الأكل تحفة"] and items["stats"]["Positive"] == 1

    client.post("/api/settings", json={"save_history": False}, headers=h)
    record_analysis(h["Authorization"], "not saved", result)
    assert client.get("/api/history", headers=h).json()["stats"]["total"] == 1

    other = _login(client, {"username": "other", "email": "o@example.com", "password": "pass1234"})
    assert client.delete(f"/api/history/{items['items'][0]['id']}", headers=other).status_code == 404  # not theirs
    assert client.delete(f"/api/history/{items['items'][0]['id']}", headers=h).status_code == 200
    record_analysis(h["Authorization"], "x", result)  # history still off
    assert client.get("/api/history", headers=h).json()["items"] == []


def test_logout_all_and_delete_account(client):
    h = _login(client)
    other = {"Authorization": "Bearer " + client.post("/api/login", json={"identity": "zeinab_1", "password": "pass1234"}).json()["token"]}
    new = client.post("/api/logout-all", headers=h).json()["token"]
    assert client.get("/api/me", headers=other).status_code == 401
    assert client.get("/api/me", headers=h).status_code == 401  # old token of this device is gone too...
    h = {"Authorization": f"Bearer {new}"}
    assert client.get("/api/me", headers=h).status_code == 200  # ...the fresh one works
    assert client.post("/api/delete-account", json={"password": "wrong12345"}, headers=h).status_code == 403
    assert client.post("/api/delete-account", json={"password": "pass1234"}, headers=h).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401


def test_history_filter_by_label(client):
    h = _login(client)
    uid = client.get("/api/me", headers=h).json()["user"]["id"]
    for label in ("Positive", "Negative", "Positive"):
        db.add_analysis(uid, label, label, {label: 0.9})
    r = client.get("/api/history?label=Positive", headers=h).json()
    assert [i["label"] for i in r["items"]] == ["Positive", "Positive"] and r["stats"]["total"] == 3
    assert len(client.get("/api/history", headers=h).json()["items"]) == 3
    assert client.get("/api/history?label=Neutral", headers=h).json()["items"] == []
