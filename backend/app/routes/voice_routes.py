from fastapi import APIRouter, UploadFile, File, Form, WebSocket, WebSocketDisconnect, Response, Query, Depends, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from typing import Optional, List
from sqlalchemy.orm import Session
import json
import asyncio
import io
import wave
import datetime
import random
import websockets
from ..config.settings import get_settings
from ..config.db import get_db
from ..models.clinic_handoff_model import ClinicHandoff
from ..services.voice_service import WisprMedicalCleaner, IndicSTTService, IndicTTSService, _indian_phonetic_cleanup, _is_real_key
from ..services.intake_service import ClinicIntakeService
from ..utils.exceptions import BadRequestError, ExternalServiceError, NotFoundError, ServiceUnavailableError

router = APIRouter(prefix="/voice")
settings = get_settings()


class CleanRequest(BaseModel):
    text: str
    language: Optional[str] = None


class SynthesizeRequest(BaseModel):
    text: str
    language: str = "hi"
    emotion: Optional[str] = "calm"
    voice_preference: Optional[str] = "auto"


class ClinicHandoffCreateRequest(BaseModel):
    session_id: str
    user_id: Optional[str] = "guest_patient"
    patient_label: str = "Patient"
    patient_age: Optional[str] = None
    language: str = "hi"
    chief_complaints: str
    duration: Optional[str] = None
    other_symptoms: Optional[str] = None
    medications_mentioned: Optional[str] = None
    verified_allergies: List[str] = []
    session_history: List[str] = []
    patient_summary: str
    receptionist_summary: str
    clinic_name: Optional[str] = "Primary Health Centre (PHC)"
    phone_number: Optional[str] = None


class AssignSlotRequest(BaseModel):
    queue_token: Optional[str] = None
    assigned_slot: str = "11:15 AM Today"
    clinic_name: Optional[str] = None
    reminder_label: str = "30 minutes before visit"


def _serialize_handoff(h: ClinicHandoff) -> dict:
    try:
        allergies = json.loads(h.verified_allergies or "[]")
    except Exception:
        allergies = []
    try:
        history = json.loads(h.session_history or "[]")
    except Exception:
        history = []
    return {
        "id": h.id,
        "session_id": h.session_id,
        "user_id": h.user_id,
        "patient_label": h.patient_label,
        "patient_age": h.patient_age,
        "language": h.language,
        "chief_complaints": h.chief_complaints,
        "duration": h.duration,
        "other_symptoms": h.other_symptoms,
        "medications_mentioned": h.medications_mentioned,
        "verified_allergies": allergies,
        "session_history": history,
        "patient_summary": h.patient_summary,
        "receptionist_summary": h.receptionist_summary,
        "clinic_name": h.clinic_name,
        "phone_number": h.phone_number,
        "status": h.status,
        "queue_token": h.queue_token,
        "assigned_slot": h.assigned_slot,
        "spoken_confirmation": h.spoken_confirmation,
        "reminder_label": h.reminder_label,
        "created_at": h.created_at.isoformat() if h.created_at else None,
        "updated_at": h.updated_at.isoformat() if h.updated_at else None,
    }


@router.get("/status")
async def get_voice_status():
    """
    Returns live health of the Indian Speech AI subsystems:
    1. VEXYL-STT (AI4Bharat IndicConformer) or Groq Whisper Safety Net
    2. Self-Hosted Svara-TTS or Expressive Indian Neural Voices
    3. Ultra-Fast Wispr-style Medical Sanitizer
    """
    vexyl_live = await IndicSTTService.is_vexyl_alive()
    svara_live = await IndicTTSService.is_svara_alive()
    groq_configured = _is_real_key(get_settings().GROQ_API_KEY)

    active_tts = "svara_tts" if svara_live else "neural_indic_tts"
    return {
        "status": "healthy",
        "indic_only": True,
        "indic_stt_online": vexyl_live,
        "indic_tts_online": True,
        "groq_safety_net_active": groq_configured,
        "active_stt_engine": "vexyl_indic_conformer" if vexyl_live else "groq_whisper",
        "active_tts_engine": active_tts,
    }


@router.post("/wispr-clean")
async def clean_voice_transcript(req: CleanRequest):
    """
    Wispr-style medical transcript cleaner.
    Normalizes phonetic Indian medication names, adds proper punctuation,
    and preserves exact Indian script before passing to SevaSetu AI.
    """
    if not req.text or not req.text.strip():
        return {"status": "success", "raw": "", "cleaned": "", "meaningful_words": 0}

    cleaned = await WisprMedicalCleaner.clean_transcript(req.text, req.language)
    return {
        "status": "success",
        "raw": req.text,
        "cleaned": cleaned,
        "meaningful_words": WisprMedicalCleaner.count_meaningful_words(cleaned),
        "style_hint": WisprMedicalCleaner.detect_code_switched_style(cleaned),
    }


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
):
    """
    Resilient STT endpoint:
    1. Tries self-hosted VEXYL-STT (AI4Bharat IndicConformer)
    2. Seamlessly falls back to Groq Whisper API (whisper-large-v3)
    3. Runs Wispr-style medical & phonetic cleaner on final output
    """
    content = await file.read()
    if not content:
        raise BadRequestError("Uploaded audio file is empty.")

    if not _is_real_key(get_settings().GROQ_API_KEY) and not await IndicSTTService.is_vexyl_alive():
        raise ServiceUnavailableError(
            "Speech-to-text provider is unavailable (GROQ_API_KEY not set and VEXYL-STT offline).",
            error_code="STT_NOT_CONFIGURED",
        )

    try:
        filename = file.filename or "audio.webm"

        cleaned_text, engine_used = await IndicSTTService.transcribe(
            audio_bytes=content,
            filename=filename,
            language=language,
        )

        return {
            "status": "success",
            "text": cleaned_text,
            "engine": engine_used,
        }
    except Exception as exc:
        raise ExternalServiceError(f"Voice transcription provider failed: {exc.__class__.__name__}.") from exc


@router.post("/synthesize")
async def synthesize_speech(req: SynthesizeRequest):
    """
    Expressive Multilingual Indic Text-to-Speech (Svara-TTS / Neural Indic TTS):
    Synthesizes speech with natural Indic neural voices.
    Falls back gracefully with metadata for browser speech if server TTS is unreachable.
    """
    if not req.text or not req.text.strip():
        raise BadRequestError("Text cannot be empty.")

    result = await IndicTTSService.synthesize(
        text=req.text,
        language=req.language,
        emotion=req.emotion or "calm",
        voice_preference=req.voice_preference or "auto",
    )

    if result and "audio_bytes" in result:
        return Response(
            content=result["audio_bytes"],
            media_type=result.get("content_type", "audio/mpeg"),
            headers={"X-TTS-Engine": result.get("engine", "neural_indic_tts")},
        )

    return {
        "status": "fallback",
        "message": "Use client browser speech synthesis",
        "text": req.text,
        "language": req.language,
    }


@router.get("/stream-tts")
async def stream_tts(
    text: str = Query(..., min_length=1),
    language: str = Query("auto"),
    voice_preference: str = Query("auto"),
):
    """Progressive low-latency Indian Neural TTS audio stream for instant HTML5 Audio playback."""
    clean_text, lang_key, pref = IndicTTSService._resolve_synth_params(text, language, voice_preference)
    if not clean_text:
        raise BadRequestError("Text cannot be empty.")

    media_type = "audio/wav" if pref == "svara" else "audio/mpeg"
    return StreamingResponse(
        IndicTTSService.stream_synthesize(text=text, language=lang_key, voice_preference=pref),
        media_type=media_type,
        headers={
            "X-TTS-Engine": "svara_tts" if pref == "svara" else "neural_indic_tts",
            "X-Detected-Language": lang_key,
            "Accept-Ranges": "none",
            "Cache-Control": "public, max-age=300",
        },
    )


@router.post("/clinic-handoff")
async def create_clinic_handoff(req: ClinicHandoffCreateRequest, db: Session = Depends(get_db)):
    """
    Patient confirms summary in their language -> sends structured intake summary
    to the clinic receptionist queue (never diagnoses or prescribes).
    """
    existing = db.query(ClinicHandoff).filter(ClinicHandoff.session_id == req.session_id).first()
    if existing:
        existing.patient_label = req.patient_label
        existing.patient_age = req.patient_age
        existing.language = req.language
        existing.chief_complaints = req.chief_complaints
        existing.duration = req.duration
        existing.other_symptoms = req.other_symptoms
        existing.medications_mentioned = req.medications_mentioned
        existing.verified_allergies = json.dumps(req.verified_allergies or [])
        existing.session_history = json.dumps(req.session_history or [])
        existing.patient_summary = req.patient_summary
        existing.receptionist_summary = req.receptionist_summary
        existing.clinic_name = req.clinic_name or existing.clinic_name
        existing.phone_number = req.phone_number or existing.phone_number
        existing.status = "Confirmed & Sent"
        existing.updated_at = datetime.datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return {"status": "success", "handoff": _serialize_handoff(existing)}

    handoff = ClinicHandoff(
        session_id=req.session_id,
        user_id=req.user_id or "guest_patient",
        patient_label=req.patient_label,
        patient_age=req.patient_age,
        language=req.language,
        chief_complaints=req.chief_complaints,
        duration=req.duration,
        other_symptoms=req.other_symptoms,
        medications_mentioned=req.medications_mentioned,
        verified_allergies=json.dumps(req.verified_allergies or []),
        session_history=json.dumps(req.session_history or []),
        patient_summary=req.patient_summary,
        receptionist_summary=req.receptionist_summary,
        clinic_name=req.clinic_name or "Primary Health Centre (PHC)",
        phone_number=req.phone_number,
        status="Confirmed & Sent",
    )
    db.add(handoff)
    db.commit()
    db.refresh(handoff)
    return JSONResponse(status_code=status.HTTP_201_CREATED, content={"status": "success", "handoff": _serialize_handoff(handoff)})


@router.get("/clinic-queue")
async def list_clinic_queue(db: Session = Depends(get_db)):
    """Clinic receptionist view: incoming voice intake summaries waiting for queue slot."""
    rows = db.query(ClinicHandoff).order_by(ClinicHandoff.created_at.desc()).limit(50).all()
    return {"status": "success", "queue": [_serialize_handoff(r) for r in rows]}


@router.get("/clinic-handoff/{handoff_id}")
async def get_clinic_handoff(handoff_id: str, db: Session = Depends(get_db)):
    row = db.query(ClinicHandoff).filter(ClinicHandoff.id == handoff_id).first()
    if not row:
        raise NotFoundError("Handoff not found.")
    return {"status": "success", "handoff": _serialize_handoff(row)}


@router.post("/clinic-queue/{handoff_id}/assign-slot")
async def assign_clinic_slot(handoff_id: str, req: AssignSlotRequest, db: Session = Depends(get_db)):
    """
    Clinic staff arrange an appointment or queue slot; generates spoken confirmation
    in the patient's language and reminder metadata before the visit.
    """
    row = db.query(ClinicHandoff).filter(ClinicHandoff.id == handoff_id).first()
    if not row:
        raise NotFoundError("Handoff not found.")

    token = req.queue_token or f"OPD-{random.randint(101, 999)}"
    clinic = req.clinic_name or row.clinic_name or "Primary Health Centre (PHC)"
    spoken_msg = ClinicIntakeService.build_spoken_slot_confirmation(
        lang_code=row.language,
        queue_token=token,
        assigned_slot=req.assigned_slot,
        clinic_name=clinic,
        reminder_label=req.reminder_label,
    )
    row.queue_token = token
    row.assigned_slot = req.assigned_slot
    row.clinic_name = clinic
    row.reminder_label = req.reminder_label
    row.spoken_confirmation = spoken_msg
    row.status = "Slot Assigned"
    row.updated_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(row)

    return {
        "status": "success",
        "handoff": _serialize_handoff(row),
        "spoken_confirmation": spoken_msg,
        "reminder": {
            "id": f"rem_slot_{row.id}",
            "title": f"Clinic Visit Reminder ({token})",
            "message": f"{clinic} slot at {req.assigned_slot}. Reminder scheduled ({req.reminder_label}).",
            "duration_seconds": 12,
            "due_time_str": req.assigned_slot,
        },
    }


@router.websocket("/stream-stt")
async def websocket_stream_stt(websocket: WebSocket, language: str = "auto"):
    """
    WebSocket streaming STT endpoint:
    - Accepts 16kHz 16-bit mono PCM chunks from browser microphone.
    - Tracks recent_language across turns so Marathi vs Hindi context carries forward.
    - Discards silence/fan-noise/hallucination clips without calling AI.
    - Normalizes phonetic drug names while preserving exact native script.
    """
    await websocket.accept()
    audio_buffer = bytearray()
    last_partial_len = 0
    partial_task: Optional[asyncio.Task] = None
    vexyl_ws = None
    use_vexyl = False
    active_language = language or "auto"
    recent_language: Optional[str] = active_language if active_language not in ("auto", "detect", "") else None

    current_settings = get_settings()
    if current_settings.VOICE_ENABLE_INDIC_AI and await IndicSTTService.is_vexyl_alive():
        try:
            ws_url = f"{current_settings.VEXYL_STT_WS_URL}?language={active_language}"
            vexyl_ws = await asyncio.wait_for(websockets.connect(ws_url), timeout=1.0)
            use_vexyl = True
            await websocket.send_json({
                "type": "ready",
                "engine": "vexyl_indic_conformer",
                "message": "Streaming connected to VEXYL-STT IndicConformer",
            })
        except Exception:
            use_vexyl = False
            vexyl_ws = None

    if not use_vexyl:
        await websocket.send_json({
            "type": "ready",
            "engine": "groq_whisper",
            "message": "Connected via Groq Whisper + Wispr Medical Sanitizer",
        })

    async def forward_from_vexyl():
        """Listen to VEXYL-STT responses and forward partials to browser."""
        nonlocal recent_language
        try:
            while True:
                if not vexyl_ws:
                    break
                msg = await vexyl_ws.recv()
                data = json.loads(msg) if isinstance(msg, str) else {}
                partial_text = data.get("text") or data.get("transcript") or ""
                is_final = data.get("is_final", False)

                if is_final and partial_text:
                    cleaned = await WisprMedicalCleaner.clean_transcript(partial_text, language=active_language)
                    det_lang = IndicSTTService.detect_language_code(cleaned, None, recent_language=recent_language)
                    if det_lang != "unsupported":
                        recent_language = det_lang
                    await websocket.send_json({
                        "type": "final",
                        "text": cleaned,
                        "raw": partial_text,
                        "detected_language": det_lang,
                        "style_hint": WisprMedicalCleaner.detect_code_switched_style(cleaned),
                        "meaningful_words": WisprMedicalCleaner.count_meaningful_words(cleaned),
                        "engine": "vexyl_indic_conformer",
                    })
                elif partial_text:
                    await websocket.send_json({
                        "type": "partial",
                        "text": partial_text,
                        "engine": "vexyl_indic_conformer",
                    })
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"⚠️ VEXYL streaming listener error: {e}")

    forward_task = asyncio.create_task(forward_from_vexyl()) if use_vexyl else None

    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            if "bytes" in message and message["bytes"]:
                chunk = message["bytes"]
                if use_vexyl and vexyl_ws:
                    try:
                        await vexyl_ws.send(chunk)
                    except Exception:
                        use_vexyl = False
                        audio_buffer.extend(chunk)
                else:
                    if len(audio_buffer) < 1_440_000:
                        audio_buffer.extend(chunk)

            elif "text" in message and message["text"]:
                try:
                    payload = json.loads(message["text"])
                    action = payload.get("action")
                    if action == "set_language":
                        next_lang = (payload.get("language") or "auto").strip()
                        active_language = next_lang
                        if next_lang not in ("auto", "detect", ""):
                            recent_language = next_lang
                    elif action == "partial":
                        if not use_vexyl and _is_real_key(get_settings().GROQ_API_KEY):
                            cur_len = len(audio_buffer)
                            if (
                                (partial_task is None or partial_task.done())
                                and cur_len >= 22000
                                and (cur_len - last_partial_len) >= 18000
                            ):
                                snap = bytes(audio_buffer)
                                last_partial_len = cur_len

                                async def _emit_partial(pcm_chunk: bytes, lang_hint: str, recent_hint: Optional[str]):
                                    if not IndicSTTService.has_speech_energy(pcm_chunk, min_rms=55.0):
                                        return
                                    boosted = IndicSTTService.normalize_pcm_soft_gain(pcm_chunk)
                                    wav_io = io.BytesIO()
                                    with wave.open(wav_io, "wb") as wf:
                                        wf.setnchannels(1)
                                        wf.setsampwidth(2)
                                        wf.setframerate(16000)
                                        wf.writeframes(boosted)
                                    try:
                                        p_raw, p_lang = await IndicSTTService.transcribe_with_groq_whisper_detailed(
                                            audio_bytes=wav_io.getvalue(),
                                            filename="partial.wav",
                                            language=lang_hint,
                                            recent_language=recent_hint,
                                        )
                                        if p_raw:
                                            fast_p, _ = _indian_phonetic_cleanup(p_raw)
                                            await websocket.send_json({
                                                "type": "partial",
                                                "text": fast_p,
                                                "detected_language": p_lang,
                                                "engine": "groq_whisper",
                                            })
                                    except Exception:
                                        pass

                                partial_task = asyncio.create_task(_emit_partial(snap, active_language, recent_language))
                    elif action == "finish":
                        interim_text = (payload.get("interim_text") or "").strip()
                        last_partial_len = 0
                        if partial_task and not partial_task.done():
                            partial_task.cancel()
                            partial_task = None
                        if use_vexyl and vexyl_ws:
                            try:
                                await vexyl_ws.send(json.dumps({"action": "finish"}))
                                await asyncio.sleep(0.3)
                            except Exception:
                                pass
                        else:
                            raw_text = ""
                            detected_lang = active_language if active_language and active_language != "auto" else (recent_language or "en")
                            discard_reason = None
                            try:
                                pcm_snapshot = bytes(audio_buffer)
                                audio_buffer.clear()

                                has_energy = IndicSTTService.has_speech_energy(pcm_snapshot, min_rms=65.0)
                                if len(pcm_snapshot) > 4800 and has_energy:
                                    boosted_pcm = IndicSTTService.normalize_pcm_soft_gain(pcm_snapshot)
                                    wav_io = io.BytesIO()
                                    with wave.open(wav_io, "wb") as wf:
                                        wf.setnchannels(1)
                                        wf.setsampwidth(2)
                                        wf.setframerate(16000)
                                        wf.writeframes(boosted_pcm)
                                    wav_bytes = wav_io.getvalue()

                                    raw_text, detected_lang = await IndicSTTService.transcribe_with_groq_whisper_detailed(
                                        audio_bytes=wav_bytes,
                                        filename="stream.wav",
                                        language=active_language,
                                        recent_language=recent_language,
                                    )
                                    if not raw_text:
                                        discard_reason = "silence_or_hallucination"
                                elif not interim_text:
                                    discard_reason = "silence_or_noise"
                            except Exception as stt_err:
                                print(f"⚠️ WebSocket Groq Whisper error: {stt_err}")

                            # Fallback to browser interim transcript if audio buffer missed speech
                            if not raw_text and interim_text:
                                raw_text = IndicSTTService.filter_hallucination(interim_text)
                                if raw_text:
                                    detected_lang = IndicSTTService.detect_language_code(raw_text, None, recent_language=recent_language)
                                    discard_reason = None

                            if raw_text:
                                fast_clean, _ = _indian_phonetic_cleanup(raw_text)
                                cleaned_text = await WisprMedicalCleaner.clean_transcript(fast_clean, language=detected_lang)
                                if detected_lang != "unsupported":
                                    detected_lang = IndicSTTService.detect_language_code(
                                        cleaned_text,
                                        whisper_lang="marathi" if detected_lang == "mr" else ("hindi" if detected_lang == "hi" else None),
                                        recent_language=recent_language,
                                    )
                                    if detected_lang != "unsupported":
                                        recent_language = detected_lang
                                await websocket.send_json({
                                    "type": "final",
                                    "text": cleaned_text,
                                    "raw": raw_text,
                                    "detected_language": detected_lang,
                                    "unsupported_language": detected_lang == "unsupported",
                                    "style_hint": WisprMedicalCleaner.detect_code_switched_style(cleaned_text),
                                    "meaningful_words": WisprMedicalCleaner.count_meaningful_words(cleaned_text),
                                    "engine": "groq_whisper",
                                })
                            else:
                                await websocket.send_json({
                                    "type": "final",
                                    "text": "",
                                    "raw": "",
                                    "reason": discard_reason or "silence_or_noise",
                                    "detected_language": detected_lang,
                                    "engine": "groq_whisper",
                                })

                    elif action == "reset":
                        audio_buffer.clear()
                        last_partial_len = 0
                        if partial_task and not partial_task.done():
                            partial_task.cancel()
                            partial_task = None
                except Exception as e:
                    print(f"⚠️ WebSocket text frame processing error: {e}")
                    try:
                        await websocket.send_json({
                            "type": "final",
                            "text": "",
                            "reason": "error",
                            "engine": "groq_whisper",
                            "error": str(e),
                        })
                    except Exception:
                        pass

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"⚠️ WebSocket connection closed: {e}")
    finally:
        if partial_task and not partial_task.done():
            partial_task.cancel()
        if forward_task:
            forward_task.cancel()
        if vexyl_ws:
            try:
                await vexyl_ws.close()
            except Exception:
                pass
