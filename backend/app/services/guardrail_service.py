"""
Guardrail Service for SevaSetu Awaaz:
1. Health Communication Scope Filter: Keeps conversations focused on health concerns.
2. Multilingual Emergency Detector: High-urgency danger-sign detector (EN, HI, MR + code-switched)
   that interrupts routine clarification and returns localized 112 / 108 emergency guidance.
"""

import re
from typing import Dict, Any, Optional, List


class GuardrailService:
    # 1. Non-Health / Coding / Irrelevant query triggers
    NON_HEALTH_PATTERNS = [
        r'\b(write|create|generate|show)\s+(python|javascript|code|java|c\+\+|html|css|sql|script|program)\b',
        r'\b(code|algorithm|function|debug|compile|syntax)\b',
        r'\b(capital of|who is the president|who won|score of|ipl|cricket match|crypto|bitcoin|stock market)\b',
        r'\b(write an essay|write a poem|write a song|write a story)\b',
        r'\b(solve math|calculate integral|derivative of|solve equation)\b',
    ]

    HEALTH_ALLOWLIST = [
        "health", "medicine", "symptom", "fever", "pain", "sugar", "blood",
        "allergy", "bukhar", "dard", "dawai", "taap", "108", "112", "cough",
        "breathing", "bleeding", "vomit", "dizzy", "headache",
    ]

    # 2. Multilingual Emergency patterns (tagged by clinical danger sign for clear UI context)
    EMERGENCY_RULES: List[tuple] = [
        # Chest pain / cardiac distress
        ("chest_pain", r'\b(chest pain|heart attack|angina|chest tightness|crushing chest|severe chest|pressure in chest)\b'),
        ("chest_pain", r'\b(seene mein dard|chhati mein dard|chhati me dard|dil ka daura|chhatit dukh|chhati dukh)\b'),
        ("chest_pain", r'(?:सीने|छाती)\s*(?:में|मे)\s*(?:तेज\s*)?(?:दर्द|जकड़न|दबाव)'),
        ("chest_pain", r'छातीत\s*(?:खूप\s*|तीव्र\s*)?(?:दुख|कळ|वेदना|जडपणा)'),

        # Difficulty breathing
        ("difficulty_breathing", r'\b(can\'?t breathe|cannot breathe|not able to breathe|choking|gasping|severe breathlessness|difficulty breathing|trouble breathing|shortness of breath|struggling to breathe)\b'),
        ("difficulty_breathing", r'\b(saans lene mein takleef|saans nahi aa|saans phool|shwas ghyayla tras|shwas gheta yet nahi|dam lagto)\b'),
        ("difficulty_breathing", r'(?:सांस|साँस)\s*(?:लेने\s*में\s*(?:तकलीफ|दिक्कत|परेशानी)|फूल|नहीं\s*आ\s*रही|रुक|अटक)'),
        ("difficulty_breathing", r'(?:श्वास\s*घ्यायला\s*(?:त्रास|अडचण)|श्वास\s*कळत|दम\s*लाग|श्वास\s*अडक|श्वास\s*घेता\s*येत\s*नाही)'),

        # Convulsions / seizures
        ("convulsions", r'\b(convulsion|convulsions|seizure|seizures|epileptic fit|fitting|having fits)\b'),
        ("convulsions", r'\b(daure|mirgi|jhatke|aakdi)\b'),
        ("convulsions", r'(?:दौरे|मिर्गी|झटके)'),
        ("convulsions", r'(?:आकडी|झटके|फेफर|मिरगी|फिट्स)'),

        # Heavy bleeding
        ("heavy_bleeding", r'\b(heavy bleeding|bleeding profusely|arterial bleed|severe hemorrhage|excessive bleeding|won\'?t stop bleeding|lot of blood)\b'),
        ("heavy_bleeding", r'\b(bahut khoon|tez khoon|khoon beh|zyada khoon|khup rakta|jast raktastrav|rakta thambat nahi)\b'),
        ("heavy_bleeding", r'(?:तेज|ज्यादा|बहुत|भारी|लगातार)\s*(?:खून|रक्तस्राव|खून\s*बह)'),
        ("heavy_bleeding", r'(?:खून\s*नहीं\s*रुक|खून\s*बह\s*रहा)'),
        ("heavy_bleeding", r'(?:जास्त|खूप|तीव्र|मोठा)\s*(?:रक्तस्त्राव|रक्त\s*ये|रक्त\s*वाह)'),
        ("heavy_bleeding", r'(?:रक्तस्त्राव\s*थांबत\s*नाही|खूप\s*रक्त\s*जातंय)'),

        # Unconsciousness / stroke / poisoning / severe burns / self-harm
        ("unconsciousness", r'\b(unconscious|passed out|unresponsive|fainted|coma|collapsed|not waking up)\b'),
        ("unconsciousness", r'\b(behosh|chakkar aakar gir|moorcha|beshuddha|shuddha nahi)\b'),
        ("unconsciousness", r'(?:बेहोश|बेशुद्ध|शुद्धीवर\s*नाही|होश\s*में\s*नहीं)'),
        ("stroke_signs", r'\b(stroke|facial droop|slurred speech|sudden numbness|paralysis|one side weak)\b'),
        ("poisoning_or_bite", r'\b(snake bite|snakebite|poisoning|swallowed poison|consumed pesticide|rat poison)\b'),
        ("poisoning_or_bite", r'(?:सांप\s*ने\s*काटा|जहर\s*खा|सर्पदंश|विषबाधा)'),
        ("severe_burn", r'\b(severe burn|third degree burn|electric shock)\b'),
        ("self_harm", r'\b(suicide|kill myself|end my life|self harm)\b'),
    ]

    EMERGENCY_PATTERNS = [pattern for _, pattern in EMERGENCY_RULES]

    SIGN_LABELS: Dict[str, Dict[str, str]] = {
        "chest_pain": {"en": "Chest pain or pressure", "hi": "सीने में दर्द या दबाव", "mr": "छातीत दुखणे किंवा दबाव"},
        "difficulty_breathing": {"en": "Difficulty breathing", "hi": "सांस लेने में तकलीफ", "mr": "श्वास घेण्यास त्रास"},
        "convulsions": {"en": "Convulsions or fits", "hi": "दौरे या झटके", "mr": "आकडी किंवा झटके"},
        "heavy_bleeding": {"en": "Heavy bleeding", "hi": "तेज या लगातार रक्तस्राव", "mr": "जास्त किंवा न थांबणारा रक्तस्त्राव"},
        "unconsciousness": {"en": "Unconsciousness or unresponsiveness", "hi": "बेहोशी या होश न रहना", "mr": "बेशुद्ध पडणे किंवा प्रतिसाद न देणे"},
        "stroke_signs": {"en": "Sudden weakness or slurred speech", "hi": "अचानक कमजोरी या बोलने में दिक्कत", "mr": "अचानक अशक्तपणा किंवा बोलण्यात अडचण"},
        "poisoning_or_bite": {"en": "Poisoning or snakebite", "hi": "जहर या सांप का काटना", "mr": "विषबाधा किंवा सर्पदंश"},
        "severe_burn": {"en": "Severe burn or electric shock", "hi": "गंभीर जलना या बिजली का झटका", "mr": "गंभीर भाजणे किंवा विजेचा धक्का"},
        "self_harm": {"en": "Immediate personal safety crisis", "hi": "तत्काल व्यक्तिगत सुरक्षा संकट", "mr": "तातडीची वैयक्तिक सुरक्षितता मदत"},
    }

    LOCALIZED_VOICE_SOS = {
        "hi": "यह गंभीर आपातकालीन संकेत हो सकता है। कृपया अभी बातचीत रोकें और तुरंत मदद लें। भारत में आपातकालीन सहायता के लिए 112 या एम्बुलेंस के लिए 108 पर तुरंत कॉल करें।",
        "mr": "ही गंभीर आणीबाणीची लक्षणे असू शकतात. कृपया आत्ताच संभाषण थांबवा आणि ताबडतोब मदत घ्या. भारतात आपत्कालीन मदतीसाठी 112 वर किंवा रुग्णवाहिकेसाठी 108 वर त्वरित कॉल करा.",
        "en": "This may be a medical emergency. Please stop and get urgent help right away. Call 112 for national emergency response or 108 for an ambulance immediately.",
    }

    @staticmethod
    def check_intent(query: str) -> Dict[str, Any]:
        """Runs deterministic pre-filter for clearly non-health requests."""
        clean = (query or "").lower().strip()
        for pattern in GuardrailService.NON_HEALTH_PATTERNS:
            if re.search(pattern, clean):
                if not any(hw in clean for hw in GuardrailService.HEALTH_ALLOWLIST):
                    return {
                        "is_health": False,
                        "category": "OUT_OF_DOMAIN",
                        "rejection_message": (
                            "SevaSetu Awaaz helps you describe health concerns, symptoms, and questions clearly in your own language. "
                            "Please tell me about the health concern you or your family member are experiencing."
                        ),
                    }
        return {"is_health": True, "category": "HEALTH_QUERY", "rejection_message": None}

    @staticmethod
    def _normalize_lang(lang_code: str) -> str:
        base = (lang_code or "en").lower().split("-")[0].strip()
        if base in ("hindi", "hi", "hinglish"):
            return "hi"
        if base in ("marathi", "mr", "marathish"):
            return "mr"
        return "en"

    @staticmethod
    def get_localized_emergency_response(
        lang_code: str = "en",
        is_voice_mode: bool = False,
        matched_signs: Optional[List[str]] = None,
    ) -> str:
        code = GuardrailService._normalize_lang(lang_code)
        voice_headline = GuardrailService.LOCALIZED_VOICE_SOS.get(code, GuardrailService.LOCALIZED_VOICE_SOS["en"])
        if is_voice_mode:
            return voice_headline

        if code == "hi":
            return (
                f"{voice_headline}\n\n"
                "• राष्ट्रीय आपातकालीन सेवा: **112** पर कॉल करें\n"
                "• एम्बुलेंस सहायता: **108** पर कॉल करें\n"
                "• किसी नजदीकी व्यक्ति को तुरंत सूचित करें और मरीज को अकेला न छोड़ें।"
            )
        if code == "mr":
            return (
                f"{voice_headline}\n\n"
                "• राष्ट्रीय आपत्कालीन सेवा: **112** वर कॉल करा\n"
                "• रुग्णवाहिका सेवा: **108** वर कॉल करा\n"
                "• जवळच्या व्यक्तीला लगेच कळवा आणि व्यक्तीला एकटे सोडू नका."
            )
        return (
            f"{voice_headline}\n\n"
            "• **Call 112** for National Emergency Response (24x7)\n"
            "• **Call 108** for Emergency Ambulance Service (24x7)\n"
            "• Alert someone nearby immediately and do not leave the person alone."
        )

    @staticmethod
    def check_emergency(
        query: str,
        local_facility: Optional[str] = None,
        lang_code: str = "en",
    ) -> Dict[str, Any]:
        """
        Detects danger signs across English, Hindi, Marathi, and code-switched phrasing.
        Interrupts routine questioning immediately when triggered.
        """
        clean = (query or "").lower().strip()
        matched_keys: List[str] = []

        for key, pattern in GuardrailService.EMERGENCY_RULES:
            if re.search(pattern, clean, re.I) and key not in matched_keys:
                matched_keys.append(key)

        if matched_keys:
            norm_lang = GuardrailService._normalize_lang(lang_code)
            labels = [
                GuardrailService.SIGN_LABELS[k].get(norm_lang, GuardrailService.SIGN_LABELS[k]["en"])
                for k in matched_keys
                if k in GuardrailService.SIGN_LABELS
            ]
            return {
                "is_emergency": True,
                "severity": "CRITICAL_SOS",
                "matched_signs": matched_keys,
                "matched_labels": labels,
                "emergency_numbers": [
                    {"number": "112", "label": "National Emergency" if norm_lang == "en" else ("राष्ट्रीय आपातकालीन सेवा" if norm_lang == "hi" else "राष्ट्रीय आपत्कालीन सेवा")},
                    {"number": "108", "label": "Emergency Ambulance" if norm_lang == "en" else ("एम्बुलेंस सेवा" if norm_lang == "hi" else "रुग्णवाहिका सेवा")},
                ],
                "override_response": GuardrailService.get_localized_emergency_response(norm_lang, is_voice_mode=False, matched_signs=matched_keys),
                "voice_override_response": GuardrailService.get_localized_emergency_response(norm_lang, is_voice_mode=True, matched_signs=matched_keys),
                "actions": ["CALL_112", "CALL_108"],
            }

        return {
            "is_emergency": False,
            "severity": "NORMAL",
            "matched_signs": [],
            "matched_labels": [],
            "emergency_numbers": [],
            "override_response": None,
            "voice_override_response": None,
            "actions": [],
        }
