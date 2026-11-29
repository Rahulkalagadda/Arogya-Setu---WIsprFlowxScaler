"""
End-to-end backend & multilingual voice pipeline tests for SevaSetu Awaaz
(using synthetic non-patient test data only).
Covers:
- Existing regression suite (providers, consent gates, confidence-gated meds,
  unclear repeat, multilingual emergency interruption, multi-turn save/delete)
- Auto-detect initial state ('undetermined' before first speech)
- 3+ consecutive turns in Hindi, Hinglish, and Marathi
- Localized symptom display labels & natural first-person summaries
- Urdu-script rejection (never treats Urdu transcription as Hindi)
- Spoken TTS -> STT round-trip verification & trim_silence_pcm16
"""

import re
import struct
import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.services.awaaz_service import resolve_session_language_state
from app.services.transliteration_service import (
    devanagari_to_hinglish,
    hinglish_to_devanagari,
)
from app.services.voice_service import IndicSTTService


_DEVA_RE = re.compile(r"[\u0900-\u097F]")
_URDU_RE = re.compile(r"[\u0600-\u06FF]")


class TestSevaSetuAwaaz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_auto_detect_does_not_assume_english_before_speech(self):
        state = resolve_session_language_state(language_mode="auto", text="")
        self.assertEqual(state["detected_language"], "undetermined")
        self.assertEqual(state["response_language"], "undetermined")

    def test_health_and_provider_honesty(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["languages"], ["mr", "hi", "en"])

        providers = self.client.get("/api/awaaz/providers")
        self.assertEqual(providers.status_code, 200)
        pdata = providers.json()
        self.assertEqual(pdata["mvp_languages"], ["mr", "hi", "en"])
        self.assertTrue(pdata["supports_code_switching"])
        browser_provider = [
            p for p in pdata["stt"]["providers"] if p["id"] == "browser_speech_recognition"
        ][0]
        self.assertFalse(browser_provider["is_wispr_flow"])

    def test_consent_gates_enforced(self):
        r1 = self.client.post(
            "/api/awaaz/verify-transcript",
            json={"text": "I have fever", "language": "en", "consent_granted": False},
        )
        self.assertEqual(r1.status_code, 403)

        r2 = self.client.post(
            "/api/awaaz/process-turn",
            json={"text": "I have fever", "language": "en", "consent_granted": False},
        )
        self.assertEqual(r2.status_code, 403)

        csrf = self.client.get("/api/awaaz/csrf").json()["csrf_token"]
        r3 = self.client.post(
            "/api/awaaz/save-summary",
            headers={"X-Awaaz-CSRF": csrf},
            json={
                "session_id": "test_no_consent",
                "language": "en",
                "speaker_context": "myself",
                "confirmed_summary": "Fever for 2 days",
                "structured_extraction": {},
                "transcript": [],
                "user_confirmed": True,
                "save_consent": False,
            },
        )
        self.assertEqual(r3.status_code, 403)

    def test_confidence_gated_medicine_normalization(self):
        res_high = self.client.post(
            "/api/awaaz/verify-transcript",
            json={
                "text": "I took paracetamole for fever",
                "language": "en",
                "consent_granted": True,
            },
        )
        self.assertEqual(res_high.status_code, 200)
        self.assertIn("Paracetamol", res_high.json()["normalized_text"])

        res_uncertain = self.client.post(
            "/api/awaaz/verify-transcript",
            json={
                "text": "I took azithromcyn tablet for cough",
                "language": "en",
                "consent_granted": True,
            },
        )
        self.assertEqual(res_uncertain.status_code, 200)
        data = res_uncertain.json()
        self.assertIn("azithromcyn", data["normalized_text"])
        self.assertTrue(len(data["uncertain_terms"]) >= 1)
        self.assertEqual(data["uncertain_terms"][0]["possible_match"], "Azithral")

    def test_unclear_speech_asks_repeat(self):
        res = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "umm...",
                "language": "hi",
                "speaker_context": "myself",
                "history": [],
                "consent_granted": True,
            },
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["stage"], "needs_repeat")
        self.assertTrue(data["needs_repeat"])
        self.assertFalse(data["is_emergency"])
        self.assertTrue(_DEVA_RE.search(data["assistant_reply"]))

    def test_emergency_interruption_multilingual(self):
        cases = [
            ("en", "My father is having severe chest pain and sweating"),
            ("hi", "सीने में तेज दर्द हो रहा है"),
            ("mr", "श्वास घ्यायला त्रास होतोय आणि छातीत दुखतंय"),
        ]
        for lang, text in cases:
            res = self.client.post(
                "/api/awaaz/process-turn",
                json={
                    "text": text,
                    "language": lang,
                    "speaker_context": "family_member",
                    "subject_label": "Father",
                    "history": [],
                    "consent_granted": True,
                },
            )
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertTrue(data["is_emergency"], msg=f"Failed emergency detection for {lang}")
            self.assertEqual(data["stage"], "emergency")
            self.assertFalse(data["ready_for_summary"])
            numbers = [n["number"] for n in data["emergency"]["emergency_numbers"]]
            self.assertIn("112", numbers)
            self.assertIn("108", numbers)
            if lang in ("hi", "mr"):
                self.assertTrue(_DEVA_RE.search(data["assistant_reply"]))

    def test_multiturn_marathi_hindi_english_and_save_delete(self):
        t1 = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "मला कालपासून ताप आणि खोकला आहे",
                "language": "mr",
                "speaker_context": "myself",
                "history": [],
                "consent_granted": True,
            },
        )
        self.assertEqual(t1.status_code, 200)
        d1 = t1.json()
        self.assertEqual(d1["detected_language"], "mr")
        self.assertFalse(d1["is_emergency"])
        self.assertEqual(d1["structured_extraction"]["reported_symptoms"][0]["display_label"], "ताप")

        t2 = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "सौम्य ताप आहे आणि गोळी घेतली नाही",
                "language": "mr",
                "speaker_context": "myself",
                "session_language_state": d1["session_language_state"],
                "history": [
                    {"role": "user", "text": "मला कालपासून ताप आणि खोकला आहे"},
                    {"role": "assistant", "text": d1["assistant_reply"]},
                ],
                "consent_granted": True,
            },
        )
        self.assertEqual(t2.status_code, 200)
        d2 = t2.json()
        self.assertFalse(d2["is_emergency"])
        self.assertTrue(bool(d2["summary_text"]))

        owner_client = TestClient(app)
        other_client = TestClient(app)
        csrf_owner = owner_client.get("/api/awaaz/csrf").json()["csrf_token"]
        csrf_other = other_client.get("/api/awaaz/csrf").json()["csrf_token"]

        session_id = "test_awaaz_session_mr_001"

        # CSRF must be enforced on cookie-backed save
        no_csrf_res = owner_client.post(
            "/api/awaaz/save-summary",
            json={
                "session_id": session_id,
                "language": "mr",
                "speaker_context": "myself",
                "confirmed_summary": d2["summary_text"],
                "structured_extraction": d2["structured_extraction"],
                "transcript": [{"role": "user", "text": "मला कालपासून ताप आणि खोकला आहे"}],
                "user_confirmed": True,
                "save_consent": True,
            },
        )
        self.assertEqual(no_csrf_res.status_code, 403)

        save_res = owner_client.post(
            "/api/awaaz/save-summary",
            headers={"X-Awaaz-CSRF": csrf_owner},
            json={
                "session_id": session_id,
                "language": "mr",
                "speaker_context": "myself",
                "confirmed_summary": d2["summary_text"],
                "structured_extraction": d2["structured_extraction"],
                "transcript": [{"role": "user", "text": "मला कालपासून ताप आणि खोकला आहे"}],
                "user_confirmed": True,
                "save_consent": True,
            },
        )
        self.assertEqual(save_res.status_code, 200)
        save_payload = save_res.json()
        saved_id = save_payload["summary"]["id"]
        # Raw owner token must never be exposed in JSON body
        self.assertNotIn("access_token", save_payload)
        set_cookie_hdr = save_res.headers.get("set-cookie", "").lower()
        self.assertIn("awaaz_owner=", set_cookie_hdr)
        self.assertIn("httponly", set_cookie_hdr)
        self.assertIn("samesite=lax", set_cookie_hdr)

        # Unauthenticated / cross-owner client sees empty list & receives 403 on delete
        unauth_list = other_client.get("/api/awaaz/saved-summaries")
        self.assertEqual(unauth_list.status_code, 200)
        self.assertEqual(unauth_list.json()["summaries"], [])

        unauth_del = other_client.delete(
            f"/api/awaaz/saved-summaries/{saved_id}",
            headers={"X-Awaaz-CSRF": csrf_other},
        )
        self.assertEqual(unauth_del.status_code, 403)

        # Owner DELETE without CSRF fails cleanly with 403
        owner_del_no_csrf = owner_client.delete(f"/api/awaaz/saved-summaries/{saved_id}")
        self.assertEqual(owner_del_no_csrf.status_code, 403)

        # Valid owner cookie + CSRF sees and deletes summary cleanly
        list_res = owner_client.get("/api/awaaz/saved-summaries")
        self.assertEqual(list_res.status_code, 200)
        self.assertTrue(any(s["id"] == saved_id for s in list_res.json()["summaries"]))

        del_res = owner_client.delete(
            f"/api/awaaz/saved-summaries/{saved_id}",
            headers={"X-Awaaz-CSRF": csrf_owner},
        )
        self.assertEqual(del_res.status_code, 200)

    def test_consecutive_three_turns_hindi_hinglish_marathi(self):
        # 3 consecutive turns in Hindi (Auto mode)
        hi_turns = [
            "मुझे कल से बुखार है।",
            "सिरदर्द भी हो रहा है।",
            "कोई दवाई नहीं ली है।",
        ]
        state = None
        hist = []
        last_hi = None
        for utt in hi_turns:
            res = self.client.post(
                "/api/awaaz/process-turn",
                json={
                    "text": utt,
                    "language": "auto",
                    "session_language_state": state,
                    "speaker_context": "myself",
                    "history": hist,
                    "consent_granted": True,
                },
            ).json()
            self.assertEqual(res["response_language"], "hi")
            self.assertTrue(_DEVA_RE.search(res["assistant_reply"]))
            self.assertFalse(_URDU_RE.search(res["assistant_reply"]))
            self.assertEqual(res["tts_language"], "hi")
            self.assertIn("Swara", res["tts_voice"])
            state = res["session_language_state"]
            hist.extend([{"role": "user", "text": utt}, {"role": "assistant", "text": res["assistant_reply"]}])
            last_hi = res

        # Verify Hindi localized symptom labels & first-person summary
        labels_hi = [s["display_label"] for s in last_hi["structured_extraction"]["reported_symptoms"]]
        self.assertIn("बुखार", labels_hi)
        self.assertIn("सिरदर्द", labels_hi)
        self.assertTrue(last_hi["summary_text"].startswith("मुझे"))

        # 3 consecutive turns in Hinglish (Auto mode)
        hg_turns = [
            "Mujhe kal se fever hai",
            "Haan headache bhi ho raha hai",
            "Abhi tak koi dawai nahi li hai",
        ]
        state = None
        hist = []
        last_hg = None
        for utt in hg_turns:
            res = self.client.post(
                "/api/awaaz/process-turn",
                json={
                    "text": utt,
                    "language": "auto",
                    "session_language_state": state,
                    "speaker_context": "myself",
                    "history": hist,
                    "consent_granted": True,
                },
            ).json()
            self.assertEqual(res["response_language"], "hi")
            self.assertEqual(res["transcript_script"], "latn")
            self.assertFalse(_DEVA_RE.search(res["assistant_reply"]))
            self.assertFalse(_URDU_RE.search(res["assistant_reply"]))
            self.assertEqual(res["tts_language"], "hi")
            state = res["session_language_state"]
            hist.extend([{"role": "user", "text": utt}, {"role": "assistant", "text": res["assistant_reply"]}])
            last_hg = res

        self.assertTrue(last_hg["summary_text"].lower().startswith("mujhe"))

        # 3 consecutive turns in Marathi (Auto mode)
        mr_turns = [
            "मला कालपासून ताप येत आहे.",
            "डोकेदुखी पण आहे.",
            "औषध घेतले नाही.",
        ]
        state = None
        hist = []
        last_mr = None
        for utt in mr_turns:
            res = self.client.post(
                "/api/awaaz/process-turn",
                json={
                    "text": utt,
                    "language": "auto",
                    "session_language_state": state,
                    "speaker_context": "myself",
                    "history": hist,
                    "consent_granted": True,
                },
            ).json()
            self.assertEqual(res["response_language"], "mr")
            self.assertTrue(_DEVA_RE.search(res["assistant_reply"]))
            self.assertEqual(res["tts_language"], "mr")
            self.assertIn("Aarohi", res["tts_voice"])
            state = res["session_language_state"]
            hist.extend([{"role": "user", "text": utt}, {"role": "assistant", "text": res["assistant_reply"]}])
            last_mr = res

        labels_mr = [s["display_label"] for s in last_mr["structured_extraction"]["reported_symptoms"]]
        self.assertIn("ताप", labels_mr)
        self.assertIn("डोकेदुखी", labels_mr)
        self.assertTrue(last_mr["summary_text"].startswith("मला"))

    def test_mixed_code_switching_and_intentional_switch(self):
        t1 = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "मुझे बुखार और सिरदर्द है।",
                "language": "auto",
                "speaker_context": "myself",
                "history": [],
                "consent_granted": True,
            },
        ).json()
        self.assertEqual(t1["response_language"], "hi")

        # Short neutral continuation stays Hindi
        t2 = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "2 din",
                "language": "auto",
                "session_language_state": t1["session_language_state"],
                "speaker_context": "myself",
                "history": [
                    {"role": "user", "text": "मुझे बुखार और सिरदर्द है।"},
                    {"role": "assistant", "text": t1["assistant_reply"]},
                ],
                "consent_granted": True,
            },
        ).json()
        self.assertEqual(t2["response_language"], "hi")

        # Switch to Marathi + English code-switching
        t3 = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "मला कालपासून fever आणि cough येत आहे",
                "language": "auto",
                "session_language_state": t2["session_language_state"],
                "speaker_context": "myself",
                "history": [
                    {"role": "user", "text": "मुझे बुखार और सिरदर्द है।"},
                    {"role": "assistant", "text": t1["assistant_reply"]},
                ],
                "consent_granted": True,
            },
        ).json()
        self.assertEqual(t3["response_language"], "mr")
        self.assertTrue(_DEVA_RE.search(t3["assistant_reply"]))

    def test_transliteration_and_transcript_display_preferences(self):
        roman = devanagari_to_hinglish("मुझे दो दिन से फीवर आ रहा है।")
        self.assertIn("mujhe", roman.lower())
        self.assertIn("fever", roman.lower())
        self.assertFalse(_DEVA_RE.search(roman))
        self.assertFalse(_URDU_RE.search(roman))

        deva = hinglish_to_devanagari("Mujhe do din se bukhar hai")
        self.assertIn("मुझे", deva)
        self.assertIn("बुखार", deva)

        fmt = self.client.post(
            "/api/awaaz/format-transcript",
            json={
                "original_text": "मुझे दो दिन से बुखार है।",
                "display_pref": "hinglish",
                "detected_language": "hi",
            },
        )
        self.assertEqual(fmt.status_code, 200)
        fdata = fmt.json()
        self.assertEqual(fdata["original_transcript"], "मुझे दो दिन से बुखार है।")
        self.assertIn("bukhar", fdata["display_transcript"].lower())
        self.assertEqual(fdata["script"], "latn")

    def test_urdu_never_treated_as_hindi(self):
        det = IndicSTTService.detect_language_code("مجھے دو دن سے بخار ہے", whisper_lang="urdu")
        self.assertEqual(det, "ur")

        res = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "مجھے دو دن سے بخار ہے",
                "language": "auto",
                "speaker_context": "myself",
                "history": [],
                "consent_granted": True,
            },
        ).json()
        self.assertTrue(res.get("urdu_rejected"))
        self.assertTrue(res["needs_repeat"])
        self.assertEqual(res["normalized_text"], "")

    def test_pcm_trim_silence(self):
        silence = struct.pack("<8000h", *([0] * 8000))  # 0.5s silence
        speech = struct.pack("<8000h", *([1200 if i % 2 == 0 else -1200 for i in range(8000)]))
        raw = silence + speech + silence
        trimmed = IndicSTTService.trim_silence_pcm16(raw)
        self.assertTrue(len(trimmed) < len(raw))
        self.assertTrue(len(trimmed) >= len(speech))

    def test_tts_endpoint_and_spoken_audio_roundtrip(self):
        for lang_in, expected_voice_sub, txt in [
            ("hi", "Swara", "आपको दो दिन से बुखार है।"),
            ("hinglish", "Swara", "Achha, aapko do din se fever hai."),
            ("mr", "Aarohi", "तुम्हाला दोन दिवसांपासून ताप येत आहे."),
            ("en", "Neerja", "You have had a fever for two days."),
        ]:
            syn = self.client.post(
                "/api/voice/synthesize",
                json={"text": txt, "language": lang_in},
            )
            self.assertEqual(syn.status_code, 200)
            self.assertIn(expected_voice_sub, syn.headers.get("X-TTS-Voice", ""))
            self.assertTrue(len(syn.content) > 1000)

        # Spoken Hindi audio -> /api/voice/transcribe -> Devanagari Hindi, zero Urdu script -> process_turn -> Hindi reply + Swara TTS
        hi_audio = self.client.post(
            "/api/voice/synthesize",
            json={"text": "मुझे दो दिन से बुखार आ रहा है।", "language": "hi"},
        ).content
        tr_hi = self.client.post(
            "/api/voice/transcribe",
            files={"file": ("hi_sample.mp3", hi_audio, "audio/mpeg")},
            data={"language": "auto"},
        )
        self.assertEqual(tr_hi.status_code, 200)
        hi_json = tr_hi.json()
        self.assertEqual(hi_json["detected_language"], "hi")
        self.assertFalse(_URDU_RE.search(hi_json["text"]))
        self.assertTrue(_DEVA_RE.search(hi_json["text"]))

        turn_hi = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": hi_json["text"],
                "language": "auto",
                "session_language_state": hi_json["session_language_state"],
                "speaker_context": "myself",
                "history": [],
                "consent_granted": True,
            },
        ).json()
        self.assertEqual(turn_hi["response_language"], "hi")
        self.assertTrue(_DEVA_RE.search(turn_hi["assistant_reply"]))
        self.assertEqual(turn_hi["tts_language"], "hi")

        # Spoken Marathi audio -> /api/voice/transcribe -> Devanagari Marathi -> process_turn -> Marathi reply + Aarohi TTS
        mr_audio = self.client.post(
            "/api/voice/synthesize",
            json={"text": "मला कालपासून ताप आणि डोकेदुखी होत आहे.", "language": "mr"},
        ).content
        tr_mr = self.client.post(
            "/api/voice/transcribe",
            files={"file": ("mr_sample.mp3", mr_audio, "audio/mpeg")},
            data={"language": "auto"},
        )
        self.assertEqual(tr_mr.status_code, 200)
        mr_json = tr_mr.json()
        self.assertEqual(mr_json["detected_language"], "mr")
        self.assertTrue(_DEVA_RE.search(mr_json["text"]))

        turn_mr = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": mr_json["text"],
                "language": "auto",
                "session_language_state": mr_json["session_language_state"],
                "speaker_context": "myself",
                "history": [],
                "consent_granted": True,
            },
        ).json()
        self.assertEqual(turn_mr["response_language"], "mr")
        self.assertTrue(_DEVA_RE.search(turn_mr["assistant_reply"]))
        self.assertEqual(turn_mr["tts_language"], "mr")

    def test_clarification_question_cap_and_age_extraction(self):
        # Family member context extracts age
        fam_res = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "My father is 68 years old and has had body ache since yesterday",
                "language": "en",
                "speaker_context": "family_member",
                "subject_label": "Father",
                "history": [],
                "consent_granted": True,
            },
        )
        self.assertEqual(fam_res.status_code, 200)
        fam_data = fam_res.json()
        age_obj = fam_data["structured_extraction"].get("age")
        self.assertIsNotNone(age_obj)
        self.assertIn("68", age_obj["value"])

        # Hard cap on clarifications: at user_turn_count >= 4 without uncertain terms, move to summary_ready
        cap_res = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "Only mild discomfort right now",
                "language": "en",
                "speaker_context": "myself",
                "history": [
                    {"role": "user", "text": "I have mild stomach discomfort"},
                    {"role": "assistant", "text": "How long has it lasted?"},
                    {"role": "user", "text": "Since this morning"},
                    {"role": "assistant", "text": "Anything else?"},
                    {"role": "user", "text": "No"},
                    {"role": "assistant", "text": "Any medicines taken?"},
                ],
                "consent_granted": True,
            },
        )
        self.assertEqual(cap_res.status_code, 200)
        cap_data = cap_res.json()
        self.assertTrue(cap_data["ready_for_summary"])
        self.assertEqual(cap_data["stage"], "summary_ready")

    def test_validation_and_security_headers(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(health.headers.get("X-Frame-Options"), "DENY")

        too_long = self.client.post(
            "/api/awaaz/process-turn",
            json={
                "text": "a" * 2100,
                "language": "en",
                "consent_granted": True,
            },
        )
        self.assertEqual(too_long.status_code, 422)

        tts_too_long = self.client.post(
            "/api/voice/synthesize",
            json={"text": "a" * 2100, "language": "en"},
        )
        self.assertEqual(tts_too_long.status_code, 422)

        clean_too_long = self.client.post(
            "/api/voice/wispr-clean",
            json={"text": "a" * 2100, "language": "en"},
        )
        self.assertEqual(clean_too_long.status_code, 422)

    def test_legacy_migration_and_production_settings_validation(self):
        import asyncio
        from fastapi import Response
        from app.config.settings import Settings
        from app.routes.awaaz_routes import _set_security_cookie

        # Production settings MUST fail cleanly when secrets / DB / GROQ key are missing
        bad_prod = Settings(ENVIRONMENT="production", SECRET_KEY="", DATABASE_URL="", GROQ_API_KEY="", ALLOWED_ORIGINS="")
        with self.assertRaises(RuntimeError):
            bad_prod.validate_runtime_security()

        # Verify Secure attribute logic cleanly
        resp = Response()
        _set_security_cookie(resp, "test_cookie", "val", httponly=True)
        cookie_hdr = resp.headers.get("set-cookie", "").lower()
        self.assertIn("httponly", cookie_hdr)

        # Legacy token migration re-binds legacy row to HttpOnly cookie
        legacy_client = TestClient(app)
        csrf_tok = legacy_client.get("/api/awaaz/csrf").json()["csrf_token"]
        legacy_secret = "legacy_synthetic_token_001"
        sv = legacy_client.post(
            "/api/awaaz/save-summary",
            headers={"X-Awaaz-CSRF": csrf_tok, "X-Awaaz-Token": legacy_secret},
            json={
                "session_id": "legacy_mig_001",
                "language": "en",
                "speaker_context": "myself",
                "confirmed_summary": "Mild headache since morning",
                "structured_extraction": {"reported_symptoms": [{"value": "Headache", "status": "user_confirmed"}]},
                "transcript": [{"role": "user", "text": "Headache"}],
                "user_confirmed": True,
                "save_consent": True,
            },
        )
        self.assertEqual(sv.status_code, 200)
        mig_id = sv.json()["summary"]["id"]

        browser_client = TestClient(app)
        csrf_b = browser_client.get("/api/awaaz/csrf").json()["csrf_token"]
        mig = browser_client.post(
            "/api/awaaz/migrate-legacy-tokens",
            headers={"X-Awaaz-CSRF": csrf_b},
            json={"legacy_tokens": [legacy_secret]},
        )
        self.assertEqual(mig.status_code, 200)
        self.assertGreaterEqual(mig.json()["migrated_count"], 1)

        # Migrated browser cookie owns and can delete it; old legacy token no longer owns it
        self.assertEqual(
            legacy_client.delete(
                f"/api/awaaz/saved-summaries/{mig_id}",
                headers={"X-Awaaz-CSRF": csrf_tok, "X-Awaaz-Token": legacy_secret},
            ).status_code,
            403,
        )
        self.assertEqual(
            browser_client.delete(
                f"/api/awaaz/saved-summaries/{mig_id}",
                headers={"X-Awaaz-CSRF": csrf_b},
            ).status_code,
            200,
        )

    def test_rate_limiter_categories_failed_requests_and_proxy_spoof(self):
        import asyncio
        from types import SimpleNamespace
        from app.services.rate_limiter import SlidingWindowRateLimiter, resolve_client_ip
        from app.main import rate_limiter as app_rate_limiter

        # Trusted proxy isolation
        req_untrusted = SimpleNamespace(
            client=SimpleNamespace(host="198.51.100.99"),
            headers={"x-forwarded-for": "10.0.0.1"},
        )
        self.assertEqual(resolve_client_ip(req_untrusted, {"127.0.0.1"}), "198.51.100.99")

        req_trusted = SimpleNamespace(
            client=SimpleNamespace(host="127.0.0.1"),
            headers={"x-forwarded-for": "203.0.113.5, 127.0.0.1"},
        )
        self.assertEqual(resolve_client_ip(req_trusted, {"127.0.0.1"}), "203.0.113.5")

        # Redis failure falls back safely without crashing
        class _BrokenRedis:
            async def eval(self, *args, **kwargs):
                raise ConnectionError("Redis offline")

        lim = SlidingWindowRateLimiter(limits={"stt": 2})
        lim._redis_client = _BrokenRedis()
        ok1, cat1, rem1, _, mode1 = asyncio.run(lim.check("1.2.3.4", "/api/voice/transcribe"))
        self.assertTrue(ok1)
        self.assertEqual(cat1, "stt")
        self.assertEqual(rem1, 1)
        self.assertEqual(mode1, "memory_fallback")

        # Verify failed 403 requests consume rate limit quota until 429 triggers
        app_rate_limiter.clear()
        statuses = []
        for _ in range(32):
            r = self.client.post(
                "/api/awaaz/save-summary",
                json={"session_id": "rl_s", "confirmed_summary": "x", "user_confirmed": True, "save_consent": False},
            )
            statuses.append(r.status_code)
        app_rate_limiter.clear()
        self.assertTrue(all(s == 403 for s in statuses[:30]))
        self.assertEqual(statuses[30], 429)

    def test_natural_speech_eval_consent_and_script_hinglish(self):
        from pathlib import Path
        from tests.natural_speech_eval import (
            compute_script_aware_hinglish_wer,
            validate_manifest_entry,
        )

        # Consent and patient data safety enforcement
        tests_dir = Path(__file__).resolve().parent
        with self.assertRaises(PermissionError):
            validate_manifest_entry(
                {"id": "x", "consent_confirmed": False, "contains_patient_data": False, "file_path": "test_awaaz_flow.py"},
                tests_dir,
                allow_external=False,
            )
        with self.assertRaises(PermissionError):
            validate_manifest_entry(
                {"id": "x", "consent_confirmed": True, "contains_patient_data": True, "file_path": "test_awaaz_flow.py"},
                tests_dir,
                allow_external=False,
            )
        with self.assertRaises(PermissionError):
            validate_manifest_entry(
                {
                    "id": "x",
                    "consent_confirmed": True,
                    "contains_patient_data": False,
                    "authorized_for_external_stt": False,
                    "file_path": "test_awaaz_flow.py",
                },
                tests_dir,
                allow_external=True,
            )

        # Script-aware Hinglish WER reduces Devanagari mismatch cleanly
        wer_hg = compute_script_aware_hinglish_wer(
            "mujhe kal se fever aur weakness lag rahi hai",
            "मुझे कल से high fever और weakness लग रही है",
        )
        self.assertLess(wer_hg, 0.3)


if __name__ == "__main__":
    unittest.main()
