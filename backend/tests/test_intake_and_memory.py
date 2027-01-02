import time
import pytest

from app.services.intake_service import ClinicIntakeService
from app.services.memory_service import MemoryService


@pytest.mark.unit
def test_appointment_intent_gate():
    assert ClinicIntakeService.has_appointment_intent("Mere bete ko bukhar hai, doctor ko dikhana hai") is True
    assert ClinicIntakeService.has_appointment_intent("Please book a clinic appointment for tomorrow") is True
    assert ClinicIntakeService.has_appointment_intent("Mujhe kal se high fever hai, can I take Dolo 650?") is False


@pytest.mark.unit
def test_intake_state_general_qa_returns_qa_stage():
    state = ClinicIntakeService.build_intake_state(
        turns=[{"role": "user", "content": "What should I eat during mild fever?"}],
        language="en",
    )
    assert state["appointment_requested"] is False
    assert state["intake_stage"] == "qa"
    assert state["ready_for_summary"] is False


@pytest.mark.unit
def test_intake_state_multiturn_extraction_and_confirmation():
    turns = [
        {"role": "user", "content": "Mere bete ko kal se bukhar aur sar dard hai, doctor ko dikhana hai."},
        {"role": "assistant", "content": "Uski umar kitni hai?"},
        {"role": "user", "content": "Uski umar 7 saal hai, aur Paracetamol li thi"},
    ]
    state = ClinicIntakeService.build_intake_state(
        turns=turns,
        session_allergies=["Sulfa"],
        language="hi",
        style_hint="hinglish",
    )
    assert state["appointment_requested"] is True
    assert state["patient_label"] == "Son"
    assert state["age"] == "7 yrs"
    assert "Fever" in state["symptoms_list"]
    assert "Headache" in state["symptoms_list"]
    assert state["duration"] is not None
    assert "Paracetamol" in state["medications_mentioned"]
    assert state["ready_for_summary"] is True
    assert state["intake_stage"] == "summary_readback"
    assert "Sulfa" in state["patient_summary"]

    confirmed_turns = turns + [
        {"role": "assistant", "content": "Summary ready. Please confirm if this is correct to send?"},
        {"role": "user", "content": "Haan sahi hai bhej do"},
    ]
    confirmed = ClinicIntakeService.build_intake_state(turns=confirmed_turns, language="hi", style_hint="hinglish")
    assert confirmed["intake_stage"] == "confirmed"


@pytest.mark.unit
def test_spoken_slot_confirmation_multilingual():
    for lang in ("en", "hi", "mr", "te"):
        msg = ClinicIntakeService.build_spoken_slot_confirmation(
            lang_code=lang,
            queue_token="T-104",
            assigned_slot="10:30 AM",
            clinic_name="PHC Pune",
        )
        assert "T-104" in msg
        assert "10:30 AM" in msg
        assert "PHC Pune" in msg


@pytest.mark.unit
def test_memory_extraction_categories():
    allergy = MemoryService.extract_candidate_memory("My son is allergic to Sulfa")
    assert allergy is not None and allergy["memory_type"] == "allergy"
    assert "Sulfa" in allergy["display_name"]

    condition = MemoryService.extract_candidate_memory("I have been diagnosed with diabetes")
    assert condition is not None and condition["memory_type"] == "condition"
    assert "Diabetes" in condition["display_name"]

    treatment = MemoryService.extract_candidate_memory("I recently had a nebulisation of Budesal because I had cold")
    assert treatment is not None and treatment["memory_type"] == "treatment"

    rx = MemoryService.extract_candidate_memory("Doctor prescribed Amoxicillin 500mg for throat infection")
    assert rx is not None and rx["memory_type"] == "prescription"


@pytest.mark.integration
def test_strict_active_session_allergy_isolation(db_session):
    uid = int(time.time() * 1000)
    sess_a = f"ep_scope_A_{uid}"
    sess_b = f"ep_scope_B_{uid}"

    cand = MemoryService.extract_candidate_memory("My son is allergic to Sulfa")
    assert cand is not None
    MemoryService.record_user_reported_memory(db_session, "guest_patient", cand, session_id=sess_a)

    ctx_a = MemoryService.get_session_scoped_health_context(db_session, sess_a)
    ctx_b = MemoryService.get_session_scoped_health_context(db_session, sess_b)

    assert "Sulfa" in ctx_a
    assert "Sulfa" not in ctx_b
    assert "Penicillin" not in ctx_b
