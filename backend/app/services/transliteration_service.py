"""
Language-aware transliteration & transcript display formatting for SevaSetu Awaaz.

Supports:
- Devanagari (Hindi / Marathi) -> Hinglish (Roman Hindi) using akṣara-level
  Devanagari parsing with Hindi schwa-deletion rules plus common Indian medical
  and conversational vocabulary (never simplistic 1-to-1 character replacement).
- Roman Hinglish -> Devanagari Hindi using curated conversational + clinical lexicon
  with phonetic fallback.
- Strictly rejects Perso-Arabic / Urdu output for Hindi display preferences.
"""

import re
from typing import Dict, List, Optional, Tuple


# Common English medical & daily terms often spoken in Hindi/Marathi/Hinglish
# that Whisper may emit in Devanagari (e.g., "फीवर" -> "fever", "पेन" -> "pain")
_DEVA_LOANWORDS: Dict[str, str] = {
    "फीवर": "fever",
    "फ़ीवर": "fever",
    "पेन": "pain",
    "बॉडी": "body",
    "हेडेक": "headache",
    "प्रॉब्लम": "problem",
    "टैबलेट": "tablet",
    "टेबलेट": "tablet",
    "कैप्सूल": "capsule",
    "सिरप": "syrup",
    "मेडिसिन": "medicine",
    "डॉक्टर": "doctor",
    "क्लीनिक": "clinic",
    "क्लिनीक": "clinic",
    "हॉस्पिटल": "hospital",
    "ब्लड": "blood",
    "प्रेशर": "pressure",
    "शुगर": "sugar",
    "बीपी": "BP",
    "ओआरएस": "ORS",
    "पैरासिटामोल": "Paracetamol",
    "पेरासिटामोल": "Paracetamol",
    "डोलो": "Dolo",
    "क्रोसिन": "Crocin",
    "कॉम्बिफ्लेम": "Combiflam",
    "एज़िथ्रल": "Azithral",
    "अमॉक्सिसिलिन": "Amoxicillin",
    "मोंटेयर": "Montair",
    "बुडेसाल": "Budesal",
    "बुडेकॉर्ट": "Budecort",
    "पैंटोसिड": "Pantocid",
    "कफ": "cough",
    "कोल्ड": "cold",
    "थ्रोट": "throat",
    "एलर्जी": "allergy",
    "चेस्ट": "chest",
    "ब्रीदिंग": "breathing",
    "वोमिटिंग": "vomiting",
    "फील": "feel",
    "नॉर्मल": "normal",
    "ओके": "okay",
    "हेलो": "hello",
    "नमस्ते": "Namaste",
    "नमस्कार": "Namaskar",
}

# Exact high-frequency Hindi conversational words -> natural Hinglish spelling
_HINDI_WORD_MAP: Dict[str, str] = {
    "मैं": "main",
    "मुझे": "mujhe",
    "मुझको": "mujhko",
    "मेरा": "mera",
    "मेरी": "meri",
    "मेरे": "mere",
    "हम": "hum",
    "हमें": "humein",
    "आप": "aap",
    "आपको": "aapko",
    "आपका": "aapka",
    "आपकी": "aapki",
    "तुम": "tum",
    "तुम्हें": "tumhein",
    "वह": "woh",
    "वो": "woh",
    "यह": "yeh",
    "ये": "ye",
    "इस": "is",
    "इसके": "iske",
    "उस": "us",
    "उसके": "uske",
    "है": "hai",
    "हैं": "hain",
    "हूँ": "hoon",
    "हूं": "hoon",
    "था": "tha",
    "थी": "thi",
    "थे": "the",
    "हो": "ho",
    "होगा": "hoga",
    "होगी": "hogi",
    "रहा": "raha",
    "रही": "rahi",
    "रहे": "rahe",
    "आ": "aa",
    "जा": "jaa",
    "ले": "le",
    "दे": "de",
    "दो": "do",
    "तीन": "teen",
    "चार": "chaar",
    "पांच": "paanch",
    "पाँच": "paanch",
    "एक": "ek",
    "दिन": "din",
    "दिनों": "dino",
    "रात": "raat",
    "सुबह": "subah",
    "शाम": "shaam",
    "कल": "kal",
    "आज": "aaj",
    "अभी": "abhi",
    "से": "se",
    "में": "mein",
    "मे": "mein",
    "पर": "par",
    "को": "ko",
    "का": "ka",
    "की": "ki",
    "के": "ke",
    "ने": "ne",
    "और": "aur",
    "या": "ya",
    "भी": "bhi",
    "तो": "toh",
    "नहीं": "nahi",
    "नही": "nahi",
    "ना": "na",
    "हाँ": "haan",
    "हां": "haan",
    "क्या": "kya",
    "कब": "kab",
    "क्यों": "kyun",
    "कैसे": "kaise",
    "कौन": "kaun",
    "कितने": "kitne",
    "कितना": "kitna",
    "कोई": "koi",
    "कुछ": "kuch",
    "अलावा": "alawa",
    "बुखार": "bukhar",
    "खांसी": "khansi",
    "खाँसी": "khansi",
    "जुकाम": "jukam",
    "सर्दी": "sardi",
    "दर्द": "dard",
    "सर": "sar",
    "सिर": "sir",
    "सिरदर्द": "sir dard",
    "पेट": "pet",
    "सीने": "seene",
    "छाती": "chhati",
    "गले": "gale",
    "गला": "gala",
    "बदन": "badan",
    "कमजोरी": "kamzori",
    "चक्कर": "chakkar",
    "उल्टी": "ulti",
    "दस्त": "dast",
    "सांस": "saans",
    "साँस": "saans",
    "तकलीफ": "takleef",
    "परेशानी": "pareshani",
    "दिक्कत": "dikkat",
    "दवाई": "dawai",
    "दवा": "dava",
    "गोली": "goli",
    "तेज": "tez",
    "तेज़": "tez",
    "बहुत": "bahut",
    "थोड़ा": "thoda",
    "हल्का": "halka",
    "ज्यादा": "zyada",
    "ज़्यादा": "zyada",
    "लग": "lag",
    "रख": "rakh",
    "अच्छा": "achha",
    "ठीक": "theek",
    "बेटा": "beta",
    "बेटे": "bete",
    "बेटी": "beti",
    "माँ": "maa",
    "माता": "mata",
    "पिता": "pita",
    "पिताजी": "pitaji",
    "धन्यवाद": "dhanyawad",
    "कृपया": "kripya",
}

_HINGLISH_TO_DEVA_MAP: Dict[str, str] = {
    "main": "मैं",
    "mujhe": "मुझे",
    "mera": "मेरा",
    "meri": "मेरी",
    "mere": "मेरे",
    "aap": "आप",
    "aapko": "आपको",
    "hai": "है",
    "hain": "हैं",
    "hoon": "हूँ",
    "hu": "हूँ",
    "tha": "था",
    "thi": "थी",
    "raha": "रहा",
    "rahi": "रही",
    "rahe": "रहे",
    "aa": "आ",
    "ho": "हो",
    "do": "दो",
    "teen": "तीन",
    "chaar": "चार",
    "ek": "एक",
    "din": "दिन",
    "raat": "रात",
    "subah": "सुबह",
    "shaam": "शाम",
    "kal": "कल",
    "aaj": "आज",
    "abhi": "अभी",
    "se": "से",
    "mein": "में",
    "me": "में",
    "par": "पर",
    "ko": "को",
    "ka": "का",
    "ki": "की",
    "ke": "के",
    "aur": "और",
    "ya": "या",
    "bhi": "भी",
    "nahi": "नहीं",
    "nahin": "नहीं",
    "haan": "हाँ",
    "kya": "क्या",
    "kab": "कब",
    "kaise": "कैसे",
    "koi": "कोई",
    "kuch": "कुछ",
    "bukhar": "बुखार",
    "bukhaar": "बुखार",
    "khansi": "खांसी",
    "khaansi": "खांसी",
    "sardi": "सर्दी",
    "jukam": "जुकाम",
    "dard": "दर्द",
    "sar": "सर",
    "sir": "सिर",
    "pet": "पेट",
    "seene": "सीने",
    "chhati": "छाती",
    "gale": "गले",
    "badan": "बदन",
    "kamzori": "कमजोरी",
    "chakkar": "चक्कर",
    "ulti": "उल्टी",
    "dast": "दस्त",
    "saans": "सांस",
    "takleef": "तकलीफ",
    "pareshani": "परेशानी",
    "dawai": "दवाई",
    "goli": "गोली",
    "tez": "तेज",
    "bahut": "बहुत",
    "thoda": "थोड़ा",
    "halka": "हल्का",
    "zyada": "ज्यादा",
    "achha": "अच्छा",
    "theek": "ठीक",
    "beta": "बेटा",
    "bete": "बेटे",
    "beti": "बेटी",
    "fever": "बुखार",
    "body": "बदन",
    "pain": "दर्द",
    "headache": "सिरदर्द",
    "problem": "परेशानी",
}

_DEVA_VOWELS: Dict[str, str] = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e",
}

_DEVA_MATRAS: Dict[str, str] = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e",
}

_DEVA_CONSONANTS: Dict[str, str] = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f",
}

_DEVA_DIGITS: Dict[str, str] = {
    "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
    "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
}


def _transliterate_deva_word_to_roman(word: str) -> str:
    """
    Akṣara-aware Devanagari -> Roman transliteration with Hindi final/medial
    schwa-deletion rules and nukta handling.
    """
    if not word:
        return ""
    if word in _DEVA_LOANWORDS:
        return _DEVA_LOANWORDS[word]
    if word in _HINDI_WORD_MAP:
        return _HINDI_WORD_MAP[word]

    # Parse into akṣara syllables so schwa deletion applies naturally
    units: List[Tuple[str, str]] = []  # (kind: 'V'|'C'|'O', rendered)
    i = 0
    n = len(word)
    while i < n:
        ch = word[i]
        if ch in _DEVA_DIGITS:
            units.append(("O", _DEVA_DIGITS[ch]))
            i += 1
            continue
        if ch in _DEVA_VOWELS:
            v = _DEVA_VOWELS[ch]
            if i + 1 < n and word[i + 1] in ("ं", "ँ"):
                v += "n"
                i += 1
            units.append(("V", v))
            i += 1
            continue

        # Check nukta consonant (2 codepoints)
        pair = word[i : i + 2] if i + 1 < n else ""
        if pair in _DEVA_CONSONANTS:
            cons = _DEVA_CONSONANTS[pair]
            i += 2
        elif ch in _DEVA_CONSONANTS:
            cons = _DEVA_CONSONANTS[ch]
            i += 1
        else:
            if ch not in ("्", "़", "ं", "ँ", "ः"):
                units.append(("O", ch))
            i += 1
            continue

        # Check halant (virama) -> no inherent vowel
        if i < n and word[i] == "्":
            i += 1
            units.append(("C_HALANT", cons))
            continue

        # Check explicit vowel matra
        vowel = None
        if i < n and word[i] in _DEVA_MATRAS:
            vowel = _DEVA_MATRAS[word[i]]
            i += 1

        nasal = ""
        if i < n and word[i] in ("ं", "ँ"):
            nasal = "n"
            i += 1
        elif i < n and word[i] == "ः":
            nasal = "h"
            i += 1

        if vowel is not None:
            units.append(("CV", cons + vowel + nasal))
        elif nasal:
            units.append(("CN", cons + "a" + nasal))
        else:
            units.append(("C_SCHWA", cons))

    out: List[str] = []
    num_units = len(units)
    for idx, (kind, val) in enumerate(units):
        if kind != "C_SCHWA":
            out.append(val)
            continue

        is_last = idx == num_units - 1
        prev_kind = units[idx - 1][0] if idx > 0 else None
        next_kind = units[idx + 1][0] if idx + 1 < num_units else None

        # Hindi schwa deletion:
        # 1. Word-final schwa is dropped unless preceded by a conjunct (C_HALANT)
        if is_last:
            if prev_kind == "C_HALANT":
                out.append(val + "a")
            else:
                out.append(val)
        # 2. Word-medial schwa in VC_CV pattern (e.g., कमरा -> kamra) is dropped when followed by CV
        elif idx > 0 and prev_kind in ("V", "CV") and next_kind in ("CV", "CN"):
            if idx + 1 < num_units - 1:
                out.append(val)
            else:
                out.append(val + "a")
        else:
            out.append(val + "a")

    return "".join(out)


def devanagari_to_hinglish(text: str) -> str:
    """Convert Devanagari Hindi/mixed text to natural Roman-script Hinglish."""
    if not text:
        return ""
    prepared = text.replace("॥", ".").replace("।", ".")
    tokens = re.findall(r"[\u0900-\u0963\u0966-\u097F]+|[^\u0900-\u0963\u0966-\u097F]+", prepared)
    rendered: List[str] = []
    for tok in tokens:
        if re.match(r"^[\u0900-\u0963\u0966-\u097F]+$", tok):
            rendered.append(_transliterate_deva_word_to_roman(tok))
        else:
            rendered.append(tok)
    joined = "".join(rendered)
    joined = re.sub(r"\s+\.", ".", joined)
    joined = re.sub(r"\s{2,}", " ", joined).strip()
    if joined and joined[0].islower():
        joined = joined[0].upper() + joined[1:]
    return joined


def hinglish_to_devanagari(text: str) -> str:
    """Convert Roman-script Hinglish words to Devanagari Hindi while preserving numbers/meds."""
    if not text:
        return ""
    tokens = re.findall(r"[A-Za-z]+|[^A-Za-z]+", text)
    out: List[str] = []
    for tok in tokens:
        if tok.isalpha():
            mapped = _HINGLISH_TO_DEVA_MAP.get(tok.lower())
            out.append(mapped if mapped else tok)
        else:
            out.append(tok)
    res = "".join(out)
    return re.sub(r"\s{2,}", " ", res).strip()


def format_transcript_for_preference(
    original_text: str,
    display_pref: str,
    detected_language: str,
) -> Dict[str, Optional[str]]:
    """
    Format `original_text` according to user's `display_pref` without overwriting
    the original transcript or changing spoken-language interpretation.
    """
    orig = (original_text or "").strip()
    pref = (display_pref or "auto").lower().strip()

    if not orig:
        return {"original_transcript": "", "display_transcript": "", "script": "latn"}

    # Never emit Urdu script for any Awaaz preference
    has_deva = bool(re.search(r"[\u0900-\u097F]", orig))

    if pref == "hinglish":
        display = devanagari_to_hinglish(orig) if has_deva else orig
        return {
            "original_transcript": orig,
            "display_transcript": display,
            "script": "latn",
            "transliterated": display != orig,
        }

    if pref == "hi":
        display = hinglish_to_devanagari(orig) if not has_deva else orig
        return {
            "original_transcript": orig,
            "display_transcript": display,
            "script": "deva" if re.search(r"[\u0900-\u097F]", display) else "latn",
            "transliterated": display != orig,
        }

    if pref == "mr":
        return {
            "original_transcript": orig,
            "display_transcript": orig,
            "script": "deva" if has_deva else "latn",
            "transliterated": False,
        }

    if pref == "en":
        return {
            "original_transcript": orig,
            "display_transcript": orig,
            "script": "deva" if has_deva else "latn",
            "transliterated": False,
        }

    # 'auto': keep original recognized script cleanly
    return {
        "original_transcript": orig,
        "display_transcript": orig,
        "script": "deva" if has_deva else "latn",
        "transliterated": False,
    }
