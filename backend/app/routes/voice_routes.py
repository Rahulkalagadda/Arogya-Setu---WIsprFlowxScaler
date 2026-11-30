from fastapi import APIRouter, UploadFile, File, Form, HTTPException, WebSocket, WebSocketDisconnect, Response, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional
import json
import asyncio
import io
import wave
import websockets

from ..config.settings import get_settings
from ..services.voice_service import IndicSTTService, IndicTTSService
from ..services.speech_providers import ConfidenceGatedNormalizer, speech_registry
from ..services.awaaz_service import resolve_session_language_state
from ..services.transliteration_service import format_transcript_for_preference

router = APIRouter(prefix="/voice", tags=["Voice Speech Providers"])
settings = get_settings()


_MAX_AUDIO_UPLOAD_BYTES = 10 * 1024 * 1024


class CleanRequest(BaseModel):
    text: str = Field(..., max_length=2000)
    language: Optional[str] = Field(None, max_length=24)


class SynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    language: str = Field("hi", max_length=24)
    emotion: Optional[str] = Field("calm", max_length=24)
    voice_preference: Optional[str] = Field("auto", max_length=24)


@router.get("/status")
async def get_voice_status():
    """
    Returns live health of speech input & output providers:
    1. VEXYL-STT (IndicConformer) or Groq Whisper backend STT
    2. Svara-TTS or Neural Indic TTS
    3. Confidence-gated normalization + Wispr Flow demonstration status
    """
    provider_status = await speech_registry.get_provider_status()
    vexyl_live = await IndicSTTService.is_vexyl_alive()
    svara_live = await IndicTTSService.is_svara_alive()
    groq_configured = _is_real_key(get_settings().GROQ_API_KEY)

    return {
        "status": "healthy",
        "indic_only": True,
        "indic_stt_online": vexyl_live,
        "indic_tts_online": True,
        "groq_safety_net_active": groq_configured,
        "active_stt_engine": "vexyl_indic_conformer" if vexyl_live else "groq_whisper",
        "active_tts_engine": "svara_tts" if svara_live else "neural_indic_tts",
        "providers": provider_status,
    }


@router.post("/wispr-clean")
async def clean_voice_transcript(req: CleanRequest):
    """
    Confidence-gated transcript normalizer (with optional Wispr Flow dictation demonstration).
    Only normalizes phonetic medicine names when confident; uncertain terms are flagged
    instead of silently overwritten.
    """
    if not req.text or not req.text.strip():
        return {
            "status": "success",
            "raw": "",
            "cleaned": "",
            "meaningful_words": 0,
            "uncertain_terms": [],
            "applied_corrections": [],
        }

    norm = await ConfidenceGatedNormalizer.normalize(req.text, req.language or "auto")
    return {
        "status": "success",
        "raw": req.text,
        "cleaned": norm.normalized_text,
        "meaningful_words": norm.meaningful_words,
        "style_hint": norm.style_hint,
        "applied_corrections": norm.applied_corrections,
        "uncertain_terms": norm.uncertain_terms,
    }


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
    recent_language: Optional[str] = Form(None),
    transcript_display_pref: Optional[str] = Form(None),
):
    """
    Resilient STT endpoint for recorded voice messages:
    1. Uses speech provider abstraction (VEXYL-STT -> Groq Whisper fallback with Urdu-script guard)
    2. Applies confidence-gated normalization preserving original transcript
    3. Formats display transcript according to user preference without altering spoken-language state
    """
    try:
        content = await file.read()
        if len(content) > _MAX_AUDIO_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Audio upload exceeds 10 MB limit.")
        filename = file.filename or "audio.webm"
        req_lang = (language or "auto").strip()
        disp_pref = (transcript_display_pref or "auto").strip()

        stt_res = await speech_registry.transcribe_audio(
            audio_bytes=content,
            filename=filename,
            language=req_lang,
            recent_language=recent_language,
        )
        norm = await ConfidenceGatedNormalizer.normalize(stt_res.text, req_lang)
        lang_state = resolve_session_language_state(
            language_mode=req_lang,
            text=norm.normalized_text or stt_res.text,
            whisper_lang=stt_res.detected_language,
            previous_state={"response_language": recent_language} if recent_language else None,
            transcript_display_pref=disp_pref,
        )
        effective_disp = disp_pref if disp_pref != "auto" else ("hinglish" if lang_state["language_mode"] == "hinglish" or (lang_state["response_language"] == "hi" and lang_state["transcript_script"] == "latn") else "auto")
        formatted = format_transcript_for_preference(
            norm.normalized_text,
            display_pref=effective_disp,
            detected_language=lang_state["detected_language"],
        )

        return {
            "status": "success",
            "raw_text": stt_res.text,
            "original_text": formatted["original_transcript"],
            "text": formatted["display_transcript"],
            "detected_language": lang_state["detected_language"],
            "response_language": lang_state["response_language"],
            "transcript_script": formatted["script"],
            "session_language_state": lang_state,
            "style_hint": norm.style_hint,
            "engine": stt_res.provider,
            "fallback_used": stt_res.fallback_used,
            "is_unclear": stt_res.is_unclear,
            "is_low_confidence": stt_res.is_low_confidence,
            "low_confidence_segments": stt_res.low_confidence_segments,
            "applied_corrections": norm.applied_corrections,
            "uncertain_terms": norm.uncertain_terms,
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"⚠️ Voice transcription error: {e}")
        raise HTTPException(status_code=500, detail="Voice transcription failed. Please try again.")


@router.post("/synthesize")
async def synthesize_speech(req: SynthesizeRequest):
    """Expressive Multilingual Indic Text-to-Speech with explicit voice metadata and browser fallback."""
    if not req.text or not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    clean_text, lang_key, pref = IndicTTSService._resolve_synth_params(
        req.text, req.language, req.voice_preference or "auto"
    )
    voice_name = IndicTTSService._resolve_indic_voice(lang_key, pref)

    result = await IndicTTSService.synthesize(
        text=req.text,
        language=lang_key,
        emotion=req.emotion or "calm",
        voice_preference=pref,
    )

    if result and "audio_bytes" in result:
        return Response(
            content=result["audio_bytes"],
            media_type=result.get("content_type", "audio/mpeg"),
            headers={
                "X-TTS-Engine": result.get("engine", "neural_indic_tts"),
                "X-TTS-Language": lang_key,
                "X-TTS-Voice": result.get("voice", voice_name),
            },
        )

    return {
        "status": "fallback",
        "message": "Use client browser speech synthesis",
        "text": clean_text,
        "language": lang_key,
        "voice": voice_name,
    }


@router.get("/stream-tts")
async def stream_tts(
    text: str = Query(..., min_length=1, max_length=2000),
    language: str = Query("auto", max_length=24),
    voice_preference: str = Query("auto", max_length=24),
):
    """Progressive low-latency Indian Neural TTS audio stream."""
    clean_text, lang_key, pref = IndicTTSService._resolve_synth_params(text, language, voice_preference)
    if not clean_text:
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    voice_name = IndicTTSService._resolve_indic_voice(lang_key, pref)
    media_type = "audio/wav" if pref == "svara" else "audio/mpeg"
    return StreamingResponse(
        IndicTTSService.stream_synthesize(text=text, language=lang_key, voice_preference=pref),
        media_type=media_type,
        headers={
            "X-TTS-Engine": "svara_tts" if pref == "svara" else "neural_indic_tts",
            "X-Detected-Language": lang_key,
            "X-TTS-Voice": voice_name,
            "Cache-Control": "public, max-age=300",
        },
    )


@router.websocket("/stream-stt")
async def websocket_stream_stt(
    websocket: WebSocket,
    language: str = "auto",
    transcript_display_pref: str = "auto",
):
    """
    WebSocket streaming STT endpoint:
    - Accepts 16kHz 16-bit mono PCM chunks from browser microphone.
    - Maintains explicit session_language_state across turns so Hindi/Marathi/Hinglish
      persists naturally without reverting to English or emitting Urdu script.
    - Supports mid-session language_mode and transcript_display_pref updates.
    """
    await websocket.accept()
    audio_buffer = bytearray()
    last_partial_len = 0
    partial_task: Optional[asyncio.Task] = None
    vexyl_ws = None
    use_vexyl = False
    active_language = language or "auto"
    display_pref = transcript_display_pref or "auto"
    session_lang_state = (
        resolve_session_language_state(
            language_mode=active_language,
            text="",
            transcript_display_pref=display_pref,
        )
        if active_language != "auto"
        else {
            "detected_language": "undetermined",
            "response_language": "undetermined",
            "transcript_script": "latn",
            "language_mode": "auto",
        }
    )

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
            "message": "Connected via Groq Whisper STT provider",
        })

    async def forward_from_vexyl():
        nonlocal session_lang_state
        try:
            while True:
                if not vexyl_ws:
                    break
                msg = await vexyl_ws.recv()
                data = json.loads(msg) if isinstance(msg, str) else {}
                partial_text = data.get("text") or data.get("transcript") or ""
                is_final = data.get("is_final", False)

                if is_final and partial_text:
                    norm = await ConfidenceGatedNormalizer.normalize(partial_text, active_language)
                    session_lang_state = resolve_session_language_state(
                        language_mode=active_language,
                        text=norm.normalized_text,
                        previous_state=session_lang_state,
                        transcript_display_pref=display_pref,
                    )
                    effective_disp = display_pref if display_pref != "auto" else (
                        "hinglish" if session_lang_state["transcript_script"] == "latn" and session_lang_state["response_language"] == "hi" else "auto"
                    )
                    formatted = format_transcript_for_preference(
                        norm.normalized_text,
                        display_pref=effective_disp,
                        detected_language=session_lang_state["detected_language"],
                    )
                    await websocket.send_json({
                        "type": "final",
                        "text": formatted["display_transcript"],
                        "original_text": formatted["original_transcript"],
                        "raw": partial_text,
                        "detected_language": session_lang_state["detected_language"],
                        "response_language": session_lang_state["response_language"],
                        "transcript_script": formatted["script"],
                        "session_language_state": session_lang_state,
                        "style_hint": norm.style_hint,
                        "meaningful_words": norm.meaningful_words,
                        "applied_corrections": norm.applied_corrections,
                        "uncertain_terms": norm.uncertain_terms,
                        "is_low_confidence": False,
                        "low_confidence_segments": [],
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
                        if "transcript_display_pref" in payload and payload["transcript_display_pref"]:
                            display_pref = payload["transcript_display_pref"].strip()
                        session_lang_state = resolve_session_language_state(
                            language_mode=active_language,
                            text="",
                            previous_state=session_lang_state,
                            transcript_display_pref=display_pref,
                        )
                    elif action == "set_display_pref":
                        display_pref = (payload.get("transcript_display_pref") or "auto").strip()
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
                            whisper_lang_code = None
                            low_conf_segs = []
                            discard_reason = None
                            prev_resp = session_lang_state.get("response_language")
                            recent_lang = prev_resp if prev_resp in ("hi", "mr", "en") else None
                            try:
                                pcm_snapshot = bytes(audio_buffer)
                                audio_buffer.clear()

                                has_energy = IndicSTTService.has_speech_energy(pcm_snapshot, min_rms=95.0)
                                pcm_trimmed = IndicSTTService.trim_silence_pcm16(pcm_snapshot)
                                if len(pcm_trimmed) > 6400 and has_energy:
                                    wav_io = io.BytesIO()
                                    with wave.open(wav_io, "wb") as wf:
                                        wf.setnchannels(1)
                                        wf.setsampwidth(2)
                                        wf.setframerate(16000)
                                        wf.writeframes(pcm_trimmed)
                                    wav_bytes = wav_io.getvalue()

                                    stt_meta = await IndicSTTService.transcribe_with_groq_whisper_meta(
                                        audio_bytes=wav_bytes,
                                        filename="stream.wav",
                                        language=active_language,
                                        recent_language=recent_lang,
                                    )
                                    raw_text = stt_meta["text"]
                                    whisper_lang_code = stt_meta["detected_language"]
                                    low_conf_segs = stt_meta.get("low_confidence_segments", [])
                                    if stt_meta.get("urdu_rejected"):
                                        discard_reason = "urdu_script_rejected"
                                    elif not raw_text:
                                        discard_reason = "silence_or_hallucination"
                                elif not interim_text:
                                    discard_reason = "silence_or_noise"
                            except Exception as stt_err:
                                print(f"⚠️ WebSocket Groq Whisper error: {stt_err}")
                                discard_reason = "stt_provider_error"

                            if not raw_text and interim_text:
                                raw_text = IndicSTTService.filter_hallucination(interim_text)
                                if raw_text:
                                    whisper_lang_code = IndicSTTService.detect_language_code(
                                        raw_text, None, recent_language=recent_lang
                                    )
                                    discard_reason = None

                            if raw_text:
                                norm = await ConfidenceGatedNormalizer.normalize(raw_text, active_language)
                                session_lang_state = resolve_session_language_state(
                                    language_mode=active_language,
                                    text=norm.normalized_text,
                                    whisper_lang=whisper_lang_code,
                                    previous_state=session_lang_state,
                                    transcript_display_pref=display_pref,
                                )
                                effective_disp = display_pref if display_pref != "auto" else (
                                    "hinglish"
                                    if session_lang_state["response_language"] == "hi"
                                    and session_lang_state["transcript_script"] == "latn"
                                    else "auto"
                                )
                                formatted = format_transcript_for_preference(
                                    norm.normalized_text,
                                    display_pref=effective_disp,
                                    detected_language=session_lang_state["detected_language"],
                                )
                                await websocket.send_json({
                                    "type": "final",
                                    "text": formatted["display_transcript"],
                                    "original_text": formatted["original_transcript"],
                                    "raw": raw_text,
                                    "detected_language": session_lang_state["detected_language"],
                                    "response_language": session_lang_state["response_language"],
                                    "transcript_script": formatted["script"],
                                    "session_language_state": session_lang_state,
                                    "unsupported_language": whisper_lang_code == "unsupported",
                                    "style_hint": norm.style_hint,
                                    "meaningful_words": norm.meaningful_words,
                                    "applied_corrections": norm.applied_corrections,
                                    "uncertain_terms": norm.uncertain_terms,
                                    "is_low_confidence": bool(low_conf_segs),
                                    "low_confidence_segments": low_conf_segs,
                                    "engine": "groq_whisper",
                                })
                            else:
                                await websocket.send_json({
                                    "type": "final",
                                    "text": "",
                                    "original_text": "",
                                    "raw": "",
                                    "reason": discard_reason or "silence_or_noise",
                                    "detected_language": session_lang_state["detected_language"],
                                    "session_language_state": session_lang_state,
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
