"""Run from the backend folder:  pip install -r requirements-dev.txt && pytest"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["ADMIN_SIGNUP_CODE"] = "let-me-in"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


def signup(email, **extra):
    res = client.post("/api/auth/signup", json={"email": email, "password": "secret1", **extra})
    assert res.status_code == 200, res.text
    body = res.json()
    return body["user"], {"Authorization": f"Bearer {body['token']}"}


@pytest.fixture(scope="module")
def admin():
    return signup("admin@test.com", adminCode="let-me-in", displayName="Boss")


@pytest.fixture(scope="module")
def employee():
    return signup("staff@test.com")


def test_admin_code_is_checked_on_the_server(admin, employee):
    assert admin[0]["role"] == "admin"
    assert employee[0]["role"] == "employee"
    res = client.post("/api/auth/signup", json={"email": "x@test.com", "password": "secret1", "adminCode": "wrong"})
    assert res.status_code == 403


def test_login(admin):
    assert client.post("/api/auth/login", json={"email": "ADMIN@test.com", "password": "secret1"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "admin@test.com", "password": "nope"}).status_code == 401


def test_employee_cannot_promote_themselves(employee):
    user, headers = employee
    client.put(f"/api/users/{user['uid']}", json={"role": "admin"}, headers=headers)
    assert client.patch(f"/api/users/{user['uid']}", json={"role": "admin"}, headers=headers).status_code == 403
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "employee"


def test_employee_can_manage_boxes_but_not_delete(employee, admin):
    _, headers = employee
    assert client.put("/api/boxes/b1", json={"serial": "S-1"}, headers=headers).status_code == 200
    assert client.patch("/api/boxes/b1", json={"status": "sold"}, headers=headers).json()["serial"] == "S-1"
    assert client.delete("/api/boxes/b1", headers=headers).status_code == 403
    assert client.delete("/api/boxes/b1", headers=admin[1]).status_code == 200


@pytest.mark.parametrize("collection", ["orders", "invoices", "customers", "auditLog", "users"])
def test_employee_cannot_read_commercial_data(employee, admin, collection):
    assert client.get(f"/api/{collection}", headers=employee[1]).status_code == 403
    assert client.get(f"/api/{collection}", headers=admin[1]).status_code == 200


def test_audit_log_is_append_only_and_signed_by_the_server(employee, admin):
    res = client.post("/api/auditLog", json={"msg": "hi", "user": "someone.else@test.com"}, headers=employee[1])
    doc_id = res.json()["id"]
    entry = next(e for e in client.get("/api/auditLog", headers=admin[1]).json() if e["id"] == doc_id)
    assert entry["user"] == "staff@test.com"
    assert client.delete(f"/api/auditLog/{doc_id}", headers=admin[1]).status_code == 403
    assert client.patch(f"/api/auditLog/{doc_id}", json={"msg": "x"}, headers=admin[1]).status_code == 403


def test_document_ids_are_safe(admin):
    assert client.put("/api/boxes/a'b", json={}, headers=admin[1]).status_code == 400
    client.put("/api/boxes/real", json={"id": "fake"}, headers=admin[1])
    assert client.get("/api/boxes/real", headers=admin[1]).json()["id"] == "real"


def test_live_updates_respect_roles(employee, admin):
    e_token = employee[1]["Authorization"].split()[1]
    with client.websocket_connect(f"/ws?token={e_token}") as ws:
        client.put("/api/invoices/i1", json={"total": 5}, headers=admin[1])
        client.put("/api/boxes/b2", json={"serial": "S-2"}, headers=admin[1])
        assert ws.receive_json()["channel"] == "boxes"  # the invoice was never sent


def test_needs_login():
    assert client.get("/api/boxes").status_code == 401
