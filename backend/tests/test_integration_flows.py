import time
import uuid
import pytest

pytestmark = pytest.mark.integration


def test_full_patient_lifecycle_integration(client):
    """Signup -> Login -> Profile CRUD -> Report Vault CRUD -> Appointment CRUD."""
    email = f"journey_{uuid.uuid4().hex[:8]}@example.com"

    # 1. Signup (201)
    r_signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Meera Nair",
            "email": email,
            "password": "StrongPassword@1",
            "district": "Kochi",
            "blood_group": "A+",
            "allergies": ["Aspirin"],
        },
    )
    assert r_signup.status_code == 201
    user_id = r_signup.json()["user"]["id"]

    # 2. Login (200)
    r_login = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword@1"})
    assert r_login.status_code == 200
    assert r_login.json()["user"]["id"] == user_id

    # 3. Profile read + update
    r_profile = client.get(f"/api/profile/{user_id}")
    assert r_profile.status_code == 200
    assert "Aspirin" in r_profile.json()["user"]["allergies"]

    r_update = client.put(
        f"/api/profile/{user_id}",
        json={"district": "Thrissur", "allergies": ["Aspirin", "Sulfa"]},
    )
    assert r_update.status_code == 200
    assert r_update.json()["user"]["district"] == "Thrissur"
    assert "Sulfa" in r_update.json()["user"]["allergies"]

    # 4. Report vault create -> list -> delete
    r_rep = client.post(
        f"/api/reports/{user_id}",
        json={
            "title": "Fasting Glucose Panel",
            "category": "lab",
            "facility": "District Hospital",
            "summary": "Fasting sugar normal at 92 mg/dL.",
            "biomarkers": "blood_sugar: 92 mg/dL",
        },
    )
    assert r_rep.status_code == 201
    rep_id = r_rep.json()["report"]["id"]

    r_list = client.get(f"/api/reports/{user_id}")
    assert r_list.status_code == 200
    assert any(r["id"] == rep_id for r in r_list.json()["reports"])

    r_del = client.delete(f"/api/reports/{user_id}/{rep_id}")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] == 1

    # 5. Book and list appointment
    r_appt = client.post(
        "/api/appointments",
        json={
            "userId": user_id,
            "patient_name": "Meera Nair",
            "facility_name": "District Hospital Kochi",
            "appointment_date": "2027-01-15T10:30:00",
            "phone_number": "+91 98765 43210",
            "symptoms": "Annual checkup",
        },
    )
    assert r_appt.status_code == 201
    appt_id = r_appt.json()["appointment"]["id"]

    r_appts = client.get(f"/api/appointments/{user_id}")
    assert r_appts.status_code == 200
    assert any(a["id"] == appt_id for a in r_appts.json()["appointments"])


def test_full_abdm_consent_and_fhir_export_integration(client):
    """ABHA OTP -> Create -> Doctor Consent Pass -> Wrong PIN 403 -> Right PIN 200 -> FHIR R4 Bundle."""
    otp = client.post(
        "/api/abha/create/generate-otp",
        json={"identity_type": "aadhaar", "identity_value": "918273645102"},
    )
    assert otp.status_code == 200
    created = client.post(
        "/api/abha/create/verify-otp",
        json={"txn_id": otp.json()["txn_id"], "otp": "123456", "preferred_abha_address": "meera.int@abdm"},
    )
    assert created.status_code == 200
    assert created.json()["abha"]["abha_address"] == "meera.int@abdm"

    consent = client.post(
        "/api/abha/consent/create",
        json={
            "user_id": "rahul_mumbai_demo",
            "document_ids": ["doc_cbc"],
            "document_titles": ["CBC Report"],
            "duration_hours": 4,
            "purpose": "Follow-up",
            "doctor_name": "Dr. Kulkarni",
        },
    )
    assert consent.status_code == 200
    cid = consent.json()["consent_id"]
    pin = consent.json()["pass_code"]

    assert client.post("/api/abha/consent/verify", json={"consent_id": cid, "pass_code": "SEVA-0001"}).status_code == 403

    verified = client.post("/api/abha/consent/verify", json={"consent_id": cid, "pass_code": pin})
    assert verified.status_code == 200
    assert verified.json()["authorized_documents"] == ["CBC Report"]

    bundle = client.post(
        "/api/abha/fhir/export",
        json={"user_id": "rahul_mumbai_demo", "documents": [{"id": "doc_cbc", "title": "CBC Report"}]},
    )
    assert bundle.status_code == 200
    types = {e["resource"]["resourceType"] for e in bundle.json()["entry"]}
    assert {"Patient", "AllergyIntolerance"}.issubset(types)


def test_full_blood_sos_and_fulfillment_integration(client):
    """Search Banks -> Create SOS (201) -> Active Queue Contains SOS -> Fulfill -> Removed from Active."""
    banks = client.get("/api/blood/banks", params={"district": "Mumbai", "blood_group": "O-"})
    assert banks.status_code == 200
    assert len(banks.json()) >= 1

    sos = client.post(
        "/api/blood/sos",
        json={
            "patient_name": "Integration Case",
            "blood_group": "O-",
            "component_type": "PRBC",
            "units_needed": 2,
            "hospital_name": "KEM Hospital",
            "hospital_district": "Mumbai",
            "hospital_state": "Maharashtra",
            "urgency_level": "STAT",
            "attendant_name": "Ravi",
            "attendant_phone": "9999988888",
            "clinical_reason": "Integration test",
        },
    )
    assert sos.status_code == 201
    sos_id = sos.json()["id"]

    active_before = client.get("/api/blood/sos", params={"district": "Mumbai"}).json()
    assert any(item["id"] == sos_id for item in active_before)

    fulfilled = client.post(f"/api/blood/sos/{sos_id}/fulfill")
    assert fulfilled.status_code == 200

    active_after = client.get("/api/blood/sos", params={"district": "Mumbai"}).json()
    assert all(item["id"] != sos_id for item in active_after)


def test_full_voice_clinic_handoff_lifecycle_integration(client):
    """Wispr Clean -> Create Handoff (201) -> Update Same Session (200) -> Assign Slot -> Fetch by ID."""
    sess_id = f"ep_int_handoff_{int(time.time() * 1000)}"

    cleaned = client.post("/api/voice/wispr-clean", json={"text": "paracitamol", "language": "en"})
    assert cleaned.status_code == 200
    assert cleaned.json()["cleaned"] == "Paracetamol"

    payload = {
        "session_id": sess_id,
        "user_id": "guest_patient",
        "patient_label": "Mother",
        "patient_age": "58 yrs",
        "language": "en",
        "chief_complaints": "Fever, Cough",
        "duration": "2 days",
        "verified_allergies": ["Sulfa"],
        "patient_summary": "Mother (58 yrs, Fever, Cough for 2 days).",
        "receptionist_summary": "Patient: Mother (58 yrs) | Fever, Cough | Allergy: Sulfa",
        "clinic_name": "PHC Pune",
    }
    created = client.post("/api/voice/clinic-handoff", json=payload)
    assert created.status_code == 201
    hid = created.json()["handoff"]["id"]

    # Updating the same session returns 200 OK instead of duplicating rows
    payload["duration"] = "3 days"
    updated = client.post("/api/voice/clinic-handoff", json=payload)
    assert updated.status_code == 200
    assert updated.json()["handoff"]["id"] == hid
    assert updated.json()["handoff"]["duration"] == "3 days"

    assigned = client.post(
        f"/api/voice/clinic-queue/{hid}/assign-slot",
        json={"assigned_slot": "4:00 PM Today", "clinic_name": "PHC Pune"},
    )
    assert assigned.status_code == 200
    assert assigned.json()["handoff"]["status"] == "Slot Assigned"

    fetched = client.get(f"/api/voice/clinic-handoff/{hid}")
    assert fetched.status_code == 200
    assert fetched.json()["handoff"]["assigned_slot"] == "4:00 PM Today"
