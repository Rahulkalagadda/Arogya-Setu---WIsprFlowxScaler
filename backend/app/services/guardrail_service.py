"""
Guardrail Service for SevaSetu Health Platform:
1. Medical Intent Firewall: Zero-token deterministic pre-filter for non-health queries.
2. Multilingual Emergency Detector: High-urgency danger-sign detector (EN, HI, MR, TE + Romanized)
   that bypasses normal chat and displays/speaks localized 108 ambulance guidance.
"""

import re
from typing import Dict, Any, Optional


class GuardrailService:
    # 1. Non-Health / Coding / Irrelevant query triggers
    NON_HEALTH_PATTERNS = [
        r'\b(write|create|generate|show)\s+(python|javascript|code|java|c\+\+|html|css|sql|script|program)\b',
        r'\b(code|algorithm|function|debug|compile|syntax)\b',
        r'\b(capital of|who is the president|who won|score of|ipl|cricket match|crypto|bitcoin|stock market)\b',
        r'\b(write an essay|write a poem|write a song|write a story)\b',
        r'\b(solve math|calculate integral|derivative of|solve equation)\b',
    ]

    # Health whitelist keywords to avoid false positives (e.g. "genetic code" or "medical code")
    HEALTH_ALLOWLIST = [
        "health", "doctor", "medicine", "symptom", "hospital", "fever", "pain",
        "sugar", "blood", "ayushman", "scheme", "allergy", "report", "diet",
        "bukhar", "dard", "dawai", "clinic", "108",
    ]

    # 2. Multilingual Emergency keywords triggering immediate hard-stop
    # Covers chest pain, difficulty breathing, heavy bleeding, convulsions/seizures, unconsciousness, stroke, poisoning
    EMERGENCY_PATTERNS = [
        # English
        r'\b(chest pain|heart attack|angina|chest tightness|crushing chest|severe chest)\b',
        r'\b(can\'?t breathe|cannot breathe|not able to breathe|choking|gasping|severe breathlessness|difficulty breathing|trouble breathing|shortness of breath)\b',
        r'\b(unconscious|passed out|unresponsive|fainted|coma|collapsed|not waking up)\b',
        r'\b(heavy bleeding|bleeding profusely|arterial bleed|severe hemorrhage|excessive bleeding|won\'?t stop bleeding)\b',
        r'\b(convulsion|convulsions|seizure|seizures|epileptic fit|fitting|having fits)\b',
        r'\b(stroke|facial droop|slurred speech|arm numbness|paralysis)\b',
        r'\b(snake bite|snakebite|poisoning|swallowed poison|consumed pesticide|rat poison)\b',
        r'\b(severe burn|third degree burn|electric shock)\b',
        r'\b(suicide|kill myself|end my life|self harm)\b',
        # Romanized Hindi / Hinglish / Marathish / Telugish
        r'\b(seene mein dard|chhati mein dard|chhati me dard|dil ka daura|chhatit dukh|chhati dukh)\b',
        r'\b(saans lene mein takleef|saans nahi aa|saans phool|shwas ghyayla tras|shwas gheta yet nahi|dam lagto)\b',
        r'\b(bahut khoon|tez khoon|khoon beh|zyada khoon|khup rakta|jast raktastrav|rakta thambat nahi)\b',
        r'\b(daure|mirgi|jhatke|aakdi|behosh|chakkar aakar gir|moorcha)\b',
        r'\b(chhati noppi|gunde noppi|oopiri aadakapovadam|swasa teesukovadam|raktham ekkuva|raktasravam|fits vach)\b',
        # Hindi (Devanagari)
        r'(?:सीने|छाती)\s*(?:में|मे)\s*(?:तेज\s*)?(?:दर्द|जकड़न)',
        r'(?:सांस|साँस)\s*(?:लेने\s*में\s*(?:तकलीफ|दिक्कत|परेशानी)|फूल|नहीं\s*आ\s*रही|रुक)',
        r'(?:तेज|ज्यादा|बहुत|भारी|लगातार)\s*(?:खून|रक्तस्राव|खून\s*बह)',
        r'(?:खून\s*नहीं\s*रुक|खून\s*बह\s*रहा)',
        r'(?:दौरे|मिर्गी|झटके|बेहोश|सांप\s*ने\s*काटा|जहर\s*खा)',
        # Marathi (Devanagari)
        r'छातीत\s*(?:खूप\s*|तीव्र\s*)?(?:दुख|कळ|वेदना)',
        r'(?:श्वास\s*घ्यायला\s*(?:त्रास|अडचण)|श्वास\s*कळत|दम\s*लाग|श्वास\s*अडक)',
        r'(?:जास्त|खूप|तीव्र|मोठा)\s*(?:रक्तस्त्राव|रक्त\s*ये|रक्त\s*वाह)',
        r'(?:रक्तस्त्राव\s*थांबत\s*नाही|खूप\s*रक्त\s*जातंय)',
        r'(?:आकडी|झटके|फेफर|मिरगी|बेशुद्ध|सर्पदंश|विषबाधा)',
        # Telugu (Telugu script)
        r'ఛాతీ(?:లో)?\s*(?:తీవ్రమైన\s*)?నొప్పి',
        r'(?:శ్వాస\s*తీసుకోవడంలో\s*ఇబ్బంది|ఊపిరి\s*ఆడటం\s*లేదు|ఊపిరి\s*ఆడకపోవడం|శ్వాస\s*అందడం\s*లేదు)',
        r'(?:తీవ్రమైన\s*రక్తస్రావం|రక్తం\s*ఎక్కువగా\s*(?:రావడం|పోవడం|కారుతోంది)|రక్తస్రావం\s*ఆగడం\s*లేదు)',
        r'(?:మూర్ఛ|ఫిట్స్|స్పృహ\s*తప్పి|పాము\s*కాటు|విషం)',
    ]

    LOCALIZED_VOICE_SOS = {
        "hi": "यह गंभीर आपातकालीन संकेत है, तुरंत बातचीत रोकें और मदद लें। अभी 108 पर कॉल करके एम्बुलेंस बुलाएं और मरीज को तुरंत नजदीकी अस्पताल ले जाएं।",
        "mr": "ही गंभीर आणीबाणीची लक्षणे आहेत, कृपया आत्ताच मदत घ्या। ताबडतोब 108 वर कॉल करून रुग्णवाहिका बोलवा आणि रुग्णाला जवळच्या रुग्णालयात न्या।",
        "te": "ఇది అత్యవసర పరిస్థితి, దయచేసి వెంటనే సహాయం తీసుకోండి. తక్షణమే 108 కి కాల్ చేసి అంబులెన్స్ పిలవండి మరియు దగ్గరలోని ఆసుపత్రికి వెళ్ళండి.",
        "ta": "இது அவசர நிலை, உடனே உதவி பெறுங்கள். உடனடியாக 108 அழைத்து ஆம்புலன்ஸ் வரவழைத்து அருகிலுள்ள மருத்துவமனைக்குச் செல்லுங்கள்.",
        "bn": "এটি জরুরি অবস্থা, এখনই সাহায্য নিন। অবিলম্বে 108 নম্বরে কল করে অ্যাম্বুলেন্স ডাকুন এবং নিকটস্থ হাসপাতালে যান।",
        "gu": "આ કટોકટીની સ્થિતિ છે, કૃપા કરીને તરત જ મદદ લો. તાત્કાલिक 108 પર કૉલ કરીને એમ્બ્યુલન્સ બોલાવો અને નજીકની હોસ્પિટલે જાઓ.",
        "kn": "ಇದು ತುರ್ತು ಪರಿಸ್ಥಿತಿ, ದಯವಿಟ್ಟು ತಕ್ಷಣ ಸಹಾಯ ಪಡೆಯಿರಿ. ಕೂಡಲೇ 108 ಗೆ ಕರೆ ಮಾಡಿ ಆಂಬ್ಯುಲೆನ್ಸ್ ಕರೆಸಿ ಹತ್ತಿರದ ಆಸ್ಪತ್ರೆಗೆ ಹೋಗಿ.",
        "ml": "ഇത് അടിയന്തര സാഹചര്യമാണ്, ഉടൻ സഹായം തേടുക. ഉടനെ 108 വിളಿಸಿ ആംബുലൻസ് വരുത്തി അടുത്തുള്ള ആശുപത്രിയിൽ പോവുക.",
        "pa": "ਇਹ ਗੰਭੀਰ ਐਮਰਜੈਂਸੀ ਹੈ, ਤੁਰੰਤ ਮਦਦ ਲਓ। ਹੁਣੇ 108 ਤੇ ਕਾਲ ਕਰਕੇ ਐਂਬੂਲੈਂਸ ਬੁਲਾਓ ਅਤੇ ਨਜ਼ਦੀਕੀ ਹਸਪਤਾਲ ਜਾਓ।",
        "or": "ଏହା ଜରୁରୀକାଳୀନ ଅବସ୍ଥା, ଦୟାକରି ତୁରନ୍ତ ସାହାଯ୍ୟ ନିଅନ୍ତୁ। ଏବେই 108 କୁ କଲ୍ କରି ଆମ୍ବୁଲାନ୍ସ ଡାକନ୍ତୁ।",
        "ur": "یہ ہنگامی صورتحال ہے، فوراً مدد لیں۔ ابھی 108 پر کال کر کے ایمبولینس بلائیں اور قریبی اسپتال جائیں۔",
        "as": "এইটো জৰুৰীকালীন অৱস্থা, অনুগ্ৰহ কৰি এতিয়াই সহায় লওক। এতিয়াই 108 নম্বৰত কল কৰি এম্বুলেন্স মাতক।",
        "en": "This sounds like a medical emergency, please stop and get help now. Call 108 immediately for an ambulance and go to the nearest hospital.",
    }

    @staticmethod
    def check_intent(query: str) -> Dict[str, Any]:
        """
        Runs Tier-0 pre-filter in ~10-15ms.
        Returns:
            {"is_health": bool, "rejection_message": Optional[str]}
        """
        clean = query.lower().strip()

        for pattern in GuardrailService.NON_HEALTH_PATTERNS:
            if re.search(pattern, clean):
                if not any(hw in clean for hw in GuardrailService.HEALTH_ALLOWLIST):
                    return {
                        "is_health": False,
                        "category": "OUT_OF_DOMAIN",
                        "rejection_message": (
                            "**SevaSetu Medical Intent Firewall**\n\n"
                            "I am specialized exclusively for **health, clinical wellness, government schemes, and medical emergency access** for Bharat.\n\n"
                            "I cannot help with computer programming, general trivia, or non-healthcare tasks. "
                            "Please ask me about your symptoms, lab reports, government healthcare benefits (PM-JAY/MJPJAY), or finding a doctor."
                        ),
                    }

        return {"is_health": True, "category": "HEALTH_QUERY", "rejection_message": None}

    @staticmethod
    def get_localized_emergency_response(
        lang_code: str = "en",
        is_voice_mode: bool = False,
        candidate_facility: Optional[Dict[str, Any]] = None,
    ) -> str:
        base = (lang_code or "en").lower().split("-")[0]
        lang_map = {
            "english": "en", "hindi": "hi", "marathi": "mr", "telugu": "te",
            "tamil": "ta", "bengali": "bn", "gujarati": "gu", "kannada": "kn",
            "malayalam": "ml", "punjabi": "pa", "odia": "or", "urdu": "ur",
            "assamese": "as", "hinglish": "hi",
        }
        code = lang_map.get(base, base)

        if is_voice_mode:
            return GuardrailService.LOCALIZED_VOICE_SOS.get(code, GuardrailService.LOCALIZED_VOICE_SOS["en"])

        voice_headline = GuardrailService.LOCALIZED_VOICE_SOS.get(code, GuardrailService.LOCALIZED_VOICE_SOS["en"])
        if candidate_facility:
            loc_label = f" in {candidate_facility['district']}" if candidate_facility.get("district") else ""
            facility_text = (
                f"• **Nearest Verified Emergency Facility{loc_label}:** **{candidate_facility['name']}**\n"
                f"  - Address: {candidate_facility.get('address') or candidate_facility.get('district', '')}\n"
                f"  - Emergency / Contact: **{candidate_facility.get('contact', '108')}**\n"
            )
        else:
            facility_text = (
                "• **Immediate Emergency Routing:** Dialing 108 connects you with your local Emergency Dispatcher for immediate ambulance and trauma triage.\n"
            )

        return (
            f"**CRITICAL MEDICAL EMERGENCY DETECTED**\n\n"
            f"{voice_headline}\n\n"
            "**Immediate Direct Action:**\n"
            "• **Call 108** immediately for Emergency Ambulance dispatch (Toll-Free, 24x7).\n"
            "• **Call 104** for the State Medical Helpline.\n"
            f"{facility_text}\n"
            "*Keep calm, sit in a comfortable position, and stay on the line with 108.*"
        )

    @staticmethod
    def check_emergency(query: str, local_facility: Optional[str] = None, lang_code: str = "en") -> Dict[str, Any]:
        """
        Detects life-threatening emergencies across English, Hindi, Marathi, Telugu & Romanized variants.
        """
        clean = query.lower().strip()

        for pattern in GuardrailService.EMERGENCY_PATTERNS:
            if re.search(pattern, clean, re.I):
                facility_line = (
                    f"4. **Nearest Emergency Facility:** **{local_facility}**\n\n"
                    if local_facility
                    else "4. **Nearest Emergency Facility:** Dialing 108 coordinates directly with the nearest local Government Trauma Care & District Hospital.\n\n"
                )
                return {
                    "is_emergency": True,
                    "severity": "CRITICAL_SOS",
                    "override_response": GuardrailService.get_localized_emergency_response(lang_code, is_voice_mode=False),
                    "voice_override_response": GuardrailService.get_localized_emergency_response(lang_code, is_voice_mode=True),
                    "actions": ["CALL_108", "CALL_104", "OPEN_OFFLINE_FIRST_AID", "LOCATE_TRAUMA_CENTER"],
                }

        return {"is_emergency": False, "severity": "NORMAL", "override_response": None, "actions": []}
