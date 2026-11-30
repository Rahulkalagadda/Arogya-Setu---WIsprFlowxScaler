"""
Multilingual Voice Booking NLU for SevaSetu Awaaz × Medora 2.0.
Supports Marathi, Hindi, Hinglish, and Indian English across:
- Booking intent detection
- All 28 Indian States + 8 Union Territories & major Indian cities
- Ordinal / pagination / repeat / change / cancel commands
- Timezone-aware natural-language date & time slot matching
- Spoken Indian mobile number & patient detail parsing
- High-confidence yes/no confirmation gating
"""

from datetime import date, datetime, timedelta, timezone
import re
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo


def resolve_timezone(tz_name: str = "Asia/Kolkata"):
    try:
        return ZoneInfo(tz_name or "Asia/Kolkata")
    except Exception:
        fixed = {
            "asia/kolkata": timezone(timedelta(hours=5, minutes=30)),
            "asia/calcutta": timezone(timedelta(hours=5, minutes=30)),
            "asia/karachi": timezone(timedelta(hours=5)),
            "utc": timezone.utc,
        }
        return fixed.get((tz_name or "").strip().lower(), timezone(timedelta(hours=5, minutes=30)))

# All 28 Indian States & 8 Union Territories with multilingual aliases
INDIAN_STATES_AND_UTS: List[Dict[str, Any]] = [
    {"canonical": "Andhra Pradesh", "hi": "आंध्र प्रदेश", "mr": "आंध्र प्रदेश", "aliases": ["andhra pradesh", "andhra", "आंध्र प्रदेश", "आंध्र"]},
    {"canonical": "Arunachal Pradesh", "hi": "अरुणाचल प्रदेश", "mr": "अरुणाचल प्रदेश", "aliases": ["arunachal pradesh", "arunachal", "अरुणाचल प्रदेश"]},
    {"canonical": "Assam", "hi": "असम", "mr": "आसाम", "aliases": ["assam", "असम", "आसाम"]},
    {"canonical": "Bihar", "hi": "बिहार", "mr": "बिहार", "aliases": ["bihar", "बिहार"]},
    {"canonical": "Chhattisgarh", "hi": "छत्तीसगढ़", "mr": "छत्तीसगड", "aliases": ["chhattisgarh", "छत्तीसगढ़", "छत्तीसगड"]},
    {"canonical": "Goa", "hi": "गोवा", "mr": "गोवा", "aliases": ["goa", "गोवा"]},
    {"canonical": "Gujarat", "hi": "गुजरात", "mr": "गुजरात", "aliases": ["gujarat", "गुजरात"]},
    {"canonical": "Haryana", "hi": "हरियाणा", "mr": "हरियाणा", "aliases": ["haryana", "हरियाणा"]},
    {"canonical": "Himachal Pradesh", "hi": "हिमाचल प्रदेश", "mr": "हिमाचल प्रदेश", "aliases": ["himachal pradesh", "himachal", "हिमाचल प्रदेश", "हिमाचल"]},
    {"canonical": "Jharkhand", "hi": "झारखंड", "mr": "झारखंड", "aliases": ["jharkhand", "झारखंड"]},
    {"canonical": "Karnataka", "hi": "कर्नाटक", "mr": "कर्नाटक", "aliases": ["karnataka", "कर्नाटक"]},
    {"canonical": "Kerala", "hi": "केरल", "mr": "केरळ", "aliases": ["kerala", "केरल", "केरळ"]},
    {"canonical": "Madhya Pradesh", "hi": "मध्य प्रदेश", "mr": "मध्य प्रदेश", "aliases": ["madhya pradesh", "mp", "मध्य प्रदेश"]},
    {"canonical": "Maharashtra", "hi": "महाराष्ट्र", "mr": "महाराष्ट्र", "aliases": ["maharashtra", "maharastra", "महाराष्ट्र", "mh"]},
    {"canonical": "Manipur", "hi": "मणिपुर", "mr": "मणिपूर", "aliases": ["manipur", "मणिपुर", "मणिपूर"]},
    {"canonical": "Meghalaya", "hi": "मेघालय", "mr": "मेघालय", "aliases": ["meghalaya", "मेघालय"]},
    {"canonical": "Mizoram", "hi": "मिजोरम", "mr": "मिझोराम", "aliases": ["mizoram", "मिजोरम", "मिझोराम"]},
    {"canonical": "Nagaland", "hi": "नागालैंड", "mr": "नागालँड", "aliases": ["nagaland", "नागालैंड", "नागालँड"]},
    {"canonical": "Odisha", "hi": "ओडिशा", "mr": "ओडिशा", "aliases": ["odisha", "orissa", "ओडिशा", "उड़ीसा"]},
    {"canonical": "Punjab", "hi": "पंजाब", "mr": "पंजाब", "aliases": ["punjab", "पंजाब"]},
    {"canonical": "Rajasthan", "hi": "राजस्थान", "mr": "राजस्थान", "aliases": ["rajasthan", "राजस्थान"]},
    {"canonical": "Sikkim", "hi": "सिक्किम", "mr": "सिक्कीम", "aliases": ["sikkim", "सिक्किम", "सिक्कीम"]},
    {"canonical": "Tamil Nadu", "hi": "तमिलनाडु", "mr": "तामिळनाडू", "aliases": ["tamil nadu", "tamilnadu", "तमिलनाडु", "तामिळनाडू"]},
    {"canonical": "Telangana", "hi": "तेलंगाना", "mr": "तेलंगणा", "aliases": ["telangana", "तेलंगाना", "तेलंगणा"]},
    {"canonical": "Tripura", "hi": "त्रिपुरा", "mr": "त्रिपुरा", "aliases": ["tripura", "त्रिपुरा"]},
    {"canonical": "Uttar Pradesh", "hi": "उत्तर प्रदेश", "mr": "उत्तर प्रदेश", "aliases": ["uttar pradesh", "up", "उत्तर प्रदेश", "यूपी"]},
    {"canonical": "Uttarakhand", "hi": "उत्तराखंड", "mr": "उत्तराखंड", "aliases": ["uttarakhand", "उत्तराखंड"]},
    {"canonical": "West Bengal", "hi": "पश्चिम बंगाल", "mr": "पश्चिम बंगाल", "aliases": ["west bengal", "bengal", "पश्चिम बंगाल"]},
    # 8 Union Territories
    {"canonical": "Andaman and Nicobar Islands", "hi": "अंडमान और निकोबार", "mr": "अंदमान आणि निकोबार", "aliases": ["andaman", "nicobar", "andaman and nicobar", "अंडमान", "अंदमान"]},
    {"canonical": "Chandigarh", "hi": "चंडीगढ़", "mr": "चंदीगड", "aliases": ["chandigarh", "चंडीगढ़", "चंदीगड"]},
    {"canonical": "Dadra and Nagar Haveli and Daman and Diu", "hi": "दादरा और नगर हवेली और दमन और दीव", "mr": "दादरा आणि नगर हवेली आणि दमण आणि दीव", "aliases": ["dadra", "nagar haveli", "daman", "diu", "दमन", "दादरा"]},
    {"canonical": "Delhi", "hi": "दिल्ली", "mr": "दिल्ली", "aliases": ["delhi", "new delhi", "ncr", "दिल्ली", "नई दिल्ली", "नवी दिल्ली"]},
    {"canonical": "Jammu and Kashmir", "hi": "जम्मू और कश्मीर", "mr": "जम्मू आणि काश्मीर", "aliases": ["jammu", "kashmir", "jammu and kashmir", "जम्मू", "कश्मीर", "काश्मीर"]},
    {"canonical": "Ladakh", "hi": "लद्दाख", "mr": "लडाख", "aliases": ["ladakh", "leh", "लद्दाख", "लडाख"]},
    {"canonical": "Lakshadweep", "hi": "लक्षद्वीप", "mr": "लक्षद्वीप", "aliases": ["lakshadweep", "लक्षद्वीप"]},
    {"canonical": "Puducherry", "hi": "पुडुचेरी", "mr": "पुद्दुचेरी", "aliases": ["puducherry", "pondicherry", "पुडुचेरी", "पांडिचेरी", "पुद्दुचेरी"]},
]

CITY_TO_STATE: Dict[str, Tuple[str, str]] = {
    "mumbai": ("Mumbai", "Maharashtra"),
    "मुंबई": ("Mumbai", "Maharashtra"),
    "pune": ("Pune", "Maharashtra"),
    "पुणे": ("Pune", "Maharashtra"),
    "nagpur": ("Nagpur", "Maharashtra"),
    "नागपूर": ("Nagpur", "Maharashtra"),
    "नागपुर": ("Nagpur", "Maharashtra"),
    "nashik": ("Nashik", "Maharashtra"),
    "नाशिक": ("Nashik", "Maharashtra"),
    "thane": ("Thane", "Maharashtra"),
    "ठाणे": ("Thane", "Maharashtra"),
    "aurangabad": ("Chhatrapati Sambhajinagar", "Maharashtra"),
    "bengaluru": ("Bengaluru", "Karnataka"),
    "bangalore": ("Bengaluru", "Karnataka"),
    "बेंगलुरु": ("Bengaluru", "Karnataka"),
    "mysuru": ("Mysuru", "Karnataka"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "हैदराबाद": ("Hyderabad", "Telangana"),
    "chennai": ("Chennai", "Tamil Nadu"),
    "चेन्नई": ("Chennai", "Tamil Nadu"),
    "coimbatore": ("Coimbatore", "Tamil Nadu"),
    "ahmedabad": ("Ahmedabad", "Gujarat"),
    "अहमदाबाद": ("Ahmedabad", "Gujarat"),
    "surat": ("Surat", "Gujarat"),
    "jaipur": ("Jaipur", "Rajasthan"),
    "जयपुर": ("Jaipur", "Rajasthan"),
    "lucknow": ("Lucknow", "Uttar Pradesh"),
    "लखनऊ": ("Lucknow", "Uttar Pradesh"),
    "noida": ("Noida", "Uttar Pradesh"),
    "kanpur": ("Kanpur", "Uttar Pradesh"),
    "varanasi": ("Varanasi", "Uttar Pradesh"),
    "patna": ("Patna", "Bihar"),
    "पटना": ("Patna", "Bihar"),
    "bhopal": ("Bhopal", "Madhya Pradesh"),
    "indore": ("Indore", "Madhya Pradesh"),
    "kolkata": ("Kolkata", "West Bengal"),
    "कोलकाता": ("Kolkata", "West Bengal"),
    "kochi": ("Kochi", "Kerala"),
    "thiruvananthapuram": ("Thiruvananthapuram", "Kerala"),
    "bhubaneswar": ("Bhubaneswar", "Odisha"),
    "guwahati": ("Guwahati", "Assam"),
    "ranchi": ("Ranchi", "Jharkhand"),
    "raipur": ("Raipur", "Chhattisgarh"),
    "dehradun": ("Dehradun", "Uttarakhand"),
    "shimla": ("Shimla", "Himachal Pradesh"),
    "panaji": ("Panaji", "Goa"),
    "new delhi": ("New Delhi", "Delhi"),
    "delhi": ("Delhi", "Delhi"),
    "दिल्ली": ("Delhi", "Delhi"),
}

_BOOKING_INTENT_PATTERNS = [
    r"\bbook\b",
    r"\bappointment\b",
    r"\bschedule\b",
    r"\bslot\b",
    r"\bhospital\b",
    r"\bdoctor\b.*\b(meet|see|visit|book|consult|find)\b",
    r"बुक",
    r"अपॉइंटमेंट",
    r"डॉक्टर.*(मिलना|दाखवायच|भेटायच|बुक)",
    r"डॉक्टरांची",
    r"अस्पताल",
    r"हॉस्पिटल",
    r"रुग्णालय",
    r"hospital.*book",
    r"appointment.*kar",
]

_YES_TOKENS = {
    "yes", "yeah", "yep", "sure", "confirm", "confirmed", "book", "book it", "ok", "okay", "go ahead",
    "हो", "होय", "बुक करा", "हो बुक करा", "नक्की", "पुढे जा",
    "हाँ", "हां", "हा", "जी", "जी हाँ", "ठीक है", "बुक कर दीजिए", "कन्फर्म", "पक्का",
    "haan", "ha", "ho", "hoy", "thik hai", "book karo", "book kar do", "confirm karo",
}

_NO_TOKENS = {
    "no", "nope", "nah", "cancel", "stop", "don't", "do not", "reject", "change", "wait",
    "नाही", "नको", "रद्द करा", "थांबा", "बदला",
    "नहीं", "नही", "मत करो", "रद्द", "कैंसल", "रुको", "बदलो",
    "nahi", "na", "nako", "mat karo", "cancel karo",
}

_ORDINALS: List[Tuple[int, List[str]]] = [
    (0, ["first", "1st", "one", "pahila", "pahili", "pahile", "पहिला", "पहिलं", "पहिली", "पहला", "पहले", "पहली", "एक"]),
    (1, ["second", "2nd", "two", "dusra", "dusri", "dusre", "दुसरा", "दुसरं", "दुसरी", "दूसरा", "दूसरी", "दूसरे", "दो", "दोन"]),
    (2, ["third", "3rd", "three", "tisra", "tisri", "tisre", "तिसरा", "तिसरं", "तिसरी", "तीसरा", "तीसरी", "तीन"]),
    (3, ["fourth", "4th", "four", "chautha", "चौथा", "चौथं", "चार"]),
    (4, ["fifth", "5th", "five", "पाचवा", "पांचवा", "पाच", "पांच"]),
]

_DEVA_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_SPOKEN_NUM_WORDS: Dict[str, str] = {
    "zero": "0", "oh": "0", "शून्य": "0", "सिफर": "0", "shunya": "0",
    "one": "1", "एक": "1", "ek": "1",
    "two": "2", "दो": "2", "दोन": "2", "do": "2", "don": "2",
    "three": "3", "तीन": "3", "teen": "3",
    "four": "4", "चार": "4", "char": "4",
    "five": "5", "पांच": "5", "पाच": "5", "paanch": "5", "pach": "5",
    "six": "6", "छह": "6", "सहा": "6", "chhah": "6", "saha": "6",
    "seven": "7", "सात": "7", "saat": "7",
    "eight": "8", "आठ": "8", "aath": "8",
    "nine": "9", "नौ": "9", "नऊ": "9", "nau": "9",
}

_WEEKDAYS = {
    "monday": 0, "mon": 0, "सोमवार": 0, "somvar": 0, "somwar": 0,
    "tuesday": 1, "tue": 1, "मंगळवार": 1, "मंगलवार": 1, "mangalwar": 1, "mangalvar": 1,
    "wednesday": 2, "wed": 2, "बुधवार": 2, "budhwar": 2, "budhvar": 2,
    "thursday": 3, "thu": 3, "गुरुवार": 3, "guruwar": 3, "guruvar": 3,
    "friday": 4, "fri": 4, "शुक्रवार": 4, "shukrawar": 4, "shukravar": 4,
    "saturday": 5, "sat": 5, "शनिवार": 5, "shaniwar": 5, "shanivar": 5,
    "sunday": 6, "sun": 6, "रविवार": 6, "raviwar": 6, "ravivar": 6,
}

_MONTHS = {
    "jan": 1, "january": 1, "जानेवारी": 1, "जनवरी": 1,
    "feb": 2, "february": 2, "फेब्रुवारी": 2, "फरवरी": 2,
    "mar": 3, "march": 3, "मार्च": 3,
    "apr": 4, "april": 4, "एप्रिल": 4, "अप्रैल": 4,
    "may": 5, "मे": 5, "मई": 5,
    "jun": 6, "june": 6, "जून": 6,
    "jul": 7, "july": 7, "जुलै": 7, "जुलाई": 7,
    "aug": 8, "august": 8, "ऑगस्ट": 8, "अगस्त": 8,
    "sep": 9, "sept": 9, "september": 9, "सप्टेंबर": 9, "सितंबर": 9,
    "oct": 10, "october": 10, "ऑक्टोबर": 10, "अक्टूबर": 10,
    "nov": 11, "november": 11, "नोव्हेंबर": 11, "नवंबर": 11,
    "dec": 12, "december": 12, "डिसेंबर": 12, "दिसंबर": 12,
}


def detect_booking_intent(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low:
        return False
    return any(re.search(pat, low, re.IGNORECASE) for pat in _BOOKING_INTENT_PATTERNS)


def parse_state_and_city(text: str) -> Tuple[Optional[str], Optional[str]]:
    clean = (text or "").strip().lower()
    if not clean:
        return None, None

    if any(
        re.search(rf"(?<!\w){re.escape(tok)}(?!\w)", clean)
        for tok in ["all", "show all", "any hospital", "all hospitals", "सर्व", "सगळे", "सभी", "सब"]
    ):
        return "__ALL__", None

    matched_city: Optional[str] = None
    matched_state: Optional[str] = None

    # Check city aliases first so Pune / Mumbai also resolves Maharashtra cleanly
    for city_alias, (city_canonical, state_canonical) in sorted(
        CITY_TO_STATE.items(), key=lambda kv: -len(kv[0])
    ):
        if re.search(rf"(?<!\w){re.escape(city_alias)}(?!\w)", clean):
            matched_city = city_canonical
            matched_state = state_canonical
            break

    # Explicit state mention overrides city-inferred state if explicitly stated
    for st in INDIAN_STATES_AND_UTS:
        for alias in sorted(st["aliases"], key=lambda a: -len(a)):
            if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", clean):
                matched_state = st["canonical"]
                return matched_state, matched_city

    return matched_state, matched_city


def parse_navigation_command(text: str) -> Optional[str]:
    low = (text or "").strip().lower()
    if not low:
        return None
    if any(k in low for k in ["cancel booking", "cancel appointment", "रद्द करा", "कॅन्सल", "रद्द कर", "stop booking"]):
        return "cancel"
    if any(k in low for k in ["change hospital", "दुसरे रुग्णालय", "हॉस्पिटल बदला", "अस्पताल बदलो"]):
        return "change_hospital"
    if any(k in low for k in ["change department", "विभाग बदला", "डिपार्टमेंट बदलो"]):
        return "change_department"
    if any(k in low for k in ["change doctor", "डॉक्टर बदला", "डॉक्टर बदलो", "other doctor", "another doctor", "वेगळा डॉक्टर", "अन्य डॉक्टर"]):
        return "change_doctor"
    if any(k in low for k in ["change date", "change slot", "change time", "वेळ बदला", "तारीख बदला", "समय बदलो", "तारीख बदलो"]):
        return "change_slot"
    if any(k in low for k in ["next", "more", "show more", "पुढचे", "अजून", "अगला", "और दिखाओ", "आगे"]):
        return "next"
    if any(k in low for k in ["repeat", "again", "पुन्हा सांगा", "परत सांगा", "फिर से", "दोबारा"]):
        return "repeat"
    return None


def parse_ordinal_choice(text: str, option_count: int) -> Optional[int]:
    normalized = (text or "").translate(_DEVA_DIGITS).strip().lower()
    if not normalized or option_count <= 0:
        return None

    m = re.search(r"\b([1-9])\b", normalized)
    if m:
        idx = int(m.group(1)) - 1
        if 0 <= idx < option_count:
            return idx

    for idx, tokens in _ORDINALS:
        if idx >= option_count:
            continue
        for tok in tokens:
            if re.search(rf"(?<!\w){re.escape(tok)}(?!\w)", normalized):
                return idx
    return None


def match_option_by_name(text: str, options: List[Dict[str, Any]], keys: Tuple[str, ...]) -> Optional[int]:
    low = (text or "").strip().lower()
    if not low or not options:
        return None

    ordinal = parse_ordinal_choice(text, len(options))
    if ordinal is not None:
        return ordinal

    tokens = {t for t in re.split(r"[\s,./()-]+", low) if len(t) >= 3}
    best_idx = None
    best_score = 0
    for i, opt in enumerate(options):
        haystack = " ".join(str(opt.get(k) or "") for k in keys).lower()
        if not haystack:
            continue
        if haystack.strip() in low or low in haystack:
            return i
        overlap = sum(1 for tok in tokens if tok in haystack)
        if overlap > best_score:
            best_score = overlap
            best_idx = i
    return best_idx if best_score > 0 else None


def parse_date_and_time_preference(
    text: str,
    tz_name: str = "Asia/Kolkata",
) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """
    Returns (iso_date, time_bucket, exact_hhmm, error_reason) using hospital timezone.
    time_bucket in {'morning', 'afternoon', 'evening', None}
    """
    clean = (text or "").translate(_DEVA_DIGITS).strip().lower()
    tz = resolve_timezone(tz_name)
    today = datetime.now(tz).date()

    # Time-of-day bucket
    bucket: Optional[str] = None
    if any(w in clean for w in ["morning", "सकाळ", "सकाळी", "सुबह", "subah", "sakali"]):
        bucket = "morning"
    elif any(w in clean for w in ["afternoon", "दुपार", "दुपारी", "दोपहर", "dopahar", "dupari"]):
        bucket = "afternoon"
    elif any(w in clean for w in ["evening", "night", "संध्याकाळ", "संध्याकाळी", "शाम", "रात्री", "sandhyakali", "shaam"]):
        bucket = "evening"

    # Explicit HH:MM or H am/pm
    exact_hhmm: Optional[str] = None
    tm = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", clean)
    if tm:
        hr = int(tm.group(1))
        mn = int(tm.group(2) or 0)
        ampm = tm.group(3)
        # Ensure we didn't grab a day-of-month near month name or 10-digit number
        if 0 <= mn < 60 and (ampm or ":" in tm.group(0) or (bucket and 1 <= hr <= 12)):
            if ampm == "pm" and hr < 12:
                hr += 12
            elif ampm == "am" and hr == 12:
                hr = 0
            elif not ampm and bucket == "evening" and 1 <= hr <= 9:
                hr += 12
            elif not ampm and bucket == "afternoon" and 1 <= hr <= 6:
                hr += 12
            if 0 <= hr <= 23:
                exact_hhmm = f"{hr:02d}:{mn:02d}"

    target_date: Optional[date] = None
    err: Optional[str] = None

    # 1. Explicit ISO YYYY-MM-DD
    iso_m = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", clean)
    if iso_m:
        try:
            target_date = date(int(iso_m.group(1)), int(iso_m.group(2)), int(iso_m.group(3)))
        except ValueError:
            err = "invalid_date"

    # 2. Explicit DD/MM/YYYY or DD-MM-YYYY
    if not target_date and not err:
        dmy = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](20\d{2}))?\b", clean)
        if dmy:
            d_val, m_val = int(dmy.group(1)), int(dmy.group(2))
            y_val = int(dmy.group(3)) if dmy.group(3) else today.year
            try:
                cand = date(y_val, m_val, d_val)
                if not dmy.group(3) and cand < today:
                    cand = date(y_val + 1, m_val, d_val)
                target_date = cand
            except ValueError:
                err = "invalid_date"

    # 3. Month-name date e.g. "30 november" / "1 dec"
    if not target_date and not err:
        for m_tok, m_num in _MONTHS.items():
            mm = re.search(rf"\b(\d{{1,2}})\s+{re.escape(m_tok)}\b|\b{re.escape(m_tok)}\s+(\d{{1,2}})\b", clean)
            if mm:
                day_num = int(mm.group(1) or mm.group(2))
                try:
                    cand = date(today.year, m_num, day_num)
                    if cand < today - timedelta(days=1):
                        cand = date(today.year + 1, m_num, day_num)
                    target_date = cand
                except ValueError:
                    err = "invalid_date"
                break

    # 4. Relative words
    if not target_date and not err:
        if any(w in clean for w in ["day after tomorrow", "परवा", "परसों", "parwa", "parson"]):
            target_date = today + timedelta(days=2)
        elif any(w in clean for w in ["tomorrow", "उद्या", "कल", "udya", "kal"]):
            target_date = today + timedelta(days=1)
        elif any(w in clean for w in ["today", "आज", "aaj"]):
            target_date = today
        elif any(w in clean for w in ["yesterday", "काल"]):
            # Note: "काल" in Marathi means yesterday; "कल" in Hindi can mean tomorrow or yesterday
            if "काल" in clean:
                err = "past_date"

    # 5. Weekdays ("next monday", "पुढच्या सोमवारी")
    if not target_date and not err:
        for w_tok, w_idx in _WEEKDAYS.items():
            if re.search(rf"(?<!\w){re.escape(w_tok)}(?!\w)", clean):
                delta = (w_idx - today.weekday()) % 7
                if delta == 0 or any(nxt in clean for nxt in ["next", "पुढच्या", "अगले", "pudchya", "agle"]):
                    if delta == 0:
                        delta = 7
                target_date = today + timedelta(days=delta)
                break

    if target_date and target_date < today:
        err = "past_date"
        target_date = None

    return (target_date.isoformat() if target_date else None), bucket, exact_hhmm, err


def extract_phone_digits(text: str) -> Optional[str]:
    clean = (text or "").translate(_DEVA_DIGITS)
    for word, digit in _SPOKEN_NUM_WORDS.items():
        clean = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", digit, clean, flags=re.IGNORECASE)
    digits = re.sub(r"\D", "", clean)
    if len(digits) >= 10:
        if digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        elif digits.startswith("0") and len(digits) == 11:
            digits = digits[1:]
        if len(digits) == 10 and digits[0] in "6789":
            return digits
    return None


def parse_confirmation_decision(text: str) -> Optional[bool]:
    """
    Strict confirmation detector: returns True ONLY on unambiguous confirmation,
    False ONLY on explicit rejection/cancel/change, None if uncertain.
    """
    low = re.sub(r"[.!?,।]+", "", (text or "").strip().lower())
    if not low:
        return None
    if low in _NO_TOKENS or any(re.search(rf"(?<!\w){re.escape(tok)}(?!\w)", low) for tok in ["no", "nope", "cancel", "नाही", "नको", "नहीं", "रद्द", "change", "बदला", "बदलो"]):
        return False
    if low in _YES_TOKENS or any(re.search(rf"(?<!\w){re.escape(tok)}(?!\w)", low) for tok in ["yes", "confirm", "हो", "होय", "हाँ", "हां", "बुक करा", "बुक कर दीजिए"]):
        return True
    return None


def localize_state_name(canonical: str, lang: str) -> str:
    for item in INDIAN_STATES_AND_UTS:
        if item["canonical"].lower() == (canonical or "").lower():
            if lang == "hi":
                return item["hi"]
            if lang == "mr":
                return item["mr"]
            return item["canonical"]
    return canonical
