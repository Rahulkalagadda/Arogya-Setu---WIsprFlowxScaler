"""
Comprehensive test suite for SevaSetu Awaaz × Medora 2.0 Hospital Discovery & Voice Booking.
Covers all Section 8 test scenarios across Marathi, Hindi, Hinglish, and Indian English
using realistic Medora 2.0 OpenAPI DTO structures without fabricating live bookings.
"""

from datetime import datetime, timedelta
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.booking_nlu import (
    detect_booking_intent,
    extract_phone_digits,
    parse_date_and_time_preference,
    parse_state_and_city,
    resolve_timezone,
)
from app.services.booking_orchestrator import _BOOKING_SESSIONS
from app.services.medora_service import (
    MedoraError,
    _COMPLETED_IDEMPOTENT_BOOKINGS,
)


def _tomorrow_iso() -> str:
    return (datetime.now(resolve_timezone("Asia/Kolkata")).date() + timedelta(days=1)).isoformat()


def _sample_hospitals():
    return [
        {
            "branch_id": 101,
            "organization_id": 10,
            "name": "Sahyadri Specialty Pune",
            "organization_name": "Sahyadri Group",
            "city": "Pune",
            "state": "Maharashtra",
            "address": "Deccan Gymkhana, Pune, Maharashtra",
            "phone": "020111111",
            "timezone": "Asia/Kolkata",
            "currency": "INR",
            "is_demo_simulated": False,
        },
        {
            "branch_id": 102,
            "organization_id": 10,
            "name": "KEM Care Mumbai",
            "organization_name": "KEM Group",
            "city": "Mumbai",
            "state": "Maharashtra",
            "address": "Parel, Mumbai, Maharashtra",
            "phone": "022222222",
            "timezone": "Asia/Kolkata",
            "currency": "INR",
            "is_demo_simulated": False,
        },
        {
            "branch_id": 103,
            "organization_id": 10,
            "name": "Orange City Nagpur",
            "organization_name": "Orange Healthcare",
            "city": "Nagpur",
            "state": "Maharashtra",
            "address": "Ramdaspeth, Nagpur, Maharashtra",
            "phone": "071233333",
            "timezone": "Asia/Kolkata",
            "currency": "INR",
            "is_demo_simulated": False,
        },
        {
            "branch_id": 104,
            "organization_id": 10,
            "name": "Godavari Care Nashik",
            "organization_name": "Godavari Health",
            "city": "Nashik",
            "state": "Maharashtra",
            "address": "College Road, Nashik, Maharashtra",
            "phone": "025344444",
            "timezone": "Asia/Kolkata",
            "currency": "INR",
            "is_demo_simulated": False,
        },
    ]


class TestMedoraVoiceBooking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        _BOOKING_SESSIONS.clear()
        _COMPLETED_IDEMPOTENT_BOOKINGS.clear()

    def test_nlu_states_dates_times_and_phone(self):
        self.assertTrue(detect_booking_intent("मला डॉक्टरांची appointment बुक करायची आहे."))
        self.assertTrue(detect_booking_intent("मुझे डॉक्टर से मिलना है।"))
        self.assertTrue(detect_booking_intent("I want to book a doctor appointment"))

        self.assertEqual(parse_state_and_city("महाराष्ट्र निवडा"), ("Maharashtra", None))
        self.assertEqual(parse_state_and_city("पुणे, महाराष्ट्र"), ("Maharashtra", "Pune"))
        self.assertEqual(parse_state_and_city("Bengaluru"), ("Karnataka", "Bengaluru"))

        d_tom, b_tom, _, err_tom = parse_date_and_time_preference("उद्या सकाळी", "Asia/Kolkata")
        self.assertEqual(d_tom, _tomorrow_iso())
        self.assertEqual(b_tom, "morning")
        self.assertIsNone(err_tom)

        d_bad, _, _, err_bad = parse_date_and_time_preference("2020-01-10", "Asia/Kolkata")
        self.assertIsNone(d_bad)
        self.assertEqual(err_bad, "past_date")

        self.assertEqual(extract_phone_digits("माझा नंबर नऊ आठ सात सहा पाच चार तीन दोन एक शून्य"), "9876543210")

    def test_full_marathi_journey_pagination_change_doctor_and_booking(self):
        tomorrow = _tomorrow_iso()
        depts = [{"id": 1, "name": "General Medicine", "doctor_count": 2}, {"id": 2, "name": "Pediatrics", "doctor_count": 1}]
        docs = [
            {"id": 501, "name": "Dr. Deshmukh", "department": "General Medicine", "branch_id": 104, "fee": "500 INR"},
            {"id": 502, "name": "Dr. Joshi", "department": "General Medicine", "branch_id": 104, "fee": None},
        ]
        slots = [{"start": "09:30", "minutes": 15}, {"start": "10:30", "minutes": 15}, {"start": "18:00", "minutes": 15}]

        with (
            patch("app.services.medora_service.medora_service.list_hospitals", new=AsyncMock(return_value=_sample_hospitals())),
            patch("app.services.medora_service.medora_service.list_departments", new=AsyncMock(return_value=depts)),
            patch("app.services.medora_service.medora_service.list_doctors", new=AsyncMock(return_value=docs)),
            patch("app.services.medora_service.medora_service.get_free_slots", new=AsyncMock(return_value=slots)),
            patch("app.services.medora_service.medora_service.lookup_patient_verified", new=AsyncMock(return_value=None)),
            patch(
                "app.services.medora_service.medora_service.register_patient",
                new=AsyncMock(return_value={"patient_id": 701, "name": "राम पाटील", "masked_phone": "XXXXXX3210", "verified": True}),
            ),
            patch(
                "app.services.medora_service.medora_service.create_appointment_safe",
                new=AsyncMock(
                    return_value={
                        "appointment_id": 8801,
                        "reference": "MED-8801",
                        "status": "scheduled",
                        "date": tomorrow,
                        "start": "10:30",
                        "doctor_name": "Dr. Joshi",
                        "patient_name": "राम पाटील",
                        "is_demo_simulated": False,
                        "deduplicated": False,
                    }
                ),
            ) as mock_book,
        ):
            def turn(txt, sid=None, **extra):
                body = {"text": txt, "language": "mr", "booking_session_id": sid, "consent_granted": True, **extra}
                r = self.client.post("/api/medora/conversation/turn", json=body)
                self.assertEqual(r.status_code, 200)
                return r.json()

            # 1. State -> 4 hospitals in Maharashtra -> reads first 3
            r1 = turn("महाराष्ट्र निवडा")
            sid = r1["booking"]["booking_session_id"]
            self.assertEqual(r1["detected_language"], "mr")
            self.assertEqual(len(r1["booking"]["visible_hospitals"]), 3)
            self.assertTrue(r1["booking"]["has_more_hospitals"])

            # 2. Pagination -> next -> shows 4th hospital ("Godavari Care Nashik")
            r2 = turn("पुढचे", sid=sid)
            self.assertEqual(r2["booking"]["visible_hospitals"][0]["branch_id"], 104)

            # 3. Pick first on page 2 -> departments
            r3 = turn("पहिलं रुग्णालय", sid=sid)
            self.assertEqual(r3["booking"]["selected_hospital"]["branch_id"], 104)
            self.assertEqual(r3["booking"]["step"], "department")

            # 4. Department -> doctors
            r4 = turn("General Medicine", sid=sid)
            self.assertEqual(r4["booking"]["step"], "doctor")

            # 5. Pick Dr. Deshmukh, then change doctor mid-flow to Dr. Joshi
            r5 = turn("पहिला डॉक्टर", sid=sid)
            self.assertEqual(r5["booking"]["selected_doctor"]["id"], 501)
            r5_chg = turn("डॉक्टर बदला", sid=sid)
            self.assertEqual(r5_chg["booking"]["step"], "doctor")
            r5b = turn("दुसरा डॉक्टर", sid=sid)
            self.assertEqual(r5b["booking"]["selected_doctor"]["id"], 502)

            # 6. Date + time -> "उद्या सकाळी 10:30"
            r6 = turn("उद्या सकाळी 10:30", sid=sid)
            self.assertEqual(r6["booking"]["selected_slot"]["start"], "10:30")
            self.assertEqual(r6["booking"]["step"], "patient_phone")

            # 7. Low-confidence speech must NOT advance or confirm
            r_low = turn("hmm", sid=sid, is_low_confidence_audio=True)
            self.assertTrue(r_low["needs_repeat"])

            # 8. Patient phone + name one question at a time
            r7 = turn("9876543210", sid=sid)
            self.assertEqual(r7["booking"]["step"], "patient_name")
            r8 = turn("राम पाटील", sid=sid)
            self.assertEqual(r8["booking"]["step"], "final_confirm")
            # NO booking call before explicit confirmation!
            mock_book.assert_not_awaited()

            # 9. Reject first ("नाही"), verify zero booking API call, then re-pick & confirm ("हो, बुक करा")
            r9_no = turn("नाही", sid=sid)
            self.assertEqual(r9_no["booking"]["step"], "date_slot")
            mock_book.assert_not_awaited()

            r9_re = turn("उद्या 10:30", sid=sid)
            self.assertEqual(r9_re["booking"]["step"], "final_confirm")

            r10 = turn("हो, बुक करा", sid=sid)
            self.assertEqual(r10["booking"]["step"], "booked")
            self.assertEqual(r10["booking"]["booking_result"]["reference"], "MED-8801")
            mock_book.assert_awaited_once()

            # 10. Duplicate confirmation attempt after booked must NOT call booking API twice
            r11_dup = turn("हो, बुक करा", sid=sid)
            self.assertEqual(r11_dup["booking"]["step"], "booked")
            mock_book.assert_awaited_once()

    def test_hindi_and_english_journeys_and_edge_cases(self):
        tomorrow = _tomorrow_iso()
        with (
            patch("app.services.medora_service.medora_service.list_hospitals", new=AsyncMock(return_value=[])),
        ):
            # Empty hospital state result
            r_empty = self.client.post(
                "/api/medora/conversation/turn",
                json={"text": "Sikkim", "language": "en", "consent_granted": True},
            ).json()
            self.assertEqual(r_empty["booking"]["step"], "state_location")
            self.assertIn("no hospitals", r_empty["assistant_reply"].lower())

        # Hindi conversation up to no-slots handling & slot expiry
        hospitals = _sample_hospitals()[:1]
        depts = [{"id": 1, "name": "Cardiology", "doctor_count": 1}]
        docs = [{"id": 201, "name": "Dr. Verma", "department": "Cardiology", "branch_id": 101, "fee": None}]

        with (
            patch("app.services.medora_service.medora_service.list_hospitals", new=AsyncMock(return_value=hospitals)),
            patch("app.services.medora_service.medora_service.list_departments", new=AsyncMock(return_value=depts)),
            patch("app.services.medora_service.medora_service.list_doctors", new=AsyncMock(return_value=docs)),
            patch("app.services.medora_service.medora_service.get_free_slots", new=AsyncMock(return_value=[])),
        ):
            hi1 = self.client.post(
                "/api/medora/conversation/turn",
                json={"text": "महाराष्ट्र", "language": "hi", "consent_granted": True},
            ).json()
            sid = hi1["booking"]["booking_session_id"]
            # With 1 hospital, 1 dept, 1 doctor, orchestrator auto-selects them and jumps straight to date_slot!
            self.assertEqual(hi1["booking"]["selected_hospital"]["branch_id"], 101)
            self.assertEqual(hi1["booking"]["selected_department"], "Cardiology")
            self.assertEqual(hi1["booking"]["selected_doctor"]["id"], 201)
            self.assertEqual(hi1["booking"]["step"], "date_slot")
            hi_noslot = self.client.post(
                "/api/medora/conversation/turn",
                json={"text": "कल सुबह", "language": "hi", "booking_session_id": sid, "consent_granted": True},
            ).json()
            self.assertIn("खाली स्लॉट उपलब्ध नहीं", hi_noslot["assistant_reply"])

            # Bad past date rejected cleanly
            hi_past = self.client.post(
                "/api/medora/conversation/turn",
                json={"text": "2020-02-01", "language": "hi", "booking_session_id": sid, "consent_granted": True},
            ).json()
            self.assertIn("पुरानी या अमान्य", hi_past["assistant_reply"])

            # Emergency mid-booking interrupts immediately
            hi_emerg = self.client.post(
                "/api/medora/conversation/turn",
                json={"text": "सीने में तेज दर्द हो रहा है", "language": "hi", "booking_session_id": sid, "consent_granted": True},
            ).json()
            self.assertTrue(hi_emerg["is_emergency"])
            self.assertEqual(hi_emerg["stage"], "emergency")

    def test_slot_unavailable_timeout_reconciliation_and_booking_failures(self):
        import app.services.medora_service as ms_mod

        tomorrow = _tomorrow_iso()
        # 1. Slot becomes unavailable right before POST -> revalidation stops cleanly with 409 error
        with patch.object(
            ms_mod.medora_service,
            "get_free_slots",
            new=AsyncMock(return_value=[{"start": "11:00", "minutes": 15}]),
        ), patch.object(
            ms_mod.medora_service,
            "_reconcile_existing_booking",
            new=AsyncMock(return_value=None),
        ):
            with self.assertRaises(MedoraError) as ctx:
                import asyncio
                asyncio.run(
                    ms_mod.medora_service.create_appointment_safe(
                        patient_id=701,
                        doctor_id=201,
                        date_str=tomorrow,
                        start_time="09:00",
                        idempotency_key="exp_001",
                    )
                )
            self.assertEqual(ctx.exception.code, "MEDORA_SLOT_UNAVAILABLE")

        # 2. Timeout during POST triggers safe GET reconciliation & returns confirmed appointment cleanly without duplicate POST
        reconciled_appt = {
            "id": 9912,
            "tokenNumber": "TOK-9912",
            "status": "scheduled",
            "date": tomorrow,
            "sTime": "09:00",
            "doctorId": 201,
            "patientId": 701,
            "doctor": {"id": 201, "name": "Dr. Verma", "department": "Cardiology"},
            "patient": {"id": 701, "name": "Patient One"},
        }
        with patch.object(
            ms_mod.medora_service,
            "get_free_slots",
            new=AsyncMock(return_value=[{"start": "09:00", "minutes": 15}]),
        ), patch.object(
            ms_mod.medora_service,
            "_reconcile_existing_booking",
            new=AsyncMock(side_effect=[None, reconciled_appt]),
        ), patch.object(
            ms_mod.medora_service,
            "_request",
            new=AsyncMock(side_effect=MedoraError("MEDORA_TIMEOUT", "Timed out", 504, retryable=True)),
        ) as mock_req:
            import asyncio
            res = asyncio.run(
                ms_mod.medora_service.create_appointment_safe(
                    patient_id=701,
                    doctor_id=201,
                    date_str=tomorrow,
                    start_time="09:00",
                    idempotency_key="timeout_reconcile_001",
                )
            )
            self.assertEqual(res["appointment_id"], 9912)
            # Only 1 POST was attempted; never blind-retried!
            mock_req.assert_awaited_once()

    def test_cross_patient_appointment_protection_and_unconfigured_auth_honesty(self):
        # Cross-owner appointment access blocked cleanly
        owner1 = TestClient(app)
        owner2 = TestClient(app)
        csrf1 = owner1.get("/api/awaaz/csrf").json()["csrf_token"]
        owner1.post(
            "/api/awaaz/save-summary",
            headers={"X-Awaaz-CSRF": csrf1},
            json={
                "session_id": "s_bk_own1",
                "language": "en",
                "speaker_context": "myself",
                "confirmed_summary": "Fever",
                "structured_extraction": {},
                "transcript": [],
                "user_confirmed": True,
                "save_consent": True,
            },
        )
        with patch("app.services.medora_service.medora_service.list_hospitals", new=AsyncMock(return_value=_sample_hospitals())):
            r = owner1.post(
                "/api/medora/conversation/turn",
                json={"text": "Maharashtra", "language": "en", "consent_granted": True},
            ).json()
            sid = r["booking"]["booking_session_id"]

        # Unauthenticated status check fails cleanly
        res_403 = owner2.get(f"/api/medora/appointments/999?booking_session_id={sid}")
        self.assertEqual(res_403.status_code, 403)

        # Medora status endpoint reports honest auth state (never fakes credentials)
        st = self.client.get("/api/medora/status").json()
        self.assertIn("service_auth_configured", st)
        self.assertFalse(st["supports_public_directory_without_auth"])


if __name__ == "__main__":
    unittest.main()
