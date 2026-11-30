import os
import re
import time
import struct
import math
import asyncio
from typing import Optional, Dict, Any, Tuple, AsyncGenerator, List
import httpx
from groq import Groq
from ..config.settings import get_settings


_GROQ_CLIENT_CACHE: Tuple[str, Optional[Groq]] = ("", None)
_CLEANER_MODEL_COOLDOWN_UNTIL: Dict[str, float] = {}


def _is_real_key(key: Optional[str]) -> bool:
    if not key:
        return False
    low = key.strip().lower()
    return bool(low and not low.startswith("your_") and "placeholder" not in low and low != "changeme")


def _get_groq_client() -> Optional[Groq]:
    """Return a singleton keep-alive Groq client so TLS connections are reused across turns."""
    global _GROQ_CLIENT_CACHE
    api_key = (get_settings().GROQ_API_KEY or "").strip()
    if not _is_real_key(api_key):
        return None
    cached_key, cached_client = _GROQ_CLIENT_CACHE
    if cached_client is not None and cached_key == api_key:
        return cached_client
    http_client = httpx.Client(
        timeout=httpx.Timeout(15.0, connect=4.0),
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
    )
    client = Groq(api_key=api_key, http_client=http_client)
    _GROQ_CLIENT_CACHE = (api_key, client)
    return client


# <1ms deterministic phonetic medication & acronym normalizer for Indian speech transcripts
_PHONETIC_MED_RULES = [
    (re.compile(r"\bb[uy]d[eia]?s[aeou]l+\b", re.I), "Budesal"),
    (re.compile(r"\bbudec[ao]r?t\b|\bbudicort\b", re.I), "Budecort"),
    (re.compile(r"\bpar[ae]c[ei]t[ae]?mol+e?\b|\bpara\s*sitamol\b", re.I), "Paracetamol"),
    (re.compile(r"\bmont[aei]+r[\s\-]*(?:el|l)[\s\-]*c\b", re.I), "Montair-LC"),
    (re.compile(r"\bamoxicil+in\b|\bamoxycil+in\b", re.I), "Amoxicillin"),
    (re.compile(r"\bazithr[ao]l\b", re.I), "Azithral"),
    (re.compile(r"\bpantoc[ie]d\b", re.I), "Pantocid"),
    (re.compile(r"\bpan[\s\-]*40\b", re.I), "Pan-40"),
    (re.compile(r"\bcombifl[ao]m\b", re.I), "Combiflam"),
    (re.compile(r"\bdolo[\s\-]*650\b", re.I), "Dolo-650"),
    (re.compile(r"\b[ck]roc[ie]n\b", re.I), "Crocin"),
    (re.compile(r"\b[ao]ugm[ae]ntin\b", re.I), "Augmentin"),
    (re.compile(r"\bmjpjay\b", re.I), "MJPJAY"),
    (re.compile(r"\bayushman\s+bharat\b", re.I), "Ayushman Bharat"),
    (re.compile(r"\bpm[-\s]?jay\b", re.I), "PM-JAY"),
    (re.compile(r"\ba+bha\s+card\b", re.I), "ABHA Card"),
    (re.compile(r"\ba+bha\s+id\b", re.I), "ABHA ID"),
    (re.compile(r"\bo[\s.]?r[\s.]?s\b", re.I), "ORS"),
]

_FILLER_TOKENS = {
    "uh", "um", "umm", "hmm", "hm", "ah", "eh", "oh", "uhh", "erm", "er",
    "a", "an", "the", "ji", "ok", "okay", "hello", "hi", "hey", "please", "pls",
    "ना", "अं", "हं", "जी", "ओके", "हॅलो", "हेलो", "नमस्ते",
}

_CONFIRMATION_TOKENS = {
    "yes", "yeah", "yep", "yup", "ok", "okay", "confirm", "correct", "right", "send",
    "no", "nope", "wrong", "change", "edit",
    "haan", "ha", "han", "ji", "sahi", "theek", "thik", "bhejo", "nahi", "galat", "badlo",
    "हाँ", "हां", "हा", "जी", "सही", "ठीक", "भेजो", "भेजें", "नहीं", "गलत",
    "हो", "होय", "बरोबर", "पाठवा", "नाही", "चूक",
    "అవును", "సరి", "పంపండి", "కాదు",
}

_HINGLISH_MARKERS = {
    "mujhe", "mujhko", "mere", "meri", "mera", "bete", "beti", "kal", "aaj", "se", "bukhar", "bukhaar",
    "dard", "sar", "sir", "khansi", "khaansi", "sardi", "jukam", "zukaam", "pet", "ulti",
    "saans", "chakkar", "kya", "hai", "hain", "hoon", "hu", "ahe", "mala", "tap", "taap",
    "dokhe", "dukh", "dukhna", "dikhana", "dawai", "dava", "goli", "subah", "raat", "din",
    "saal", "varsh", "bacche", "baccha", "bimar", "beemar", "chahiye", "karu", "karun", "lena",
    "le", "sakta", "sakti", "khana", "pani", "neend", "aaram", "ko", "aur", "ya",
    "nahi", "nahin", "takleef", "uski", "uska", "umar", "kuch", "koi", "bimari", "bataiye",
    "do", "teen", "chaar", "aa", "raha", "rahi", "rahe", "ho", "aap", "aapko", "achha",
    "theek", "bhi", "pareshani", "dikkat", "kalpasun", "divas", "khokla", "ani", "pan",
    "hotoy", "yeto", "yetoy", "dukhate", "dukhtay", "kasa", "kashi", "kay", "aani", "divsanpasun",
}


def _indian_phonetic_cleanup(text: str) -> Tuple[str, bool]:
    """
    Fast (<1ms) Indian medical phonetic correction.
    Returns (cleaned_text, had_medical_correction).
    """
    updated = text
    changed = False
    for pattern, repl in _PHONETIC_MED_RULES:
        next_val = pattern.sub(repl, updated)
        if next_val != updated:
            changed = True
            updated = next_val
    return updated, changed


class WisprMedicalCleaner:
    """
    Wispr-style transcript cleaner using fast deterministic Indian medical rules
    with Groq LLM fallback only for fragmented or ambiguous transcripts.
    """

    SYSTEM_PROMPT = """You are a medical speech-to-text post-processor for an Indian healthcare system ('SevaSetu AI').
Your task is to clean, punctuate, and correct raw speech-to-text transcripts in Indian languages ONLY.

CRITICAL INSTRUCTIONS:
1. Punctuation & Capitalization: Add appropriate commas, periods, question marks, or danda (।).
2. Medical Term Correction: Map phonetically misheard Indian medications to accurate clinical spellings (Budesal, Budecort, Paracetamol, Montair-LC, Augmentin, Amoxicillin, Pan-40, Pantocid, Azithral, Combiflam, Dolo-650, MJPJAY, Ayushman Bharat, PM-JAY, ABHA ID).
3. Preserve Exact Indian Language & Script: Never translate Hindi, Marathi, Telugu, Tamil, Bengali, Gujarati, Kannada, Malayalam, Punjabi, Odia, Urdu, Assamese, or Indian English into another language.
4. Keep Romanized Hinglish/Marathish in Roman Script: If the raw transcript uses Latin/Roman letters (such as Hinglish or Marathish), NEVER transliterate it into Devanagari or another script.
5. Output ONLY the cleaned transcript string with no quotes or preamble.
"""

    @staticmethod
    def _clean_sync(raw_text: str, language: Optional[str] = None) -> str:
        clean_input = raw_text.strip()
        client = _get_groq_client()
        if not client:
            return clean_input

        try:
            current_settings = get_settings()
            primary_model = (current_settings.AI_MODEL or "openai/gpt-oss-20b").strip()
            if _CLEANER_MODEL_COOLDOWN_UNTIL.get(primary_model, 0.0) > time.monotonic():
                return clean_input
            user_msg = f"Raw transcript: {clean_input}"
            if language:
                user_msg += f"\nSpoken Language: {language}"

            kwargs: Dict[str, Any] = {
                "model": primary_model,
                "messages": [
                    {"role": "system", "content": WisprMedicalCleaner.SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
                "temperature": 0.1,
                "max_tokens": 350,
            }
            if "gpt-oss" in primary_model.lower():
                kwargs["reasoning_effort"] = "low"

            completion = client.chat.completions.create(**kwargs)

            raw_content = completion.choices[0].message.content or ""
            cleaned = raw_content.strip()
            if not cleaned or len(cleaned) > max(len(clean_input) * 3, 120):
                return clean_input

            if (cleaned.startswith('"') and cleaned.endswith('"')) or (
                cleaned.startswith("'") and cleaned.endswith("'")
            ):
                cleaned = cleaned[1:-1].strip()

            # Preserve exact script: reject unwanted Latin -> Indic transliteration
            if not re.search(r"[\u0900-\u0DFF]", clean_input) and re.search(r"[\u0900-\u0DFF]", cleaned):
                return clean_input

            return cleaned
        except Exception as e:
            if "429" in str(e) or "rate_limit" in str(e).lower():
                _CLEANER_MODEL_COOLDOWN_UNTIL[(get_settings().AI_MODEL or "openai/gpt-oss-20b").strip()] = time.monotonic() + 120.0
            print(f"⚠️ Wispr-style cleaner error: {e}. Falling back to raw transcript.")
            return clean_input

    @staticmethod
    def _needs_llm_cleanup(text: str) -> bool:
        """Skip slow LLM cleanup when Whisper already returned clean, punctuated Indian speech."""
        stripped = text.strip()
        words = stripped.split()
        if len(words) <= 9:
            return False
        has_punct = any(ch in stripped for ch in (".", "?", "!", "।", ",", "؟"))
        return not has_punct

    @staticmethod
    def count_meaningful_words(text: str) -> int:
        """Count non-filler meaningful words remaining after phonetic cleanup."""
        if not text:
            return 0
        cleaned = re.sub(r"[.,!?।؟\-_~*\"'()\[\]{}:;/\\]+", " ", text.strip())
        tokens = [t.strip().lower() for t in cleaned.split() if t.strip()]
        meaningful = [t for t in tokens if t not in _FILLER_TOKENS and len(t) >= 1]
        return len(meaningful)

    @staticmethod
    def is_confirmation_or_numeric_answer(text: str) -> bool:
        """Allow explicit confirmation/correction or numeric age answers during active intake."""
        if not text:
            return False
        stripped = re.sub(r"[.,!?।؟\"']+", " ", text.strip()).strip().lower()
        tokens = stripped.split()
        if not tokens:
            return False
        if any(t in _CONFIRMATION_TOKENS for t in tokens):
            return True
        if len(tokens) == 1 and re.fullmatch(r"\d{1,3}", tokens[0]):
            return True
        return False

    @staticmethod
    def detect_code_switched_style(text: str) -> Optional[str]:
        """Detect Romanized Hinglish / Marathish code-switching in Latin-script utterances."""
        if not text or re.search(r"[\u0900-\u0DFF]", text):
            return None
        words = set(re.findall(r"[a-zA-Z]+", text.lower()))
        hits = words.intersection(_HINGLISH_MARKERS)
        strong_hindi = {
            "mujhe", "mujhko", "bukhar", "bukhaar", "dard", "khansi", "khaansi", "sardi",
            "jukam", "zukaam", "saans", "chakkar", "takleef", "dawai", "dava", "goli",
            "aapko", "raha", "rahi", "hai", "hain", "hoon", "nahi", "nahin", "kya",
        }
        strong_marathi = {
            "ahe", "mala", "kase", "dokhe", "tap", "taap", "kay", "aani", "ani",
            "kalpasun", "divsanpasun", "hotoy", "yeto", "yetoy", "dukhate", "dukhtay",
            "khokla", "tras",
        }
        if len(hits) >= 2 or (len(hits) >= 1 and bool(words.intersection(strong_hindi | strong_marathi)) and len(words) <= 6):
            if words.intersection(strong_marathi):
                return "marathish"
            if words.intersection(strong_hindi) or len(hits) >= 2:
                return "hinglish"
        return None

    @staticmethod
    async def clean_transcript(raw_text: str, language: Optional[str] = None) -> str:
        """Ultra-low-latency Wispr-style medical transcript cleanup."""
        if not raw_text or not raw_text.strip():
            return ""

        clean_input = raw_text.strip()
        fast_cleaned, _ = _indian_phonetic_cleanup(clean_input)
        if len(fast_cleaned.split()) <= 1 and len(fast_cleaned) < 15:
            return fast_cleaned

        if WisprMedicalCleaner.detect_code_switched_style(fast_cleaned):
            return fast_cleaned

        if not WisprMedicalCleaner._needs_llm_cleanup(fast_cleaned):
            return fast_cleaned

        return await asyncio.to_thread(WisprMedicalCleaner._clean_sync, fast_cleaned, language)


def _local_ipv4_url(url: str) -> str:
    """Avoid Windows IPv6 ::1 loopback fallback delays when probing local IPv4 servers."""
    return url.replace("://localhost:", "://127.0.0.1:").replace("://localhost/", "://127.0.0.1/")


class IndicSTTService:
    """
    Indian-Only Speech-to-Text service supporting:
    1. VEXYL-STT (Self-hosted server wrapping AI4Bharat IndicConformer for Indian languages)
    2. Groq Whisper API (whisper-large-v3) restricted to Indian languages + Indian English
    """

    _vexyl_cache: Tuple[float, bool] = (0.0, False)
    _CACHE_TTL_SEC = 60.0

    # Common Whisper hallucinations on silent/noisy clips
    SILENCE_HALLUCINATIONS = {
        "thank you.",
        "thank you",
        "thank you very much",
        "thank you very much.",
        "thanks for watching.",
        "thanks for watching",
        "thank you for watching.",
        "thank you for watching",
        "please subscribe",
        "please subscribe.",
        "you",
        "you.",
        "bye.",
        "bye",
        "subtitles by the amara.org community",
        "amara.org",
        "mbc 뉴스",
        "...",
        "..",
        ".",
        "uh",
        "um",
        "hmm",
        "silence",
        "applause",
        "[music]",
        "[blank_audio]",
        "music",
        "♪",
    }

    SUPPORTED_WHISPER_LANGS = {"hi", "mr", "en"}

    WHISPER_LANG_NAME_TO_CODE = {
        "hindi": "hi",
        "marathi": "mr",
        "urdu": "ur",  # Never treat Urdu as Hindi
        "nepali": "hi",
        "konkani": "mr",
        "sanskrit": "hi",
        "sindhi": "hi",
        "english": "en",
    }

    NON_INDIAN_WHISPER_LANGS = {
        "spanish", "french", "german", "italian", "portuguese", "dutch", "russian",
        "japanese", "korean", "chinese", "mandarin", "cantonese", "arabic", "persian",
        "farsi", "turkish", "polish", "vietnamese", "thai", "indonesian", "malay",
        "swedish", "norwegian", "danish", "finnish", "greek", "hebrew", "ukrainian",
        "czech", "romanian", "hungarian", "swahili", "tagalog", "filipino",
    }

    NON_INDIAN_TEXT_PATTERN = re.compile(
        r"(?:\b(?:bonjour|salut|merci|j'ai|mal à la|tengo|fiebre|dolor|gracias|hola|buenos|"
        r"ich habe|schmerzen|danke|guten|wie geht|ciao|grazie|ho mal|obrigado|privet|spasibo)\b)",
        re.I,
    )

    MARATHI_STRICT_MARKERS = (
        "ळ", "आहे", "आहेत", "नाही", "मला", "काय", "तुम्ही", "तुम्हाला", "माझा", "माझी", "माझे",
        "माझ्या", "पासून", "आणि", "करू", "कसे", "कसा", "कशी", "झालं", "झाला", "झाली",
        "दुखतंय", "दुखते", "येतोय", "येतेय", "येत", "घेऊ", "होय", "बरं", "सांगा", "डोकेदुखी",
        "कालपासून", "दिवसांपासून", "सर्दी", "वाटतंय", "वाटत", "होतोय", "त्रास", "खोकला", "तापा",
    )

    HINDI_STRICT_MARKERS = (
        "है", "हैं", "हूँ", "हूं", "मैं", "मुझे", "मेरा", "मेरी", "मेरे", "नहीं", "नही", "क्या",
        "कैसे", "कैसा", "कैसी", "और", "करूँ", "बताइए", "हुआ", "हुई", "रहा", "रही", "रहे",
        "बेटे", "बेटी", "चाहिए", "दवाई", "बुखार", "आपको", "इसके", "अलावा", "परेशानी",
    )

    CLARIFICATION_PROMPTS = {
        "hi": "मुझे पूरी बात साफ सुनाई नहीं दी। कृपया उम्र और लक्षण थोड़ा विस्तार से बताइए।",
        "mr": "मला नीट ऐकू आले नाही. कृपया वय आणि लक्षणे थोडी सविस्तर सांगाल का?",
        "te": "నాకు స్పష్టంగా వినిపించలేదు. దయచేసి వయసు మరియు లక్షణాలు కొంచెం స్పష్టంగా చెప్పగలరా?",
        "ta": "எனக்கு தெளிவாகக் கேட்கவில்லை. தயவுசெய்து வயது மற்றும் அறிகுறிகளைச் சொல்லுங்கள்.",
        "bn": "আমি স্পষ্ট শুনতে পাইনি। অনুগ্রহ করে বয়স এবং উপসর্গগুলো একটু বিস্তারিত বলুন।",
        "gu": "મને સ્પષ્ટ સંભળાયું નથી. કૃપા કરીને ઉંમર અને લક્ષણો થોડા વિગતવાર જણાવશો?",
        "kn": "ನನಗೆ ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ವಯಸ್ಸು ಮತ್ತು ಲಕ್ಷಣಗಳನ್ನು ಸ್ವಲ್ಪ ವಿವರವಾಗಿ ಹೇಳಿ.",
        "ml": "എനിക്ക് വ്യക്തമായി കേട്ടില്ല. ദയവായി പ്രായവും ലക്ഷണങ്ങളും ഒന്നു കൂടി പറയാമോ?",
        "pa": "ਮੈਨੂੰ ਸਾਫ਼ ਸੁਣਾਈ ਨਹੀਂ ਦਿੱਤਾ। ਕਿਰਪਾ ਕਰਕੇ ਉਮਰ ਅਤੇ ਲੱਛਣ ਦੁਬਾਰਾ ਦੱਸੋ।",
        "or": "ମୁଁ ସ୍ପଷ୍ଟ ଶୁଣିପାରିଲି ନାହିଁ। ଦୟାକରି ବୟସ ଏବଂ ଲକ୍ଷଣ ଟିକେ ବିସ୍ତାରରେ କୁହନ୍ତୁ।",
        "ur": "مجھے واضح سنائی نہیں دیا۔ براہ کرم عمر اور علامات ذرا تفصیل سے بتائیے۔",
        "as": "মই স্পষ্টকৈ শুনা নাপালোঁ। অনুগ্ৰহ কৰি বয়স আৰু লক্ষণবোৰ আকৌ কওকচোন।",
        "en": "I didn't catch the full details clearly. Could you please share the symptoms and age again?",
    }

    @staticmethod
    def get_clarification_question(lang_code: str) -> str:
        base = (lang_code or "en").lower().split("-")[0]
        return IndicSTTService.CLARIFICATION_PROMPTS.get(base, IndicSTTService.CLARIFICATION_PROMPTS["en"])

    @staticmethod
    def get_unsupported_language_message() -> str:
        return (
            "Namaste! SevaSetu AI only supports Indian languages like Hindi, Marathi, Telugu, "
            "Tamil, Bengali, Gujarati, and Indian English. Please speak in an Indian language."
        )

    @staticmethod
    def detect_language_code(
        text: str,
        whisper_lang: Optional[str] = None,
        recent_language: Optional[str] = None,
    ) -> str:
        """
        Strictly detect Indian languages (+ Indian English) from script, Marathi/Hindi markers,
        Whisper hint, and recent session context. Rejects non-Indian languages as 'unsupported'.
        """
        wl = (whisper_lang or "").lower().strip()

        if text:
            # 1. Explicit non-Indian scripts (CJK, Kana, Hangul, Cyrillic, Greek, Hebrew, Thai)
            if re.search(r"[\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF\u0400-\u04FF\u0370-\u03FF\u0590-\u05FF\u0E00-\u0E7F]", text):
                return "unsupported"

            # 2. Never treat Perso-Arabic / Urdu script as Hindi
            if re.search(r"[\u0600-\u06FF]", text):
                if wl in ("arabic", "persian", "farsi"):
                    return "unsupported"
                return "ur"

            # 3. Devanagari disambiguation: Marathi vs Hindi using markers + recent context
            if re.search(r"[\u0900-\u097F]", text):
                mr_score = sum(2 if m == "ळ" else 1 for m in IndicSTTService.MARATHI_STRICT_MARKERS if m in text)
                hi_score = sum(1 for m in IndicSTTService.HINDI_STRICT_MARKERS if m in text)

                if mr_score > hi_score:
                    return "mr"
                if hi_score > mr_score:
                    return "hi"
                if wl == "marathi":
                    return "mr"
                if wl == "hindi":
                    return "hi"
                if recent_language in ("mr", "hi"):
                    return recent_language
                return "hi"

            # 4. Non-Indian European phrases in Latin script
            if IndicSTTService.NON_INDIAN_TEXT_PATTERN.search(text):
                return "unsupported"

            # 5. Latin-script Romanized Hinglish / Marathish detection before English fallback
            style = WisprMedicalCleaner.detect_code_switched_style(text)
            if style == "marathish":
                return "mr"
            if style == "hinglish":
                return "hi"

            # 6. Short/ambiguous replies ("2 din", "haan", "ok", "yes", "101") preserve active session language
            words = re.findall(r"[A-Za-z]+", text.lower())
            if recent_language in ("hi", "mr") and len(words) <= 2:
                return recent_language

        if wl in IndicSTTService.NON_INDIAN_WHISPER_LANGS:
            return "unsupported"

        if wl:
            mapped = IndicSTTService.WHISPER_LANG_NAME_TO_CODE.get(wl)
            if mapped:
                return mapped

        if recent_language in ("hi", "mr", "en"):
            return recent_language

        return "en"

    @staticmethod
    def normalize_pcm_soft_gain(
        pcm_bytes: bytes, target_rms: float = 2800.0, max_gain: float = 6.0
    ) -> bytes:
        """Apply clean soft gain boost when microphone recording level is quiet."""
        if not pcm_bytes or len(pcm_bytes) < 640:
            return pcm_bytes
        num_samples = len(pcm_bytes) // 2
        samples = struct.unpack(f"<{num_samples}h", pcm_bytes[: num_samples * 2])
        sq_sum = 0.0
        for s in samples:
            sq_sum += s * s
        rms = math.sqrt(sq_sum / max(1, num_samples))
        if rms < 35.0 or rms >= target_rms:
            return pcm_bytes

        # Cap amplification cleanly relative to expected crest factor (~4.5x RMS) rather than single-sample pops
        desired_gain = min(max_gain, target_rms / max(1.0, rms))
        crest_safe_gain = 26000.0 / max(1.0, rms * 4.2)
        gain = min(desired_gain, max(1.8, crest_safe_gain))
        if gain <= 1.1:
            return pcm_bytes

        boosted = [
            max(-32768, min(32767, int(round(s * gain))))
            for s in samples
        ]
        return struct.pack(f"<{num_samples}h", *boosted)

    @staticmethod
    def has_speech_energy(pcm_bytes: bytes, min_rms: float = 65.0) -> bool:
        """
        Verify 16-bit PCM buffer contains modulated human speech energy rather than
        pure silence or steady flat room/fan noise.
        """
        if not pcm_bytes or len(pcm_bytes) < 2400:
            return False
        num_samples = len(pcm_bytes) // 2
        if num_samples < 1200:
            return False
        samples = struct.unpack(f"<{num_samples}h", pcm_bytes[: num_samples * 2])

        # Compute RMS across 80ms frames (1280 samples at 16kHz) to separate steady fan hum from speech
        frame_size = 1280
        frame_rms_list = []
        for start in range(0, num_samples - frame_size + 1, frame_size):
            sq = 0.0
            for i in range(start, start + frame_size):
                s = samples[i]
                sq += s * s
            frame_rms_list.append(math.sqrt(sq / frame_size))

        if not frame_rms_list:
            return False

        sorted_rms = sorted(frame_rms_list)
        median_rms = sorted_rms[len(sorted_rms) // 2]
        max_rms = sorted_rms[-1]

        if max_rms < min_rms:
            return False

        # Steady fan hum has moderate median and very flat dynamic range (max / median < 1.22)
        if median_rms > 60.0 and max_rms < 240.0 and (max_rms / max(1.0, median_rms)) < 1.22:
            return False

        return True

    @staticmethod
    def trim_silence_pcm16(
        pcm_bytes: bytes,
        sample_rate: int = 16000,
        min_frame_rms: float = 95.0,
        pad_ms: int = 180,
    ) -> bytes:
        """
        Trim leading and trailing silence from 16kHz 16-bit PCM while retaining `pad_ms`
        margin around active speech so Whisper does not hallucinate or misdetect language
        on long pre-speech room noise.
        """
        if not pcm_bytes or len(pcm_bytes) < 6400:
            return pcm_bytes
        num_samples = len(pcm_bytes) // 2
        samples = struct.unpack(f"<{num_samples}h", pcm_bytes[: num_samples * 2])
        frame_len = max(320, int(sample_rate * 0.05))  # 50ms frames
        first_active = None
        last_active = None

        for idx, start in enumerate(range(0, num_samples - frame_len + 1, frame_len)):
            sq = 0.0
            for i in range(start, start + frame_len, 2):
                s = samples[i]
                sq += s * s
            rms = math.sqrt(sq / (frame_len / 2))
            if rms >= min_frame_rms:
                if first_active is None:
                    first_active = start
                last_active = start + frame_len

        if first_active is None or last_active is None:
            return pcm_bytes

        pad_samples = int((sample_rate * pad_ms) / 1000)
        trim_start = max(0, first_active - pad_samples)
        trim_end = min(num_samples, last_active + pad_samples)
        if trim_end <= trim_start:
            return pcm_bytes
        return pcm_bytes[trim_start * 2 : trim_end * 2]

    @staticmethod
    def filter_hallucination(text: str, segments: Optional[Any] = None) -> str:
        if not text:
            return ""
        cleaned = text.strip()
        low = cleaned.lower().strip(" .!?,।")
        if cleaned.lower() in IndicSTTService.SILENCE_HALLUCINATIONS or low in IndicSTTService.SILENCE_HALLUCINATIONS:
            return ""
        if len(cleaned) <= 1 and not re.search(r"[\u0900-\u0DFF0-9]", cleaned):
            return ""
        if segments:
            try:
                seg_list = list(segments)
                if seg_list and all(
                    (getattr(seg, "no_speech_prob", None) if not isinstance(seg, dict) else seg.get("no_speech_prob", 0.0)) > 0.92
                    for seg in seg_list
                ) and len(cleaned.split()) <= 3:
                    return ""
            except Exception:
                pass
        return cleaned

    @staticmethod
    async def is_vexyl_alive() -> bool:
        """Check if self-hosted VEXYL-STT server is reachable (cached for 60s)."""
        current_settings = get_settings()
        if not current_settings.VOICE_ENABLE_INDIC_AI or not current_settings.VEXYL_STT_REST_URL:
            return False

        now = time.monotonic()
        cached_at, cached_val = IndicSTTService._vexyl_cache
        if now - cached_at < IndicSTTService._CACHE_TTL_SEC:
            return cached_val

        alive = False
        try:
            probe_base = _local_ipv4_url(current_settings.VEXYL_STT_REST_URL.rstrip('/'))
            async with httpx.AsyncClient(timeout=0.15) as client:
                res = await client.get(f"{probe_base}/health")
                alive = res.status_code == 200
        except Exception:
            alive = False

        IndicSTTService._vexyl_cache = (now, alive)
        return alive

    @staticmethod
    async def transcribe_with_vexyl(
        audio_bytes: bytes, filename: str, language: Optional[str] = None
    ) -> Optional[str]:
        """Send audio to self-hosted VEXYL-STT server."""
        current_settings = get_settings()
        try:
            url = f"{current_settings.VEXYL_STT_REST_URL.rstrip('/')}/api/v1/transcribe"
            data = {}
            if language:
                data["language"] = language

            files = {"file": (filename, audio_bytes, "audio/webm")}
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.post(url, data=data, files=files)
                if res.status_code == 200:
                    resp_json = res.json()
                    return resp_json.get("text") or resp_json.get("transcript")
        except Exception as e:
            print(f"⚠️ VEXYL-STT request failed: {e}")

        return None

    @staticmethod
    def _extract_low_confidence_segments(segments: Optional[Any]) -> List[Dict[str, Any]]:
        """Identify segments with low Whisper log-probability or high no-speech probability."""
        low_conf: List[Dict[str, Any]] = []
        if not segments:
            return low_conf
        try:
            for seg in list(segments):
                seg_text = (getattr(seg, "text", None) if not isinstance(seg, dict) else seg.get("text", "")) or ""
                avg_lp = getattr(seg, "avg_logprob", None) if not isinstance(seg, dict) else seg.get("avg_logprob", None)
                no_sp = getattr(seg, "no_speech_prob", None) if not isinstance(seg, dict) else seg.get("no_speech_prob", None)
                if not seg_text.strip():
                    continue
                is_low = (avg_lp is not None and float(avg_lp) < -0.75) or (no_sp is not None and float(no_sp) > 0.45)
                if is_low:
                    low_conf.append({
                        "text": seg_text.strip(),
                        "avg_logprob": round(float(avg_lp), 3) if avg_lp is not None else None,
                        "no_speech_prob": round(float(no_sp), 3) if no_sp is not None else None,
                    })
        except Exception:
            pass
        return low_conf

    @staticmethod
    def _transcribe_groq_meta_sync(
        audio_bytes: bytes,
        filename: str,
        language: Optional[str] = None,
        recent_language: Optional[str] = None,
    ) -> Dict[str, Any]:
        client = _get_groq_client()
        if not client:
            raise RuntimeError("GROQ_API_KEY is not configured.")

        req_mode = (language or "auto").lower().split("-")[0].strip()
        lang_code = req_mode if req_mode in IndicSTTService.SUPPORTED_WHISPER_LANGS else None

        def _build_kwargs(force_lang: Optional[str]) -> Dict[str, Any]:
            kw: Dict[str, Any] = {
                "file": (filename or "audio.webm", audio_bytes),
                "model": "whisper-large-v3",
                "response_format": "verbose_json",
                "temperature": 0.0,
            }
            if force_lang == "en":
                kw["language"] = "en"
                kw["prompt"] = (
                    "Indian English health conversation. I have had fever, cough, body pain since two days. "
                    "Medicines: Paracetamol, Dolo-650, Crocin, Budesal, Montair-LC, ORS."
                )
            elif force_lang == "mr":
                kw["language"] = "mr"
                kw["prompt"] = (
                    "हे भारतीय आरोग्य संभाषण आहे. मला दोन दिवसांपासून ताप, खोकला, सर्दी, डोकेदुखी आणि अशक्तपणा आहे. "
                    "औषधे: पॅरासिटामॉल, डोलो-650, क्रोसिन, ओआरएस."
                )
            elif force_lang == "hi":
                kw["language"] = "hi"
                kw["prompt"] = (
                    "यह भारतीय स्वास्थ्य बातचीत है। मुझे दो दिन से बुखार, खांसी, जुकाम, सिरदर्द और कमजोरी है। "
                    "दवाइयाँ: पैरासिटामोल, डोलो-650, क्रोसिन, ओआरएस।"
                )
            elif req_mode == "hinglish":
                # Do not lock Whisper into Devanagari-only so English words (fever, body pain, tablet) stay crisp
                kw["prompt"] = (
                    "Namaste, mujhe do din se fever aa raha hai aur body pain ho raha hai. "
                    "मुझे दो दिन से बुखार और खांसी है। Paracetamol, Dolo-650, tablet, problem."
                )
            else:
                # Focused MVP prompt (Marathi, Hindi, Hinglish, Indian English only — no unrelated Indic/Urdu scripts)
                kw["prompt"] = (
                    "नमस्ते, मुझे दो दिन से बुखार आ रहा है। "
                    "मला दोन दिवसांपासून ताप येत आहे. "
                    "Mujhe kal se fever aur body pain hai. I have fever and cough. Paracetamol, Dolo-650."
                )
            return kw

        transcription = client.audio.transcriptions.create(**_build_kwargs(lang_code))
        segments = getattr(transcription, "segments", None)
        raw_text = IndicSTTService.filter_hallucination(getattr(transcription, "text", "") or "", segments=segments)
        whisper_lang = (getattr(transcription, "language", None) or "").lower().strip()

        # If Whisper returned Perso-Arabic script or classified Hindi audio as Urdu in auto/hi/hinglish,
        # re-transcribe the audio explicitly as Hindi Devanagari. Never silently treat Urdu script as Hindi.
        has_perso_arabic = bool(re.search(r"[\u0600-\u06FF]", raw_text))
        if (has_perso_arabic or whisper_lang == "urdu") and lang_code not in ("en", "mr"):
            retry = client.audio.transcriptions.create(**_build_kwargs("hi"))
            retry_segs = getattr(retry, "segments", None)
            retry_text = IndicSTTService.filter_hallucination(getattr(retry, "text", "") or "", segments=retry_segs)
            if retry_text and not re.search(r"[\u0600-\u06FF]", retry_text):
                raw_text = retry_text
                segments = retry_segs
                whisper_lang = "hindi"
                has_perso_arabic = False

        if has_perso_arabic:
            # Do not treat unrecoverable Urdu transcription as Hindi
            return {
                "text": "",
                "raw_rejected_text": raw_text,
                "detected_language": "ur",
                "whisper_language": whisper_lang or "urdu",
                "urdu_rejected": True,
                "low_confidence_segments": IndicSTTService._extract_low_confidence_segments(segments),
            }

        detected_code = IndicSTTService.detect_language_code(raw_text, whisper_lang, recent_language=recent_language)
        if detected_code in ("unsupported", "ur"):
            return {
                "text": "" if detected_code == "ur" else raw_text,
                "detected_language": detected_code,
                "whisper_language": whisper_lang,
                "urdu_rejected": detected_code == "ur",
                "low_confidence_segments": IndicSTTService._extract_low_confidence_segments(segments),
            }

        if lang_code in ("mr", "hi", "en"):
            if lang_code == "mr" and detected_code == "hi":
                detected_code = "mr"
            elif not raw_text:
                detected_code = lang_code
        elif req_mode == "hinglish":
            detected_code = "hi"

        low_conf_segs = IndicSTTService._extract_low_confidence_segments(segments)
        return {
            "text": raw_text,
            "detected_language": detected_code,
            "whisper_language": whisper_lang,
            "low_confidence_segments": low_conf_segs,
        }

    @staticmethod
    def _transcribe_groq_detailed_sync(
        audio_bytes: bytes,
        filename: str,
        language: Optional[str] = None,
        recent_language: Optional[str] = None,
    ) -> Tuple[str, str]:
        meta = IndicSTTService._transcribe_groq_meta_sync(audio_bytes, filename, language, recent_language)
        return meta["text"], meta["detected_language"]

    @staticmethod
    async def transcribe_with_groq_whisper_meta(
        audio_bytes: bytes,
        filename: str,
        language: Optional[str] = None,
        recent_language: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await asyncio.to_thread(
            IndicSTTService._transcribe_groq_meta_sync, audio_bytes, filename, language, recent_language
        )

    @staticmethod
    async def transcribe_with_groq_whisper(
        audio_bytes: bytes,
        filename: str,
        language: Optional[str] = None,
        recent_language: Optional[str] = None,
    ) -> str:
        """Non-blocking Groq Whisper API (whisper-large-v3) fallback STT."""
        text, _ = await asyncio.to_thread(
            IndicSTTService._transcribe_groq_detailed_sync, audio_bytes, filename, language, recent_language
        )
        return text

    @staticmethod
    async def transcribe_with_groq_whisper_detailed(
        audio_bytes: bytes,
        filename: str,
        language: Optional[str] = None,
        recent_language: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Returns (raw_text, detected_language_code) preserving native script."""
        return await asyncio.to_thread(
            IndicSTTService._transcribe_groq_detailed_sync, audio_bytes, filename, language, recent_language
        )

    @staticmethod
    async def transcribe(
        audio_bytes: bytes, filename: str = "audio.webm", language: Optional[str] = None
    ) -> Tuple[str, str]:
        """
        Unified STT pipeline:
        Attempts VEXYL-STT (AI4Bharat IndicConformer) first;
        If unreachable or failed, automatically falls back to Groq Whisper.
        Returns: (cleaned_text, engine_used)
        """
        current_settings = get_settings()
        engine_used = "groq_whisper"
        raw_text = None

        if current_settings.VOICE_ENABLE_INDIC_AI and await IndicSTTService.is_vexyl_alive():
            try:
                raw_text = await IndicSTTService.transcribe_with_vexyl(audio_bytes, filename, language)
                if raw_text:
                    engine_used = "vexyl_indic_conformer"
            except Exception as e:
                print(f"⚠️ VEXYL-STT failed, engaging fallback: {e}")

        if not raw_text:
            raw_text = await IndicSTTService.transcribe_with_groq_whisper(audio_bytes, filename, language)
            engine_used = "groq_whisper"

        if not raw_text:
            return "", engine_used

        cleaned_text = await WisprMedicalCleaner.clean_transcript(raw_text, language=language)
        return cleaned_text, engine_used


class IndicTTSService:
    """
    Natural Human-Sounding Indian-Only Text-to-Speech Service:
    1. Local / Self-Hosted Svara-TTS GPU (19 Indian languages with emotion styles)
    2. Authentic Indian Expressive Neural Voices (Female: NeerjaExpressive / Swara / Aarohi / Shruti;
       Male: Prabhat / Madhur / Manohar / Mohan) — unstretched native cadence, zero US accent
    3. Svara-TTS Live HuggingFace Space (optional when selected or GPU unavailable)
    4. Offline Hindi fallback safety net
    """

    _svara_cache: Tuple[float, bool] = (0.0, False)
    _CACHE_TTL_SEC = 15.0
    _kokoro_instance = None
    _kokoro_failed: bool = False
    _orpheus_blocked: bool = False
    _svara_space_cooldown_until: float = 0.0
    _audio_cache: Dict[str, Dict[str, Any]] = {}
    _MAX_AUDIO_CACHE = 120

    SVARA_SPACE_LANG_MAP = {
        "hi": "Hindi (हिन्दी)",
        "mr": "Marathi (मराठी)",
        "te": "Telugu (తెలుగు)",
        "ta": "Tamil (தமிழ்)",
        "bn": "Bengali (বাংলা)",
        "gu": "Gujarati (ગુજરાતી)",
        "kn": "Kannada (ಕನ್ನಡ)",
        "ml": "Malayalam (മലയാളം)",
        "pa": "Punjabi (ਪੰਜਾਬੀ)",
        "as": "Assamese (অসমীয়া)",
        "en": "English (Indian)",
    }

    # Expressive & authentic Indian Female Neural Voices (Zero global/US voices)
    INDIC_FEMALE_VOICES = {
        "hi": "hi-IN-SwaraNeural",
        "mr": "mr-IN-AarohiNeural",
        "te": "te-IN-ShrutiNeural",
        "ta": "ta-IN-PallaviNeural",
        "bn": "bn-IN-TanishaaNeural",
        "as": "bn-IN-TanishaaNeural",
        "gu": "gu-IN-DhwaniNeural",
        "kn": "kn-IN-SapnaNeural",
        "ml": "ml-IN-SobhanaNeural",
        "or": "hi-IN-SwaraNeural",
        "pa": "hi-IN-SwaraNeural",
        "ur": "ur-IN-GulNeural",
        "en": "en-IN-NeerjaExpressiveNeural",
    }

    # Warm Indian Male Neural Voices
    INDIC_MALE_VOICES = {
        "hi": "hi-IN-MadhurNeural",
        "mr": "mr-IN-ManoharNeural",
        "te": "te-IN-MohanNeural",
        "ta": "ta-IN-ValluvarNeural",
        "bn": "bn-IN-BashkarNeural",
        "as": "bn-IN-BashkarNeural",
        "gu": "gu-IN-NiranjanNeural",
        "kn": "kn-IN-GaganNeural",
        "ml": "ml-IN-MidhunNeural",
        "or": "hi-IN-MadhurNeural",
        "pa": "hi-IN-MadhurNeural",
        "ur": "ur-IN-SalmanNeural",
        "en": "en-IN-PrabhatNeural",
    }

    INDIC_VOICE_MAP = INDIC_FEMALE_VOICES

    @staticmethod
    def _get_kokoro():
        """Lazy-load singleton Kokoro-82M ONNX model into RAM."""
        if IndicTTSService._kokoro_failed:
            return None
        if IndicTTSService._kokoro_instance is not None:
            return IndicTTSService._kokoro_instance

        try:
            from kokoro_onnx import Kokoro
            backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            model_path = os.path.join(backend_dir, "models", "kokoro", "kokoro-v1.0.int8.onnx")
            voices_path = os.path.join(backend_dir, "models", "kokoro", "voices-v1.0.bin")

            if not os.path.exists(model_path) or not os.path.exists(voices_path):
                IndicTTSService._kokoro_failed = True
                return None

            IndicTTSService._kokoro_instance = Kokoro(model_path, voices_path)
            print("[TTS] Kokoro-82M ONNX natural human voice engine loaded.")
            return IndicTTSService._kokoro_instance
        except Exception as e:
            print(f"⚠️ Kokoro-82M init error: {e}")
            IndicTTSService._kokoro_failed = True
            return None

    @staticmethod
    def is_kokoro_available() -> bool:
        return IndicTTSService._get_kokoro() is not None

    @staticmethod
    def _synthesize_kokoro_sync(clean_text: str, lang_key: str) -> Optional[Dict[str, Any]]:
        import io
        import wave
        import numpy as np

        kokoro = IndicTTSService._get_kokoro()
        if not kokoro:
            return None

        if lang_key == "hi":
            voice: Any = "hf_alpha"
            kokoro_lang = "hi"
            speed = 0.98
        elif lang_key == "en":
            # Blend Kokoro warm English + Hindi female voice for natural Indian-English inflection
            try:
                af = kokoro.get_voice_style("af_heart")
                hf = kokoro.get_voice_style("hf_alpha")
                voice = af * 0.42 + hf * 0.58
            except Exception:
                voice = "af_heart"
            kokoro_lang = "en-us"
            speed = 0.96
        else:
            return None

        try:
            samples, sr = kokoro.create(clean_text, voice=voice, speed=speed, lang=kokoro_lang)
            if samples is None or len(samples) == 0:
                return None

            samples_clipped = np.clip(samples, -1.0, 1.0)
            pcm16 = (samples_clipped * 32767.0).astype(np.int16)

            wav_io = io.BytesIO()
            with wave.open(wav_io, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(pcm16.tobytes())

            return {
                "status": "success",
                "engine": "kokoro_human_tts",
                "voice": voice,
                "audio_bytes": wav_io.getvalue(),
                "content_type": "audio/wav",
            }
        except Exception as e:
            print(f"⚠️ Kokoro synthesis error: {e}")
            return None

    @staticmethod
    def _synthesize_groq_orpheus_sync(clean_text: str) -> Optional[Dict[str, Any]]:
        if IndicTTSService._orpheus_blocked:
            return None
        current_settings = get_settings()
        if not current_settings.GROQ_API_KEY:
            return None

        try:
            client = Groq(api_key=current_settings.GROQ_API_KEY)
            res = client.audio.speech.create(
                model="canopylabs/orpheus-v1-english",
                voice="autumn",
                input=clean_text,
                response_format="wav",
            )
            data = res.read()
            if data and len(data) > 200:
                return {
                    "status": "success",
                    "engine": "groq_orpheus_tts",
                    "voice": "autumn",
                    "audio_bytes": data,
                    "content_type": "audio/wav",
                }
        except Exception as e:
            if "model_terms_required" in str(e) or "400" in str(e):
                IndicTTSService._orpheus_blocked = True
            print(f"⚠️ Groq Orpheus notice: {e}")
        return None

    @staticmethod
    async def _synthesize_svara_space(clean_text: str, lang_key: str) -> Optional[Dict[str, Any]]:
        """Call public kenpath/svara-tts HuggingFace Space via Gradio REST/SSE."""
        if time.monotonic() < IndicTTSService._svara_space_cooldown_until:
            return None

        svara_lang = IndicTTSService.SVARA_SPACE_LANG_MAP.get(lang_key)
        if not svara_lang:
            return None

        try:
            import json as _json

            base = "https://kenpath-svara-tts.hf.space"
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                r1 = await client.post(
                    f"{base}/gradio_api/call/generate_speech",
                    json={"data": [svara_lang, "Female", clean_text, 0.7, 0.8, 1.1, 2000]},
                )
                if r1.status_code != 200:
                    IndicTTSService._svara_space_cooldown_until = time.monotonic() + 60.0
                    return None

                event_id = r1.json().get("event_id")
                if not event_id:
                    return None

                async with client.stream(
                    "GET", f"{base}/gradio_api/call/generate_speech/{event_id}"
                ) as r2:
                    async for line in r2.aiter_lines():
                        if line.startswith("event:") and "error" in line:
                            IndicTTSService._svara_space_cooldown_until = time.monotonic() + 60.0
                            return None
                        if line.startswith("data:"):
                            payload_str = line[5:].strip()
                            parsed = _json.loads(payload_str)
                            if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                                file_url = parsed[0].get("url")
                                if file_url:
                                    wav_res = await client.get(file_url)
                                    if wav_res.status_code == 200 and len(wav_res.content) > 500:
                                        return {
                                            "status": "success",
                                            "engine": "svara_tts_space",
                                            "voice": svara_lang,
                                            "audio_bytes": wav_res.content,
                                            "content_type": "audio/wav",
                                        }
        except Exception as e:
            print(f"⚠️ Svara-TTS Space timeout/quota: {e}")
            IndicTTSService._svara_space_cooldown_until = time.monotonic() + 45.0
        return None

    @staticmethod
    def _indic_script_to_devanagari(text: str, lang_key: str) -> str:
        """
        Convert Gurmukhi (pa) or Odia (or) Unicode characters to phonetic Devanagari
        via Brahmic block alignment when speaking through hi-IN neural voices,
        while preserving native script in displayed text.
        """
        if lang_key not in ("pa", "or"):
            return text
        base = 0x0A00 if lang_key == "pa" else 0x0B00
        gurmukhi_extras = {
            "\u0A70": "ं",   # Gurmukhi tippi
            "\u0A02": "ं",   # Gurmukhi bindi
            "\u0A03": "ः",   # visarga
            "\u0A74": "एक ओंकार",
            "\u0A59": "ख़",
            "\u0A5A": "ग़",
            "\u0A5B": "ज़",
            "\u0A5C": "ड़",
            "\u0A5E": "फ़",
            "\u0A33": "ळ",
            "\u0A72": "इ",
            "\u0A73": "उ",
        }
        odia_extras = {
            "\u0B01": "ँ",
            "\u0B02": "ं",
            "\u0B03": "ः",
            "\u0B33": "ळ",
            "\u0B5C": "ड़",
            "\u0B5D": "ढ़",
            "\u0B5F": "य",
            "\u0B71": "व",
        }
        extras = gurmukhi_extras if lang_key == "pa" else odia_extras
        out = []
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            # Handle Gurmukhi addak (geminates the following consonant)
            if lang_key == "pa" and ch == "\u0A71":
                if i + 1 < n:
                    nxt = text[i + 1]
                    nxt_mapped = extras.get(nxt)
                    if not nxt_mapped and base <= ord(nxt) <= base + 0x7F and 0x15 <= (ord(nxt) - base) <= 0x39:
                        nxt_mapped = chr(0x0900 + (ord(nxt) - base))
                    if nxt_mapped:
                        out.append(nxt_mapped + "्")
                i += 1
                continue
            if ch in extras:
                out.append(extras[ch])
                i += 1
                continue
            code = ord(ch)
            if base <= code <= base + 0x7F:
                offset = code - base
                # Convert regional Indic digits (0x66..0x6F) to clean ASCII digits for TTS clarity
                if 0x66 <= offset <= 0x6F:
                    out.append(str(offset - 0x66))
                elif 0x01 <= offset <= 0x65:
                    out.append(chr(0x0900 + offset))
                else:
                    out.append(ch)
            else:
                out.append(ch)
            i += 1
        return "".join(out)

    @staticmethod
    def _resolve_indic_voice(lang_key: str, voice_preference: str, text_hint: str = "") -> str:
        pref = (voice_preference or "auto").lower()
        effective_key = lang_key
        # Use native Indian Hindi voice for Romanized Hinglish sentences so Hindi words sound authentic, not Westernized
        if effective_key == "en" and text_hint:
            words = set(re.findall(r"[a-zA-Z]+", text_hint.lower()))
            if len(words.intersection(_HINGLISH_MARKERS)) >= 2:
                effective_key = "hi"
        if pref in ("indian_male", "male", "prabhat", "madhur"):
            return IndicTTSService.INDIC_MALE_VOICES.get(effective_key, "en-IN-PrabhatNeural")
        return IndicTTSService.INDIC_FEMALE_VOICES.get(effective_key, "en-IN-NeerjaExpressiveNeural")

    @staticmethod
    def _prepare_spoken_text_for_voice(clean_text: str, lang_key: str) -> str:
        """Prepare text so native Indian neural voices read naturally without script errors."""
        if lang_key in ("pa", "or"):
            return IndicTTSService._indic_script_to_devanagari(clean_text, lang_key)
        return clean_text

    @staticmethod
    async def _stream_edge_persistent(spoken_text: str, voice_name: str) -> AsyncGenerator[bytes, None]:
        """
        Reuses a warm Edge Speech WebSocket per event loop for sub-350ms TTFA across Indian languages.
        Falls back automatically to a clean fresh connection on socket close/reset.
        """
        import ssl
        import certifi
        import aiohttp
        import edge_tts
        from edge_tts.communicate import (
            WSS_URL,
            WSS_HEADERS,
            SEC_MS_GEC_VERSION,
            DRM,
            connect_id,
            date_to_string,
            ssml_headers_plus_data,
            mkssml,
            get_headers_and_data,
        )

        loop = asyncio.get_running_loop()
        pools = getattr(IndicTTSService, "_edge_pools", None)
        if pools is None:
            pools = {}
            IndicTTSService._edge_pools = pools

        loop_key = id(loop)
        state = pools.get(loop_key)
        if state is None:
            state = {"lock": asyncio.Lock(), "session": None, "ws": None, "ssl": ssl.create_default_context(cafile=certifi.where())}
            pools[loop_key] = state

        async def _ensure_ws():
            if state["session"] is None or state["session"].closed:
                connector = aiohttp.TCPConnector(ttl_dns_cache=600, keepalive_timeout=60)
                state["session"] = aiohttp.ClientSession(connector=connector, trust_env=True)
            if state["ws"] is None or state["ws"].closed:
                ws = await asyncio.wait_for(
                    state["session"].ws_connect(
                        f"{WSS_URL}&ConnectionId={connect_id()}&Sec-MS-GEC={DRM.generate_sec_ms_gec()}&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}",
                        compress=15,
                        headers=DRM.headers_with_muid(WSS_HEADERS),
                        ssl=state["ssl"],
                    ),
                    timeout=8.0,
                )
                cfg_msg = (
                    f"X-Timestamp:{date_to_string()}\r\n"
                    "Content-Type:application/json; charset=utf-8\r\n"
                    "Path:speech.config\r\n\r\n"
                    '{"context":{"synthesis":{"audio":{"metadataoptions":{'
                    '"sentenceBoundaryEnabled":"false","wordBoundaryEnabled":"false"},'
                    '"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}\r\n'
                )
                await ws.send_str(cfg_msg)
                state["ws"] = ws
            return state["ws"]

        cfg = edge_tts.Communicate(spoken_text, voice_name, rate="+3%", pitch="+0Hz").tts_config
        ssml_payload = ssml_headers_plus_data(connect_id(), date_to_string(), mkssml(cfg, spoken_text))

        async with state["lock"]:
            for attempt in range(2):
                finished = False
                yielded_any = False
                try:
                    ws = await _ensure_ws()
                    await ws.send_str(ssml_payload)
                    while True:
                        msg = await asyncio.wait_for(ws.receive(), timeout=8.0)
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            idx = msg.data.find("\r\n\r\n")
                            params, _ = get_headers_and_data(msg.data.encode("utf-8"), idx if idx >= 0 else len(msg.data))
                            if params.get(b"Path") == b"turn.end":
                                finished = True
                                break
                        elif msg.type == aiohttp.WSMsgType.BINARY:
                            if len(msg.data) >= 2:
                                hlen = int.from_bytes(msg.data[:2], "big")
                                params, data = get_headers_and_data(msg.data, hlen)
                                if params.get(b"Path") == b"audio" and data:
                                    yielded_any = True
                                    yield data
                        elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                            raise RuntimeError("Edge persistent WS closed")
                    if finished:
                        return
                except Exception:
                    if state["ws"] is not None:
                        try:
                            await state["ws"].close()
                        except Exception:
                            pass
                        state["ws"] = None
                    if yielded_any or attempt == 1:
                        raise
                finally:
                    if not finished and state["ws"] is not None:
                        try:
                            await state["ws"].close()
                        except Exception:
                            pass
                        state["ws"] = None

    @staticmethod
    async def _synthesize_edge_natural(
        clean_text: str, lang_key: str, voice_preference: str = "auto"
    ) -> Optional[Dict[str, Any]]:
        try:
            voice_name = IndicTTSService._resolve_indic_voice(lang_key, voice_preference, text_hint=clean_text)
            spoken_text = IndicTTSService._prepare_spoken_text_for_voice(clean_text, lang_key)
            audio_buffer = bytearray()
            async for data in IndicTTSService._stream_edge_persistent(spoken_text, voice_name):
                audio_buffer.extend(data)

            if len(audio_buffer) > 100:
                return {
                    "status": "success",
                    "engine": "neural_indic_tts",
                    "voice": voice_name,
                    "audio_bytes": bytes(audio_buffer),
                    "content_type": "audio/mpeg",
                }
        except Exception as e:
            print(f"⚠️ Persistent Indian Neural TTS retry/notice: {e}")
            try:
                import edge_tts

                voice_name = IndicTTSService._resolve_indic_voice(lang_key, voice_preference, text_hint=clean_text)
                spoken_text = IndicTTSService._prepare_spoken_text_for_voice(clean_text, lang_key)
                communicate = edge_tts.Communicate(spoken_text, voice_name, rate="+3%", pitch="+0Hz")
                audio_buffer = bytearray()
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_buffer.extend(chunk["data"])
                if len(audio_buffer) > 100:
                    return {
                        "status": "success",
                        "engine": "neural_indic_tts",
                        "voice": voice_name,
                        "audio_bytes": bytes(audio_buffer),
                        "content_type": "audio/mpeg",
                    }
            except Exception as e2:
                print(f"⚠️ Indian Neural TTS fallback error: {e2}")
        return None

    @staticmethod
    async def is_svara_alive() -> bool:
        """Check if self-hosted Svara-TTS server is reachable (cached for 60s)."""
        current_settings = get_settings()
        if not current_settings.VOICE_ENABLE_INDIC_AI or not current_settings.SVARA_TTS_URL:
            return False

        now = time.monotonic()
        cached_at, cached_val = IndicTTSService._svara_cache
        if now - cached_at < 60.0:
            return cached_val

        alive = False
        try:
            base_url = _local_ipv4_url(current_settings.SVARA_TTS_URL.rsplit("/", 1)[0])
            async with httpx.AsyncClient(timeout=0.15) as client:
                res = await client.get(f"{base_url}/health")
                alive = res.status_code == 200
        except Exception:
            alive = False

        IndicTTSService._svara_cache = (now, alive)
        return alive

    @staticmethod
    def clean_text_for_speech(text: str, lang_key: str = "en") -> str:
        """Normalize markdown, URLs, phone masks, units, and clause punctuation for natural spoken cadence."""
        if not text:
            return ""
        cleaned = re.sub(r"https?://\S+", "", text)
        cleaned = re.sub(r"[*#_~`\[\]]", "", cleaned)
        cleaned = re.sub(r"(?m)^\s*[•\-]\s*", "", cleaned)
        # Strip masked placeholder phone numbers & smooth parenthetical notes without awkward choppy commas
        cleaned = re.sub(r"\([^)]*XXXX[^)]*\)", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\b\d{2,4}[-‑]?XXXX[-‑]?XXXX\b", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\(([^)]{1,40})\)", r" \1", cleaned)
        # Improve natural cadence on pauses
        cleaned = cleaned.replace("\n", ". ").replace(";", ", ").replace(":", ", ")
        # Expand clinical symbols and units across ALL Indian languages + Indian English
        cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*mg\b", r"\1 milligrams", cleaned, flags=re.I)
        cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*ml\b", r"\1 milliliters", cleaned, flags=re.I)
        cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*g\b", r"\1 grams", cleaned, flags=re.I)
        cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*°\s*C\b", r"\1 degrees Celsius", cleaned, flags=re.I)
        cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*°\s*F\b", r"\1 degrees Fahrenheit", cleaned, flags=re.I)
        cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 percent", cleaned)
        # Only expand short numeric ranges like "2-3 days", never drug names like Dolo-650
        cleaned = re.sub(r"(?<![A-Za-z\-])(\d{1,3})\s*[–-]\s*(\d{1,3})(?![A-Za-z\-])", r"\1 to \2", cleaned)
        if lang_key == "en":
            cleaned = re.sub(r"\bPM-JAY\b", "P M Jay", cleaned, flags=re.I)
            cleaned = re.sub(r"\bABHA\b", "Abha", cleaned)
        cleaned = re.sub(r"\s*,\s*,+", ", ", cleaned)
        cleaned = re.sub(r"\.\s*\.+", ".", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    @staticmethod
    def normalize_for_spoken_reply(text: str, lang_key: str = "en", max_sentences: int = 2, max_words: int = 35) -> str:
        """
        Format an AI voice reply for speech & display:
        - Strips markdown and URLs
        - Expands symbols ("500 mg" -> "500 milligrams")
        - Enforces warm brevity (<= 2 sentences, <= 35 words)
        """
        cleaned = IndicTTSService.clean_text_for_speech(text, lang_key)
        if not cleaned:
            return ""
        # Split sentences cleanly on ".", "!", "?", "।" (without splitting decimals like 98.4)
        parts = re.split(r"(?<=[!?।])\s*|(?<!\d)\.(?:\s+|(?=[A-Z\u0900-\u0DFF]))", cleaned)
        parts = [p.strip() for p in parts if p.strip()]
        # Restore trailing period on non-final parts cleanly (never ",।" or ",.")
        rebuilt_parts = []
        for p in parts:
            p = p.rstrip(",;: ")
            if p and p[-1] not in ".!?।":
                p += "।" if lang_key in ("hi", "mr", "bn", "or", "pa", "as") else "."
            rebuilt_parts.append(p)
        parts = rebuilt_parts
        if len(parts) > max_sentences:
            parts = parts[:max_sentences]
        combined = " ".join(parts)
        words = combined.split()
        if len(words) > max_words:
            trimmed = " ".join(words[:max_words]).rstrip(",;:")
            if trimmed and trimmed[-1] not in ".!?।":
                trimmed += "।" if lang_key in ("hi", "mr", "bn", "or", "pa", "as") else "."
            combined = trimmed
        return combined

    @staticmethod
    def _resolve_synth_params(text: str, language: str, voice_preference: str) -> Tuple[str, str, str]:
        lang_key = language.lower().split("-")[0] if language else "auto"
        if lang_key == "hinglish":
            lang_key = "hi"
        elif lang_key == "marathish":
            lang_key = "mr"

        prelim_clean = IndicTTSService.clean_text_for_speech(text, "en")
        style_hint = WisprMedicalCleaner.detect_code_switched_style(prelim_clean)
        script_lang = IndicSTTService.detect_language_code(prelim_clean, None)

        if lang_key in ("auto", "detect", ""):
            if style_hint == "hinglish":
                lang_key = "hi"
            elif style_hint == "marathish":
                lang_key = "mr"
            else:
                lang_key = script_lang
        elif lang_key == "en":
            # Only switch from explicit 'en' if text itself is clearly Devanagari or Hinglish/Marathish
            if style_hint == "hinglish":
                lang_key = "hi"
            elif style_hint == "marathish":
                lang_key = "mr"
            elif script_lang in ("hi", "mr"):
                lang_key = script_lang

        # Note: if lang_key is explicitly 'hi' or 'mr' (including Hinglish responses), keep it
        # so Roman-script Hinglish speaks through the Hindi neural voice (hi-IN-SwaraNeural).
        if lang_key not in IndicTTSService.INDIC_FEMALE_VOICES:
            lang_key = "en"
        clean_text = IndicTTSService.clean_text_for_speech(text, lang_key)
        pref = (voice_preference or "auto").lower()
        return clean_text, lang_key, pref

    @staticmethod
    async def synthesize(
        text: str,
        language: str = "hi",
        emotion: str = "calm",
        voice_preference: str = "auto",
    ) -> Optional[Dict[str, Any]]:
        """
        Synthesizes natural Indian-only speech:
        - Local GPU Svara-TTS (if live)
        - Explicit Svara HF Space (only when user picks 'svara')
        - Authentic Indian Neural Expressive Voices (Female: NeerjaExpressive / Swara / Aarohi / Shruti, Male: Prabhat / Madhur)
        - Offline Hindi Kokoro fallback if network is unavailable
        """
        current_settings = get_settings()
        clean_text, lang_key, pref = IndicTTSService._resolve_synth_params(text, language, voice_preference)
        if not clean_text:
            return None

        cache_key = f"{pref}:{lang_key}:{clean_text}"
        if cache_key in IndicTTSService._audio_cache:
            return IndicTTSService._audio_cache[cache_key]

        result: Optional[Dict[str, Any]] = None

        # 1. Self-hosted Svara-TTS GPU server (if online)
        if (
            pref in ("auto", "svara", "indian_female", "indian_male")
            and current_settings.VOICE_ENABLE_INDIC_AI
            and current_settings.SVARA_TTS_URL
            and await IndicTTSService.is_svara_alive()
        ):
            try:
                svara_prompt = f"<{emotion}> {clean_text}" if emotion in ("calm", "empathetic") else clean_text
                async with httpx.AsyncClient(timeout=8.0) as client:
                    res = await client.post(
                        current_settings.SVARA_TTS_URL,
                        json={"text": svara_prompt, "language": lang_key, "emotion": emotion, "sample_rate": 24000},
                    )
                    if res.status_code == 200 and len(res.content) > 100:
                        result = {
                            "status": "success",
                            "engine": "svara_tts",
                            "audio_bytes": res.content,
                            "content_type": res.headers.get("content-type", "audio/wav"),
                        }
            except Exception as e:
                print(f"⚠️ Self-hosted Svara-TTS failed: {e}")

        # 2. Explicit Svara-TTS HF Space mode
        if not result and pref == "svara":
            result = await IndicTTSService._synthesize_svara_space(clean_text, lang_key)

        # 3. Primary Authentic Indian Neural Voices (fast, unstretched, unmistakable Indian accent)
        if not result:
            result = await IndicTTSService._synthesize_edge_natural(clean_text, lang_key, voice_preference=pref)

        # 4. Offline Hindi safety net via local Kokoro model if Edge unreachable offline
        if not result and lang_key == "hi":
            result = await asyncio.to_thread(IndicTTSService._synthesize_kokoro_sync, clean_text, "hi")

        if result and "audio_bytes" in result:
            if len(IndicTTSService._audio_cache) >= IndicTTSService._MAX_AUDIO_CACHE:
                IndicTTSService._audio_cache.pop(next(iter(IndicTTSService._audio_cache)))
            IndicTTSService._audio_cache[cache_key] = result
            return result

        return {
            "status": "fallback",
            "message": "Use client speech synthesis",
            "text": clean_text,
            "language": lang_key,
        }

    @staticmethod
    async def stream_synthesize(
        text: str,
        language: str = "auto",
        voice_preference: str = "auto",
    ) -> AsyncGenerator[bytes, None]:
        """
        Progressive chunked audio generator (~750ms time-to-first-audio for Edge Neural,
        <5ms when served from startup/warm RAM cache).
        """
        clean_text, lang_key, pref = IndicTTSService._resolve_synth_params(text, language, voice_preference)
        if not clean_text:
            return

        cache_key = f"{pref}:{lang_key}:{clean_text}"
        cached = IndicTTSService._audio_cache.get(cache_key)
        if cached and "audio_bytes" in cached:
            yield cached["audio_bytes"]
            return

        # Fast-stream MP3 frames directly over persistent Indian Neural WS
        yielded_any = False
        if pref != "svara":
            try:
                voice_name = IndicTTSService._resolve_indic_voice(lang_key, pref, text_hint=clean_text)
                spoken_text = IndicTTSService._prepare_spoken_text_for_voice(clean_text, lang_key)
                acc = bytearray()
                async for data in IndicTTSService._stream_edge_persistent(spoken_text, voice_name):
                    yielded_any = True
                    acc.extend(data)
                    yield data
                if len(acc) > 100:
                    if len(IndicTTSService._audio_cache) >= IndicTTSService._MAX_AUDIO_CACHE:
                        IndicTTSService._audio_cache.pop(next(iter(IndicTTSService._audio_cache)))
                    IndicTTSService._audio_cache[cache_key] = {
                        "status": "success",
                        "engine": "neural_indic_tts",
                        "voice": voice_name,
                        "audio_bytes": bytes(acc),
                        "content_type": "audio/mpeg",
                    }
                    return
            except Exception as e:
                print(f"⚠️ Streaming Indian TTS fallback: {e}")

        if yielded_any:
            return

        fallback_res = await IndicTTSService.synthesize(text, language=lang_key, voice_preference=pref)
        if fallback_res and "audio_bytes" in fallback_res:
            yield fallback_res["audio_bytes"]

    @staticmethod
    async def warmup_indian_greetings() -> None:
        """Pre-synthesize starter Indian greetings sequentially so persistent WS stays warm & ready."""
        awaaz_greeting = "Namaste! Main SevaSetu hoon. Aaj kaise madad kar sakti hoon?"
        greetings = [
            (awaaz_greeting, "en", "auto"),
            (awaaz_greeting, "en", "indian_male"),
            ("नमस्ते! मैं सेवासेतु हूँ। बताइए, आज क्या मदद करूँ?", "hi", "auto"),
            ("नमस्कार! मी सेवासेतू आहे. बोला, आज कशी मदत करू?", "mr", "auto"),
            ("నమస్కారం! నేను సేవాసేతు. చెప్పండి, ఈ రోజు ఎలా సహాయం చేయగలను?", "te", "auto"),
        ]
        try:
            for txt, code, pref in greetings:
                await IndicTTSService.synthesize(txt, language=code, voice_preference=pref)
            print("[TTS] Indian neural voice greetings & persistent WS pre-warmed.")
        except Exception as e:
            print(f"⚠️ Greeting warmup notice: {e}")
