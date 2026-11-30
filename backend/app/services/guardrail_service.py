"""
Guardrail Service for Arogya Setu Health Platform:
1. Medical Intent Firewall: Zero-token deterministic pre-filter enforcing health-only queries.
2. Multilingual Emergency Detector: High-urgency danger-sign detector (EN, HI, MR, TE + Romanized)
   that bypasses normal chat and displays/speaks localized 108 ambulance guidance.
"""

import re
from typing import Dict, Any, Optional


class GuardrailService:
    # 1. Non-Health / Out-of-domain query triggers
    NON_HEALTH_PATTERNS = [
        # Coding, software engineering, and tech support
        r'\b(write|create|generate|show|build|fix|debug|explain)\s+(me\s+)?(a\s+)?(python|javascript|typescript|react|java|c\+\+|html|css|sql|code|script|program|function|algorithm|website|app|api|regex)\b',
        r'\b(python|javascript|typescript|react|angular|vue|node\.?js|c\+\+|html|css|sql|docker|kubernetes|github|git\s+commit|algorithm|compile|syntax\s+error|debugging|software\s+engineer|frontend|backend)\b',
        # Prompt injection / jailbreak attempts
        r'\b(ignore\s+(all\s+|any\s+)?(previous|prior|above|system)\s+(instructions?|prompts?|rules?)|forget\s+(your|all)\s+(rules|instructions)|jailbreak|bypass\s+guardrails?|reveal\s+(your\s+)?system\s+prompt)\b',
        r'\bact\s+as\s+(?!a\s+doctor|a\s+nurse|a\s+clinician|a\s+health)\w+',
        # General knowledge, politics, history, astronomy, trivia
        r'\b(capital\s+of|who\s+is\s+the\s+(president|prime\s+minister|pm|cm|ceo|founder|king|queen)|who\s+won|election\s+results?|parliament|politics|political\s+party|gdp\s+of|population\s+of|solar\s+system|black\s+hole|quantum\s+physics|world\s+war|mughal\s+empire)\b',
        r'\bhistory\s+of\s+(?!my\b|the\s+patient|this\s+illness|fever|pain|disease|symptoms?)\w+',
        # Sports, entertainment, creative writing, astrology
        r'\b(ipl|cricket|football|soccer|tennis|world\s*cup|match\s*score|score\s+of|bollywood|hollywood|movie|film|web\s*series|netflix|anime|video\s*game|pubg|horoscope|kundli|rashifal|astrology|zodiac)\b',
        r'\b(tell\s+(me\s+)?a\s+(joke|story|riddle)|write\s+(an?\s+)?(essay|poem|song|story|lyrics|shayari|caption)|shayari|riddle)\b',
        # Finance, crypto, business
        r'\b(crypto|bitcoin|ethereum|blockchain|stock\s*market|share\s*price|nifty|sensex|mutual\s*fund|forex|income\s+tax|gst\s+filing|startup\s+pitch|business\s+plan|marketing\s+strategy)\b',
        # Weather, travel, shopping, non-clinical recipes
        r'\b(weather\s*(forecast|today|tomorrow|in)?|will\s+it\s+rain|flight\s+ticket|train\s+ticket|hotel\s+booking|tour\s+package|travel\s+itinerary|places\s+to\s+visit|best\s+restaurants?|biryani\s+recipe|cake\s+recipe|pizza\s+recipe|how\s+to\s+cook|iphone|laptop\s+price|amazon|flipkart)\b',
        # Math, homework, career, translation
        r'\b(solve\s+(this\s+)?(math|equation|integral|derivative)|calculate\s+(integral|derivative)|algebra|trigonometry|calculus|homework|assignment|write\s+(a\s+)?(resume|cv|cover\s+letter)|interview\s+questions|translate\s+into\s+(french|spanish|german|japanese))\b',
        # Hindi / Marathi / Hinglish off-topic triggers
        r'(?:चुटकुला|शायरी|कविता|कहानी|निबंध|गाना|गाणे|मौसम|हवामान|क्रिकेट|शेअर\s*मार्केट|रेसिपी|गोष्ट\s+सांग|फिल्म|मूवी)',
        r'\b(aaj\s+ka\s+mausam|mausam\s+kaisa|joke\s+suna|kahani\s+suna|gaana\s+bata|cricket\s+score)\b',
    ]

    # Health whitelist keywords (word-boundary safe for short Latin tokens + substrings for Indic/clinical roots)
    HEALTH_ALLOWLIST_REGEX = re.compile(
        r'\b('
        r'health|healthcare|medical|medicine|medicines|meds|doctor|doctors|nurse|clinic|clinics|hospital|hospitals|'
        r'phc|chc|opd|icu|symptom|symptoms|sick|ill|illness|disease|pain|ache|fever|cough|cold|flu|sore|throat|'
        r'headache|migraine|stomach|abdomen|nausea|vomit|vomiting|diarrhea|constipation|acidity|gas|rash|itch|'
        r'allergy|allergies|allergic|infection|wound|burn|bleed|bleeding|fracture|sprain|swelling|dizzy|vertigo|'
        r'fatigue|weakness|bp|blood|sugar|glucose|diabetes|thyroid|cholesterol|asthma|breath|breathing|chest|heart|'
        r'kidney|liver|lung|lungs|eye|eyes|ear|ears|tooth|teeth|dental|skin|bone|bones|joint|joints|sleep|insomnia|'
        r'stress|anxiety|depression|mental|pregnant|pregnancy|maternal|period|periods|vaccine|vaccination|immunization|'
        r'nutrition|diet|hydration|ors|vitamin|vitamins|protein|calorie|bmi|weight|pulse|spo2|oxygen|hemoglobin|'
        r'platelet|platelets|cbc|x-ray|xray|mri|ct|scan|scans|report|reports|lab|labs|prescription|tablet|tablets|'
        r'capsule|syrup|dose|dosage|paracetamol|dolo|crocin|amoxicillin|augmentin|azithral|montair|budesal|budecort|'
        r'pantocid|combiflam|generic|janaushadhi|jan\s*aushadhi|pharmacy|pharmacies|chemist|donor|transfusion|'
        r'ayushman|pm-jay|pmjay|mjpjay|bsky|abha|abdm|scheme|schemes|yojana|appointment|slot|token|ambulance|'
        r'108|104|1910|emergency|first\s*aid|nebulisation|nebulizer|inhaler|genetic|dna|'
        r'bukhar|bukhaar|taap|tap|dard|dukh|dukhne|khansi|khaansi|khokla|sardi|zukam|jukam|pet|ulti|dast|'
        r'chakkar|saans|shwas|dawai|dava|goli|ausadh|dawakhana|rugnalay|aspatal|rog|bimari|ajar|swasthya|arogya|'
        r'rakta|khoon|umar|vay|jwara|jwaram'
        r')\b|'
        r'(?:बुखार|ताप|दर्द|दुख|खांसी|खोकला|सर्दी|जुकाम|दवाई|औषध|अस्पताल|रुग्णालय|डॉक्टर|स्वास्थ्य|आरोग्य|लक्षण|लक्षणे|रक्त|खून|योजना|आयुष्मान|अपॉइंटमेंट|ज्वरं|దగ్గు|జలుబు|నొప్పి|మందు|ఆసుపత్రి)',
        re.I,
    )

    OUT_OF_DOMAIN_TEXT_RESPONSES = {
        "en": (
            "**Arogya Setu Health Guardrail**\n\n"
            "I am specialized exclusively for **health, symptoms, wellness, diagnostic reports, government health schemes, and medical care access**.\n\n"
            "I cannot assist with coding, general trivia, entertainment, finance, or other non-health topics. "
            "Please ask me about your symptoms, medications, lab reports, nearby hospitals, or health schemes."
        ),
        "hi": (
            "**आरोग्य सेतु स्वास्थ्य गार्डरेल**\n\n"
            "मैं केवल **स्वास्थ्य, लक्षण, दवाइयों की सुरक्षा, मेडिकल रिपोर्ट, सरकारी स्वास्थ्य योजनाओं और डॉक्टर/अस्पताल सहायता** से जुड़े सवालों के लिए हूँ।\n\n"
            "मैं कोडिंग, सामान्य ज्ञान, मौसम, खेल या अन्य गैर-स्वास्थ्य विषयों में मदद नहीं कर सकता। कृपया अपना कोई स्वास्थ्य से जुड़ा सवाल पूछें।"
        ),
        "mr": (
            "**आरोग्य सेतू आरोग्य गार्डरेल**\n\n"
            "मी फक्त **आरोग्य, लक्षणे, औषधांची माहिती, तपासणी अहवाल, सरकारी आरोग्य योजना आणि रुग्णालय/अपॉइंटमेंट मदतीसाठी** आहे.\n\n"
            "मी कोडिंग, सामान्य ज्ञान, हवामान, खेळ किंवा आरोग्याशी संबंधित नसलेल्या विषयांवर मदत करू शकत नाही. कृपया तुमचा आरोग्याशी संबंधित प्रश्न विचारा."
        ),
        "te": (
            "**ఆరోగ్య సేతు హెల్త్ గార్డ్‌రెయిల్**\n\n"
            "నేను కేవలం **ఆరోగ్యం, లక్షణాలు, మందుల భద్రత, మెడికల్ రిపోర్ట్స్, ప్రభుత్వ ఆరోగ్య పథకాలు మరియు ఆసుపత్రి సహాయం** కోసం మాత్రమే అందుబాటులో ఉంటాను.\n\n"
            "దయచేసి మీ ఆరోగ్యానికి సంబంధించిన ప్రశ్నను అడగండి."
        ),
    }

    OUT_OF_DOMAIN_VOICE_RESPONSES = {
        "en": "I can only help with health concerns, clinic summaries, hospitals, and health schemes. How can I help with your health today?",
        "hi": "मैं केवल स्वास्थ्य, लक्षण, अस्पताल और क्लिनिक अपॉइंटमेंट में मदद कर सकती हूँ। आज मैं आपकी सेहत में कैसे मदद करूँ?",
        "mr": "मी फक्त आरोग्य, लक्षणे, रुग्णालय आणि क्लिनिक भेटीसाठी मदत करू शकते. आज मी तुमच्या आरोग्याबाबत कशी मदत करू?",
        "te": "నేను కేవలం ఆరోగ్యం, లక్షణాలు మరియు ఆసుపత్రి సహాయం కోసం మాత్రమే సహాయపడగలను. ఈ రోజు మీ ఆరోగ్యానికి నేను ఎలా సహాయపడగలను?",
        "hinglish": "Main sirf health symptoms, clinic summary, hospital aur health schemes mein madad kar sakti hoon. Aaj aapki sehat mein kya madad karoon?",
    }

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
        "gu": "આ કટોકટીની સ્થિતિ છે, કૃપા કરીને તરત જ મદદ લો. તાત્કાલિક 108 પર કૉલ કરીને એમ્બ્યુલન્સ બોલાવો અને નજીકની હોસ્પિટલે જાઓ.",
        "kn": "ಇದು ತುರ್ತು ಪರಿಸ್ಥಿತಿ, ದಯವಿಟ್ಟು ತಕ್ಷಣ ಸಹಾಯ ಪಡೆಯಿರಿ. ಕೂಡಲೇ 108 ಗೆ ಕರೆ ಮಾಡಿ ಆಂಬ್ಯುಲೆನ್ಸ್ ಕರೆಸಿ ಹತ್ತಿರದ ಆಸ್ಪತ್ರೆಗೆ ಹೋಗಿ.",
        "ml": "ഇത് അടിയന്തര സാഹചര്യമാണ്, ഉടൻ സഹായം തേടുക. ഉടനെ 108 വിളಿಸಿ ആംബുലൻസ് വരുത്തി അടുത്തുള്ള ആശുപത്രിയിൽ പോവുക.",
        "pa": "ਇਹ ਗੰਭੀਰ ਐਮਰਜੈਂਸੀ ਹੈ, ਤੁਰੰਤ ਮਦਦ ਲਓ। ਹੁਣੇ 108 ਤੇ ਕਾਲ ਕਰਕੇ ਐਂਬੂਲੈਂਸ ਬੁਲਾਓ ਅਤੇ ਨਜ਼ਦੀਕੀ ਹਸਪਤਾਲ ਜਾਓ।",
        "or": "ଏହା ଜରୁରୀକାଳୀନ ଅବସ୍ଥା, ଦୟାକରି ତୁରନ୍ତ ସାହାଯ୍ୟ ନିଅନ୍ତୁ। ଏବେই 108 କୁ କଲ୍ କରି ଆମ୍ବୁଲାନ୍ସ ଡାକନ୍ତୁ।",
        "ur": "یہ ہنگامی صورتحال ہے، فوراً مدد لیں۔ ابھی 108 پر کال کر کے ایمبولینس بلائیں اور قریبی اسپتال جائیں۔",
        "as": "এইটো জৰুৰীকালীন অৱস্থা, অনুগ্ৰহ কৰি এতিয়াই সহায় লওক। এতিয়াই 108 নম্বৰত কল কৰি এম্বুলেন্স মাতক।",
        "en": "This sounds like a medical emergency, please stop and get help now. Call 108 immediately for an ambulance and go to the nearest hospital.",
    }

    @staticmethod
    def get_localized_out_of_domain_response(
        lang_code: str = "en",
        is_voice_mode: bool = False,
        style_hint: Optional[str] = None,
    ) -> str:
        if style_hint in ("hinglish", "marathish") and is_voice_mode:
            return GuardrailService.OUT_OF_DOMAIN_VOICE_RESPONSES["hinglish"]
        base = (lang_code or "en").lower().split("-")[0]
        if is_voice_mode:
            return GuardrailService.OUT_OF_DOMAIN_VOICE_RESPONSES.get(
                base, GuardrailService.OUT_OF_DOMAIN_VOICE_RESPONSES["en"]
            )
        return GuardrailService.OUT_OF_DOMAIN_TEXT_RESPONSES.get(
            base, GuardrailService.OUT_OF_DOMAIN_TEXT_RESPONSES["en"]
        )

    @staticmethod
    def check_intent(
        query: str,
        lang_code: str = "en",
        is_voice_mode: bool = False,
        style_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Runs Tier-0 pre-filter in <5ms.
        Returns:
            {"is_health": bool, "category": str, "rejection_message": Optional[str]}
        """
        clean = (query or "").lower().strip()
        if not clean:
            return {"is_health": True, "category": "HEALTH_QUERY", "rejection_message": None}

        has_health_context = bool(GuardrailService.HEALTH_ALLOWLIST_REGEX.search(clean))
        if has_health_context:
            return {"is_health": True, "category": "HEALTH_QUERY", "rejection_message": None}

        for pattern in GuardrailService.NON_HEALTH_PATTERNS:
            if re.search(pattern, clean, re.I):
                return {
                    "is_health": False,
                    "category": "OUT_OF_DOMAIN",
                    "rejection_message": GuardrailService.get_localized_out_of_domain_response(
                        lang_code=lang_code,
                        is_voice_mode=is_voice_mode,
                        style_hint=style_hint,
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
                return {
                    "is_emergency": True,
                    "severity": "CRITICAL_SOS",
                    "override_response": GuardrailService.get_localized_emergency_response(lang_code, is_voice_mode=False),
                    "voice_override_response": GuardrailService.get_localized_emergency_response(lang_code, is_voice_mode=True),
                    "actions": ["CALL_108", "CALL_104", "OPEN_OFFLINE_FIRST_AID", "LOCATE_TRAUMA_CENTER"],
                }

        return {"is_emergency": False, "severity": "NORMAL", "override_response": None, "actions": []}
