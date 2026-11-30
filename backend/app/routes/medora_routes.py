"""
FastAPI routes for SevaSetu Awaaz × Medora 2.0 Hospital Discovery & Voice Booking.
All Medora credentials stay strictly server-side; browser requests interact only with
SevaSetu's FastAPI layer with consent, CSRF, ownership isolation, and rate limiting.
"""

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from typing import Any, Dict, Literal, Optional

from ..services.booking_nlu import INDIAN_STATES_AND_UTS
from ..services.booking_orchestrator import BookingOrchestrator, _BOOKING_SESSIONS
from ..services.medora_service import MedoraError, medora_service
from .awaaz_routes import OWNER_COOKIE_NAME, _hash_owner_token, _verify_csrf

router = APIRouter(prefix="/medora", tags=["SevaSetu Medora Booking"])


class SessionLanguageStateIn(BaseModel):
    detected_language: Literal["hi", "mr", "en", "undetermined"] = "undetermined"
    response_language: Literal["hi", "mr", "en", "undetermined"] = "undetermined"
    transcript_script: Literal["deva", "latn"] = "latn"
    language_mode: Literal["auto", "hi", "hinglish", "mr", "en"] = "auto"


class BookingTurnRequest(BaseModel):
    text: str = Field(..., max_length=2000)
    language: str = Field("auto", max_length=24)
    transcript_display_pref: str = Field("auto", max_length=24)
    booking_session_id: Optional[str] = Field(None, max_length=80)
    session_language_state: Optional[SessionLanguageStateIn] = None
    consent_granted: bool = False
    is_low_confidence_audio: bool = False
    reason: Optional[str] = Field(None, max_length=500)


class BookingActionRequest(BaseModel):
    action: Literal[
        "select_state",
        "select_hospital",
        "select_department",
        "select_doctor",
        "select_slot",
        "confirm_booking",
        "reject_confirmation",
        "cancel",
    ]
    value: Optional[Any] = None
    language: str = Field("auto", max_length=24)
    booking_session_id: Optional[str] = Field(None, max_length=80)
    session_language_state: Optional[SessionLanguageStateIn] = None
    consent_granted: bool = False


def _caller_cookie_hash(request: Request) -> Optional[str]:
    raw = (request.cookies.get(OWNER_COOKIE_NAME) or "").strip()
    return _hash_owner_token(raw) if raw else None


@router.get("/status")
async def medora_status():
    """Return safe, credential-free Medora integration reachability & auth configuration state."""
    return await medora_service.get_health_and_status()


@router.get("/states")
async def list_indian_states():
    """Return all 28 Indian states + 8 union territories with Hindi/Marathi localized labels."""
    return {
        "states": [
            {"canonical": s["canonical"], "hi": s["hi"], "mr": s["mr"]}
            for s in INDIAN_STATES_AND_UTS
        ]
    }


@router.get("/hospitals")
async def discover_hospitals(
    state: Optional[str] = Query(None, max_length=80),
    city: Optional[str] = Query(None, max_length=80),
):
    try:
        rows = await medora_service.list_hospitals(state=state, city=city)
        return {"status": "success", "hospitals": rows, "count": len(rows)}
    except MedoraError as e:
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})


@router.get("/hospitals/{branch_id}/departments")
async def list_hospital_departments(
    branch_id: int,
    organization_id: Optional[int] = Query(None),
):
    try:
        rows = await medora_service.list_departments(branch_id=branch_id, organization_id=organization_id)
        return {"status": "success", "departments": rows, "count": len(rows)}
    except MedoraError as e:
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})


@router.get("/doctors")
async def list_branch_doctors(
    branch_id: Optional[int] = Query(None),
    department: Optional[str] = Query(None, max_length=80),
    organization_id: Optional[int] = Query(None),
):
    try:
        rows = await medora_service.list_doctors(
            branch_id=branch_id,
            department=department,
            organization_id=organization_id,
        )
        return {"status": "success", "doctors": rows, "count": len(rows)}
    except MedoraError as e:
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})


@router.get("/slots")
async def get_doctor_free_slots(
    doctor_id: int = Query(...),
    date: str = Query(..., pattern=r"^20\d{2}-\d{2}-\d{2}$"),
    branch_id: Optional[int] = Query(None),
    organization_id: Optional[int] = Query(None),
):
    try:
        slots = await medora_service.get_free_slots(
            date_str=date,
            doctor_id=doctor_id,
            branch_id=branch_id,
            organization_id=organization_id,
        )
        return {"status": "success", "date": date, "doctor_id": doctor_id, "slots": slots}
    except MedoraError as e:
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})


@router.post("/conversation/turn")
async def booking_conversation_turn(req: BookingTurnRequest, request: Request):
    if not req.consent_granted:
        raise HTTPException(status_code=403, detail="Explicit consent is required before voice booking.")
    try:
        return await BookingOrchestrator.process_turn(
            text=req.text,
            language=req.language,
            consent_granted=req.consent_granted,
            booking_session_id=req.booking_session_id,
            owner_cookie_hash=_caller_cookie_hash(request),
            session_language_state=req.session_language_state.model_dump() if req.session_language_state else None,
            transcript_display_pref=req.transcript_display_pref,
            is_low_confidence_audio=req.is_low_confidence_audio,
            reason=req.reason,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.post("/conversation/action")
async def booking_ui_action(
    req: BookingActionRequest,
    request: Request,
    x_awaaz_csrf: Optional[str] = Header(default=None),
):
    if not req.consent_granted:
        raise HTTPException(status_code=403, detail="Explicit consent is required before booking actions.")
    if req.action == "confirm_booking":
        _verify_csrf(request, x_awaaz_csrf)
    try:
        return await BookingOrchestrator.apply_ui_action(
            action=req.action,
            value=req.value,
            language=req.language,
            booking_session_id=req.booking_session_id,
            owner_cookie_hash=_caller_cookie_hash(request),
            session_language_state=req.session_language_state.model_dump() if req.session_language_state else None,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/appointments/{appointment_id}")
async def get_booking_status(
    appointment_id: int,
    booking_session_id: str = Query(..., min_length=3, max_length=80),
    request: Request = None,
):
    sess = _BOOKING_SESSIONS.get(booking_session_id)
    if not sess or not sess.patient_record:
        raise HTTPException(status_code=403, detail="Verified booking session is required to view appointment status.")
    caller_hash = _caller_cookie_hash(request) if request else None
    if sess.owner_cookie_hash and caller_hash and sess.owner_cookie_hash != caller_hash:
        raise HTTPException(status_code=403, detail="Unauthorized to view this appointment.")
    try:
        return await medora_service.get_appointment_status(
            appointment_id=appointment_id,
            expected_patient_id=sess.patient_record.get("patient_id"),
            organization_id=(sess.selected_hospital or {}).get("organization_id"),
        )
    except MedoraError as e:
        raise HTTPException(status_code=e.status_code, detail={"code": e.code, "message": e.message})
