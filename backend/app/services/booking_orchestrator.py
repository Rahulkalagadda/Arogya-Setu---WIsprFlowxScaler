"""
Stateful Multilingual Voice Booking Orchestrator for SevaSetu Awaaz × Medora 2.0.
Supports Marathi (mr), Hindi (hi), Hinglish (hi latn), and Indian English (en).
Enforces:
- Emergency screening first on every turn
- Low-confidence / unclear repeat gate (never silently confirms uncertain speech)
- Complete Medora source-of-truth discovery (states, hospitals, departments, doctors, slots)
- Privacy-preserving patient lookup/registration (one question at a time)
- Mandatory full readback + explicit confirmation before calling Medora booking
- Idempotent booking & slot revalidation
"""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional
import uuid

from ..config.settings import get_settings
from .awaaz_service import resolve_session_language_state
from .booking_nlu import (
    INDIAN_STATES_AND_UTS,
    extract_phone_digits,
    localize_state_name,
    match_option_by_name,
    parse_confirmation_decision,
    parse_date_and_time_preference,
    parse_navigation_command,
    parse_state_and_city,
)
from .guardrail_service import GuardrailService
from .medora_service import MedoraError, medora_service
from .speech_providers import ConfidenceGatedNormalizer
from .transliteration_service import format_transcript_for_preference
from .voice_service import IndicTTSService

_PAGE_SIZE = 3

# Controlled demo catalog used ONLY when MEDORA_DEMO_FALLBACK=true explicitly.
_DEMO_HOSPITALS = [
    {
        "branch_id": 9001,
        "organization_id": 901,
        "name": "Sahyadri Demo Hospital Pune",
        "organization_name": "Medora Controlled Demo",
        "city": "Pune",
        "state": "Maharashtra",
        "address": "FC Road, Pune, Maharashtra (DEMO ONLY)",
        "phone": "",
        "timezone": "Asia/Kolkata",
        "currency": "INR",
        "is_demo_simulated": True,
    },
    {
        "branch_id": 9002,
        "organization_id": 901,
        "name": "City Care Demo Hospital Mumbai",
        "organization_name": "Medora Controlled Demo",
        "city": "Mumbai",
        "state": "Maharashtra",
        "address": "Dadar East, Mumbai, Maharashtra (DEMO ONLY)",
        "phone": "",
        "timezone": "Asia/Kolkata",
        "currency": "INR",
        "is_demo_simulated": True,
    },
]


@dataclass
class BookingSessionState:
    session_id: str
    owner_cookie_hash: Optional[str] = None
    step: str = "state_location"
    # step values: state_location | hospital | department | doctor | date_slot | patient_phone | patient_name | final_confirm | booked | cancelled
    state_name: Optional[str] = None
    city_name: Optional[str] = None
    hospitals: List[Dict[str, Any]] = field(default_factory=list)
    hospital_page: int = 0
    selected_hospital: Optional[Dict[str, Any]] = None
    departments: List[Dict[str, Any]] = field(default_factory=list)
    department_page: int = 0
    selected_department: Optional[str] = None
    doctors: List[Dict[str, Any]] = field(default_factory=list)
    doctor_page: int = 0
    selected_doctor: Optional[Dict[str, Any]] = None
    selected_date: Optional[str] = None
    time_bucket: Optional[str] = None
    slots: List[Dict[str, Any]] = field(default_factory=list)
    slot_page: int = 0
    selected_slot: Optional[Dict[str, Any]] = None
    patient_phone: Optional[str] = None
    patient_name: Optional[str] = None
    patient_record: Optional[Dict[str, Any]] = None
    reason: Optional[str] = None
    confirmation_idempotency_key: Optional[str] = None
    booking_result: Optional[Dict[str, Any]] = None
    last_prompt: str = ""
    is_demo_simulated: bool = False


_BOOKING_SESSIONS: Dict[str, BookingSessionState] = {}


def _is_hinglish_style(lang_state: Dict[str, Any]) -> bool:
    return lang_state.get("response_language") == "hi" and lang_state.get("transcript_script") == "latn"


def _msg(lang_state: Dict[str, Any], *, en: str, hi: str, hinglish: str, mr: str) -> str:
    resp = lang_state.get("response_language", "en")
    if resp == "mr":
        return mr
    if resp == "hi":
        return hinglish if _is_hinglish_style(lang_state) else hi
    return en


def _format_options_speech(items: List[str], lang_state: Dict[str, Any], has_more: bool) -> str:
    numbered = []
    for idx, label in enumerate(items, 1):
        numbered.append(f"{idx}) {label}")
    joined = "; ".join(numbered)
    if has_more:
        more_hint = _msg(
            lang_state,
            en="Say first, second, third, or say next for more options.",
            hi="पहला, दूसरा, तीसरा कहें, या और विकल्प सुनने के लिए अगला कहें।",
            hinglish="Pehla, dusra, teesra bolein, ya aur options ke liye next bolein.",
            mr="पहिला, दुसरा, तिसरा म्हणा किंवा पुढचे पर्याय ऐकण्यासाठी 'पुढचे' म्हणा.",
        )
    else:
        more_hint = _msg(
            lang_state,
            en="Please say the number or name of your choice.",
            hi="कृपया नंबर या नाम बताएं।",
            hinglish="Kripya number ya naam batayein.",
            mr="कृपया क्रमांक किंवा नाव सांगा.",
        )
    return f"{joined}. {more_hint}"


def _session_snapshot(sess: BookingSessionState) -> Dict[str, Any]:
    h_start = sess.hospital_page * _PAGE_SIZE
    d_start = sess.department_page * _PAGE_SIZE
    doc_start = sess.doctor_page * _PAGE_SIZE
    s_start = sess.slot_page * _PAGE_SIZE

    return {
        "booking_session_id": sess.session_id,
        "step": sess.step,
        "state": sess.state_name,
        "city": sess.city_name,
        "selected_hospital": sess.selected_hospital,
        "selected_department": sess.selected_department,
        "selected_doctor": sess.selected_doctor,
        "selected_date": sess.selected_date,
        "time_bucket": sess.time_bucket,
        "selected_slot": sess.selected_slot,
        "patient_name": sess.patient_name,
        "patient_masked_phone": f"XXXXXX{sess.patient_phone[-4:]}" if sess.patient_phone and len(sess.patient_phone) >= 4 else None,
        "patient_verified": bool(sess.patient_record),
        "visible_hospitals": sess.hospitals[h_start : h_start + _PAGE_SIZE],
        "has_more_hospitals": len(sess.hospitals) > h_start + _PAGE_SIZE,
        "visible_departments": sess.departments[d_start : d_start + _PAGE_SIZE],
        "has_more_departments": len(sess.departments) > d_start + _PAGE_SIZE,
        "visible_doctors": sess.doctors[doc_start : doc_start + _PAGE_SIZE],
        "has_more_doctors": len(sess.doctors) > doc_start + _PAGE_SIZE,
        "visible_slots": sess.slots[s_start : s_start + _PAGE_SIZE],
        "has_more_slots": len(sess.slots) > s_start + _PAGE_SIZE,
        "booking_result": sess.booking_result,
        "is_demo_simulated": sess.is_demo_simulated,
    }


def _medora_error_reply(err: MedoraError, lang_state: Dict[str, Any]) -> str:
    if err.code == "MEDORA_AUTH_UNCONFIGURED":
        return _msg(
            lang_state,
            en="Medora hospital service credentials are not configured on the backend yet, so live hospitals and bookings cannot be fetched.",
            hi="बैकएंड पर Medora सेवा लॉगिन कॉन्फ़िगर नहीं है, इसलिए लाइव अस्पताल और स्लॉट नहीं मिल सकते।",
            hinglish="Backend par Medora service login configure nahi hai, isliye live hospitals aur slots nahi mil sakte.",
            mr="बॅकएंडवर Medora सेवा लॉगिन सेट केलेले नाही, त्यामुळे थेट रुग्णालये आणि स्लॉट मिळू शकत नाहीत.",
        )
    if err.code == "MEDORA_TIMEOUT":
        return _msg(
            lang_state,
            en="Medora hospital system took too long to respond. Please try again in a moment.",
            hi="Medora सिस्टम से जवाब आने में समय लग रहा है। कृपया थोड़ी देर बाद फिर प्रयास करें।",
            hinglish="Medora system se response aane mein der lag rahi hai. Kripya thodi der baad try karein.",
            mr="Medora सिस्टीमकडून प्रतिसाद येण्यास वेळ लागत आहे. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
        )
    if err.code == "MEDORA_SLOT_UNAVAILABLE":
        return _msg(
            lang_state,
            en="That slot just became unavailable. Let me check the remaining free slots for you.",
            hi="यह समय अभी बुक हो गया है। मैं आपके लिए बाकी खाली स्लॉट देख रहा हूँ।",
            hinglish="Yeh slot abhi unavailable ho gaya hai. Main bache hue free slots check karta hoon.",
            mr="हा स्लॉट आत्ता उपलब्ध नाही राहिला. मी तुमच्यासाठी उरलेले मोकळे स्लॉट तपासत आहे.",
        )
    return _msg(
        lang_state,
        en=f"Could not complete Medora request: {err.message}",
        hi=f"Medora अनुरोध पूरा नहीं हो सका: {err.message}",
        hinglish=f"Medora request poori nahi ho saki: {err.message}",
        mr=f"Medora विनंती पूर्ण होऊ शकली नाही: {err.message}",
    )


class BookingOrchestrator:
    @staticmethod
    def get_or_create_session(
        booking_session_id: Optional[str],
        owner_cookie_hash: Optional[str] = None,
    ) -> BookingSessionState:
        if booking_session_id and booking_session_id in _BOOKING_SESSIONS:
            sess = _BOOKING_SESSIONS[booking_session_id]
            # Prevent cross-user hijacking of a bound booking session
            if sess.owner_cookie_hash and owner_cookie_hash and sess.owner_cookie_hash != owner_cookie_hash:
                raise PermissionError("Unauthorized access to this booking session.")
            if not sess.owner_cookie_hash and owner_cookie_hash:
                sess.owner_cookie_hash = owner_cookie_hash
            return sess

        sid = booking_session_id or f"bk_{uuid.uuid4().hex[:16]}"
        sess = BookingSessionState(session_id=sid, owner_cookie_hash=owner_cookie_hash)
        _BOOKING_SESSIONS[sid] = sess
        return sess

    @staticmethod
    def _prompt_for_step(sess: BookingSessionState, lang_state: Dict[str, Any]) -> str:
        if sess.step == "state_location":
            return _msg(
                lang_state,
                en="Which Indian state or city would you like to find a hospital in? For example, Maharashtra or Pune.",
                hi="आप किस राज्य या शहर में अस्पताल खोजना चाहते हैं? जैसे महाराष्ट्र या पुणे।",
                hinglish="Aap kis state ya city mein hospital dhoondhna chahte hain? Jaise Maharashtra ya Pune.",
                mr="तुम्हाला कोणत्या राज्यात किंवा शहरात रुग्णालय हवे आहे? उदाहरणार्थ महाराष्ट्र किंवा पुणे.",
            )
        if sess.step == "hospital":
            start = sess.hospital_page * _PAGE_SIZE
            chunk = sess.hospitals[start : start + _PAGE_SIZE]
            has_more = len(sess.hospitals) > start + _PAGE_SIZE
            labels = [
                f"{h['name']}" + (f" ({h['city']})" if h.get("city") else (f" ({h['address']})" if h.get("address") else ""))
                for h in chunk
            ]
            prefix = _msg(
                lang_state,
                en="Available hospitals: ",
                hi="उपलब्ध अस्पताल: ",
                hinglish="Available hospitals: ",
                mr="उपलब्ध रुग्णालये: ",
            )
            return prefix + _format_options_speech(labels, lang_state, has_more)

        if sess.step == "department":
            start = sess.department_page * _PAGE_SIZE
            chunk = sess.departments[start : start + _PAGE_SIZE]
            has_more = len(sess.departments) > start + _PAGE_SIZE
            labels = [d["name"] for d in chunk]
            prefix = _msg(
                lang_state,
                en="Available departments: ",
                hi="उपलब्ध विभाग: ",
                hinglish="Available departments: ",
                mr="उपलब्ध विभाग: ",
            )
            return prefix + _format_options_speech(labels, lang_state, has_more)

        if sess.step == "doctor":
            start = sess.doctor_page * _PAGE_SIZE
            chunk = sess.doctors[start : start + _PAGE_SIZE]
            has_more = len(sess.doctors) > start + _PAGE_SIZE
            labels = [
                f"{d['name']}" + (f" (Fee: {d['fee']})" if d.get("fee") else "")
                for d in chunk
            ]
            prefix = _msg(
                lang_state,
                en="Available doctors: ",
                hi="उपलब्ध डॉक्टर: ",
                hinglish="Available doctors: ",
                mr="उपलब्ध डॉक्टर: ",
            )
            return prefix + _format_options_speech(labels, lang_state, has_more)

        if sess.step == "date_slot":
            if sess.selected_date and sess.slots:
                start = sess.slot_page * _PAGE_SIZE
                chunk = sess.slots[start : start + _PAGE_SIZE]
                has_more = len(sess.slots) > start + _PAGE_SIZE
                labels = [f"{s['start']}" for s in chunk]
                prefix = _msg(
                    lang_state,
                    en=f"Free slots on {sess.selected_date}: ",
                    hi=f"{sess.selected_date} के लिए खाली समय: ",
                    hinglish=f"{sess.selected_date} ke liye free slots: ",
                    mr=f"{sess.selected_date} रोजी उपलब्ध वेळा: ",
                )
                return prefix + _format_options_speech(labels, lang_state, has_more)
            return _msg(
                lang_state,
                en="Which date and time would you like? For example, tomorrow morning or next Monday.",
                hi="आप किस तारीख और समय पर दिखाना चाहते हैं? जैसे कल सुबह या अगले सोमवार।",
                hinglish="Aap kis date aur time par dikhana chahte hain? Jaise kal subah ya next Monday.",
                mr="तुम्हाला कोणत्या तारखेला आणि वेळी भेटायचे आहे? उदाहरणार्थ उद्या सकाळी किंवा पुढच्या सोमवारी.",
            )

        if sess.step == "patient_phone":
            return _msg(
                lang_state,
                en="Please tell me the patient's 10-digit mobile number to check existing registration.",
                hi="कृपया मरीज का 10 अंकों का मोबाइल नंबर बताएं।",
                hinglish="Kripya patient ka 10-digit mobile number batayein.",
                mr="कृपया रुग्णाचा १० अंकी मोबाईल क्रमांक सांगा.",
            )

        if sess.step == "patient_name":
            return _msg(
                lang_state,
                en="Please tell me the patient's full name.",
                hi="कृपया मरीज का पूरा नाम बताएं।",
                hinglish="Kripya patient ka poora naam batayein.",
                mr="कृपया रुग्णाचे पूर्ण नाव सांगा.",
            )

        if sess.step == "final_confirm":
            hosp = (sess.selected_hospital or {}).get("name", "")
            dept = sess.selected_department or ""
            doc = (sess.selected_doctor or {}).get("name", "")
            fee = (sess.selected_doctor or {}).get("fee")
            slot_t = (sess.selected_slot or {}).get("start", "")
            fee_txt_en = f"Fee: {fee}." if fee else "Consultation fee: not listed in Medora."
            fee_txt_hi = f"शुल्क: {fee}।" if fee else "शुल्क की जानकारी Medora में उपलब्ध नहीं है।"
            fee_txt_mr = f"फी: {fee}." if fee else "तपासणी फीची माहिती Medora मध्ये दिलेली नाही."
            return _msg(
                lang_state,
                en=(
                    f"Please confirm these booking details: Hospital {hosp}, Department {dept}, "
                    f"Doctor {doc}, Patient {sess.patient_name}, Date {sess.selected_date} at {slot_t}. "
                    f"{fee_txt_en} Should I confirm this appointment?"
                ),
                hi=(
                    f"कृपया विवरण जांचें: अस्पताल {hosp}, विभाग {dept}, डॉक्टर {doc}, "
                    f"मरीज {sess.patient_name}, तारीख {sess.selected_date}, समय {slot_t}। "
                    f"{fee_txt_hi} क्या मैं यह अपॉइंटमेंट बुक कर दूँ?"
                ),
                hinglish=(
                    f"Kripya details confirm karein: Hospital {hosp}, Department {dept}, Doctor {doc}, "
                    f"Patient {sess.patient_name}, Date {sess.selected_date} at {slot_t}. "
                    f"{fee_txt_en} Kya main yeh appointment confirm kar doon?"
                ),
                mr=(
                    f"कृपया तपशील तपासा: रुग्णालय {hosp}, विभाग {dept}, डॉक्टर {doc}, "
                    f"रुग्ण {sess.patient_name}, तारीख {sess.selected_date}, वेळ {slot_t}. "
                    f"{fee_txt_mr} मी ही अपॉइंटमेंट बुक करू का?"
                ),
            )

        if sess.step == "booked" and sess.booking_result:
            br = sess.booking_result
            ref = br.get("reference") or br.get("appointment_id")
            demo_tag = " (DEMO ONLY)" if br.get("is_demo_simulated") else ""
            return _msg(
                lang_state,
                en=f"Your appointment{demo_tag} is confirmed! Reference: {ref}, Doctor {br.get('doctor_name')}, Date {br.get('date')} at {br.get('start')}.",
                hi=f"आपका अपॉइंटमेंट{demo_tag} बुक हो गया है! रेफरेंस नंबर: {ref}, डॉक्टर {br.get('doctor_name')}, तारीख {br.get('date')}, समय {br.get('start')}।",
                hinglish=f"Aapka appointment{demo_tag} confirm ho gaya hai! Reference: {ref}, Doctor {br.get('doctor_name')}, Date {br.get('date')} at {br.get('start')}.",
                mr=f"तुमची अपॉइंटमेंट{demo_tag} बुक झाली आहे! संदर्भ क्रमांक: {ref}, डॉक्टर {br.get('doctor_name')}, तारीख {br.get('date')}, वेळ {br.get('start')}.",
            )

        return _msg(
            lang_state,
            en="Booking was cancelled. You can start again anytime.",
            hi="बुकिंग रद्द कर दी गई है। आप कभी भी फिर से शुरू कर सकते हैं।",
            hinglish="Booking cancel kar di gayi hai. Aap kabhi bhi phir se shuru kar sakte hain.",
            mr="बुकिंग रद्द केली आहे. तुम्ही कधीही पुन्हा सुरू करू शकता.",
        )

    @staticmethod
    async def _load_hospitals(sess: BookingSessionState) -> List[Dict[str, Any]]:
        s = get_settings()
        query_state = None if sess.state_name == "__ALL__" else sess.state_name
        query_city = None if sess.state_name == "__ALL__" else sess.city_name
        try:
            hospitals = await medora_service.list_hospitals(state=query_state, city=query_city)
            sess.is_demo_simulated = False
            return hospitals
        except MedoraError as err:
            if s.MEDORA_DEMO_FALLBACK and err.code == "MEDORA_AUTH_UNCONFIGURED":
                st = (query_state or "").lower()
                sess.is_demo_simulated = True
                return [h for h in _DEMO_HOSPITALS if not st or st in h["state"].lower()]
            raise

    @staticmethod
    async def _advance_after_hospital(sess: BookingSessionState, lang_state: Dict[str, Any]) -> str:
        assert sess.selected_hospital is not None
        bid = sess.selected_hospital.get("branch_id")
        oid = sess.selected_hospital.get("organization_id")
        if sess.is_demo_simulated:
            sess.departments = [
                {"id": 1, "name": "General Medicine", "doctor_count": 1},
                {"id": 2, "name": "Pediatrics", "doctor_count": 1},
            ]
        else:
            sess.departments = await medora_service.list_departments(branch_id=bid, organization_id=oid)
        sess.department_page = 0
        sess.selected_department = None
        sess.selected_doctor = None
        sess.slots = []
        sess.selected_slot = None

        if not sess.departments:
            sess.step = "hospital"
            return _msg(
                lang_state,
                en="No departments were returned for this hospital in Medora. Please choose another hospital.",
                hi="इस अस्पताल के लिए Medora में कोई विभाग नहीं मिला। कृपया दूसरा अस्पताल चुनें।",
                hinglish="Is hospital ke liye Medora mein koi department nahi mila. Kripya doosra hospital chunein.",
                mr="या रुग्णालयासाठी Medora मध्ये कोणताही विभाग आढळला नाही. कृपया दुसरे रुग्णालय निवडा.",
            )
        if len(sess.departments) == 1:
            only_dept = sess.departments[0]["name"]
            sess.selected_department = only_dept
            intro = _msg(
                lang_state,
                en=f"Only {only_dept} is available here, so I selected it.",
                hi=f"यहाँ केवल {only_dept} विभाग उपलब्ध है, इसलिए मैंने इसे चुन लिया है।",
                hinglish=f"Yahan sirf {only_dept} department available hai, isliye maine ise select kar liya hai.",
                mr=f"येथे फक्त {only_dept} विभाग उपलब्ध आहे, त्यामुळे मी तो निवडला आहे.",
            )
            next_msg = await BookingOrchestrator._advance_after_department(sess, lang_state)
            return f"{intro} {next_msg}"
        sess.step = "department"
        return BookingOrchestrator._prompt_for_step(sess, lang_state)

    @staticmethod
    async def _advance_after_department(sess: BookingSessionState, lang_state: Dict[str, Any]) -> str:
        assert sess.selected_hospital is not None
        bid = sess.selected_hospital.get("branch_id")
        oid = sess.selected_hospital.get("organization_id")
        if sess.is_demo_simulated:
            sess.doctors = [
                {
                    "id": 9101,
                    "name": "Dr. Demo Kulkarni",
                    "department": sess.selected_department or "General Medicine",
                    "branch_id": bid,
                    "fee": None,
                    "is_demo_simulated": True,
                }
            ]
        else:
            sess.doctors = await medora_service.list_doctors(
                branch_id=bid,
                department=sess.selected_department,
                organization_id=oid,
            )
        sess.doctor_page = 0
        sess.selected_doctor = None
        sess.slots = []
        sess.selected_slot = None

        if not sess.doctors:
            sess.step = "department"
            return _msg(
                lang_state,
                en=f"No doctors found in {sess.selected_department} at this hospital. Please pick another department.",
                hi=f"इस अस्पताल के {sess.selected_department} विभाग में कोई डॉक्टर नहीं मिला। कृपया दूसरा विभाग चुनें।",
                hinglish=f"Is hospital ke {sess.selected_department} department mein koi doctor nahi mila. Kripya doosra department chunein.",
                mr=f"या रुग्णालयाच्या {sess.selected_department} विभागात डॉक्टर उपलब्ध नाहीत. कृपया दुसरा विभाग निवडा.",
            )
        if len(sess.doctors) == 1:
            only_doc = sess.doctors[0]
            sess.selected_doctor = only_doc
            sess.step = "date_slot"
            intro = _msg(
                lang_state,
                en=f"{only_doc['name']} is available in {sess.selected_department}, so I selected them.",
                hi=f"{sess.selected_department} में केवल {only_doc['name']} उपलब्ध हैं, इसलिए मैंने उन्हें चुन लिया है।",
                hinglish=f"{sess.selected_department} mein sirf {only_doc['name']} available hain, isliye maine unhe select kar liya hai.",
                mr=f"{sess.selected_department} मध्ये फक्त {only_doc['name']} उपलब्ध आहेत, त्यामुळे मी त्यांना निवडले आहे.",
            )
            return f"{intro} {BookingOrchestrator._prompt_for_step(sess, lang_state)}"
        sess.step = "doctor"
        return BookingOrchestrator._prompt_for_step(sess, lang_state)

    @staticmethod
    async def _fetch_and_filter_slots(
        sess: BookingSessionState,
        target_date: str,
        bucket: Optional[str],
        exact_hhmm: Optional[str],
        lang_state: Dict[str, Any],
    ) -> str:
        assert sess.selected_hospital is not None and sess.selected_doctor is not None
        bid = sess.selected_hospital.get("branch_id")
        oid = sess.selected_hospital.get("organization_id")
        if sess.is_demo_simulated:
            all_slots = [
                {"start": "10:00", "minutes": 15, "is_demo_simulated": True},
                {"start": "11:30", "minutes": 15, "is_demo_simulated": True},
                {"start": "17:00", "minutes": 15, "is_demo_simulated": True},
            ]
        else:
            all_slots = await medora_service.get_free_slots(
                date_str=target_date,
                doctor_id=int(sess.selected_doctor["id"]),
                branch_id=bid,
                organization_id=oid,
            )

        if not all_slots:
            sess.selected_date = None
            sess.slots = []
            sess.selected_slot = None
            return _msg(
                lang_state,
                en=f"No free slots are available on {target_date}. Please say another date like tomorrow or next Monday.",
                hi=f"{target_date} को कोई खाली स्लॉट उपलब्ध नहीं है। कृपया कोई अन्य तारीख बताएं।",
                hinglish=f"{target_date} ko koi free slot available nahi hai. Kripya koi aur date batayein.",
                mr=f"{target_date} रोजी कोणताही मोकळा स्लॉट उपलब्ध नाही. कृपया दुसरी तारीख सांगा.",
            )

        filtered = all_slots
        if bucket == "morning":
            sub = [s for s in all_slots if s["start"] < "12:00"]
            if sub:
                filtered = sub
        elif bucket == "afternoon":
            sub = [s for s in all_slots if "12:00" <= s["start"] < "17:00"]
            if sub:
                filtered = sub
        elif bucket == "evening":
            sub = [s for s in all_slots if s["start"] >= "17:00"]
            if sub:
                filtered = sub

        sess.selected_date = target_date
        sess.time_bucket = bucket
        sess.slots = filtered
        sess.slot_page = 0

        # If exact spoken time matches or only one slot is free, select it automatically
        if exact_hhmm:
            exact = next((s for s in filtered if s["start"] == exact_hhmm), None)
            if exact:
                sess.selected_slot = exact
                return await BookingOrchestrator._advance_after_slot(sess, lang_state)

        if len(filtered) == 1:
            only_slot = filtered[0]
            sess.selected_slot = only_slot
            intro = _msg(
                lang_state,
                en=f"Only {only_slot['start']} is available on {target_date}, so I selected it.",
                hi=f"{target_date} को केवल {only_slot['start']} का समय खाली है, इसलिए मैंने इसे चुन लिया है।",
                hinglish=f"{target_date} ko sirf {only_slot['start']} ka slot available hai, isliye maine ise select kar liya hai.",
                mr=f"{target_date} रोजी फक्त {only_slot['start']} ही वेळ उपलब्ध आहे, त्यामुळे मी ती निवडली आहे.",
            )
            next_msg = await BookingOrchestrator._advance_after_slot(sess, lang_state)
            return f"{intro} {next_msg}"

        return BookingOrchestrator._prompt_for_step(sess, lang_state)

    @staticmethod
    async def _advance_after_slot(sess: BookingSessionState, lang_state: Dict[str, Any]) -> str:
        if sess.patient_record and sess.patient_phone and sess.patient_name:
            sess.step = "final_confirm"
        elif sess.patient_phone:
            sess.step = "patient_name"
        else:
            sess.step = "patient_phone"
        return BookingOrchestrator._prompt_for_step(sess, lang_state)

    @staticmethod
    async def _execute_confirmed_booking(sess: BookingSessionState, lang_state: Dict[str, Any]) -> str:
        if not (sess.selected_hospital and sess.selected_doctor and sess.selected_slot and sess.selected_date and sess.patient_record):
            sess.step = "state_location"
            return _msg(
                lang_state,
                en="Some booking details are missing. Let's verify them first.",
                hi="बुकिंग के कुछ विवरण अधूरे हैं। कृपया फिर से जांचें।",
                hinglish="Booking ki kuch details missing hain. Chaliye pehle check karte hain.",
                mr="बुकिंगचे काही तपशील अपूर्ण आहेत. आपण ते पुन्हा तपासूया.",
            )

        if not sess.confirmation_idempotency_key:
            sess.confirmation_idempotency_key = f"{sess.session_id}:{sess.selected_doctor['id']}:{sess.selected_date}:{sess.selected_slot['start']}"

        if sess.is_demo_simulated:
            sess.booking_result = {
                "appointment_id": 99001,
                "reference": "DEMO-99001",
                "status": "scheduled",
                "date": sess.selected_date,
                "start": sess.selected_slot["start"],
                "doctor_name": sess.selected_doctor["name"],
                "patient_name": sess.patient_name,
                "is_demo_simulated": True,
                "deduplicated": False,
            }
            sess.step = "booked"
            return BookingOrchestrator._prompt_for_step(sess, lang_state)

        try:
            booked = await medora_service.create_appointment_safe(
                patient_id=sess.patient_record["patient_id"],
                doctor_id=int(sess.selected_doctor["id"]),
                date_str=sess.selected_date,
                start_time=sess.selected_slot["start"],
                minutes=int(sess.selected_slot.get("minutes") or 15),
                department=sess.selected_department,
                reason=sess.reason or "OPD Consultation via SevaSetu Awaaz",
                branch_id=sess.selected_hospital.get("branch_id"),
                organization_id=sess.selected_hospital.get("organization_id"),
                idempotency_key=sess.confirmation_idempotency_key,
            )
            sess.booking_result = booked
            sess.step = "booked"
            return BookingOrchestrator._prompt_for_step(sess, lang_state)
        except MedoraError as err:
            if err.code == "MEDORA_SLOT_UNAVAILABLE":
                sess.slots = err.details.get("available_slots") or []
                sess.slot_page = 0
                sess.selected_slot = None
                sess.confirmation_idempotency_key = None
                sess.step = "date_slot"
                if sess.slots:
                    return _medora_error_reply(err, lang_state) + " " + BookingOrchestrator._prompt_for_step(sess, lang_state)
                sess.selected_date = None
                return _msg(
                    lang_state,
                    en="That slot just became unavailable and no slots remain on that day. Please choose another date.",
                    hi="वह स्लॉट अभी समाप्त हो गया और इस तारीख पर कोई स्लॉट शेष नहीं है। कृपया दूसरी तारीख बताएं।",
                    hinglish="Woh slot abhi book ho gaya aur us din koi aur slot nahi bacha. Kripya doosri date batayein.",
                    mr="तो स्लॉट आत्ता उपलब्ध नाही आणि या दिवशी दुसरे स्लॉट शिल्लक नाहीत. कृपया दुसरी तारीख सांगा.",
                )
            return _medora_error_reply(err, lang_state)

    @staticmethod
    async def process_turn(
        *,
        text: str,
        language: str,
        consent_granted: bool,
        booking_session_id: Optional[str] = None,
        owner_cookie_hash: Optional[str] = None,
        session_language_state: Optional[Dict[str, Any]] = None,
        transcript_display_pref: str = "auto",
        is_low_confidence_audio: bool = False,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not consent_granted:
            raise PermissionError("Explicit consent is required before voice booking.")

        clean_in = (text or "").strip()
        lang_state = resolve_session_language_state(
            language_mode=language,
            text=clean_in,
            previous_state=session_language_state,
            transcript_display_pref=transcript_display_pref,
        )
        effective_resp_lang = (
            lang_state["response_language"] if lang_state["response_language"] in ("hi", "mr", "en") else "en"
        )
        eval_lang_state = dict(lang_state)
        if eval_lang_state["response_language"] == "undetermined":
            eval_lang_state["response_language"] = effective_resp_lang

        # 1. Emergency screening ALWAYS overrides booking
        emerg = GuardrailService.check_emergency(clean_in, lang_code=effective_resp_lang)
        if emerg.get("is_emergency"):
            tts_voice = IndicTTSService._resolve_indic_voice(effective_resp_lang, "auto")
            return {
                "stage": "emergency",
                "is_emergency": True,
                "emergency": emerg,
                "assistant_reply": emerg["voice_override_response"],
                "detected_language": lang_state["detected_language"],
                "response_language": lang_state["response_language"],
                "transcript_script": lang_state["transcript_script"],
                "session_language_state": lang_state,
                "tts_language": effective_resp_lang,
                "tts_voice": tts_voice,
                "booking": None,
            }

        sess = BookingOrchestrator.get_or_create_session(booking_session_id, owner_cookie_hash)
        if reason and not sess.reason:
            sess.reason = reason[:500]

        # 2. Low-confidence / unclear ASR gate (never guess or confirm on noisy speech)
        norm = await ConfidenceGatedNormalizer.normalize(clean_in, language)
        has_urdu = bool(re.search(r"[\u0600-\u06FF]", clean_in))
        if is_low_confidence_audio or has_urdu or not clean_in:
            reply = _msg(
                eval_lang_state,
                en="I did not hear that clearly. Please speak again slowly.",
                hi="मुझे ठीक से सुनाई नहीं दिया। कृपया धीरे और साफ दोहराएं।",
                hinglish="Mujhe saaf sunai nahi diya. Kripya dheere se dobara bolein.",
                mr="मला स्पष्ट ऐकू आले नाही. कृपया हळू आणि स्पष्ट पुन्हा सांगा.",
            )
            tts_voice = IndicTTSService._resolve_indic_voice(effective_resp_lang, "auto")
            return {
                "stage": "needs_repeat",
                "is_emergency": False,
                "needs_repeat": True,
                "assistant_reply": reply,
                "detected_language": lang_state["detected_language"],
                "response_language": lang_state["response_language"],
                "transcript_script": lang_state["transcript_script"],
                "session_language_state": lang_state,
                "tts_language": effective_resp_lang,
                "tts_voice": tts_voice,
                "booking": _session_snapshot(sess),
            }

        formatted = format_transcript_for_preference(
            norm.normalized_text,
            display_pref=transcript_display_pref if transcript_display_pref != "auto" else ("hinglish" if _is_hinglish_style(lang_state) else "auto"),
            detected_language=lang_state["detected_language"],
        )

        # 3. Check global navigation / change / repeat / cancel commands
        nav = parse_navigation_command(clean_in)
        reply = ""
        medora_error_code = None

        try:
            if nav == "cancel":
                sess.step = "cancelled"
                reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            elif nav == "repeat":
                reply = sess.last_prompt or BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            elif nav == "change_hospital":
                sess.selected_hospital = None
                sess.selected_department = None
                sess.selected_doctor = None
                sess.selected_slot = None
                sess.confirmation_idempotency_key = None
                sess.step = "hospital" if sess.hospitals else "state_location"
                reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            elif nav == "change_department":
                sess.selected_department = None
                sess.selected_doctor = None
                sess.selected_slot = None
                sess.confirmation_idempotency_key = None
                sess.step = "department" if sess.departments else "hospital"
                reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            elif nav == "change_doctor":
                sess.selected_doctor = None
                sess.selected_slot = None
                sess.confirmation_idempotency_key = None
                sess.step = "doctor" if sess.doctors else "department"
                reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            elif nav == "change_slot":
                sess.selected_slot = None
                sess.selected_date = None
                sess.slots = []
                sess.confirmation_idempotency_key = None
                sess.step = "date_slot"
                reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            elif nav == "next":
                if sess.step == "hospital" and (sess.hospital_page + 1) * _PAGE_SIZE < len(sess.hospitals):
                    sess.hospital_page += 1
                elif sess.step == "department" and (sess.department_page + 1) * _PAGE_SIZE < len(sess.departments):
                    sess.department_page += 1
                elif sess.step == "doctor" and (sess.doctor_page + 1) * _PAGE_SIZE < len(sess.doctors):
                    sess.doctor_page += 1
                elif sess.step == "date_slot" and (sess.slot_page + 1) * _PAGE_SIZE < len(sess.slots):
                    sess.slot_page += 1
                reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            else:
                # Step-specific processing
                if sess.step == "state_location":
                    state_name, city_name = parse_state_and_city(clean_in)
                    if not state_name and not city_name:
                        # If user simply initiated booking ("I want to book an appointment"), prompt cleanly for state
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
                    else:
                        sess.state_name = state_name
                        sess.city_name = city_name
                        hospitals = await BookingOrchestrator._load_hospitals(sess)
                        sess.hospitals = hospitals
                        sess.hospital_page = 0
                        if not hospitals:
                            st_label = localize_state_name(state_name or city_name or "", effective_resp_lang)
                            unfiltered = []
                            if state_name != "__ALL__" and not sess.is_demo_simulated:
                                try:
                                    unfiltered = await medora_service.list_hospitals()
                                except MedoraError:
                                    unfiltered = []
                            if unfiltered:
                                reply = _msg(
                                    eval_lang_state,
                                    en=f"No hospitals in Medora list {st_label} in their address, though {len(unfiltered)} Medora hospitals are available (e.g. {unfiltered[0]['name']}). Say 'show all' to hear them, or try another state.",
                                    hi=f"{st_label} पते के साथ Medora में कोई अस्पताल नहीं मिला, लेकिन Medora में {len(unfiltered)} अस्पताल उपलब्ध हैं (जैसे {unfiltered[0]['name']})। उन्हें सुनने के लिए 'सभी दिखाओ' कहें या दूसरा राज्य बताएं।",
                                    hinglish=f"{st_label} address ke saath Medora mein koi hospital nahi mila, par {len(unfiltered)} Medora hospitals available hain (jaise {unfiltered[0]['name']}). Unhe sunne ke liye 'show all' bolein ya doosra state batayein.",
                                    mr=f"{st_label} पत्त्यासह Medora मध्ये रुग्णालय आढळले नाही, पण Medora मध्ये {len(unfiltered)} रुग्णालये उपलब्ध आहेत (उदा. {unfiltered[0]['name']}). ती ऐकण्यासाठी 'सर्व दाखवा' म्हणा किंवा दुसरे राज्य सांगा.",
                                )
                            else:
                                reply = _msg(
                                    eval_lang_state,
                                    en=f"No hospitals were found in Medora for {st_label}. Please say another Indian state or city.",
                                    hi=f"{st_label} के लिए Medora में कोई अस्पताल नहीं मिला। कृपया किसी अन्य राज्य या शहर का नाम बताएं।",
                                    hinglish=f"{st_label} ke liye Medora mein koi hospital nahi mila. Kripya koi aur state ya city batayein.",
                                    mr=f"{st_label} साठी Medora मध्ये कोणतेही रुग्णालय आढळले नाही. कृपया दुसरे राज्य किंवा शहर सांगा.",
                                )
                        elif len(hospitals) == 1:
                            only_hosp = hospitals[0]
                            sess.selected_hospital = only_hosp
                            intro = _msg(
                                eval_lang_state,
                                en=f"{only_hosp['name']} is available, so I selected it.",
                                hi=f"{only_hosp['name']} अस्पताल उपलब्ध है, इसलिए मैंने इसे चुन लिया है।",
                                hinglish=f"{only_hosp['name']} available hai, isliye maine ise select kar liya hai.",
                                mr=f"{only_hosp['name']} हे रुग्णालय उपलब्ध आहे, त्यामुळे मी ते निवडले आहे.",
                            )
                            next_msg = await BookingOrchestrator._advance_after_hospital(sess, eval_lang_state)
                            reply = f"{intro} {next_msg}"
                        else:
                            sess.step = "hospital"
                            reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                elif sess.step == "hospital":
                    start = sess.hospital_page * _PAGE_SIZE
                    page_items = sess.hospitals[start : start + _PAGE_SIZE]
                    idx = match_option_by_name(clean_in, page_items, ("name", "city", "address"))
                    if idx is None:
                        idx = match_option_by_name(clean_in, sess.hospitals, ("name", "city", "address"))
                        if idx is not None:
                            sess.selected_hospital = sess.hospitals[idx]
                    else:
                        sess.selected_hospital = page_items[idx]

                    if sess.selected_hospital:
                        reply = await BookingOrchestrator._advance_after_hospital(sess, eval_lang_state)
                    else:
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                elif sess.step == "department":
                    start = sess.department_page * _PAGE_SIZE
                    page_items = sess.departments[start : start + _PAGE_SIZE]
                    idx = match_option_by_name(clean_in, page_items, ("name", "description"))
                    if idx is None:
                        idx_all = match_option_by_name(clean_in, sess.departments, ("name", "description"))
                        if idx_all is not None:
                            sess.selected_department = sess.departments[idx_all]["name"]
                    else:
                        sess.selected_department = page_items[idx]["name"]

                    if sess.selected_department:
                        reply = await BookingOrchestrator._advance_after_department(sess, eval_lang_state)
                    else:
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                elif sess.step == "doctor":
                    start = sess.doctor_page * _PAGE_SIZE
                    page_items = sess.doctors[start : start + _PAGE_SIZE]
                    idx = match_option_by_name(clean_in, page_items, ("name", "department"))
                    if idx is None:
                        idx_all = match_option_by_name(clean_in, sess.doctors, ("name", "department"))
                        if idx_all is not None:
                            sess.selected_doctor = sess.doctors[idx_all]
                    else:
                        sess.selected_doctor = page_items[idx]

                    if sess.selected_doctor:
                        sess.step = "date_slot"
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
                    else:
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                elif sess.step == "date_slot":
                    tz = (sess.selected_hospital or {}).get("timezone") or "Asia/Kolkata"
                    iso_date, bucket, exact_hhmm, dt_err = parse_date_and_time_preference(clean_in, tz)

                    if dt_err in ("past_date", "invalid_date"):
                        reply = _msg(
                            eval_lang_state,
                            en="That date is in the past or invalid. Please say an upcoming date like tomorrow or next Monday.",
                            hi="यह तारीख पुरानी या अमान्य है। कृपया आने वाली तारीख बताएं, जैसे कल या अगला सोमवार।",
                            hinglish="Yeh date purani ya invalid hai. Kripya aane wali date bolein, jaise kal ya next Monday.",
                            mr="ही तारीख मागील किंवा चुकीची आहे. कृपया पुढची तारीख सांगा, जसे उद्या किंवा पुढचा सोमवार.",
                        )
                    elif iso_date:
                        reply = await BookingOrchestrator._fetch_and_filter_slots(
                            sess, iso_date, bucket, exact_hhmm, eval_lang_state
                        )
                    elif sess.slots:
                        start = sess.slot_page * _PAGE_SIZE
                        page_slots = sess.slots[start : start + _PAGE_SIZE]
                        idx = match_option_by_name(clean_in, page_slots, ("start",))
                        if idx is not None:
                            sess.selected_slot = page_slots[idx]
                            reply = await BookingOrchestrator._advance_after_slot(sess, eval_lang_state)
                        elif exact_hhmm:
                            exact = next((s for s in sess.slots if s["start"] == exact_hhmm), None)
                            if exact:
                                sess.selected_slot = exact
                                reply = await BookingOrchestrator._advance_after_slot(sess, eval_lang_state)
                            else:
                                reply = _msg(
                                    eval_lang_state,
                                    en=f"{exact_hhmm} is not open. " + BookingOrchestrator._prompt_for_step(sess, eval_lang_state),
                                    hi=f"{exact_hhmm} का स्लॉट खाली नहीं है। " + BookingOrchestrator._prompt_for_step(sess, eval_lang_state),
                                    hinglish=f"{exact_hhmm} ka slot free nahi hai. " + BookingOrchestrator._prompt_for_step(sess, eval_lang_state),
                                    mr=f"{exact_hhmm} ची वेळ मोकळी नाही. " + BookingOrchestrator._prompt_for_step(sess, eval_lang_state),
                                )
                        else:
                            reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
                    else:
                        reply = _msg(
                            eval_lang_state,
                            en="Please say which date you prefer, such as tomorrow morning or Monday.",
                            hi="कृपया तारीख बताएं, जैसे कल सुबह या सोमवार।",
                            hinglish="Kripya date batayein, jaise kal subah ya Monday.",
                            mr="कृपया तारीख सांगा, जसे उद्या सकाळी किंवा सोमवार.",
                        )

                elif sess.step == "patient_phone":
                    digits = extract_phone_digits(clean_in)
                    if not digits:
                        reply = _msg(
                            eval_lang_state,
                            en="Please provide a valid 10-digit Indian mobile number.",
                            hi="कृपया सही 10 अंकों का मोबाइल नंबर बताएं।",
                            hinglish="Kripya sahi 10-digit mobile number batayein.",
                            mr="कृपया अचूक १० अंकी मोबाईल क्रमांक सांगा.",
                        )
                    else:
                        sess.patient_phone = digits
                        sess.step = "patient_name"
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                elif sess.step == "patient_name":
                    if len(clean_in) < 2 or clean_in.isdigit():
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
                    else:
                        sess.patient_name = clean_in
                        bid = (sess.selected_hospital or {}).get("branch_id")
                        oid = (sess.selected_hospital or {}).get("organization_id")
                        if sess.is_demo_simulated:
                            sess.patient_record = {
                                "patient_id": 99501,
                                "name": sess.patient_name,
                                "masked_phone": f"XXXXXX{sess.patient_phone[-4:]}" if sess.patient_phone else "",
                                "verified": True,
                            }
                        else:
                            found = await medora_service.lookup_patient_verified(
                                phone=sess.patient_phone or "",
                                name=sess.patient_name,
                                branch_id=bid,
                                organization_id=oid,
                            )
                            if found:
                                sess.patient_record = found
                            else:
                                sess.patient_record = await medora_service.register_patient(
                                    name=sess.patient_name,
                                    phone=sess.patient_phone,
                                    city=sess.city_name,
                                    branch_id=bid,
                                    organization_id=oid,
                                )
                        sess.step = "final_confirm"
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                elif sess.step == "final_confirm":
                    decision = parse_confirmation_decision(clean_in)
                    if decision is True:
                        reply = await BookingOrchestrator._execute_confirmed_booking(sess, eval_lang_state)
                    elif decision is False:
                        sess.confirmation_idempotency_key = None
                        sess.step = "date_slot"
                        reply = _msg(
                            eval_lang_state,
                            en="Okay, appointment not booked. Would you like to change the slot, doctor, hospital, or cancel?",
                            hi="ठीक है, अपॉइंटमेंट बुक नहीं किया है। क्या आप समय, डॉक्टर या अस्पताल बदलना चाहते हैं?",
                            hinglish="Theek hai, appointment book nahi kiya gaya. Kya aap slot, doctor, ya hospital badalna chahte hain?",
                            mr="ठीक आहे, अपॉइंटमेंट बुक केले नाही. तुम्हाला वेळ, डॉक्टर किंवा रुग्णालय बदलायचे आहे का?",
                        )
                    else:
                        reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                elif sess.step == "booked":
                    # Prevent duplicate confirmation submissions
                    reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

                else:
                    reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)

        except MedoraError as merr:
            medora_error_code = merr.code
            reply = _medora_error_reply(merr, eval_lang_state)

        sess.last_prompt = reply
        tts_voice = IndicTTSService._resolve_indic_voice(effective_resp_lang, "auto")
        return {
            "stage": "booking",
            "is_emergency": False,
            "needs_repeat": False,
            "medora_error": medora_error_code,
            "detected_language": lang_state["detected_language"],
            "response_language": lang_state["response_language"],
            "transcript_script": formatted["script"],
            "session_language_state": lang_state,
            "tts_language": effective_resp_lang,
            "tts_voice": tts_voice,
            "original_text": formatted["original_transcript"],
            "display_text": formatted["display_transcript"],
            "assistant_reply": reply,
            "booking": _session_snapshot(sess),
        }

    @staticmethod
    async def apply_ui_action(
        *,
        action: str,
        value: Any,
        language: str,
        booking_session_id: Optional[str],
        owner_cookie_hash: Optional[str] = None,
        session_language_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        sess = BookingOrchestrator.get_or_create_session(booking_session_id, owner_cookie_hash)
        lang_state = resolve_session_language_state(
            language_mode=language,
            text="",
            previous_state=session_language_state,
        )
        effective_resp_lang = (
            lang_state["response_language"] if lang_state["response_language"] in ("hi", "mr", "en") else "en"
        )
        eval_lang_state = dict(lang_state)
        if eval_lang_state["response_language"] == "undetermined":
            eval_lang_state["response_language"] = effective_resp_lang

        reply = ""
        medora_error_code = None
        try:
            if action == "select_state" and isinstance(value, str):
                state_name, city_name = parse_state_and_city(value)
                sess.state_name = state_name or value.strip()
                sess.city_name = city_name
                sess.hospitals = await BookingOrchestrator._load_hospitals(sess)
                sess.hospital_page = 0
                sess.step = "hospital" if sess.hospitals else "state_location"
                reply = (
                    BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
                    if sess.hospitals
                    else _msg(
                        eval_lang_state,
                        en=f"No hospitals found in Medora for {sess.state_name}.",
                        hi=f"{sess.state_name} के लिए Medora में कोई अस्पताल नहीं मिला।",
                        hinglish=f"{sess.state_name} ke liye Medora mein koi hospital nahi mila.",
                        mr=f"{sess.state_name} साठी Medora मध्ये कोणतेही रुग्णालय आढळले नाही.",
                    )
                )
            elif action == "select_hospital":
                match = next((h for h in sess.hospitals if str(h.get("branch_id")) == str(value)), None)
                if match:
                    sess.selected_hospital = match
                    reply = await BookingOrchestrator._advance_after_hospital(sess, eval_lang_state)
            elif action == "select_department" and isinstance(value, str):
                sess.selected_department = value
                reply = await BookingOrchestrator._advance_after_department(sess, eval_lang_state)
            elif action == "select_doctor":
                match = next((d for d in sess.doctors if str(d.get("id")) == str(value)), None)
                if match:
                    sess.selected_doctor = match
                    sess.step = "date_slot"
                    reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
            elif action == "select_slot" and isinstance(value, str):
                match = next((s for s in sess.slots if str(s.get("start")) == str(value)), None)
                if match:
                    sess.selected_slot = match
                    reply = await BookingOrchestrator._advance_after_slot(sess, eval_lang_state)
            elif action == "confirm_booking":
                if sess.step != "final_confirm":
                    raise ValueError("Explicit final confirmation step has not been reached.")
                reply = await BookingOrchestrator._execute_confirmed_booking(sess, eval_lang_state)
            elif action == "reject_confirmation":
                sess.confirmation_idempotency_key = None
                sess.step = "date_slot"
                reply = _msg(
                    eval_lang_state,
                    en="Booking paused. Choose another slot, doctor, or hospital.",
                    hi="बुकिंग रोकी गई। आप दूसरा समय, डॉक्टर या अस्पताल चुन सकते हैं।",
                    hinglish="Booking roki gayi. Aap doosra slot, doctor ya hospital chun sakte hain.",
                    mr="बुकिंग थांबवली आहे. तुम्ही दुसरा स्लॉट, डॉक्टर किंवा रुग्णालय निवडू शकता.",
                )
            elif action == "cancel":
                sess.step = "cancelled"
                reply = BookingOrchestrator._prompt_for_step(sess, eval_lang_state)
        except MedoraError as merr:
            medora_error_code = merr.code
            reply = _medora_error_reply(merr, eval_lang_state)

        sess.last_prompt = reply
        tts_voice = IndicTTSService._resolve_indic_voice(effective_resp_lang, "auto")
        return {
            "stage": "booking",
            "is_emergency": False,
            "medora_error": medora_error_code,
            "assistant_reply": reply,
            "tts_language": effective_resp_lang,
            "tts_voice": tts_voice,
            "session_language_state": lang_state,
            "booking": _session_snapshot(sess),
        }
