import io
import uuid
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import translation_routes, voice_routes
from app.utils.exceptions import BadRequestError

pytestmark = pytest.mark.integration


def _assert_error_envelope(resp, expected_status: int, expected_code: str | None = None):
    assert resp.status_code == expected_status, f"Expected {expected_status}, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert body["status"] == "error"
    assert "error_code" in body
    assert "message" in body
    assert "detail" in body
    assert body["request_id"]
    assert resp.headers.get("X-Request-ID") == body["request_id"]
    if expected_code:
        assert body["error_code"] == expected_code
    return body


def test_400_bad_request_status_codes(client):
    _assert_error_envelope(
        client.post("/api/chat", json={"message": "   ", "user_id": "guest_patient"}),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.get("/api/blood/compatibility", params={"blood_group": "Z+"}),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.get("/api/blood/eligibility", params={"gender": "Male", "weight_kg": -5}),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.get("/api/blood/eligibility", params={"gender": "Unknown", "weight_kg": 60}),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.post("/api/pmjay/check-status", json={"id_number": "   ", "id_type": "aadhaar"}),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.post(
            "/api/voice/transcribe",
            files={"file": ("empty.webm", io.BytesIO(b""), "audio/webm")},
        ),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.post("/api/voice/synthesize", json={"text": "   ", "language": "en"}),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.post("/api/translate", json={"text": "   ", "target_language": "Hindi"}),
        400,
        "BAD_REQUEST",
    )
    _assert_error_envelope(
        client.post("/api/abha/create/generate-otp", json={"identity_type": "aadhaar", "identity_value": "1234"}),
        400,
        "BAD_REQUEST",
    )


def test_401_unauthorized_status_codes(client):
    _assert_error_envelope(
        client.post("/api/auth/login", json={"email": "missing@example.com", "password": "Password@123"}),
        401,
        "UNAUTHORIZED",
    )
    otp_init = client.post(
        "/api/abha/create/generate-otp",
        json={"identity_type": "aadhaar", "identity_value": "918273645102"},
    )
    assert otp_init.status_code == 200
    _assert_error_envelope(
        client.post(
            "/api/abha/create/verify-otp",
            json={"txn_id": otp_init.json()["txn_id"], "otp": "000000"},
        ),
        401,
        "INVALID_OTP",
    )


def test_403_and_404_status_codes(client):
    _assert_error_envelope(client.get("/api/profile/does-not-exist-user"), 404, "NOT_FOUND")
    _assert_error_envelope(client.delete("/api/profile/rahul_mumbai_demo/memory/no-such-mem"), 404, "NOT_FOUND")
    _assert_error_envelope(client.post("/api/blood/sos/SOS-MISSING/fulfill"), 404, "NOT_FOUND")
    _assert_error_envelope(client.get("/api/voice/clinic-handoff/missing-handoff-id"), 404, "NOT_FOUND")
    _assert_error_envelope(
        client.post(
            "/api/voice/clinic-queue/missing-handoff-id/assign-slot",
            json={"assigned_slot": "10:00 AM"},
        ),
        404,
        "NOT_FOUND",
    )
    _assert_error_envelope(
        client.post("/api/abha/consent/verify", json={"consent_id": "cns_missing", "pass_code": "SEVA-0000"}),
        404,
        "CONSENT_NOT_FOUND",
    )

    # Create a real consent pass and verify wrong PIN returns 403 Forbidden
    consent = client.post(
        "/api/abha/consent/create",
        json={"user_id": "rahul_mumbai_demo", "document_ids": ["d1"], "document_titles": ["CBC"]},
    )
    assert consent.status_code == 200
    cid = consent.json()["consent_id"]
    _assert_error_envelope(
        client.post("/api/abha/consent/verify", json={"consent_id": cid, "pass_code": "SEVA-0000"}),
        403,
        "CONSENT_DENIED",
    )


def test_409_conflict_and_422_validation_envelope(client):
    email = f"conflict_{uuid.uuid4().hex[:8]}@example.com"
    r1 = client.post(
        "/api/auth/signup",
        json={"name": "First", "email": email, "password": "Password@123"},
    )
    assert r1.status_code == 201
    _assert_error_envelope(
        client.post("/api/auth/signup", json={"name": "Second", "email": email, "password": "Password@123"}),
        409,
        "CONFLICT",
    )

    body_422 = _assert_error_envelope(
        client.post("/api/auth/login", json={"email": "not-an-email"}),
        422,
        "VALIDATION_ERROR",
    )
    assert isinstance(body_422["errors"], list) and len(body_422["errors"]) >= 1


def test_503_service_unavailable_when_key_missing(client):
    _assert_error_envelope(
        client.post("/api/translate", json={"text": "Take rest and drink water", "target_language": "Hindi"}),
        503,
        "LLM_NOT_CONFIGURED",
    )
    _assert_error_envelope(
        client.post(
            "/api/voice/transcribe",
            files={"file": ("sample.webm", io.BytesIO(b"RIFFWAVEBYTES"), "audio/webm")},
        ),
        503,
        "STT_NOT_CONFIGURED",
    )


def test_502_bad_gateway_on_upstream_provider_error(client, monkeypatch):
    class _BrokenCompletions:
        def create(self, **kwargs):
            raise RuntimeError("Upstream Groq timeout")

    class _BrokenChat:
        completions = _BrokenCompletions()

    class _BrokenClient:
        chat = _BrokenChat()

    monkeypatch.setattr(translation_routes, "_get_ai_groq_client", lambda: _BrokenClient())
    _assert_error_envelope(
        client.post("/api/translate", json={"text": "Drink ORS", "target_language": "Hindi"}),
        502,
        "BAD_GATEWAY",
    )


def test_500_unhandled_exception_is_sanitized(monkeypatch):
    # Mount a temporary route returning an unhandled error on a fresh TestClient check
    route_path = f"/__test_boom_{uuid.uuid4().hex[:6]}"

    @app.get(route_path)
    def _boom():
        raise RuntimeError("sensitive internal connection string leaked")

    try:
        safe_client = TestClient(app, raise_server_exceptions=False)
        body = _assert_error_envelope(safe_client.get(route_path), 500, "INTERNAL_SERVER_ERROR")
        assert "sensitive internal connection string" not in body["message"]
        assert "sensitive internal connection string" not in body["detail"]
    finally:
        app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", None) != route_path]


def test_custom_request_id_header_echoed(client):
    resp = client.get("/health", headers={"X-Request-ID": "trace-abc-123"})
    assert resp.status_code == 200
    assert resp.headers.get("X-Request-ID") == "trace-abc-123"
