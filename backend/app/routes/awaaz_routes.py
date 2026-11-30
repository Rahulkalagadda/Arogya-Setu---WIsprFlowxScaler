from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Any, Dict, List, Literal, Optional
import datetime
import hashlib
import hmac
import json
import secrets

from ..config.db import get_db
from ..config.settings import get_settings
from ..models.awaaz_model import AwaazSavedSummary
from ..services.awaaz_service import AwaazService
from ..services.speech_providers import speech_registry
from ..services.transliteration_service import format_transcript_for_preference

router = APIRouter(prefix="/awaaz", tags=["SevaSetu Awaaz"])

OWNER_COOKIE_NAME = "awaaz_owner"
CSRF_COOKIE_NAME = "awaaz_csrf"
_COOKIE_MAX_AGE_SEC = 60 * 60 * 24 * 30  # 30 days


def _hash_owner_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _sign_csrf_token(raw_csrf: str) -> str:
    key = get_settings().get_effective_secret_key().encode("utf-8")
    return hmac.new(key, raw_csrf.encode("utf-8"), hashlib.sha256).hexdigest()


def _set_security_cookie(
    response: Response,
    name: str,
    value: str,
    httponly: bool = True,
    max_age: int = _COOKIE_MAX_AGE_SEC,
) -> None:
    cfg = get_settings()
    samesite = (cfg.COOKIE_SAMESITE or "lax").strip().lower()
    if samesite not in ("lax", "strict", "none"):
        samesite = "lax"
    secure = cfg.get_cookie_secure()
    if samesite == "none" and not secure:
        # Browsers reject SameSite=None without Secure; downgrade cleanly to Lax in local HTTP dev
        samesite = "lax"

    response.set_cookie(
        key=name,
        value=value,
        max_age=max_age,
        httponly=httponly,
        secure=secure,
        samesite=samesite,
        path="/api",
    )


def _verify_csrf(request: Request, x_awaaz_csrf: Optional[str]) -> None:
    cfg = get_settings()
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    if origin:
        allowed = set(cfg.get_allowed_origins())
        is_dev_local = (
            not cfg.is_production
            and (origin.startswith("http://localhost:") or origin.startswith("http://127.0.0.1:"))
        )
        if origin not in allowed and not is_dev_local:
            raise HTTPException(status_code=403, detail="Origin not permitted for state-changing request.")

    cookie_val = (request.cookies.get(CSRF_COOKIE_NAME) or "").strip()
    header_val = (x_awaaz_csrf or "").strip()
    if not cookie_val or not header_val or "." not in cookie_val:
        raise HTTPException(status_code=403, detail="Missing or invalid CSRF token.")

    token_part, sig_part = cookie_val.split(".", 1)
    expected_sig = _sign_csrf_token(token_part)
    if not (hmac.compare_digest(sig_part, expected_sig) and hmac.compare_digest(header_val, token_part)):
        raise HTTPException(status_code=403, detail="CSRF token verification failed.")


def _extract_caller_tokens(
    request: Request,
    x_awaaz_token: Optional[str],
    x_awaaz_tokens: Optional[str],
) -> List[str]:
    tokens: List[str] = []
    cookie_token = (request.cookies.get(OWNER_COOKIE_NAME) or "").strip()
    if cookie_token:
        tokens.append(cookie_token)
    if x_awaaz_token and x_awaaz_token.strip():
        clean = x_awaaz_token.strip()
        if clean not in tokens:
            tokens.append(clean)
    if x_awaaz_tokens and x_awaaz_tokens.strip():
        for part in x_awaaz_tokens.split(","):
            clean = part.strip()
            if clean and clean not in tokens:
                tokens.append(clean)
    return tokens


class TurnItem(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(..., max_length=2000)


class SessionLanguageStateSchema(BaseModel):
    detected_language: Literal["hi", "mr", "en", "undetermined"] = "undetermined"
    response_language: Literal["hi", "mr", "en", "undetermined"] = "undetermined"
    transcript_script: Literal["deva", "latn"] = "latn"
    language_mode: Literal["auto", "hi", "hinglish", "mr", "en"] = "auto"


class VerifyTranscriptRequest(BaseModel):
    text: str = Field(..., max_length=2000)
    language: str = Field("auto", max_length=24)
    transcript_display_pref: str = Field("auto", max_length=24)
    session_language_state: Optional[SessionLanguageStateSchema] = None
    consent_granted: bool = False


class FormatTranscriptRequest(BaseModel):
    original_text: str = Field(..., max_length=2000)
    display_pref: str = Field("auto", max_length=24)
    detected_language: str = Field("hi", max_length=24)


class ProcessTurnRequest(BaseModel):
    text: str = Field(..., max_length=2000)
    language: str = Field("auto", max_length=24)
    transcript_display_pref: str = Field("auto", max_length=24)
    session_language_state: Optional[SessionLanguageStateSchema] = None
    speaker_context: Literal["myself", "family_member", "helping_someone"] = "myself"
    subject_label: Optional[str] = Field(None, max_length=120)
    history: List[TurnItem] = Field(default_factory=list, max_length=40)
    consent_granted: bool = False


class SummarizeRequest(BaseModel):
    turns: List[TurnItem] = Field(default_factory=list, max_length=40)
    language: str = Field("en", max_length=24)
    transcript_display_pref: str = Field("auto", max_length=24)
    session_language_state: Optional[SessionLanguageStateSchema] = None
    speaker_context: Literal["myself", "family_member", "helping_someone"] = "myself"
    subject_label: Optional[str] = Field(None, max_length=120)
    consent_granted: bool = False


class SaveSummaryRequest(BaseModel):
    session_id: str = Field(..., min_length=3, max_length=100)
    language: str = Field("en", max_length=24)
    speaker_context: Literal["myself", "family_member", "helping_someone"] = "myself"
    subject_label: Optional[str] = Field(None, max_length=120)
    confirmed_summary: str = Field(..., min_length=1, max_length=4000)
    structured_extraction: Dict[str, Any] = Field(default_factory=dict)
    transcript: List[TurnItem] = Field(default_factory=list, max_length=40)
    user_confirmed: bool = False
    save_consent: bool = False


class MigrateLegacyTokensRequest(BaseModel):
    legacy_tokens: List[str] = Field(default_factory=list, max_length=50)


def _serialize_saved_summary(row: AwaazSavedSummary) -> Dict[str, Any]:
    try:
        structured = json.loads(row.structured_json or "{}")
    except Exception:
        structured = {}
    try:
        transcript = json.loads(row.transcript_json or "[]")
    except Exception:
        transcript = []

    return {
        "id": row.id,
        "session_id": row.session_id,
        "language": row.language,
        "speaker_context": row.speaker_context,
        "subject_label": row.subject_label,
        "confirmed_summary": row.confirmed_summary,
        "structured_extraction": structured,
        "transcript": transcript,
        "user_confirmed": bool(row.user_confirmed),
        "consent_saved_at": row.consent_saved_at.isoformat() if row.consent_saved_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.get("/csrf")
async def issue_csrf_token(response: Response):
    """
    Issue a signed HttpOnly CSRF cookie and return the corresponding CSRF token
    for double-submit header verification (`X-Awaaz-CSRF`).
    """
    raw_csrf = secrets.token_urlsafe(32)
    signed = f"{raw_csrf}.{_sign_csrf_token(raw_csrf)}"
    _set_security_cookie(response, CSRF_COOKIE_NAME, signed, httponly=True, max_age=60 * 60 * 12)
    return {"csrf_token": raw_csrf}


@router.get("/providers")
async def get_awaaz_providers():
    """Return active STT, TTS, and Wispr Flow demonstration status."""
    return await speech_registry.get_provider_status()


@router.post("/verify-transcript")
async def verify_transcript(req: VerifyTranscriptRequest):
    if not req.consent_granted:
        raise HTTPException(status_code=403, detail="Explicit consent is required before processing transcripts.")
    return await AwaazService.verify_transcript(
        req.text,
        req.language,
        transcript_display_pref=req.transcript_display_pref,
        previous_language_state=req.session_language_state.model_dump() if req.session_language_state else None,
    )


@router.post("/format-transcript")
async def format_transcript(req: FormatTranscriptRequest):
    """Re-format an existing transcript into preferred display script without altering meaning."""
    return format_transcript_for_preference(
        original_text=req.original_text,
        display_pref=req.display_pref,
        detected_language=req.detected_language,
    )


@router.post("/process-turn")
async def process_awaaz_turn(req: ProcessTurnRequest):
    if not req.consent_granted:
        raise HTTPException(status_code=403, detail="Explicit consent is required before processing speech or text.")
    try:
        return await AwaazService.process_turn(
            text=req.text,
            language=req.language,
            speaker_context=req.speaker_context,
            subject_label=req.subject_label,
            history=[t.model_dump() for t in req.history],
            consent_granted=req.consent_granted,
            session_language_state=req.session_language_state.model_dump() if req.session_language_state else None,
            transcript_display_pref=req.transcript_display_pref,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.post("/summarize")
async def generate_awaaz_summary(req: SummarizeRequest):
    if not req.consent_granted:
        raise HTTPException(status_code=403, detail="Explicit consent is required before generating a summary.")
    return await AwaazService.generate_summary(
        turns=[t.model_dump() for t in req.turns],
        language=req.language,
        speaker_context=req.speaker_context,
        subject_label=req.subject_label,
        session_language_state=req.session_language_state.model_dump() if req.session_language_state else None,
        transcript_display_pref=req.transcript_display_pref,
    )


@router.post("/save-summary")
async def save_confirmed_summary(
    req: SaveSummaryRequest,
    request: Request,
    response: Response,
    x_awaaz_csrf: Optional[str] = Header(default=None),
    x_awaaz_token: Optional[str] = Header(default=None),
    x_awaaz_tokens: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    _verify_csrf(request, x_awaaz_csrf)

    if not req.save_consent:
        raise HTTPException(status_code=403, detail="Separate save consent is required before storing a summary.")
    if not req.user_confirmed:
        raise HTTPException(status_code=400, detail="Please confirm the summary before saving.")
    if not req.confirmed_summary.strip():
        raise HTTPException(status_code=400, detail="Summary text cannot be empty.")

    caller_tokens = _extract_caller_tokens(request, x_awaaz_token, x_awaaz_tokens)
    primary_token = caller_tokens[0] if caller_tokens else secrets.token_urlsafe(32)
    caller_hashes = {_hash_owner_token(t) for t in caller_tokens}
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)

    existing = db.query(AwaazSavedSummary).filter(AwaazSavedSummary.session_id == req.session_id).first()
    if existing:
        if existing.owner_token_hash:
            if existing.owner_token_hash not in caller_hashes:
                raise HTTPException(status_code=403, detail="Unauthorized to update this saved summary.")
            active_token = next(
                (t for t in caller_tokens if _hash_owner_token(t) == existing.owner_token_hash),
                primary_token,
            )
        else:
            active_token = primary_token
            existing.owner_token_hash = _hash_owner_token(active_token)

        existing.language = req.language
        existing.speaker_context = req.speaker_context
        existing.subject_label = req.subject_label
        existing.confirmed_summary = req.confirmed_summary.strip()
        existing.structured_json = json.dumps(req.structured_extraction, ensure_ascii=False)
        existing.transcript_json = json.dumps([t.model_dump() for t in req.transcript], ensure_ascii=False)
        existing.user_confirmed = True
        existing.consent_saved_at = now
        existing.updated_at = now
        db.commit()
        db.refresh(existing)
        _set_security_cookie(response, OWNER_COOKIE_NAME, active_token, httponly=True)
        return {"status": "saved", "summary": _serialize_saved_summary(existing)}

    row = AwaazSavedSummary(
        session_id=req.session_id,
        owner_token_hash=_hash_owner_token(primary_token),
        language=req.language,
        speaker_context=req.speaker_context,
        subject_label=req.subject_label,
        confirmed_summary=req.confirmed_summary.strip(),
        structured_json=json.dumps(req.structured_extraction, ensure_ascii=False),
        transcript_json=json.dumps([t.model_dump() for t in req.transcript], ensure_ascii=False),
        user_confirmed=True,
        consent_saved_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    _set_security_cookie(response, OWNER_COOKIE_NAME, primary_token, httponly=True)
    return {"status": "saved", "summary": _serialize_saved_summary(row)}


@router.post("/migrate-legacy-tokens")
async def migrate_legacy_owner_tokens(
    req: MigrateLegacyTokensRequest,
    request: Request,
    response: Response,
    x_awaaz_csrf: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """
    Re-bind summaries previously created with legacy localStorage tokens to
    an HttpOnly owner cookie without exposing any raw tokens in JS responses or logs.
    """
    _verify_csrf(request, x_awaaz_csrf)
    legacy_tokens = [t.strip() for t in req.legacy_tokens if isinstance(t, str) and t.strip()]
    if not legacy_tokens:
        return {"status": "ok", "migrated_count": 0}

    cookie_token = (request.cookies.get(OWNER_COOKIE_NAME) or "").strip() or secrets.token_urlsafe(32)
    target_hash = _hash_owner_token(cookie_token)
    legacy_hashes = {_hash_owner_token(t) for t in legacy_tokens[:50]}

    rows = (
        db.query(AwaazSavedSummary)
        .filter(AwaazSavedSummary.owner_token_hash.in_(legacy_hashes))
        .all()
    )
    migrated = 0
    for row in rows:
        if row.owner_token_hash != target_hash:
            row.owner_token_hash = target_hash
            migrated += 1
    if migrated:
        db.commit()

    _set_security_cookie(response, OWNER_COOKIE_NAME, cookie_token, httponly=True)
    return {"status": "ok", "migrated_count": migrated}


@router.get("/saved-summaries")
async def list_saved_summaries(
    request: Request,
    x_awaaz_token: Optional[str] = Header(default=None),
    x_awaaz_tokens: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """
    Return ONLY summaries owned by the caller's HttpOnly owner cookie (or explicit
    legacy header fallback) so unauthorized users cannot enumerate or read others' records.
    """
    tokens = _extract_caller_tokens(request, x_awaaz_token, x_awaaz_tokens)
    if not tokens:
        return {"status": "success", "summaries": []}

    hashes = [_hash_owner_token(t) for t in tokens[:50]]
    rows = (
        db.query(AwaazSavedSummary)
        .filter(AwaazSavedSummary.owner_token_hash.in_(hashes))
        .order_by(AwaazSavedSummary.created_at.desc())
        .limit(30)
        .all()
    )
    return {"status": "success", "summaries": [_serialize_saved_summary(r) for r in rows]}


@router.delete("/saved-summaries/{summary_id}")
async def delete_saved_summary(
    summary_id: str,
    request: Request,
    x_awaaz_csrf: Optional[str] = Header(default=None),
    x_awaaz_token: Optional[str] = Header(default=None),
    x_awaaz_tokens: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    _verify_csrf(request, x_awaaz_csrf)

    row = db.query(AwaazSavedSummary).filter(AwaazSavedSummary.id == summary_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Saved summary not found")

    tokens = _extract_caller_tokens(request, x_awaaz_token, x_awaaz_tokens)
    hashes = {_hash_owner_token(t) for t in tokens[:50]}
    if not row.owner_token_hash or row.owner_token_hash not in hashes:
        raise HTTPException(status_code=403, detail="Unauthorized to delete this saved summary.")

    db.delete(row)
    db.commit()
    return {"status": "deleted", "id": summary_id}
