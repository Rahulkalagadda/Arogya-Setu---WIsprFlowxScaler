from datetime import timedelta
import uuid
import pytest

from jose import jwt

from app.config.settings import get_settings
from app.utils.security import create_access_token, get_password_hash, verify_password


@pytest.mark.unit
def test_password_hash_and_verify():
    hashed = get_password_hash("StrongPass@2026")
    assert hashed != "StrongPass@2026"
    assert verify_password("StrongPass@2026", hashed) is True
    assert verify_password("WrongPass@2026", hashed) is False


@pytest.mark.unit
def test_jwt_access_token_roundtrip():
    settings = get_settings()
    token = create_access_token({"sub": "user_123", "role": "patient"}, expires_delta=timedelta(minutes=5))
    decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert decoded["sub"] == "user_123"
    assert decoded["role"] == "patient"
    assert "exp" in decoded


@pytest.mark.integration
def test_signup_login_duplicate_and_oauth_sync(client):
    email = f"ci_{uuid.uuid4().hex[:8]}@example.com"

    r_signup = client.post(
        "/api/auth/signup",
        json={
            "name": "CI Test Patient",
            "email": email,
            "password": "Password@123",
            "district": "Pune",
            "blood_group": "B+",
            "allergies": ["Dust"],
        },
    )
    assert r_signup.status_code == 201
    body = r_signup.json()
    assert body["status"] == "success"
    assert body["user"]["email"] == email
    assert body["user"]["profile"]["blood_group"] == "B+"
    assert "Dust" in body["user"]["profile"]["allergies"]

    # Duplicate email must fail cleanly with 409 Conflict
    r_dup = client.post(
        "/api/auth/signup",
        json={"name": "Duplicate", "email": email, "password": "Password@123"},
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["error_code"] == "CONFLICT"

    # Valid login succeeds
    r_login = client.post("/api/auth/login", json={"email": email, "password": "Password@123"})
    assert r_login.status_code == 200
    assert r_login.json()["user"]["email"] == email

    # Wrong password returns 401
    r_bad = client.post("/api/auth/login", json={"email": email, "password": "WrongPassword"})
    assert r_bad.status_code == 401

    # Unknown user returns 401
    r_unknown = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "Password@123"})
    assert r_unknown.status_code == 401

    # OAuth sync creates then reuses user idempotently
    oauth_email = f"oauth_{uuid.uuid4().hex[:8]}@example.com"
    oauth_id = f"oauth-{uuid.uuid4().hex[:8]}"
    r_oauth_1 = client.post("/api/auth/oauth-sync", json={"id": oauth_id, "email": oauth_email, "name": "OAuth User"})
    assert r_oauth_1.status_code == 200
    assert r_oauth_1.json()["user"]["id"] == oauth_id

    r_oauth_2 = client.post("/api/auth/oauth-sync", json={"id": oauth_id, "email": oauth_email, "name": "OAuth User"})
    assert r_oauth_2.status_code == 200
    assert r_oauth_2.json()["user"]["id"] == oauth_id
