import datetime
import pytest

from app.services.abha_service import AbhaService
from app.services.blood_service import blood_service


@pytest.mark.unit
def test_blood_compatibility_prbc_and_plasma():
    o_neg = blood_service.get_compatibility("O-", "prbc")
    assert o_neg["is_universal_donor"] is True
    assert len(o_neg["can_donate_to"]) == 8
    assert o_neg["can_receive_from"] == ["O-"]

    ab_pos = blood_service.get_compatibility("AB+", "prbc")
    assert ab_pos["is_universal_recipient"] is True
    assert len(ab_pos["can_receive_from"]) == 8

    plasma_ab = blood_service.get_compatibility("AB+", "plasma")
    assert plasma_ab["is_universal_donor"] is True
    assert len(plasma_ab["can_donate_to"]) == 8

    plasma_o = blood_service.get_compatibility("O-", "ffp")
    assert plasma_o["is_universal_recipient"] is True


@pytest.mark.unit
def test_haversine_distance_and_donor_eligibility():
    assert blood_service.haversine_distance(19.0, 72.8, 19.0, 72.8) == 0.0
    mumbai_delhi_km = blood_service.haversine_distance(19.0760, 72.8777, 28.6139, 77.2090)
    assert 1100 <= mumbai_delhi_km <= 1200

    recent = (datetime.date.today() - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    male_recent = blood_service.calculate_donor_eligibility("Male", recent, 70.0)
    assert male_recent["is_eligible"] is False
    assert male_recent["days_remaining"] == 60

    female_100 = (datetime.date.today() - datetime.timedelta(days=100)).strftime("%Y-%m-%d")
    assert blood_service.calculate_donor_eligibility("Female", female_100, 55.0)["is_eligible"] is False

    low_weight = blood_service.calculate_donor_eligibility("Male", None, 40.0)
    assert low_weight["is_eligible"] is False
    assert low_weight["weight_qualified"] is False


@pytest.mark.integration
def test_blood_routes_search_sos_and_fulfill(client):
    r_banks = client.get("/api/blood/banks", params={"district": "Mumbai", "blood_group": "O+"})
    assert r_banks.status_code == 200
    banks = r_banks.json()
    assert len(banks) >= 1
    assert any("Mumbai" in b["district"] for b in banks)

    r_compat = client.get("/api/blood/compatibility", params={"blood_group": "O-", "component": "prbc"})
    assert r_compat.status_code == 200
    assert r_compat.json()["is_universal_donor"] is True

    r_sos = client.post(
        "/api/blood/sos",
        json={
            "patient_name": "Test Patient",
            "blood_group": "A+",
            "component_type": "PRBC",
            "units_needed": 1,
            "hospital_name": "KEM Hospital",
            "hospital_district": "Mumbai",
            "hospital_state": "Maharashtra",
            "urgency_level": "URGENT",
            "attendant_name": "Family",
            "attendant_phone": "9999999999",
            "clinical_reason": "CI Test",
        },
    )
    assert r_sos.status_code == 201
    created = r_sos.json()
    sos_id = created["id"]
    assert "api.whatsapp.com/send" in created["whatsapp_share_url"]

    r_fulfill = client.post(f"/api/blood/sos/{sos_id}/fulfill")
    assert r_fulfill.status_code == 200


@pytest.mark.integration
def test_abha_creation_verification_consent_and_fhir(db_session):
    bad_aadhaar = AbhaService.generate_creation_otp("aadhaar", "1234")
    assert bad_aadhaar["status"] == "error"

    otp_res = AbhaService.generate_creation_otp("aadhaar", "918273645102")
    assert otp_res["status"] == "success"
    assert "XXXX-XXXX-5102" in otp_res["masked_target"]

    create_res = AbhaService.verify_and_create_abha(
        txn_id=otp_res["txn_id"],
        otp="123456",
        preferred_abha_address="rahul.ci@abdm",
        user_id="rahul_mumbai_demo",
        db=None,
    )
    assert create_res["status"] == "success"
    assert create_res["abha"]["abha_number"].startswith("91-")
    assert create_res["abha"]["abha_address"] == "rahul.ci@abdm"

    verify_init = AbhaService.initiate_abha_verification("91-8273-4920-1124")
    assert verify_init["status"] == "success"
    verify_confirm = AbhaService.confirm_abha_verification(verify_init["txn_id"], "123456")
    assert verify_confirm["status"] == "success"
    assert verify_confirm["verified_profile"]["is_verified"] is True

    consent_res = AbhaService.create_doctor_consent_token(
        user_id="rahul_mumbai_demo",
        document_ids=["doc_1"],
        document_titles=["CBC Lab Report"],
        duration_hours=2,
        purpose="Consultation",
        doctor_name="Dr. Mehta",
        db=None,
    )
    assert consent_res["status"] == "success"
    assert "SEVA-" in consent_res["pass_code"]

    bundle = AbhaService.generate_fhir_bundle(
        user_id="rahul_mumbai_demo",
        db=db_session,
        client_documents=[{"id": "doc_1", "title": "CBC Blood Panel", "category": "lab"}],
    )
    assert bundle["resourceType"] == "Bundle"
    resource_types = {e["resource"]["resourceType"] for e in bundle["entry"]}
    assert "Patient" in resource_types
    assert "AllergyIntolerance" in resource_types

    hip_res = AbhaService.fetch_hospital_records_simulation("rahul_mumbai_demo", "KEM Hospital")
    assert hip_res["status"] == "success"
    assert len(hip_res["records"]) > 0
