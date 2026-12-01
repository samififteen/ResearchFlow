"""Authentication API tests."""

from __future__ import annotations

import pytest

from tests.conftest import register_user


async def test_register_login_and_me(client):
    payload = await register_user(client, "ada@example.com")
    headers = payload["headers"]

    me = await client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "ada@example.com"
    assert me.json()["full_name"] == "Test Researcher"

    login = await client.post(
        "/api/auth/login", json={"email": "ada@example.com", "password": "password123"}
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


async def test_duplicate_email_rejected(client):
    await register_user(client, "dupe@example.com")
    response = await client.post(
        "/api/auth/register",
        json={"email": "dupe@example.com", "password": "password123", "full_name": "Dupe"},
    )
    assert response.status_code == 409


async def test_wrong_password_rejected(client):
    await register_user(client, "wrong@example.com")
    response = await client.post(
        "/api/auth/login", json={"email": "wrong@example.com", "password": "notmypassword1"}
    )
    assert response.status_code == 401


async def test_weak_password_validation(client):
    response = await client.post(
        "/api/auth/register",
        json={"email": "weak@example.com", "password": "onlyletters", "full_name": "Weak"},
    )
    assert response.status_code == 422
    assert "letter" in response.json()["detail"].lower() or "number" in response.json()["detail"].lower()


async def test_protected_route_requires_token(client):
    response = await client.get("/api/research")
    assert response.status_code == 401


async def test_invalid_token_rejected(client):
    response = await client.get("/api/research", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401


async def test_password_change_flow(client):
    payload = await register_user(client, "change@example.com")
    headers = payload["headers"]

    changed = await client.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "password123", "new_password": "newpassword456"},
    )
    assert changed.status_code == 200

    old_login = await client.post(
        "/api/auth/login", json={"email": "change@example.com", "password": "password123"}
    )
    assert old_login.status_code == 401

    new_login = await client.post(
        "/api/auth/login", json={"email": "change@example.com", "password": "newpassword456"}
    )
    assert new_login.status_code == 200


async def test_forgot_and_reset_password(client):
    await register_user(client, "reset@example.com")
    forgot = await client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200
    token = (forgot.json().get("detail") or {}).get("reset_token")
    assert token, "development mode should expose the reset token for testing"

    reset = await client.post("/api/auth/reset-password", json={"token": token, "password": "resetpass123"})
    assert reset.status_code == 200

    login = await client.post(
        "/api/auth/login", json={"email": "reset@example.com", "password": "resetpass123"}
    )
    assert login.status_code == 200


async def test_forgot_password_unknown_email_is_generic(client):
    response = await client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert response.status_code == 200
    assert response.json()["detail"] is None


@pytest.mark.parametrize("email", ["not-an-email", "missing@"])
async def test_email_validation(client, email):
    response = await client.post(
        "/api/auth/register", json={"email": email, "password": "password123", "full_name": "X"}
    )
    assert response.status_code == 422
