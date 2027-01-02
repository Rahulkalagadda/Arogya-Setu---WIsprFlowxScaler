import math
import struct
import time
import pytest

from app.services.voice_service import (
    IndicSTTService,
    IndicTTSService,
    WisprMedicalCleaner,
)


def _make_pcm_fan_noise(samples_count: int = 8000, amplitude: int = 120) -> bytes:
    """Steady low-amplitude constant fan hum (no speech modulation)."""
    return struct.pack(
        f"<{samples_count}h",
        *([amplitude if i % 2 == 0 else -amplitude for i in range(samples_count)]),
    )


def _make_pcm_speech(samples_count: int = 16000) -> bytes:
    """Modulated synthetic speech burst with clear pauses and voiced peaks."""
    vals = [int(6000 * math.sin(i * 0.15)) if 3000 <= i <= 11000 else 10 for i in range(samples_count)]
    return struct.pack(f"<{samples_count}h", *vals)


@pytest.mark.integration
def test_voice_status_keyless(client):
    res = client.get("/api/voice/status")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["indic_only"] is True
    assert "active_stt_engine" in data
    assert "active_tts_engine" in data


@pytest.mark.integration
def test_phonetic_cleanup_and_meaningful_words(client):
    res = client.post(
        "/api/voice/wispr-clean",
        json={"text": "budesel paracitamol montar el c abha card", "language": "en"},
    )
    assert res.status_code == 200
    cleaned = res.json()["cleaned"]
    assert "Budesal" in cleaned
    assert "Paracetamol" in cleaned
    assert "Montair-LC" in cleaned
    assert "ABHA Card" in cleaned

    # Single-word phonetic normalization must trigger even below 15 chars
    res_single = client.post("/api/voice/wispr-clean", json={"text": "budesel", "language": "en"})
    assert res_single.status_code == 200
    assert res_single.json()["cleaned"] == "Budesal"
    assert WisprMedicalCleaner.count_meaningful_words("uh um paracitamol") == 1


@pytest.mark.unit
def test_marathi_vs_hindi_and_recent_context():
    assert IndicSTTService.detect_language_code("मला कालपासून ताप आणि सर्दी आहे") == "mr"
    assert IndicSTTService.detect_language_code("बाळाच्या डोळ्यात जळजळ") == "mr"
    assert IndicSTTService.detect_language_code("काय झाले आहे") == "mr"
    assert IndicSTTService.detect_language_code("पाच वर्षे", recent_language="mr") == "mr"
    assert IndicSTTService.detect_language_code("मुझे कल से तेज बुखार और खांसी है", recent_language="mr") == "hi"


@pytest.mark.integration
def test_hinglish_and_unsupported_languages(client):
    assert WisprMedicalCleaner.detect_code_switched_style("Mujhe kal se high fever hai, can I take Dolo 650?") == "hinglish"
    assert IndicSTTService.detect_language_code("Bonjour, j'ai mal à la tête", whisper_lang="french") == "unsupported"
    assert IndicSTTService.detect_language_code("Hola, tengo fiebre", whisper_lang="spanish") == "unsupported"
    assert IndicSTTService.detect_language_code("こんにちは") == "unsupported"

    res = client.post(
        "/api/chat",
        json={
            "message": "Bonjour, j'ai mal à la tête",
            "user_id": "guest_patient",
            "is_voice_mode": True,
            "language": "Auto",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["unsupported_language"] is True
    assert "Indian languages" in data["response"]


@pytest.mark.unit
def test_indic_phonetic_bridging_and_spoken_reply_expansion():
    pa_bridged = IndicTTSService._indic_script_to_devanagari("ਬੱਚਾ ਨੂੰ ਬੁਖਾਰ ਹੈ", "pa")
    assert "्" in pa_bridged
    or_bridged = IndicTTSService._indic_script_to_devanagari("ମୋତେ ଜ୍ୱର ଅଛି", "or")
    assert len(or_bridged) > 0

    spoken = IndicTTSService.normalize_for_spoken_reply(
        "**Take Paracetamol 500 mg** and 5 ml syrup at 101.4°F. Visit https://example.com for details. Extra sentence should trim.",
        lang_key="hi",
        max_sentences=2,
        max_words=35,
    )
    assert "**" not in spoken
    assert "https://" not in spoken
    assert "500 milligrams" in spoken
    assert "5 milliliters" in spoken
    assert "101.4 degrees Fahrenheit" in spoken
    assert len(spoken.split()) <= 35


@pytest.mark.unit
def test_noise_silence_and_hallucination_filter():
    assert IndicSTTService.has_speech_energy(_make_pcm_fan_noise(), min_rms=95.0) is False
    assert IndicSTTService.has_speech_energy(_make_pcm_speech(), min_rms=95.0) is True
    assert IndicSTTService.filter_hallucination("Thank you for watching.") == ""
    assert IndicSTTService.filter_hallucination("Subtitles by the Amara.org community") == ""


@pytest.mark.integration
def test_multilingual_emergency_108_bypass(client):
    cases = [
        ("en", "My grandfather has severe chest pain and difficulty breathing"),
        ("hi", "सीने में तेज दर्द है और सांस लेने में तकलीफ हो रही है"),
        ("mr", "छातीत खूप दुखतंय आणि श्वास घ्यायला त्रास होतोय"),
        ("te", "ఛాతీలో తీవ్రమైన నొప్పి మరియు శ్వాస తీసుకోవడంలో ఇబ్బంది"),
        ("en_conv", "Child is having convulsions and heavy bleeding"),
    ]
    for label, text in cases:
        res = client.post(
            "/api/chat",
            json={
                "message": text,
                "user_id": "guest_patient",
                "is_voice_mode": True,
                "language": "Auto",
                "session_id": f"ep_sos_{label}",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["is_emergency"] is True, f"Failed SOS for: {text}"
        assert "108" in body["response"]
        assert "**" not in body["response"]


@pytest.mark.integration
def test_unclear_single_word_asks_clarification_instead_of_dosage(client):
    res = client.post(
        "/api/chat",
        json={
            "message": "paracitamol",
            "user_id": "guest_patient",
            "is_voice_mode": True,
            "language": "Hindi",
            "session_id": "ep_short_clarify_ci",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["needs_clarification"] is True
    assert body["cleaned_message"] == "Paracetamol"
    assert "500" not in body["response"] and "mg" not in body["response"].lower()


@pytest.mark.integration
def test_clinic_handoff_and_receptionist_slot_assignment(client):
    handoff_res = client.post(
        "/api/voice/clinic-handoff",
        json={
            "session_id": f"ep_voice_clinic_ci_{int(time.time() * 1000)}",
            "user_id": "guest_patient",
            "patient_label": "Son",
            "patient_age": "7 yrs",
            "language": "hi",
            "chief_complaints": "Fever, Headache",
            "duration": "kal se",
            "verified_allergies": [],
            "patient_summary": "बेटे (उम्र 7 yrs, कल से बुखार और सर दर्द)।",
            "receptionist_summary": "Patient: Son (7 yrs) | Chief Complaints: Fever, Headache | Duration: kal se",
            "clinic_name": "PHC Badlapur",
        },
    )
    assert handoff_res.status_code == 201
    handoff = handoff_res.json()["handoff"]
    hid = handoff["id"]
    assert handoff["status"] == "Confirmed & Sent"

    q_res = client.get("/api/voice/clinic-queue")
    assert q_res.status_code == 200
    assert any(row["id"] == hid for row in q_res.json()["queue"])

    slot_res = client.post(
        f"/api/voice/clinic-queue/{hid}/assign-slot",
        json={"assigned_slot": "11:30 AM Today", "clinic_name": "PHC Badlapur"},
    )
    assert slot_res.status_code == 200
    slot_body = slot_res.json()
    assert slot_body["handoff"]["status"] == "Slot Assigned"
    assert slot_body["handoff"]["queue_token"]
    assert "11:30 AM Today" in slot_body["spoken_confirmation"]


@pytest.mark.integration
def test_websocket_stream_stt_noise_discard_and_interim_fallback(client):
    with client.websocket_connect("/api/voice/stream-stt?language=auto") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "ready"

        ws.send_bytes(_make_pcm_fan_noise(16000, 80))
        ws.send_json({"action": "finish", "interim_text": ""})
        final_msg = ws.receive_json()
        assert final_msg["type"] == "final"
        assert final_msg["text"] == ""
        assert final_msg["reason"] == "silence_or_noise"

        ws.send_json({"action": "finish", "interim_text": "मला कालपासून ताप आहे आणि paracitamol घेतली"})
        final_mr = ws.receive_json()
        assert final_mr["type"] == "final"
        assert final_mr["detected_language"] == "mr"
        assert "Paracetamol" in final_mr["text"]


@pytest.mark.integration
def test_tts_synthesize_uses_mocked_engine_offline(client):
    res = client.post(
        "/api/voice/synthesize",
        json={"text": "Namaste from Arogya Setu", "language": "en", "voice_preference": "auto"},
    )
    assert res.status_code == 200
    assert res.content == b"ID3TEST"
