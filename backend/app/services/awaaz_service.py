"""
SevaSetu Awaaz Core Understanding, Language State, Clarification & Summary Service.

Pipeline:
1. Session-aware language detection & persistence (mr, hi, hinglish, en) — never assumes English before speech
2. Confidence-gated transcript normalization + language-aware display formatting
3. Early & continuous emergency screening (localized 112/108 response & TTS)
4. Unclear / Urdu-script / incomplete speech check (asks user to repeat in Hindi/Marathi/English)
5. Evidence-based structured extraction with localized symptom & field display labels
6. Language-locked intelligent clarification or draft summary readiness
7. Natural first-person summary generation (zero diagnosis, zero prescriptions)
"""

import asyncio
import json
import re
from typing import Any, Dict, List, Optional

from .guardrail_service import GuardrailService
from .speech_providers import ConfidenceGatedNormalizer
from .transliteration_service import format_transcript_for_preference
from .voice_service import IndicSTTService, IndicTTSService, WisprMedicalCleaner, _get_groq_client
from ..config.settings import get_settings


_MVP_LANGS = {"mr", "hi", "en"}
_SHORT_NEUTRAL_WORDS = {
    "ok", "okay", "yes", "no", "haan", "ha", "han", "nahi", "nahin", "ho",
    "hmm", "hm", "ji", "days", "day", "hours", "hour", "today", "yesterday",
    "since", "mild", "severe", "moderate", "fever", "cough", "cold", "pain",
    "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "din", "divas",
}

_SYMPTOM_LEXICON = [
    (r"\b(fever|high fever|bukhar|bukhaar|taap|tap)\b|बुखार|ताप", "Fever"),
    (r"\b(headache|sar dard|sir dard|dokhedukh|dokhe dukh)\b|सर\s*दर्द|सर\s*दर्ध|सिर\s*दर्द|सिर\s*दर्ध|डोके\s*दुखी|डोके\s*दुख", "Headache"),
    (r"\b(cough|khansi|khaansi|khokla)\b|खांसी|खोकला", "Cough"),
    (r"\b(cold|sardi|zukam|jukam|runny nose)\b|सर्दी|जुकाम|सर्दी-खोकला", "Cold"),
    (r"\b(sore throat|gala dard|gale mein dard|ghasha)\b|गले में दर्द|घसा दुखणे", "Sore throat"),
    (r"\b(stomach pain|abdominal pain|pet dard|pot dukh)\b|पेट दर्द|पोट दुखणे", "Stomach pain"),
    (r"\b(vomiting|vomit|nausea|ulti|ulati|okari)\b|उल्टी|ओकारी|मळमळ", "Vomiting / nausea"),
    (r"\b(diarrhea|loose motion|dast|julab)\b|दस्त|जुलाब", "Loose motion"),
    (r"\b(body ache|body pain|badan dard|ang dukhi)\b|बदन दर्द|अंगदुखी", "Body ache"),
    (r"\b(weakness|fatigue|kamzori|thakan|ashaktapana)\b|कमजोरी|थकान|अशक्तपणा", "Weakness / fatigue"),
    (r"\b(dizzy|dizziness|chakkar|bhovara)\b|चक्कर|भोवळ", "Dizziness"),
    (r"\b(rash|itching|khujli|khas|purle)\b|खुजली|चकत्ते|खाज", "Skin rash / itching"),
    (r"\b(joint pain|knee pain|jodon mein dard|sandhedukh)\b|जोड़ों में दर्द|सांधेदुखी", "Joint pain"),
    (r"\b(blood pressure|bp)\b|बीपी|रक्तदाब", "Blood pressure concern"),
    (r"\b(blood sugar|sugar|diabetes)\b|शुगर|मधुमेह", "Blood sugar concern"),
]

_SYMPTOM_TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "Fever": {"hi": "बुखार", "mr": "ताप", "hinglish": "fever", "en": "fever"},
    "Headache": {"hi": "सिरदर्द", "mr": "डोकेदुखी", "hinglish": "headache", "en": "headache"},
    "Cough": {"hi": "खांसी", "mr": "खोकला", "hinglish": "cough", "en": "cough"},
    "Cold": {"hi": "सर्दी-जुकाम", "mr": "सर्दी", "hinglish": "cold", "en": "cold"},
    "Sore throat": {"hi": "गले में दर्द", "mr": "घसा दुखणे", "hinglish": "gale mein dard", "en": "sore throat"},
    "Stomach pain": {"hi": "पेट दर्द", "mr": "पोट दुखणे", "hinglish": "pet dard", "en": "stomach pain"},
    "Vomiting / nausea": {"hi": "उल्टी / मितली", "mr": "उलटी / मळमळ", "hinglish": "ulti / nausea", "en": "vomiting / nausea"},
    "Loose motion": {"hi": "दस्त", "mr": "जुलाब", "hinglish": "loose motion", "en": "loose motion"},
    "Body ache": {"hi": "बदन दर्द", "mr": "अंगदुखी", "hinglish": "body pain", "en": "body ache"},
    "Weakness / fatigue": {"hi": "कमजोरी", "mr": "अशक्तपणा", "hinglish": "kamzori", "en": "weakness"},
    "Dizziness": {"hi": "चक्कर आना", "mr": "भोवळ येणे", "hinglish": "chakkar", "en": "dizziness"},
    "Skin rash / itching": {"hi": "खुजली / चकत्ते", "mr": "खाज / पुरळ", "hinglish": "khujli / rash", "en": "skin rash / itching"},
    "Joint pain": {"hi": "जोड़ों में दर्द", "mr": "सांधेदुखी", "hinglish": "joint pain", "en": "joint pain"},
    "Blood pressure concern": {"hi": "बीपी की समस्या", "mr": "रक्तदाबाचा त्रास", "hinglish": "BP ki problem", "en": "blood pressure concern"},
    "Blood sugar concern": {"hi": "शुगर की समस्या", "mr": "साखरेचा त्रास", "hinglish": "sugar ki problem", "en": "blood sugar concern"},
}

_FIELD_LABELS: Dict[str, Dict[str, str]] = {
    "hi": {
        "section_title": "आपकी बातों से मुख्य बिंदु",
        "section_hint": "केवल आपके द्वारा बताई गई जानकारी",
        "duration": "अवधि",
        "details": "विवरण",
        "medicines": "दवाइयां",
        "age": "उम्र",
    },
    "mr": {
        "section_title": "तुमच्या बोलण्यातून मुख्य मुद्दे",
        "section_hint": "फक्त तुम्ही सांगितलेली माहिती",
        "duration": "कालावधी",
        "details": "तपशील",
        "medicines": "औषधे",
        "age": "वय",
    },
    "hinglish": {
        "section_title": "Aapki baaton se mukhya points",
        "section_hint": "Sirf aapne jo bataya wahi yahan hai",
        "duration": "Samay",
        "details": "Details",
        "medicines": "Dawaiyan",
        "age": "Umar",
    },
    "en": {
        "section_title": "Captured from your words",
        "section_hint": "Only facts you shared are shown here",
        "duration": "Duration",
        "details": "Details",
        "medicines": "Medicines mentioned",
        "age": "Age",
    },
}

_AGE_PATTERNS = [
    r"\b(\d{1,3})\s*(?:years?\s*old|yrs?|y/o|saal|sal|varsh|varsha|varshacha|varshachi|साल|वर्ष|वर्षे|वयाचा|वयाची)\b",
    r"\b(?:age|umar|वय|उम्र)\s*(?:is|hai|ahe|:)?\s*(\d{1,3})\b",
]

_DURATION_PATTERNS = [
    r"\b(?:since\s+)?yesterday\b|\bkal\s+se\b|कालपासून|कल\s+से",
    r"\b(?:since\s+)?today\b|\baaj\s+se\b|आजपासून|आज\s+से|\bsubah\s+se\b|सकाळपासून|सुबह\s+से",
    r"\b\d+\s*(?:days?|din|divas|weeks?|hafta|months?|mahine|hours?|ghante)\b",
    r"\b(?:one|two|three|four|five|six|seven)\s+(?:days?|hours?|weeks?|months?)\b",
    r"(?:\d+|एक|दो|तीन|चार|पांच|पाँच|दोन|पाच|सहा|सात)\s*(?:दिन|हफ्ते|महीने|घंटे|दिवस|आठवडे|महिने|तास)",
]

_SEVERITY_PATTERNS = [
    r"\b(mild|moderate|severe|high|very high|getting worse|worsening|comes and goes|intermittent|constant)\b",
    r"\b(tez|bahut|halka|thoda|zyada|kam|khup|jast|thodasa|saukya)\b",
    r"(?:तेज|तेज़|बहुत|हल्का|थोड़ा|ज्यादा|ज़्यादा|खूप|जास्त|सौम्य|तीव्र)",
]

_KNOWN_MED_NAMES = [
    "Paracetamol", "Dolo-650", "Crocin", "Combiflam", "Budesal", "Budecort",
    "Montair-LC", "Azithral", "Amoxicillin", "Augmentin", "Pantocid", "Pan-40", "ORS",
]

_FILLER_ONLY_RE = re.compile(
    r"^(?:uh+|um+|hmm+|hm+|ah+|eh+|oh+|er+|hello|hi|hey|ok|okay|haan|ha|जी|हॅलो|हेलो|नमस्ते|अं|हं|\W)+$",
    re.I,
)


def _is_hinglish_state(lang_state: Dict[str, str]) -> bool:
    return lang_state.get("response_language") == "hi" and (
        lang_state.get("transcript_script") == "latn" or lang_state.get("language_mode") == "hinglish"
    )


def _display_lang_key(lang_state: Dict[str, str], display_pref: str = "auto") -> str:
    pref = (display_pref or "auto").lower().split("-")[0].strip()
    if pref in ("hi", "mr", "hinglish", "en"):
        return pref
    if _is_hinglish_state(lang_state):
        return "hinglish"
    resp = lang_state.get("response_language")
    if resp in ("hi", "mr", "en"):
        return resp
    return "en"


def _localize_symptom(canonical_value: str, lang_key: str) -> str:
    entry = _SYMPTOM_TRANSLATIONS.get(canonical_value)
    if not entry:
        return canonical_value
    localized = entry.get(lang_key, canonical_value)
    if lang_key in ("en", "hinglish") and localized:
        return localized[0].upper() + localized[1:]
    return localized


def _localize_duration_phrase(raw_duration: str, lang_key: str) -> str:
    d = (raw_duration or "").strip()
    if not d:
        return ""
    low = d.lower()
    if lang_key == "hi":
        if "yesterday" in low or "kal" in low or "कालपासून" in low:
            return "कल से"
        if "today" in low or "aaj" in low or "आजपासून" in low:
            return "आज से"
        m = re.match(r"(\d+)\s*(?:days?|din|divas)", low)
        if m:
            return f"{m.group(1)} दिन से"
        return d if d.endswith("से") else f"{d} से"
    if lang_key == "mr":
        if "yesterday" in low or "kal" in low or "कल" in low:
            return "कालपासून"
        if "today" in low or "aaj" in low or "आज" in low:
            return "आजपासून"
        m = re.match(r"(\d+)\s*(?:days?|din|divas)", low)
        if m:
            return f"{m.group(1)} दिवसांपासून"
        return d if "पासून" in d else f"{d} पासून"
    if lang_key == "hinglish":
        if "yesterday" in low or "कल" in d or "काल" in d:
            return "kal se"
        if "today" in low or "आज" in d:
            return "aaj se"
        m = re.match(r"(\d+)\s*(?:days?|din|divas)", low)
        if m:
            return f"{m.group(1)} din se"
        return d if "se" in low else f"{d} se"
    # English
    if "kal" in low or "कल" in d or "काल" in d:
        return "since yesterday"
    if "aaj" in low or "आज" in d:
        return "since today"
    if low.startswith("since") or low.startswith("for"):
        return d
    return f"for {d}"


def resolve_session_language_state(
    language_mode: Optional[str] = "auto",
    text: str = "",
    whisper_lang: Optional[str] = None,
    previous_state: Optional[Dict[str, Any]] = None,
    transcript_display_pref: Optional[str] = "auto",
) -> Dict[str, str]:
    """
    Compute explicit SessionLanguageState with multi-turn persistence and
    confidence-thresholded language switching.
    Never assumes English before the user speaks in `auto` mode.
    """
    mode = (language_mode or "auto").lower().split("-")[0].strip()
    if mode not in ("auto", "hi", "hinglish", "mr", "en"):
        mode = "auto"

    disp = (transcript_display_pref or "auto").lower().split("-")[0].strip()
    prev = previous_state or {}
    prev_resp = prev.get("response_language") if prev.get("response_language") in _MVP_LANGS else None
    prev_script = prev.get("transcript_script") if prev.get("transcript_script") in ("deva", "latn") else None

    # 1. Manual language override
    if mode == "hi":
        script = "latn" if disp == "hinglish" else "deva"
        return {
            "detected_language": "hi",
            "response_language": "hi",
            "transcript_script": script,
            "language_mode": "hinglish" if disp == "hinglish" else "hi",
        }
    if mode == "hinglish":
        return {
            "detected_language": "hi",
            "response_language": "hi",
            "transcript_script": "latn",
            "language_mode": "hinglish",
        }
    if mode == "mr":
        return {
            "detected_language": "mr",
            "response_language": "mr",
            "transcript_script": "deva",
            "language_mode": "mr",
        }
    if mode == "en":
        return {
            "detected_language": "en",
            "response_language": "en",
            "transcript_script": "latn",
            "language_mode": "en",
        }

    # 2. Automatic detection: before user speaks, stay 'undetermined' (never assume English!)
    clean = (text or "").strip()
    if not clean:
        if prev_resp in _MVP_LANGS:
            scr = prev_script or ("deva" if prev_resp in ("hi", "mr") else "latn")
            return {
                "detected_language": prev_resp,
                "response_language": prev_resp,
                "transcript_script": scr,
                "language_mode": "hinglish" if (prev_resp == "hi" and scr == "latn") else "auto",
            }
        return {
            "detected_language": "undetermined",
            "response_language": "undetermined",
            "transcript_script": "latn",
            "language_mode": "auto",
        }

    has_deva = bool(re.search(r"[\u0900-\u097F]", clean))
    style = WisprMedicalCleaner.detect_code_switched_style(clean)

    if has_deva:
        mr_score = sum(2 if m == "ळ" else 1 for m in IndicSTTService.MARATHI_STRICT_MARKERS if m in clean)
        hi_score = sum(1 for m in IndicSTTService.HINDI_STRICT_MARKERS if m in clean)

        if mr_score > hi_score and (mr_score >= 2 or prev_resp != "hi" or mr_score >= hi_score + 1):
            det = "mr"
        elif hi_score > mr_score and (hi_score >= 2 or prev_resp != "mr" or hi_score >= mr_score + 1):
            det = "hi"
        elif (whisper_lang or "").lower() in ("mr", "marathi"):
            det = "mr"
        elif (whisper_lang or "").lower() in ("hi", "hindi"):
            det = "hi"
        elif prev_resp in ("mr", "hi"):
            det = prev_resp
        else:
            det = "hi"

        scr = "latn" if (det == "hi" and disp == "hinglish") else "deva"
        return {
            "detected_language": det,
            "response_language": det,
            "transcript_script": scr,
            "language_mode": "hinglish" if (det == "hi" and scr == "latn") else "auto",
        }

    # Latin script: Hinglish / Marathish / short continuation / genuine English
    if style == "hinglish":
        return {
            "detected_language": "hi",
            "response_language": "hi",
            "transcript_script": "latn",
            "language_mode": "hinglish",
        }
    if style == "marathish":
        return {
            "detected_language": "mr",
            "response_language": "mr",
            "transcript_script": "latn" if disp == "hinglish" else "deva",
            "language_mode": "auto",
        }

    latin_words = [w.lower() for w in re.findall(r"[A-Za-z]+", clean)]
    non_neutral_en = [w for w in latin_words if w not in _SHORT_NEUTRAL_WORDS]
    if prev_resp in ("hi", "mr") and (len(latin_words) <= 3 or len(non_neutral_en) <= 2):
        scr = prev_script or "deva"
        return {
            "detected_language": prev_resp,
            "response_language": prev_resp,
            "transcript_script": scr,
            "language_mode": "hinglish" if (prev_resp == "hi" and scr == "latn") else "auto",
        }

    if len(non_neutral_en) >= 3 or (whisper_lang or "").lower() in ("en", "english"):
        return {
            "detected_language": "en",
            "response_language": "en",
            "transcript_script": "latn",
            "language_mode": "auto",
        }

    fallback_lang = prev_resp or "en"
    fallback_scr = prev_script or ("deva" if fallback_lang in ("hi", "mr") else "latn")
    return {
        "detected_language": fallback_lang,
        "response_language": fallback_lang,
        "transcript_script": fallback_scr,
        "language_mode": "auto",
    }


def resolve_mvp_language(raw_lang: Optional[str], text: str = "", whisper_lang: Optional[str] = None) -> str:
    state = resolve_session_language_state(
        language_mode=raw_lang,
        text=text,
        whisper_lang=whisper_lang,
    )
    resp = state["response_language"]
    return resp if resp in _MVP_LANGS else "en"


def _is_unclear_speech(text: str, meaningful_words: int) -> bool:
    stripped = (text or "").strip()
    if not stripped:
        return True
    if _FILLER_ONLY_RE.match(stripped):
        return True
    if meaningful_words == 0:
        return True
    if len(stripped) <= 2 and not re.search(r"[\u0900-\u097F0-9]", stripped):
        return True
    return False


def _localize_structured(
    structured: Dict[str, Any],
    lang_state: Dict[str, str],
    display_pref: str = "auto",
) -> Dict[str, Any]:
    """Attach localized `display_label` and `field_labels` without altering canonical extracted values."""
    lang_key = _display_lang_key(lang_state, display_pref)
    out = dict(structured)
    out["display_language"] = lang_key
    out["field_labels"] = _FIELD_LABELS.get(lang_key, _FIELD_LABELS["en"])

    localized_symptoms = []
    for item in structured.get("reported_symptoms", []):
        copy_item = dict(item)
        canonical = item.get("canonical_value") or item.get("value", "")
        copy_item["canonical_value"] = canonical
        copy_item["display_label"] = _localize_symptom(canonical, lang_key)
        localized_symptoms.append(copy_item)
    out["reported_symptoms"] = localized_symptoms
    return out


def _deterministic_extract(
    turns: List[Dict[str, str]],
    speaker_context: str,
    subject_label: Optional[str],
    uncertain_terms: List[Dict[str, str]],
    lang_state: Optional[Dict[str, str]] = None,
    display_pref: str = "auto",
) -> Dict[str, Any]:
    """
    Deterministic evidence-based extraction strictly from user-authored turns.
    Preserves canonical `value` and adds localized `display_label`.
    """
    user_texts = [
        t.get("text", "").strip()
        for t in turns
        if t.get("role") == "user" and t.get("text", "").strip()
    ]
    combined = " . ".join(user_texts)

    reported_symptoms: List[Dict[str, str]] = []
    seen_symptoms = set()
    for pat, label in _SYMPTOM_LEXICON:
        if re.search(pat, combined, re.I) and label not in seen_symptoms:
            seen_symptoms.add(label)
            reported_symptoms.append({"value": label, "canonical_value": label, "status": "user_reported"})

    duration_obj: Optional[Dict[str, str]] = None
    for pat in _DURATION_PATTERNS:
        m = re.search(pat, combined, re.I)
        if m:
            duration_obj = {"value": m.group(0).strip(), "status": "user_reported"}
            break

    severity_obj: Optional[Dict[str, str]] = None
    for pat in _SEVERITY_PATTERNS:
        m = re.search(pat, combined, re.I)
        if m:
            severity_obj = {"value": m.group(0).strip(), "status": "user_reported"}
            break

    age_obj: Optional[Dict[str, str]] = None
    for pat in _AGE_PATTERNS:
        m = re.search(pat, combined, re.I)
        if m:
            val = int(m.group(1))
            if 0 < val <= 120:
                age_obj = {"value": f"{val} yrs", "status": "user_reported"}
                break

    medications: List[Dict[str, str]] = []
    seen_meds = set()
    for med in _KNOWN_MED_NAMES:
        if re.search(r"\b" + re.escape(med) + r"\b", combined, re.I) and med not in seen_meds:
            seen_meds.add(med)
            medications.append({"value": med, "status": "user_reported"})

    for u in uncertain_terms:
        heard = u.get("heard")
        if heard and heard not in seen_meds:
            seen_meds.add(heard)
            medications.append({"value": f"{heard} (needs verification)", "status": "uncertain"})

    if not reported_symptoms and user_texts:
        snippet = user_texts[0][:100].strip()
        if snippet:
            reported_symptoms.append({"value": snippet, "canonical_value": snippet, "status": "user_reported"})

    uncertain_fields: List[str] = []
    for u in uncertain_terms:
        uncertain_fields.append(f"medication:{u.get('heard')}")

    missing_fields: List[str] = []
    if not reported_symptoms:
        missing_fields.append("main_concern")
    if not duration_obj:
        missing_fields.append("duration")
    if not severity_obj and len(user_texts) < 2:
        missing_fields.append("severity_or_other_symptoms")
    if speaker_context in ("family_member", "helping_someone") and not (subject_label or "").strip():
        missing_fields.append("person_relation")
    if speaker_context in ("family_member", "helping_someone") and not age_obj:
        missing_fields.append("age")

    base = {
        "speaker_context": speaker_context,
        "subject_label": (subject_label or "").strip() or None,
        "age": age_obj,
        "reported_symptoms": reported_symptoms,
        "duration": duration_obj,
        "severity_or_context": severity_obj,
        "medications_mentioned": medications,
        "uncertain_fields": uncertain_fields,
        "missing_fields": missing_fields,
        "user_confirmed": False,
    }
    return _localize_structured(base, lang_state or {"response_language": "en", "transcript_script": "latn"}, display_pref)


def _merge_extraction(
    det: Dict[str, Any],
    llm_data: Optional[Dict[str, Any]],
    lang_state: Dict[str, str],
    display_pref: str = "auto",
) -> Dict[str, Any]:
    if not isinstance(llm_data, dict):
        return _localize_structured(det, lang_state, display_pref)

    merged = dict(det)

    # Prefer deterministic canonical lexicon hits so canonical values stay stable, and merge any extra LLM-found symptoms
    existing_lower = {
        (s.get("canonical_value") or s.get("value", "")).lower()
        for s in merged.get("reported_symptoms", [])
    }
    if isinstance(llm_data.get("reported_symptoms"), list) and not merged.get("reported_symptoms"):
        cleaned_syms: List[Dict[str, str]] = []
        for item in llm_data["reported_symptoms"]:
            if isinstance(item, dict) and item.get("value"):
                val = str(item["value"]).strip()
                status = item.get("status") if item.get("status") in ("user_reported", "user_confirmed") else "user_reported"
                if val and val.lower() not in existing_lower:
                    existing_lower.add(val.lower())
                    cleaned_syms.append({"value": val, "canonical_value": val, "status": status})
        if cleaned_syms:
            merged["reported_symptoms"] = cleaned_syms

    if not merged.get("duration") and isinstance(llm_data.get("duration"), dict) and llm_data["duration"].get("value"):
        dur_val = str(llm_data["duration"]["value"]).strip()
        if dur_val:
            dur_status = llm_data["duration"].get("status")
            merged["duration"] = {
                "value": dur_val,
                "status": dur_status if dur_status in ("user_reported", "user_confirmed") else "user_reported",
            }

    if not merged.get("severity_or_context") and isinstance(llm_data.get("severity_or_context"), dict) and llm_data["severity_or_context"].get("value"):
        sev_val = str(llm_data["severity_or_context"]["value"]).strip()
        if sev_val:
            sev_status = llm_data["severity_or_context"].get("status")
            merged["severity_or_context"] = {
                "value": sev_val,
                "status": sev_status if sev_status in ("user_reported", "user_confirmed") else "user_reported",
            }

    missing: List[str] = []
    if not merged["reported_symptoms"]:
        missing.append("main_concern")
    if not merged["duration"]:
        missing.append("duration")
    if not merged["severity_or_context"]:
        missing.append("severity_or_other_symptoms")
    if merged["speaker_context"] in ("family_member", "helping_someone") and not merged.get("subject_label"):
        missing.append("person_relation")
    merged["missing_fields"] = missing

    return _localize_structured(merged, lang_state, display_pref)


def _join_natural(items: List[str], conj: str) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} {conj} {items[1]}"
    return f"{', '.join(items[:-1])} {conj} {items[-1]}"


def _build_patient_summary_text(
    structured: Dict[str, Any],
    lang_state: Dict[str, str],
    display_pref: str = "auto",
) -> str:
    """
    Generate natural first-person summary strictly from extracted user facts.
    Examples:
    - Hindi: "मुझे कल से बुखार और सिरदर्द हो रहा है।"
    - Hinglish: "Mujhe kal se fever aur headache ho raha hai."
    - Marathi: "मला कालपासून ताप आणि डोकेदुखी होत आहे."
    - English: "I have had fever and headache since yesterday."
    """
    lang_key = _display_lang_key(lang_state, display_pref)
    raw_syms = [
        _SYMPTOM_TRANSLATIONS.get(s.get("canonical_value") or s.get("value", ""), {}).get(
            lang_key, s.get("display_label") or s.get("value", "")
        )
        for s in structured.get("reported_symptoms", [])
        if s.get("value")
    ]
    dur = (structured.get("duration") or {}).get("value") or ""
    sev = (structured.get("severity_or_context") or {}).get("value") or ""
    meds = [m["value"] for m in structured.get("medications_mentioned", []) if m.get("value")]
    ctx = structured.get("speaker_context", "myself")
    subj = (structured.get("subject_label") or "").strip()

    if lang_key == "hinglish":
        sym_phrase = _join_natural([s.lower() for s in raw_syms] or ["health problem"], "aur")
        dur_phrase = _localize_duration_phrase(dur, "hinglish")
        dur_part = f"{dur_phrase} " if dur_phrase else ""
        if ctx == "myself":
            main = f"Mujhe {dur_part}{sym_phrase} ho raha hai."
        else:
            who = f"Mere {subj} ko" if subj else "Mere parivar ke sadasya ko"
            main = f"{who} {dur_part}{sym_phrase} ho raha hai."
        extra = []
        if sev:
            extra.append(f"Yeh {sev} lag raha hai.")
        if meds:
            extra.append(f"Abhi tak {', '.join(meds)} li hai.")
        return " ".join([main] + extra)

    if lang_key == "hi":
        sym_phrase = _join_natural(raw_syms or ["स्वास्थ्य समस्या"], "और")
        dur_phrase = _localize_duration_phrase(dur, "hi")
        dur_part = f"{dur_phrase} " if dur_phrase else ""
        if ctx == "myself":
            main = f"मुझे {dur_part}{sym_phrase} हो रहा है।"
        else:
            who = f"मेरे {subj} को" if subj else "मेरे परिवार के सदस्य को"
            main = f"{who} {dur_part}{sym_phrase} हो रहा है।"
        extra = []
        if sev:
            extra.append(f"यह {sev} महसूस हो रहा है।")
        if meds:
            extra.append(f"अभी तक {', '.join(meds)} ली है।")
        return " ".join([main] + extra)

    if lang_key == "mr":
        sym_phrase = _join_natural(raw_syms or ["आरोग्याचा त्रास"], "आणि")
        dur_phrase = _localize_duration_phrase(dur, "mr")
        dur_part = f"{dur_phrase} " if dur_phrase else ""
        if ctx == "myself":
            main = f"मला {dur_part}{sym_phrase} होत आहे."
        else:
            who = f"माझ्या {subj} यांना" if subj else "माझ्या कुटुंबातील सदस्याला"
            main = f"{who} {dur_part}{sym_phrase} होत आहे."
        extra = []
        if sev:
            extra.append(f"हा त्रास {sev} आहे.")
        if meds:
            extra.append(f"आत्तापर्यंत {', '.join(meds)} घेतले आहे.")
        return " ".join([main] + extra)

    # Indian English
    sym_phrase = _join_natural([s.lower() for s in raw_syms] or ["a health concern"], "and")
    dur_phrase = _localize_duration_phrase(dur, "en")
    dur_part = f" {dur_phrase}" if dur_phrase else ""
    if ctx == "myself":
        main = f"I have had {sym_phrase}{dur_part}."
    else:
        who = f"My {subj}" if subj else "My family member"
        main = f"{who} has had {sym_phrase}{dur_part}."
    extra = []
    if sev:
        extra.append(f"It feels {sev}.")
    if meds:
        extra.append(f"Medicines mentioned: {', '.join(meds)}.")
    return " ".join([main] + extra)


def _deterministic_followup(
    structured: Dict[str, Any],
    uncertain_terms: List[Dict[str, str]],
    lang_state: Dict[str, str],
    turn_count: int,
    display_pref: str = "auto",
) -> Dict[str, Any]:
    resp_lang = lang_state.get("response_language", "en")
    hinglish = _is_hinglish_state(lang_state)

    if uncertain_terms:
        heard = uncertain_terms[0]["heard"]
        possible = uncertain_terms[0]["possible_match"]
        if hinglish:
            return {
                "ready_for_summary": False,
                "reply": f"Aapne '{heard}' kaha — kya aapka matlab {possible} tha, ya koi aur dawai? Kripya naam saaf batayein.",
            }
        if resp_lang == "hi":
            return {
                "ready_for_summary": False,
                "reply": f"आपने '{heard}' कहा—क्या आपका मतलब {possible} था, या कोई और दवाई? कृपया नाम स्पष्ट करें।",
            }
        if resp_lang == "mr":
            return {
                "ready_for_summary": False,
                "reply": f"तुम्ही '{heard}' असे म्हणालात—तुम्हाला {possible} म्हणायचे होते का, की दुसरे औषध? कृपया नाव स्पष्ट सांगा.",
            }
        return {
            "ready_for_summary": False,
            "reply": f"I heard '{heard}'—did you mean {possible}, or a different medicine? Please confirm the name.",
        }

    missing = structured.get("missing_fields", [])
    if "person_relation" in missing:
        if hinglish:
            return {"ready_for_summary": False, "reply": "Aap yeh jankari kiske liye bata rahe hain — jaise mata, pita ya bachche ke liye?"}
        if resp_lang == "hi":
            return {"ready_for_summary": False, "reply": "आप यह जानकारी किसके लिए साझा कर रहे हैं, जैसे माता, पिता या बच्चा?"}
        if resp_lang == "mr":
            return {"ready_for_summary": False, "reply": "तुम्ही ही माहिती कोणासाठी सांगत आहात—उदाहरणार्थ आई, वडील किंवा मूल?"}
        return {"ready_for_summary": False, "reply": "Who is experiencing this concern—for example your child, parent, or someone else?"}

    if "duration" in missing and turn_count < 3:
        if hinglish:
            return {"ready_for_summary": False, "reply": "Achha, yeh takleef kab se shuru hui hai — aaj se, kal se, ya kitne dino se?"}
        if resp_lang == "hi":
            return {"ready_for_summary": False, "reply": "आपको यह परेशानी कब से हो रही है—आज से, कल से, या कितने दिनों से?"}
        if resp_lang == "mr":
            return {"ready_for_summary": False, "reply": "तुम्हाला हा त्रास कधीपासून होत आहे—आजपासून, कालपासून, की किती दिवसांपासून?"}
        return {"ready_for_summary": False, "reply": "How long have you been experiencing this—since today, yesterday, or a few days?"}

    if "severity_or_other_symptoms" in missing and turn_count < 3:
        if hinglish:
            return {"ready_for_summary": False, "reply": "Achha, kya aapko aur bhi koi problem ho rahi hai, ya abhi tak koi dawai li hai?"}
        if resp_lang == "hi":
            return {"ready_for_summary": False, "reply": "इसके अलावा क्या कोई और परेशानी हो रही है, या अभी तक कोई दवाई ली है?"}
        if resp_lang == "mr":
            return {"ready_for_summary": False, "reply": "याशिवाय आणखी काही त्रास होतोय का, किंवा आत्तापर्यंत कोणते औषध घेतले आहे का?"}
        return {"ready_for_summary": False, "reply": "Are you experiencing any other symptoms, or have you taken any medicine so far?"}

    summary_text = _build_patient_summary_text(structured, lang_state, display_pref)
    if hinglish:
        reply = f"Dhanyawad, maine aapki baat samajh li hai. {summary_text} Kripya neeche summary check karke confirm karein."
    elif resp_lang == "hi":
        reply = f"धन्यवाद। मैंने आपकी बात समझ ली है। {summary_text} कृपया नीचे दिए गए सारांश को जांचें और सही होने पर पुष्टि करें।"
    elif resp_lang == "mr":
        reply = f"धन्यवाद. मी तुमचे म्हणणे नीट समजून घेतले आहे. {summary_text} कृपया खालील सारांश तपासा आणि बरोबर असल्यास पुष्टी करा."
    else:
        reply = f"Thank you for sharing clearly. {summary_text} Please review the summary below and edit or confirm it."

    return {"ready_for_summary": True, "reply": reply, "summary_text": summary_text}


def _repeat_prompt(lang_state: Dict[str, str], urdu_rejected: bool = False) -> str:
    if _is_hinglish_state(lang_state):
        return "Maaf kijiye, aapki aawaz saaf nahi aayi. Kripya Hindi, Marathi ya English mein apni main problem phir se saaf bolein."
    resp = lang_state.get("response_language", "undetermined")
    if resp == "hi":
        return "माफ़ कीजिए, आपकी आवाज़ स्पष्ट नहीं समझ आई। कृपया अपनी समस्या हिन्दी, मराठी या अंग्रेज़ी में फिर से साफ बोलें।"
    if resp == "mr":
        return "माफ करा, तुमचे बोलणे स्पष्ट ऐकू आले नाही. कृपया तुमचा त्रास मराठी, हिन्दी किंवा इंग्रजीत पुन्हा स्पष्ट सांगा."
    if urdu_rejected or resp == "undetermined":
        return "माफ़ कीजिए, आवाज़ साफ समझ नहीं आई। कृपया हिन्दी, मराठी, Hinglish या English में अपनी बात फिर से बोलें।"
    return "I didn't catch that clearly. Could you please repeat your main concern slowly?"


def _reply_matches_language_state(reply: str, lang_state: Dict[str, str]) -> bool:
    if not reply or not reply.strip():
        return False
    if re.search(r"[\u0600-\u06FF]", reply):
        return False

    resp_lang = lang_state.get("response_language", "en")
    hinglish = _is_hinglish_state(lang_state)
    has_deva = bool(re.search(r"[\u0900-\u097F]", reply))

    if hinglish:
        if has_deva:
            return False
        return WisprMedicalCleaner.detect_code_switched_style(reply) is not None or any(
            w in reply.lower().split() for w in ("aap", "aapko", "kya", "hai", "hain", "aur", "koi", "kab", "se", "mujhe")
        )

    if resp_lang in ("hi", "mr"):
        return has_deva

    return True


def _llm_extract_and_respond_sync(
    turns: List[Dict[str, str]],
    lang_state: Dict[str, str],
    det_structured: Dict[str, Any],
    uncertain_terms: List[Dict[str, str]],
) -> Optional[Dict[str, Any]]:
    client = _get_groq_client()
    if not client:
        return None

    settings = get_settings()
    resp_lang = lang_state.get("response_language", "en")
    hinglish = _is_hinglish_state(lang_state)

    if hinglish:
        lang_instruction = (
            "Respond ONLY in natural Roman-script Hinglish (conversational Hindi written in Latin letters "
            "with common English words like fever, pain, headache, problem). "
            "Example reply: 'Achha, aapko do din se fever hai. Kya aapko aur bhi koi problem ho rahi hai?' "
            "Example summary_text (first-person): 'Mujhe kal se fever aur headache ho raha hai.' "
            "NEVER output Devanagari, NEVER output Urdu/Arabic script, and NEVER reply in pure English."
        )
    elif resp_lang == "hi":
        lang_instruction = (
            "Respond ONLY in natural conversational Hindi using Devanagari script (हिन्दी). "
            "Example reply: 'आपको दो दिन से बुखार है। इसके अलावा कोई और परेशानी है?' "
            "Example summary_text (first-person): 'मुझे कल से बुखार और सिरदर्द हो रहा है।' "
            "Do NOT switch to English and NEVER output Urdu/Arabic script."
        )
    elif resp_lang == "mr":
        lang_instruction = (
            "Respond ONLY in natural conversational Marathi using Devanagari script (मराठी) with natural "
            "Marathi grammar and vocabulary. "
            "Example reply: 'तुम्हाला दोन दिवसांपासून ताप येत आहे. आणखी काही त्रास होतोय का?' "
            "Example summary_text (first-person): 'मला कालपासून ताप आणि डोकेदुखी होत आहे.' "
            "Do NOT reply in Hindi or English."
        )
    else:
        lang_instruction = (
            "Respond ONLY in warm, simple Indian English. "
            "Example reply: 'You have had a fever for two days. Are you experiencing any other symptoms?' "
            "Example summary_text (first-person): 'I have had a fever and headache since yesterday.'"
        )

    user_only = [f"User: {t.get('text', '')}" for t in turns if t.get("role") == "user" and t.get("text")]
    convo_text = "\n".join(
        f"{'User' if t.get('role') == 'user' else 'Assistant'}: {t.get('text', '')}"
        for t in turns[-8:]
        if t.get("text")
    )

    uncertain_note = (
        f"Uncertain medicine-like terms that MUST be verified with the user (never guess): {json.dumps(uncertain_terms)}"
        if uncertain_terms
        else "No uncertain medicine terms."
    )

    system_prompt = f"""You are SevaSetu Awaaz, a calm, empathetic patient-first health communication assistant.
Your ONLY job is to help the speaker organize and express their own health concern clearly.

CRITICAL LANGUAGE RULE:
{lang_instruction}
Active session language state: {json.dumps(lang_state)}

STRICT SAFETY & BOUNDARY RULES:
1. NEVER diagnose any disease or condition.
2. NEVER recommend, prescribe, or suggest medicines or dosages.
3. NEVER mention clinics, appointments, queues, receptionists, or hospital bookings.
4. NEVER treat AI inferences as user-reported facts. Only include facts explicitly stated by the user.
5. {uncertain_note}
6. Keep `assistant_reply` warm, plain spoken text (NO markdown, NO asterisks, NO emojis), maximum 2 short sentences (under 40 words).
7. Write `summary_text` in natural first-person voice matching the user's language (never formal third-person like "यह जानकारी स्वयं के लिए दर्ज की गई है").
8. Ask AT MOST ONE gentle follow-up question if key context (like duration or severity/other symptoms or uncertain medicine confirmation) is missing; otherwise set `ready_for_summary` to true.

Return ONLY valid JSON matching this schema:
{{
  "reported_symptoms": [{{"value": "string", "status": "user_reported"}}],
  "duration": {{"value": "string", "status": "user_reported"}} | null,
  "severity_or_context": {{"value": "string", "status": "user_reported"}} | null,
  "uncertain_fields": ["string"],
  "ready_for_summary": boolean,
  "assistant_reply": "string",
  "summary_text": "string"
}}"""

    user_prompt = (
        f"Speaker context: {det_structured.get('speaker_context')} (subject: {det_structured.get('subject_label') or 'unspecified'})\n"
        f"Conversation so far:\n{convo_text}\n\n"
        f"User statements only:\n" + "\n".join(user_only)
    )

    try:
        kwargs: Dict[str, Any] = {
            "model": settings.AI_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 900,
            "response_format": {"type": "json_object"},
        }
        if "gpt-oss" in (settings.AI_MODEL or "").lower():
            kwargs["reasoning_effort"] = "low"

        completion = client.chat.completions.create(**kwargs)
        raw = (completion.choices[0].message.content or "").strip()
        return json.loads(raw)
    except Exception as e:
        print(f"⚠️ Awaaz structured LLM error (using localized deterministic fallback): {e}")
        return None


class AwaazService:
    @staticmethod
    async def verify_transcript(
        raw_text: str,
        language: str = "auto",
        transcript_display_pref: str = "auto",
        previous_language_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        norm = await ConfidenceGatedNormalizer.normalize(raw_text, language)
        has_urdu = bool(re.search(r"[\u0600-\u06FF]", norm.normalized_text or raw_text))
        lang_state = resolve_session_language_state(
            language_mode=language,
            text="" if has_urdu else (norm.normalized_text or raw_text),
            previous_state=previous_language_state,
            transcript_display_pref=transcript_display_pref,
        )
        if has_urdu:
            return {
                "raw_text": norm.raw_text,
                "original_text": "",
                "normalized_text": "",
                "detected_language": "ur",
                "response_language": lang_state["response_language"],
                "transcript_script": lang_state["transcript_script"],
                "session_language_state": lang_state,
                "urdu_rejected": True,
                "is_unclear": True,
                "applied_corrections": [],
                "uncertain_terms": [],
                "emergency": {"is_emergency": False, "severity": "NORMAL", "matched_signs": [], "matched_labels": [], "emergency_numbers": [], "override_response": None, "voice_override_response": None, "actions": []},
            }

        effective_disp = (
            transcript_display_pref
            if transcript_display_pref and transcript_display_pref != "auto"
            else ("hinglish" if _is_hinglish_state(lang_state) else "auto")
        )
        formatted = format_transcript_for_preference(
            norm.normalized_text,
            display_pref=effective_disp,
            detected_language=lang_state["detected_language"],
        )
        unclear = _is_unclear_speech(norm.normalized_text, norm.meaningful_words)
        emergency = GuardrailService.check_emergency(
            f"{norm.raw_text} {norm.normalized_text}",
            lang_code=lang_state["response_language"] if lang_state["response_language"] in _MVP_LANGS else "en",
        )
        return {
            "raw_text": norm.raw_text,
            "original_text": formatted["original_transcript"],
            "normalized_text": formatted["display_transcript"],
            "detected_language": lang_state["detected_language"],
            "response_language": lang_state["response_language"],
            "transcript_script": formatted["script"],
            "session_language_state": lang_state,
            "style_hint": norm.style_hint,
            "applied_corrections": norm.applied_corrections,
            "uncertain_terms": norm.uncertain_terms,
            "is_unclear": unclear,
            "emergency": emergency,
        }

    @staticmethod
    async def process_turn(
        text: str,
        language: str = "auto",
        speaker_context: str = "myself",
        subject_label: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
        consent_granted: bool = False,
        session_language_state: Optional[Dict[str, Any]] = None,
        transcript_display_pref: str = "auto",
    ) -> Dict[str, Any]:
        if not consent_granted:
            raise PermissionError("Explicit user consent is required before processing voice or transcript.")

        norm = await ConfidenceGatedNormalizer.normalize(text, language)
        has_urdu = bool(re.search(r"[\u0600-\u06FF]", norm.normalized_text or text))

        if has_urdu:
            # Never treat Urdu transcription as Hindi
            prev_state = session_language_state or {
                "detected_language": "undetermined",
                "response_language": "undetermined",
                "transcript_script": "latn",
                "language_mode": "auto" if language == "auto" else language,
            }
            det = _deterministic_extract(
                turns=history or [],
                speaker_context=speaker_context,
                subject_label=subject_label,
                uncertain_terms=[],
                lang_state=prev_state,
                display_pref=transcript_display_pref,
            )
            tts_lang = prev_state["response_language"] if prev_state.get("response_language") in _MVP_LANGS else "hi"
            return {
                "stage": "needs_repeat",
                "detected_language": prev_state.get("detected_language", "undetermined"),
                "response_language": prev_state.get("response_language", "undetermined"),
                "transcript_script": prev_state.get("transcript_script", "latn"),
                "session_language_state": prev_state,
                "tts_language": tts_lang,
                "tts_voice": IndicTTSService._resolve_indic_voice(tts_lang, "female"),
                "style_hint": None,
                "raw_text": "",
                "original_text": "",
                "normalized_text": "",
                "applied_corrections": [],
                "uncertain_terms": [],
                "needs_repeat": True,
                "urdu_rejected": True,
                "is_emergency": False,
                "emergency": {"is_emergency": False, "severity": "NORMAL", "matched_signs": [], "matched_labels": [], "emergency_numbers": [], "override_response": None, "voice_override_response": None, "actions": []},
                "assistant_reply": _repeat_prompt(prev_state, urdu_rejected=True),
                "structured_extraction": det,
                "ready_for_summary": False,
                "summary_text": "",
            }

        lang_state = resolve_session_language_state(
            language_mode=language,
            text=norm.normalized_text or text,
            previous_state=session_language_state,
            transcript_display_pref=transcript_display_pref,
        )
        resolved_lang = lang_state["response_language"] if lang_state["response_language"] in _MVP_LANGS else "en"

        effective_disp = (
            transcript_display_pref
            if transcript_display_pref and transcript_display_pref != "auto"
            else ("hinglish" if _is_hinglish_state(lang_state) else "auto")
        )
        formatted = format_transcript_for_preference(
            norm.normalized_text,
            display_pref=effective_disp,
            detected_language=lang_state["detected_language"],
        )
        tts_lang = resolved_lang
        tts_voice = IndicTTSService._resolve_indic_voice(tts_lang, "female")

        # 1. Early emergency screening BEFORE anything else
        emergency = GuardrailService.check_emergency(
            f"{norm.raw_text} {norm.normalized_text}",
            lang_code=resolved_lang,
        )
        if emergency.get("is_emergency"):
            det = _deterministic_extract(
                turns=(history or []) + [{"role": "user", "text": norm.normalized_text or text}],
                speaker_context=speaker_context,
                subject_label=subject_label,
                uncertain_terms=norm.uncertain_terms,
                lang_state=lang_state,
                display_pref=transcript_display_pref,
            )
            return {
                "stage": "emergency",
                "detected_language": lang_state["detected_language"],
                "response_language": resolved_lang,
                "transcript_script": formatted["script"],
                "session_language_state": lang_state,
                "tts_language": tts_lang,
                "tts_voice": tts_voice,
                "style_hint": norm.style_hint,
                "raw_text": norm.raw_text,
                "original_text": formatted["original_transcript"],
                "normalized_text": formatted["display_transcript"],
                "applied_corrections": norm.applied_corrections,
                "uncertain_terms": norm.uncertain_terms,
                "needs_repeat": False,
                "is_emergency": True,
                "emergency": emergency,
                "assistant_reply": emergency["voice_override_response"],
                "structured_extraction": det,
                "ready_for_summary": False,
                "summary_text": "",
            }

        # 2. Check unclear / incomplete speech
        if _is_unclear_speech(norm.normalized_text, norm.meaningful_words):
            det = _deterministic_extract(
                turns=history or [],
                speaker_context=speaker_context,
                subject_label=subject_label,
                uncertain_terms=norm.uncertain_terms,
                lang_state=lang_state,
                display_pref=transcript_display_pref,
            )
            return {
                "stage": "needs_repeat",
                "detected_language": lang_state["detected_language"],
                "response_language": resolved_lang,
                "transcript_script": formatted["script"],
                "session_language_state": lang_state,
                "tts_language": tts_lang,
                "tts_voice": tts_voice,
                "style_hint": norm.style_hint,
                "raw_text": norm.raw_text,
                "original_text": formatted["original_transcript"],
                "normalized_text": formatted["display_transcript"],
                "applied_corrections": norm.applied_corrections,
                "uncertain_terms": norm.uncertain_terms,
                "needs_repeat": True,
                "is_emergency": False,
                "emergency": emergency,
                "assistant_reply": _repeat_prompt(lang_state),
                "structured_extraction": det,
                "ready_for_summary": False,
                "summary_text": "",
            }

        # 3. Non-health scope check
        intent = GuardrailService.check_intent(norm.normalized_text)
        if not intent.get("is_health", True):
            det = _deterministic_extract(
                turns=history or [],
                speaker_context=speaker_context,
                subject_label=subject_label,
                uncertain_terms=norm.uncertain_terms,
                lang_state=lang_state,
                display_pref=transcript_display_pref,
            )
            return {
                "stage": "clarification",
                "detected_language": lang_state["detected_language"],
                "response_language": resolved_lang,
                "transcript_script": formatted["script"],
                "session_language_state": lang_state,
                "tts_language": tts_lang,
                "tts_voice": tts_voice,
                "style_hint": norm.style_hint,
                "raw_text": norm.raw_text,
                "original_text": formatted["original_transcript"],
                "normalized_text": formatted["display_transcript"],
                "applied_corrections": norm.applied_corrections,
                "uncertain_terms": norm.uncertain_terms,
                "needs_repeat": False,
                "is_emergency": False,
                "emergency": emergency,
                "assistant_reply": intent.get("rejection_message") or _repeat_prompt(lang_state),
                "structured_extraction": det,
                "ready_for_summary": False,
                "summary_text": "",
            }

        # 4. Build full active-session turns for evidence-based extraction (always use original_text when available!)
        turns = list(history or []) + [{"role": "user", "text": norm.normalized_text}]
        user_turn_count = sum(1 for t in turns if t.get("role") == "user" and t.get("text"))
        det = _deterministic_extract(
            turns=turns,
            speaker_context=speaker_context,
            subject_label=subject_label,
            uncertain_terms=norm.uncertain_terms,
            lang_state=lang_state,
            display_pref=transcript_display_pref,
        )

        # 5. Run LLM structured extraction & language-locked response
        llm_res = await asyncio.to_thread(
            _llm_extract_and_respond_sync,
            turns,
            lang_state,
            det,
            norm.uncertain_terms,
        )

        structured = _merge_extraction(det, llm_res, lang_state, transcript_display_pref)
        fallback = _deterministic_followup(
            structured=structured,
            uncertain_terms=norm.uncertain_terms,
            lang_state=lang_state,
            turn_count=user_turn_count,
            display_pref=transcript_display_pref,
        )

        llm_reply = str((llm_res or {}).get("assistant_reply") or "").strip()
        llm_reply_valid = _reply_matches_language_state(llm_reply, lang_state)

        ready_for_summary = bool(
            (llm_res or {}).get("ready_for_summary")
            if llm_res and llm_reply_valid and not norm.uncertain_terms
            else fallback["ready_for_summary"]
        )
        if user_turn_count == 1 and structured.get("missing_fields"):
            ready_for_summary = False
        # Enforce max 4 clarification questions: by user turn 5 (initial + 4 follow-ups), conclude cleanly
        if user_turn_count >= 5 or (user_turn_count >= 4 and not norm.uncertain_terms):
            ready_for_summary = True
            if not llm_reply_valid or not (llm_res or {}).get("ready_for_summary"):
                assistant_reply = _deterministic_followup(
                    structured=structured,
                    uncertain_terms=[],
                    lang_state=lang_state,
                    turn_count=user_turn_count,
                    display_pref=transcript_display_pref,
                )["reply"]
            else:
                assistant_reply = llm_reply
        else:
            assistant_reply = (
                llm_reply
                if llm_res and llm_reply_valid and not norm.uncertain_terms
                else fallback["reply"]
            )

        llm_summary = str((llm_res or {}).get("summary_text") or "").strip()
        summary_text = (
            llm_summary
            if llm_summary and _reply_matches_language_state(llm_summary, lang_state) and ready_for_summary
            else _build_patient_summary_text(structured, lang_state, transcript_display_pref)
        )

        return {
            "stage": "summary_ready" if ready_for_summary else "clarification",
            "detected_language": lang_state["detected_language"],
            "response_language": resolved_lang,
            "transcript_script": formatted["script"],
            "session_language_state": lang_state,
            "tts_language": tts_lang,
            "tts_voice": tts_voice,
            "style_hint": norm.style_hint,
            "raw_text": norm.raw_text,
            "original_text": formatted["original_transcript"],
            "normalized_text": formatted["display_transcript"],
            "applied_corrections": norm.applied_corrections,
            "uncertain_terms": norm.uncertain_terms,
            "needs_repeat": False,
            "is_emergency": False,
            "emergency": emergency,
            "assistant_reply": assistant_reply,
            "structured_extraction": structured,
            "ready_for_summary": ready_for_summary,
            "summary_text": summary_text,
        }

    @staticmethod
    async def generate_summary(
        turns: List[Dict[str, str]],
        language: str = "en",
        speaker_context: str = "myself",
        subject_label: Optional[str] = None,
        session_language_state: Optional[Dict[str, Any]] = None,
        transcript_display_pref: str = "auto",
    ) -> Dict[str, Any]:
        combined_user = " ".join(t.get("text", "") for t in turns if t.get("role") == "user")
        norm = await ConfidenceGatedNormalizer.normalize(combined_user, language)
        lang_state = resolve_session_language_state(
            language_mode=language,
            text=norm.normalized_text or combined_user,
            previous_state=session_language_state,
            transcript_display_pref=transcript_display_pref,
        )
        resolved_lang = lang_state["response_language"] if lang_state["response_language"] in _MVP_LANGS else "en"
        emergency = GuardrailService.check_emergency(combined_user, lang_code=resolved_lang)
        structured = _deterministic_extract(
            turns=turns,
            speaker_context=speaker_context,
            subject_label=subject_label,
            uncertain_terms=norm.uncertain_terms,
            lang_state=lang_state,
            display_pref=transcript_display_pref,
        )
        summary_text = _build_patient_summary_text(structured, lang_state, transcript_display_pref)
        return {
            "detected_language": lang_state["detected_language"],
            "response_language": resolved_lang,
            "session_language_state": lang_state,
            "is_emergency": emergency["is_emergency"],
            "emergency": emergency,
            "structured_extraction": structured,
            "summary_text": summary_text,
        }
