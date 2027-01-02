import base64
import asyncio
import datetime
import json
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..config.db import get_db
from ..models.user_model import User
from ..models.chat_model import ChatHistory, ChatEpisode
from ..models.clinic_handoff_model import ClinicHandoff
from ..services.ai_service import AIService
from ..services.guardrail_service import GuardrailService
from ..services.memory_service import MemoryService
from ..services.reminder_service import ReminderService
from ..services.voice_service import WisprMedicalCleaner, IndicSTTService, IndicTTSService, _indian_phonetic_cleanup
from ..services.intake_service import ClinicIntakeService
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

from ..services.qdrant_service import qdrant_service
from ..utils.exceptions import BadRequestError

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    userId: Optional[str] = None
    user_id: Optional[str] = None
    language: str = "English"
    episode_id: Optional[str] = None
    session_id: Optional[str] = None
    style_hint: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    district: Optional[str] = None
    state: Optional[str] = None
    is_voice_mode: Optional[bool] = False
    voice_preference: Optional[str] = "auto"

    @property
    def effective_user_id(self) -> str:
        return self.user_id or self.userId or "guest_patient"


class ChatResponse(BaseModel):
    response: str
    cleaned_message: Optional[str] = None
    detected_language: Optional[str] = None
    actions: List[str] = []
    category: Optional[str] = "HEALTH_QUERY"
    is_emergency: bool = False
    needs_clarification: bool = False
    unsupported_language: bool = False
    pending_memory: Optional[Dict[str, Any]] = None
    scheduled_reminder: Optional[Dict[str, Any]] = None
    emergency_facility: Optional[Dict[str, Any]] = None
    intake_summary: Optional[Dict[str, Any]] = None
    clinic_handoff: Optional[Dict[str, Any]] = None
    tts_audio_b64: Optional[str] = None
    tts_content_type: Optional[str] = None
    tts_engine: Optional[str] = None
    episode_id: Optional[str] = None
    episode_title: Optional[str] = None


async def _synthesize_inline_tts(text: str, lang_code: str, voice_pref: str = "auto") -> Dict[str, Optional[str]]:
    """Synthesize spoken voice bytes inline so client plays immediately without a second HTTP round-trip."""
    if not text or not text.strip():
        return {}
    try:
        res = await asyncio.wait_for(
            IndicTTSService.synthesize(
                text=text,
                language=lang_code or "auto",
                emotion="calm",
                voice_preference=voice_pref or "auto",
            ),
            timeout=4.5,
        )
        if res and "audio_bytes" in res and res["audio_bytes"]:
            return {
                "tts_audio_b64": base64.b64encode(res["audio_bytes"]).decode("ascii"),
                "tts_content_type": res.get("content_type", "audio/mpeg"),
                "tts_engine": res.get("engine", "neural_indic_tts"),
            }
    except Exception:
        pass
    return {}


def _lang_name_to_code(lang: str) -> str:
    low = (lang or "en").lower().strip()
    mapping = {
        "auto": "auto", "english": "en", "en": "en", "indian english": "en", "hinglish": "hinglish",
        "hindi": "hi", "hi": "hi", "marathi": "mr", "mr": "mr",
        "telugu": "te", "te": "te", "tamil": "ta", "ta": "ta",
        "bengali": "bn", "bn": "bn", "gujarati": "gu", "gu": "gu",
        "kannada": "kn", "kn": "kn", "malayalam": "ml", "ml": "ml",
        "punjabi": "pa", "pa": "pa", "odia": "or", "or": "or",
        "urdu": "ur", "ur": "ur", "assamese": "as", "as": "as",
    }
    return mapping.get(low.split("-")[0], "en")


def _code_to_lang_name(code: str) -> str:
    mapping = {
        "en": "English", "hinglish": "Hinglish", "hi": "Hindi", "mr": "Marathi",
        "te": "Telugu", "ta": "Tamil", "bn": "Bengali", "gu": "Gujarati",
        "kn": "Kannada", "ml": "Malayalam", "pa": "Punjabi", "or": "Odia",
        "ur": "Urdu", "as": "Assamese",
    }
    return mapping.get(code, "English")


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, db: Session = Depends(get_db)):
    if not request.message or not request.message.strip():
        raise BadRequestError("Message cannot be empty.")
    user_id = request.effective_user_id
    is_voice = bool(request.is_voice_mode)

    # 1. Ensure user record exists cleanly (including guest_patient for no-login Voice AI)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(
            id=user_id,
            name="Voice Citizen" if user_id == "guest_patient" else None,
            language=request.language,
        )
        db.add(user)
        db.commit()
    elif not is_voice and user.language != request.language:
        user.language = request.language
        db.commit()

    # Helper function to get or create strictly scoped session/episode
    requested_ep = request.session_id or request.episode_id

    def get_or_create_episode(ep_id_param: Optional[str], initial_msg: str) -> tuple[str, str]:
        if ep_id_param:
            existing = db.query(ChatEpisode).filter(ChatEpisode.id == ep_id_param).first()
            if existing:
                return existing.id, existing.title
            clean_title = initial_msg.strip().replace("\n", " ")[:36] or "SevaSetu Awaaz Voice Intake"
            new_ep = ChatEpisode(
                id=ep_id_param,
                user_id=user.id,
                title=clean_title,
                summary=f"Health consultation: {initial_msg[:80]}",
                tags="Voice Intake, Awaaz" if is_voice else "Consultation, Clinical",
                created_at=datetime.datetime.utcnow(),
                updated_at=datetime.datetime.utcnow(),
            )
            db.add(new_ep)
            db.commit()
            return new_ep.id, new_ep.title

        clean_title = initial_msg.strip().replace("\n", " ")
        if len(clean_title) > 36:
            clean_title = clean_title[:33] + "..."
        new_ep_id = f"ep_{int(datetime.datetime.utcnow().timestamp()*1000)}"
        new_ep = ChatEpisode(
            id=new_ep_id,
            user_id=user.id,
            title=clean_title or "New Consultation",
            summary=f"Health consultation: {initial_msg[:80]}",
            tags="Voice Intake, Awaaz" if is_voice else "Consultation, Clinical",
            created_at=datetime.datetime.utcnow(),
            updated_at=datetime.datetime.utcnow(),
        )
        db.add(new_ep)
        db.commit()
        return new_ep.id, new_ep.title

    # 1.5 Fast deterministic phonetic medical normalization (<1ms) + language resolution BEFORE LLM reasoning
    fast_cleaned, _ = _indian_phonetic_cleanup(request.message.strip())
    pre_style_hint = request.style_hint or WisprMedicalCleaner.detect_code_switched_style(fast_cleaned)
    cleaned_message = fast_cleaned

    req_lang_code = _lang_name_to_code(request.language)
    detected_code = IndicSTTService.detect_language_code(
        cleaned_message,
        whisper_lang=None if req_lang_code in ("auto", "hinglish") else _code_to_lang_name(req_lang_code),
        recent_language=req_lang_code if req_lang_code in ("mr", "hi") else None,
    )
    if req_lang_code not in ("auto", "en", "hinglish") and detected_code == "en":
        # Respect explicit Indic selector if text has no contradicting non-Latin foreign markers
        detected_code = req_lang_code

    style_hint = pre_style_hint or WisprMedicalCleaner.detect_code_switched_style(cleaned_message)
    if req_lang_code == "hinglish" and not style_hint:
        style_hint = "hinglish"

    # Reject non-Indian foreign languages politely
    if detected_code == "unsupported":
        active_ep_id, active_ep_title = get_or_create_episode(requested_ep, cleaned_message)
        refusal = IndicSTTService.get_unsupported_language_message()
        return ChatResponse(
            response=refusal,
            cleaned_message=cleaned_message,
            detected_language="en",
            actions=["SWITCH_INDIAN_LANGUAGE"],
            category="UNSUPPORTED_LANGUAGE",
            unsupported_language=True,
            episode_id=active_ep_id,
            episode_title=active_ep_title,
        )

    eff_lang_code = "en" if style_hint in ("hinglish", "marathish") else detected_code
    eff_lang_name = "Hinglish" if style_hint in ("hinglish", "marathish") else _code_to_lang_name(eff_lang_code)

    # 2. Tier-0 Medical Intent Firewall check (<15ms, 0 tokens)
    intent_result = GuardrailService.check_intent(
        cleaned_message,
        lang_code=eff_lang_code,
        is_voice_mode=is_voice,
        style_hint=style_hint,
    )
    if not intent_result.get("is_health", True):
        active_ep_id, active_ep_title = get_or_create_episode(requested_ep, cleaned_message)
        rej = intent_result["rejection_message"]
        chat_log = ChatHistory(
            user_id=user.id,
            episode_id=active_ep_id,
            message=cleaned_message,
            response=rej,
            language=eff_lang_code[:10],
        )
        db.add(chat_log)
        db.commit()
        inline_tts = (
            await _synthesize_inline_tts(rej, eff_lang_code, request.voice_preference or "auto")
            if is_voice
            else {}
        )
        return ChatResponse(
            response=rej,
            cleaned_message=cleaned_message,
            detected_language=eff_lang_code,
            actions=["ASK_HEALTH_QUESTION", "VIEW_GOVT_SCHEMES"],
            category="OUT_OF_DOMAIN",
            episode_id=active_ep_id,
            episode_title=active_ep_title,
            **inline_tts,
        )

    # 3. Multilingual Emergency Guardrail Check (runs BEFORE short-word clarification so single-word emergencies trigger 108!)
    candidate_facility = None
    target_district = request.district
    target_state = request.state
    if not target_district:
        common_places = [
            "thane", "mumbai", "kalyan", "badlapur", "pune", "delhi", "bhubaneswar", "cuttack",
            "kolkata", "chennai", "bangalore", "bengaluru", "hyderabad", "ahmedabad", "jaipur",
            "lucknow", "port blair", "puri", "south andaman",
        ]
        msg_l = cleaned_message.lower()
        for cp in common_places:
            if re.search(r'\b' + re.escape(cp) + r'\b', msg_l):
                target_district = cp.title()
                break

    emergency_result = GuardrailService.check_emergency(cleaned_message, lang_code=eff_lang_code)
    if emergency_result.get("is_emergency", False):
        active_ep_id, active_ep_title = get_or_create_episode(requested_ep, cleaned_message)
        try:
            import asyncio
            nearby_hospitals = await asyncio.wait_for(
                asyncio.to_thread(
                    qdrant_service.search_hospitals,
                    query="emergency trauma casualty ICU cardiac 24x7",
                    lat=request.lat,
                    lon=request.lon,
                    district=target_district,
                    state=target_state,
                    top_k=1,
                ),
                timeout=0.35 if is_voice else 0.8,
            )
            if nearby_hospitals:
                candidate_facility = nearby_hospitals[0]
        except Exception:
            candidate_facility = None

        sos_response = GuardrailService.get_localized_emergency_response(
            lang_code=eff_lang_code,
            is_voice_mode=is_voice,
            candidate_facility=candidate_facility,
        )
        chat_log = ChatHistory(
            user_id=user.id,
            episode_id=active_ep_id,
            message=cleaned_message,
            response=sos_response,
            language=eff_lang_code[:10],
        )
        db.add(chat_log)
        db.commit()
        inline_tts = await _synthesize_inline_tts(sos_response, eff_lang_code, request.voice_preference or "auto") if is_voice else {}

        return ChatResponse(
            response=sos_response,
            cleaned_message=cleaned_message,
            detected_language=eff_lang_code,
            actions=["CALL_108", "CALL_104", "LOCATE_EMERGENCY_CENTER"],
            category="CRITICAL_SOS",
            is_emergency=True,
            emergency_facility=candidate_facility,
            episode_id=active_ep_id,
            episode_title=active_ep_title,
            **inline_tts,
        )

    # 3.5 Fetch active-session-ONLY conversation history before clarification & intake checks
    active_ep_id, active_ep_title = get_or_create_episode(requested_ep, cleaned_message)
    session_rows = (
        db.query(ChatHistory)
        .filter(ChatHistory.episode_id == active_ep_id)
        .order_by(ChatHistory.created_at.asc())
        .all()
    )
    history_formatted: List[Dict[str, str]] = []
    for h in session_rows[-10:]:
        history_formatted.append({"role": "user", "content": h.message})
        history_formatted.append({"role": "assistant", "content": h.response})

    # 3.6 Heavy accent / misheard input guard (< 2 meaningful words after phonetic cleanup)
    if is_voice:
        meaningful_count = WisprMedicalCleaner.count_meaningful_words(cleaned_message)
        is_short_valid_reply = (
            len(session_rows) > 0 and WisprMedicalCleaner.is_confirmation_or_numeric_answer(cleaned_message)
        )
        if meaningful_count < 2 and not is_short_valid_reply:
            clarification = IndicSTTService.get_clarification_question(eff_lang_code)
            inline_tts = await _synthesize_inline_tts(clarification, eff_lang_code, request.voice_preference or "auto")
            return ChatResponse(
                response=clarification,
                cleaned_message=cleaned_message,
                detected_language=eff_lang_code,
                actions=["CLARIFY_SYMPTOMS"],
                category="CLARIFICATION_NEEDED",
                needs_clarification=True,
                episode_id=active_ep_id,
                episode_title=active_ep_title,
                **inline_tts,
            )

    # 4. Scheduled Alert / Health Reminder Check (when not voice intake or explicit reminder)
    if not is_voice:
        reminder_result = ReminderService.check_reminder(cleaned_message)
        if reminder_result.get("is_reminder"):
            ai_response = reminder_result["ai_response"]
            chat_log = ChatHistory(
                user_id=user.id,
                episode_id=active_ep_id,
                message=cleaned_message,
                response=ai_response,
                language=eff_lang_code[:10],
            )
            db.add(chat_log)
            db.commit()

            return ChatResponse(
                response=ai_response,
                cleaned_message=cleaned_message,
                detected_language=eff_lang_code,
                actions=["SCHEDULE_REMINDER", "VIEW_PRIORITY_ALERTS"],
                category="HEALTH_REMINDER",
                scheduled_reminder=reminder_result["reminder"],
                episode_id=active_ep_id,
                episode_title=active_ep_title,
            )

    # 4.5 Location-Based Healthcare Facilities & Medical Stores Lookup ("near me") in standard chat
    msg_lower = cleaned_message.lower().strip()
    expanded_places = [
        "thane", "mumbai", "kalyan", "badlapur", "pune", "delhi", "bhubaneswar", "cuttack",
        "kolkata", "chennai", "bangalore", "bengaluru", "hyderabad", "ahmedabad", "jaipur",
        "lucknow", "port blair", "puri", "south andaman", "patna", "nagpur", "surat", "indore",
        "bhopal", "chandigarh", "kochi", "guwahati", "ranchi", "coimbatore", "visakhapatnam",
        "dadar", "andheri", "borivali", "kurla", "bandra", "chembur", "goregaon", "malad", "navi mumbai",
    ]
    if not target_district:
        for ep in expanded_places:
            if re.search(r'\b' + re.escape(ep) + r'\b', msg_lower):
                target_district = ep.title()
                break

    NEAR_ME_TRIGGERS = [
        r'\bnear\s*(me|by|here|us)?\b', r'\baround\s*(me|here|us)\b', r'\bclose\s*to\s*(me|here|us)\b',
        r'\bclosest\b', r'\bnearest\b', r'\bin\s*my\s*(area|city|locality|district|town|village)\b',
        r'\bwhere\s*can\s*i\s*(buy|get|find)\b', r'\bwhere\s*(is|are)\s*(the\s*)?(nearest|closest|nearby|local)\b',
    ]
    PHARMACY_TRIGGERS = [
        r'\b(medical|medicals|pharmacy|pharmacies|chemist|chemists|drugstore|drug\s*store|medicine\s*shop|janaushadhi|jan\s*aushadhi|kendra|dawakhana|aushadhi|medicine|medicines)\b'
    ]
    HOSPITAL_TRIGGERS = [
        r'\b(hospital|hospitals|clinic|clinics|dispensary|phc|chc|casualty|emergency\s*room|doctor|doctors|icu|nursing\s*home|blood\s*bank|pathology|lab|diagnostic\s*center)\b'
    ]

    has_near_me = any(re.search(p, msg_lower) for p in NEAR_ME_TRIGGERS)
    is_pharmacy_query = any(re.search(f, msg_lower) for f in PHARMACY_TRIGGERS)
    is_hospital_query = any(re.search(h, msg_lower) for h in HOSPITAL_TRIGGERS)

    last_assistant_msg = (history_formatted[-1]["content"].lower() if history_formatted else "")
    was_prompted_for_location = "where are you currently located" in last_assistant_msg
    is_gps_answer = bool((request.lat and request.lon) and (re.search(r'\b(gps|location|coord|latitude|longitude|here|near)\b', msg_lower) or was_prompted_for_location))
    is_answering_location = (was_prompted_for_location and bool(target_district or (request.lat and request.lon))) or is_gps_answer

    if not is_voice and ((has_near_me and (is_pharmacy_query or is_hospital_query)) or is_answering_location):
        has_coords = bool(request.lat and request.lon)
        has_place = bool(target_district)
        if not has_coords and not has_place:
            loc_prompt = (
                "**Where are you currently located?**\n\n"
                "To locate verified **medical stores, Pradhan Mantri Jan Aushadhi Kendras, and government hospitals** in your vicinity, please specify your current location.\n\n"
                "Select **'Share Current Location'** below or specify your city (for example: **'Mumbai'**, **'Pune'**, **'Thane'**, or **'Delhi'**)."
            )
            db.add(ChatHistory(user_id=user.id, episode_id=active_ep_id, message=cleaned_message, response=loc_prompt, language=eff_lang_code[:10]))
            db.commit()
            return ChatResponse(
                response=loc_prompt,
                cleaned_message=cleaned_message,
                detected_language=eff_lang_code,
                actions=["SHARE_LOCATION", "SEARCH_DIRECTORY", "MUMBAI", "PUNE", "THANE", "DELHI"],
                category="LOCATION_REQUEST",
                episode_id=active_ep_id,
                episode_title=active_ep_title,
            )

        place_label = target_district or (f"your GPS coordinates ({request.lat:.2f}, {request.lon:.2f})" if has_coords else "your area")
        query_lat = request.lat if not target_district else None
        query_lon = request.lon if not target_district else None
        ja_res = qdrant_service.search_jan_aushadhi(query=target_district or "jan aushadhi", district=target_district, lat=query_lat, lon=query_lon, top_k=3)
        kendras = ja_res.get("kendras", [])
        hosp_query = "hospital clinic dispensary" if is_hospital_query or not kendras else "dispensary hospital"
        nearby_hosp = qdrant_service.search_hospitals(query=hosp_query, district=target_district, lat=query_lat, lon=query_lon, top_k=3)

        lines = [f"**Verified Healthcare Facilities and Medicals in {place_label}:**\n"]
        if kendras:
            lines.append("### Pradhan Mantri Jan Aushadhi Kendras (50%–90% Generic Savings):")
            for idx, k in enumerate(kendras[:3], 1):
                k_addr = k.get("address") or f"{k.get('district', '')}, PIN {k.get('pincode', '')}"
                k_phone = k.get("contact") or "1800-180-8080"
                lines.append(f"{idx}. **{k.get('name')}**\n   • **Address:** {k_addr}\n   • **Phone:** {k_phone}\n   • **Benefits:** Certified generic medicines at government-capped prices.")
            lines.append("")
        if nearby_hosp:
            lines.append("### Verified Government Hospitals and Centers (data.gov.in):")
            for idx, h in enumerate(nearby_hosp[:3], 1):
                h_addr = h.get("address") or h.get("district") or "City Center"
                h_phone = h.get("contact") or "108 (Emergency Dispatch)"
                lines.append(f"{idx}. **{h.get('name')}** ({h.get('type', 'Hospital')})\n   • **Address:** {h_addr}\n   • **Contact:** {h_phone}")
            lines.append("")
        lines.append("*Note: Jan Aushadhi Kendras provide certified generic medicines with identical active salts to branded prescriptions at 50% to 90% savings. You can also view all facilities on the **Health Directory** tab.*")
        loc_response = "\n".join(lines)
        db.add(ChatHistory(user_id=user.id, episode_id=active_ep_id, message=cleaned_message, response=loc_response, language=eff_lang_code[:10]))
        db.commit()
        return ChatResponse(
            response=loc_response,
            cleaned_message=cleaned_message,
            detected_language=eff_lang_code,
            actions=["SEARCH_DIRECTORY", "FIND_GENERIC_MEDICINES", "SHARE_LOCATION"],
            category="HEALTH_QUERY",
            episode_id=active_ep_id,
            episode_title=active_ep_title,
        )

    # 5. Extract & store candidate clinical memory (scoped STRICTLY to active_ep_id when in voice mode!)
    pending_memory = MemoryService.extract_candidate_memory(cleaned_message)
    if pending_memory:
        MemoryService.record_user_reported_memory(
            db,
            user.id,
            pending_memory,
            session_id=active_ep_id if is_voice else None,
        )

    # 6. Retrieve verified allergies and history scoped STRICTLY to active session in voice mode
    if is_voice:
        session_facts = MemoryService.get_session_allergies_and_history(db, active_ep_id)
        patient_context = MemoryService.get_session_scoped_health_context(db, active_ep_id)
        intake_state = ClinicIntakeService.build_intake_state(
            turns=history_formatted + [{"role": "user", "content": cleaned_message}],
            session_allergies=session_facts["allergies"],
            session_history=session_facts["history"],
            language=eff_lang_code,
            style_hint=style_hint,
        )
    else:
        patient_context = MemoryService.get_patient_health_context(db, user.id)
        intake_state = None

    # 7. Generate AI response
    ai_response = await AIService.get_chat_response(
        message=cleaned_message,
        history=history_formatted,
        language=eff_lang_name,
        user_id=user.id,
        patient_context=patient_context,
        is_voice_mode=is_voice,
        style_hint=style_hint,
        intake_state=intake_state,
    )

    # 8. Store turn strictly under active_ep_id
    db.add(
        ChatHistory(
            user_id=user.id,
            episode_id=active_ep_id,
            message=cleaned_message,
            response=ai_response,
            language=eff_lang_code[:10],
        )
    )
    db.commit()

    # 9. Only dispatch ClinicHandoff or expose appointment summary when user requested clinic/appointment
    appointment_requested = bool(is_voice and intake_state and intake_state.get("appointment_requested"))
    clinic_handoff_payload = None
    if appointment_requested and intake_state.get("intake_stage") == "confirmed":
        existing_handoff = db.query(ClinicHandoff).filter(ClinicHandoff.session_id == active_ep_id).first()
        if not existing_handoff:
            existing_handoff = ClinicHandoff(
                session_id=active_ep_id,
                user_id=user.id,
                patient_label=intake_state["patient_label"],
                patient_age=intake_state.get("age"),
                language=eff_lang_code,
                chief_complaints=intake_state["chief_complaints"],
                duration=intake_state.get("duration"),
                medications_mentioned=intake_state.get("medications_mentioned"),
                verified_allergies=json.dumps(intake_state.get("verified_allergies", [])),
                session_history=json.dumps(intake_state.get("session_history", [])),
                patient_summary=intake_state["patient_summary"],
                receptionist_summary=intake_state["receptionist_summary"],
                status="Confirmed & Sent",
            )
            db.add(existing_handoff)
            db.commit()
            db.refresh(existing_handoff)
        clinic_handoff_payload = {
            "id": existing_handoff.id,
            "session_id": existing_handoff.session_id,
            "status": existing_handoff.status,
            "patient_label": existing_handoff.patient_label,
            "patient_age": existing_handoff.patient_age,
            "language": existing_handoff.language,
            "chief_complaints": existing_handoff.chief_complaints,
            "duration": existing_handoff.duration,
            "patient_summary": existing_handoff.patient_summary,
            "receptionist_summary": existing_handoff.receptionist_summary,
            "queue_token": existing_handoff.queue_token,
            "assigned_slot": existing_handoff.assigned_slot,
            "clinic_name": existing_handoff.clinic_name,
        }

    inline_tts = (
        await _synthesize_inline_tts(ai_response, eff_lang_code, request.voice_preference or "auto")
        if is_voice
        else {}
    )

    return ChatResponse(
        response=ai_response,
        cleaned_message=cleaned_message,
        detected_language=eff_lang_code,
        actions=["CLINIC_HANDOFF_SENT"] if clinic_handoff_payload else [],
        category="CLINIC_INTAKE" if appointment_requested else "HEALTH_QUERY",
        is_emergency=False,
        pending_memory=pending_memory,
        intake_summary=intake_state if appointment_requested else None,
        clinic_handoff=clinic_handoff_payload,
        episode_id=active_ep_id,
        episode_title=active_ep_title,
        **inline_tts,
    )


@router.get("/chat/sessions")
@router.get("/chat/sessions/{userId}")
async def get_chat_sessions(userId: Optional[str] = None, user_id: Optional[str] = None, db: Session = Depends(get_db)):
    effective_id = userId or user_id or "guest_patient"
    episodes = db.query(ChatEpisode).filter(ChatEpisode.user_id == effective_id).order_by(ChatEpisode.created_at.desc()).all()

    result = []
    for ep in episodes:
        msg_count = db.query(ChatHistory).filter(ChatHistory.episode_id == ep.id).count()
        result.append({
            "id": ep.id,
            "title": ep.title,
            "summary": ep.summary or "",
            "tags": ep.tags or "",
            "created_at": ep.created_at.isoformat() if ep.created_at else None,
            "message_count": msg_count,
        })
    return {"status": "success", "sessions": result}


@router.get("/chat/session/{sessionId}")
async def get_session_messages(sessionId: str, db: Session = Depends(get_db)):
    episode = db.query(ChatEpisode).filter(ChatEpisode.id == sessionId).first()
    messages = db.query(ChatHistory).filter(ChatHistory.episode_id == sessionId).order_by(ChatHistory.created_at.asc()).all()

    return {
        "status": "success",
        "session": {
            "id": episode.id if episode else sessionId,
            "title": episode.title if episode else "Consultation",
            "summary": episode.summary if episode else "",
            "tags": episode.tags if episode else "",
        } if episode else None,
        "messages": [
            {
                "id": str(h.id),
                "message": h.message,
                "response": h.response,
                "language": h.language,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in messages
        ],
    }


class CreateSessionRequest(BaseModel):
    user_id: Optional[str] = "guest_patient"
    title: Optional[str] = "New Consultation"
    summary: Optional[str] = ""
    tags: Optional[str] = "General Health"


@router.post("/chat/session/new")
async def create_chat_session(data: CreateSessionRequest, db: Session = Depends(get_db)):
    new_id = f"ep_{int(datetime.datetime.utcnow().timestamp()*1000)}"
    new_ep = ChatEpisode(
        id=new_id,
        user_id=data.user_id or "guest_patient",
        title=data.title or "New Consultation",
        summary=data.summary or "",
        tags=data.tags or "General Health",
        created_at=datetime.datetime.utcnow(),
        updated_at=datetime.datetime.utcnow(),
    )
    db.add(new_ep)
    db.commit()
    db.refresh(new_ep)
    return {
        "status": "success",
        "session": {
            "id": new_ep.id,
            "title": new_ep.title,
            "summary": new_ep.summary,
            "tags": new_ep.tags,
            "created_at": new_ep.created_at.isoformat(),
        },
    }


@router.delete("/chat/session/{sessionId}")
async def delete_chat_session(sessionId: str, db: Session = Depends(get_db)):
    db.query(ChatHistory).filter(ChatHistory.episode_id == sessionId).delete()
    db.query(ChatEpisode).filter(ChatEpisode.id == sessionId).delete()
    db.commit()
    return {"status": "success", "message": "Session deleted."}


@router.get("/chat/history")
@router.get("/chat/history/{userId}")
async def get_chat_history(userId: Optional[str] = None, user_id: Optional[str] = None, limit: int = 50, db: Session = Depends(get_db)):
    effective_id = userId or user_id or "guest_patient"
    history = db.query(ChatHistory).filter(ChatHistory.user_id == effective_id).order_by(ChatHistory.created_at.asc()).limit(limit).all()
    return {
        "status": "success",
        "user_id": effective_id,
        "messages": [
            {
                "id": str(h.id),
                "message": h.message,
                "response": h.response,
                "language": h.language,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }


@router.delete("/chat/history")
@router.delete("/chat/history/{userId}")
async def clear_chat_history(userId: Optional[str] = None, user_id: Optional[str] = None, db: Session = Depends(get_db)):
    effective_id = userId or user_id or "guest_patient"
    db.query(ChatHistory).filter(ChatHistory.user_id == effective_id).delete()
    db.commit()
    return {"status": "success", "user_id": effective_id, "message": "Chat history cleared."}
