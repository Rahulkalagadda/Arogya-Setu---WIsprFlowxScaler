"""
Speech Provider Abstractions for SevaSetu Awaaz.

Separates:
1. Speech-to-Text (STT) providers:
   - VexylIndicSTTProvider (self-hosted AI4Bharat IndicConformer when online)
   - GroqWhisperSTTProvider (Groq whisper-large-v3 backend fallback)
   - BrowserSpeechRecognitionProvider (client-side fallback descriptor; explicitly NOT Wispr Flow)
2. Transcript Normalization & Wispr Flow Demonstration:
   - ConfidenceGatedNormalizer: normalizes common phonetic medicine names ONLY when
     confidence is high; flags uncertain medicine-like tokens for user verification
     instead of silently replacing them with guesses.
   - Wispr Flow status is honestly reported as a desktop dictation / local demonstration
     adapter unless official developer API access is configured.
3. Text-to-Speech (TTS) providers:
   - SvaraTTSProvider, EdgeNeuralIndicTTSProvider, KokoroTTSProvider, and
     BrowserSpeechSynthesis fallback descriptor.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from difflib import SequenceMatcher
import os
import re
from typing import Dict, Any, List, Optional, Tuple

from .voice_service import (
    IndicSTTService,
    IndicTTSService,
    WisprMedicalCleaner,
    _PHONETIC_MED_RULES,
)
from ..config.settings import get_settings


@dataclass
class STTResult:
    text: str
    detected_language: str
    provider: str
    confidence: float = 0.9
    is_unclear: bool = False
    fallback_used: bool = False
    is_low_confidence: bool = False
    low_confidence_segments: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class NormalizationResult:
    raw_text: str
    normalized_text: str
    applied_corrections: List[Dict[str, str]] = field(default_factory=list)
    uncertain_terms: List[Dict[str, str]] = field(default_factory=list)
    style_hint: Optional[str] = None
    meaningful_words: int = 0


class STTProvider(ABC):
    name: str

    @abstractmethod
    async def is_available(self) -> bool:
        ...

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes, filename: str, language: str = "auto") -> STTResult:
        ...


class VexylIndicSTTProvider(STTProvider):
    name = "vexyl_indic_conformer"

    async def is_available(self) -> bool:
        return await IndicSTTService.is_vexyl_alive()

    async def transcribe(self, audio_bytes: bytes, filename: str, language: str = "auto") -> STTResult:
        raw_text = await IndicSTTService.transcribe_with_vexyl(audio_bytes, filename, language)
        text = (raw_text or "").strip()
        detected = IndicSTTService.detect_language_code(text, None, recent_language=None if language == "auto" else language)
        return STTResult(
            text=text,
            detected_language=detected,
            provider=self.name,
            confidence=0.92 if text else 0.0,
            is_unclear=not bool(text),
        )


class GroqWhisperSTTProvider(STTProvider):
    name = "groq_whisper"

    async def is_available(self) -> bool:
        return bool(get_settings().GROQ_API_KEY)

    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str,
        language: str = "auto",
        recent_language: Optional[str] = None,
    ) -> STTResult:
        meta = await IndicSTTService.transcribe_with_groq_whisper_meta(
            audio_bytes=audio_bytes,
            filename=filename,
            language=language,
            recent_language=recent_language,
        )
        text = (meta.get("text") or "").strip()
        low_segs = meta.get("low_confidence_segments") or []
        return STTResult(
            text=text,
            detected_language=meta.get("detected_language") or (language if language != "auto" else "en"),
            provider=self.name,
            confidence=0.65 if low_segs else (0.88 if text else 0.0),
            is_unclear=not bool(text),
            is_low_confidence=bool(low_segs),
            low_confidence_segments=low_segs,
        )


class TTSProvider(ABC):
    name: str

    @abstractmethod
    async def synthesize(self, text: str, language: str, voice_preference: str = "auto") -> Optional[Dict[str, Any]]:
        ...


class IndicNeuralTTSProvider(TTSProvider):
    name = "neural_indic_tts"

    async def synthesize(self, text: str, language: str, voice_preference: str = "auto") -> Optional[Dict[str, Any]]:
        return await IndicTTSService.synthesize(
            text=text,
            language=language,
            emotion="calm",
            voice_preference=voice_preference,
        )


# Known reference medicines for confidence-gated detection (never auto-guessed when ambiguous)
_KNOWN_MEDICINE_VOCAB = [
    "Paracetamol",
    "Dolo-650",
    "Crocin",
    "Combiflam",
    "Budesal",
    "Budecort",
    "Montair-LC",
    "Azithral",
    "Amoxicillin",
    "Augmentin",
    "Pantocid",
    "Pan-40",
    "ORS",
    "Metformin",
    "Amlodipine",
    "Cetirizine",
]

# Context words indicating a speaker is naming a medication or tablet
_MED_CONTEXT_HINT_RE = re.compile(
    r"\b(?:tablet|tab|capsule|cap|syrup|drop|drops|inhaler|goli|dawai|dava|medicine|mg|ml)\b|"
    r"(?:गोळी|गोळ्या|औषध|दवाई|दवा|सिरप)",
    re.I,
)


class ConfidenceGatedNormalizer:
    """
    Normalizes common phonetic medication names ONLY when matched by high-confidence
    deterministic rules. Ambiguous or partial medicine-like tokens are flagged in
    `uncertain_terms` and preserved verbatim so the user can confirm them.
    """

    @staticmethod
    async def normalize(raw_text: str, language: str = "auto") -> NormalizationResult:
        raw = (raw_text or "").strip()
        if not raw:
            return NormalizationResult(raw_text="", normalized_text="", meaningful_words=0)

        updated = raw
        applied: List[Dict[str, str]] = []

        # 1. High-confidence deterministic phonetic rules
        for pattern, canonical in _PHONETIC_MED_RULES:
            for match in pattern.finditer(updated):
                orig = match.group(0)
                if orig != canonical:
                    applied.append({"original": orig, "normalized": canonical, "confidence": "high"})
            updated = pattern.sub(canonical, updated)

        # 2. Check for uncertain / near-miss medicine tokens ONLY in Latin tokens when not already normalized
        uncertain: List[Dict[str, str]] = []
        has_med_context = bool(_MED_CONTEXT_HINT_RE.search(updated))
        canonical_lower = {m.lower() for m in _KNOWN_MEDICINE_VOCAB}
        tokens = re.findall(r"[A-Za-z][A-Za-z0-9\-]{3,}", updated)

        seen_uncertain = set()
        for tok in tokens:
            low = tok.lower()
            if low in canonical_lower:
                continue
            # Ignore common non-medicine English/Hinglish/Marathish words
            if low in {
                "fever", "bukhar", "bukhaar", "headache", "cough", "khansi", "sardi", "pain",
                "dard", "throat", "stomach", "doctor", "family", "mother", "father", "brother",
                "sister", "myself", "yesterday", "today", "morning", "evening", "night",
                "since", "days", "hours", "weeks", "taking", "taken", "started", "feeling",
                "breathing", "chest", "bleeding", "vomit", "vomiting", "dizzy", "dizziness",
                "summary", "please", "english", "hindi", "marathi", "mujhe", "kal", "aaj",
                "kalpasun", "ahe", "mala", "taap", "khokla", "dokhe", "sevasetu", "awaaz",
            }:
                continue

            best_med = None
            best_ratio = 0.0
            for med in _KNOWN_MEDICINE_VOCAB:
                med_alpha = re.sub(r"[^a-z]", "", med.lower())
                tok_alpha = re.sub(r"[^a-z]", "", low)
                if not tok_alpha or len(tok_alpha) < 4:
                    continue
                ratio = SequenceMatcher(None, tok_alpha, med_alpha).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_med = med

            # Moderate similarity (0.68 - 0.89) or med context with >=0.62 -> DO NOT silently replace; flag as uncertain!
            threshold = 0.62 if has_med_context else 0.72
            if best_med and threshold <= best_ratio < 0.92 and low not in seen_uncertain:
                seen_uncertain.add(low)
                uncertain.append({
                    "heard": tok,
                    "possible_match": best_med,
                    "confidence": "uncertain",
                    "reason": "Did not silently replace uncertain medication spelling",
                })

        style_hint = WisprMedicalCleaner.detect_code_switched_style(updated)
        meaningful = WisprMedicalCleaner.count_meaningful_words(updated)

        return NormalizationResult(
            raw_text=raw,
            normalized_text=updated,
            applied_corrections=applied,
            uncertain_terms=uncertain,
            style_hint=style_hint,
            meaningful_words=meaningful,
        )


class SpeechProviderRegistry:
    """Reports and orchestrates available STT, TTS, and Wispr Flow demonstration providers."""

    def __init__(self) -> None:
        self.vexyl = VexylIndicSTTProvider()
        self.groq = GroqWhisperSTTProvider()
        self.tts = IndicNeuralTTSProvider()

    async def get_provider_status(self) -> Dict[str, Any]:
        vexyl_online = await self.vexyl.is_available()
        groq_online = await self.groq.is_available()
        svara_online = await IndicTTSService.is_svara_alive()
        wispr_official_configured = bool(os.environ.get("WISPR_FLOW_API_KEY"))

        return {
            "mvp_languages": ["mr", "hi", "en"],
            "supports_code_switching": True,
            "stt": {
                "primary": "vexyl_indic_conformer" if vexyl_online else ("groq_whisper" if groq_online else "browser_speech_recognition"),
                "providers": [
                    {
                        "id": "vexyl_indic_conformer",
                        "label": "VEXYL IndicConformer",
                        "available": vexyl_online,
                        "type": "backend_stt",
                    },
                    {
                        "id": "groq_whisper",
                        "label": "Groq Whisper (whisper-large-v3)",
                        "available": groq_online,
                        "type": "backend_stt",
                    },
                    {
                        "id": "browser_speech_recognition",
                        "label": "Browser Web Speech API (Separate Client Fallback)",
                        "available": True,
                        "type": "browser_fallback",
                        "is_wispr_flow": False,
                    },
                ],
            },
            "tts": {
                "primary": "svara_tts" if svara_online else "neural_indic_tts",
                "providers": [
                    {"id": "svara_tts", "label": "Svara-TTS", "available": svara_online, "type": "backend_tts"},
                    {"id": "neural_indic_tts", "label": "Neural Indic TTS", "available": True, "type": "backend_tts"},
                    {"id": "browser_speech_synthesis", "label": "Browser SpeechSynthesis Fallback", "available": True, "type": "browser_fallback"},
                ],
            },
            "wispr_flow": {
                "official_api_configured": wispr_official_configured,
                "mode": "official_api" if wispr_official_configured else "dictation_demo_and_fallback",
                "note": (
                    "Official Wispr Flow credentials detected."
                    if wispr_official_configured
                    else "Official Wispr Flow developer API is not configured. Using local confidence-gated medical normalization plus separate browser speech fallback."
                ),
            },
        }

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        language: str = "auto",
        recent_language: Optional[str] = None,
    ) -> STTResult:
        if await self.vexyl.is_available():
            try:
                res = await self.vexyl.transcribe(audio_bytes, filename, language)
                if res.text:
                    return res
            except Exception as e:
                print(f"⚠️ VEXYL STT provider error, falling back: {e}")

        if await self.groq.is_available():
            res = await self.groq.transcribe(audio_bytes, filename, language, recent_language=recent_language)
            res.fallback_used = True
            return res

        return STTResult(
            text="",
            detected_language=language if language != "auto" else "en",
            provider="unavailable",
            confidence=0.0,
            is_unclear=True,
            fallback_used=True,
        )


speech_registry = SpeechProviderRegistry()
