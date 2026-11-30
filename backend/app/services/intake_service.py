"""
SevaSetu Awaaz Clinic Intake Service:
Extracts patient relation, age, symptoms, duration, medications mentioned, and readiness
for a clinic-ready summary (without diagnosing or prescribing) strictly from the active session.
"""

import re
from typing import Dict, Any, List, Optional


_MEDICATION_WORDS = (
    "Paracetamol", "Dolo-650", "Budesal", "Budecort", "Montair-LC",
    "Crocin", "Azithral", "Amoxicillin", "Augmentin", "Pantocid", "Pan-40", "Combiflam", "ORS",
)

_SYMPTOM_PATTERNS = [
    (r"\b(fever|bukhar|bukhaar|taap|tap|jwara|jwaram)\b|बुखार|ताप|ज्वरं", "Fever"),
    (r"\b(headache|sar dard|sir dard|dokhedukh|dokhe dukh)\b|सर दर्द|सिरदर्द|डोकेदुखी|తలనొప్పి", "Headache"),
    (r"\b(cough|khansi|khaansi|khokla)\b|खांसी|खोकला|దగ్గు", "Cough"),
    (r"\b(cold|sardi|zukam|jukam)\b|सर्दी|जुकाम|జలుబు", "Cold"),
    (r"\b(sore throat|gala dard|gale mein dard|ghasha)\b|गले में दर्द|घसा दुखणे|గొంతు నొప్పి", "Sore throat"),
    (r"\b(stomach pain|pet dard|pot dukh)\b|पेट दर्द|पोट दुखणे|కడుపు నొప్పి", "Stomach pain"),
    (r"\b(vomiting|ulti|ulati)\b|उल्टी|ओकारी|వాంతులు", "Vomiting"),
    (r"\b(diarrhea|loose motion|dast)\b|दस्त|जुलाब|విరేచనాలు", "Loose motion"),
    (r"\b(body ache|badan dard|ang dukhi)\b|बदन दर्द|अंगदुखी|ఒళ్ళు నొప్పులు", "Body ache"),
    (r"\b(diabetes|sugar)\b|शुगर|मधुमेह", "Blood sugar concern"),
    (r"\b(blood pressure|bp)\b|बीपी|रक्तदाब", "Blood pressure concern"),
]

_DURATION_PATTERNS = [
    r"(?:since\s+yesterday|kal\s+se|कालपासून|निన్నటి\s+నుండి|कल\s+से)",
    r"(?:since\s+today|aaj\s+se|आजपासून|ई\s+रोज़ु|ఈరోజు\s+నుండి|आज\s+से|subah\s+se|सकाळपासून|सुबह\s+से)",
    r"\b\d+\s*(?:days?|din|divas|दिवस|दिन|रोज़|రోజులు|weeks?|hafta|months?|mahine|hours?|ghante)\b",
    r"(?:दो|तीन|चार|पांच|एक)\s*(?:दिन|हफ्ते|महीने)",
    r"(?:दोन|तीन|चार|पाच|एक)\s*(?:दिवस|आठवडे|महिने)",
]

_AGE_PATTERNS = [
    r"\b(\d{1,3})\s*(?:years?\s*old|yrs?|y/o|saal|sal|varsh|varsha|varshacha|varshachi|साल|वर्ष|वर्षे|वयाचा|वयाची|సంవత్సరాలు|ఏళ్ళు)\b",
    r"\b(?:age|umar|वय|उम्र|వయసు)\s*(?:is|hai|ahe|:)?\s*(\d{1,3})\b",
    r"^\s*(\d{1,3})\s*$",
]

_RELATION_PATTERNS = [
    (r"\b(beta|bete|son|boy|mulga|abbayi)\b|बेटा|बेटे|मुलगा|కొడుకు", "Son"),
    (r"\b(beti|daughter|girl|mulgi|ammayi)\b|बेटी|मुलगी|కూతురు", "Daughter"),
    (r"\b(mother|maa|mummy|aai|amma)\b|माँ|आई|అమ్మ", "Mother"),
    (r"\b(father|papa|pitaji|baba|nanna)\b|पिता|बाबा|నాన్న", "Father"),
    (r"\b(grandfather|dada|nana|ajoba|tata)\b|दादा|आजोबा|తాతయ్య", "Grandfather"),
    (r"\b(grandmother|dadi|nani|aji|amma)\b|दादी|आजी", "Grandmother"),
    (r"\b(wife|patni|bayko)\b|पत्नी|बायको", "Spouse"),
    (r"\b(husband|pati|navra)\b|पति|नवरा", "Spouse"),
    (r"\b(child|baby|kid|baccha|bacche|baal)\b|बच्चा|बच्चे|बाळ|పిల్ల", "Child"),
]

_CONFIRM_SEND_RE = re.compile(
    r"\b(confirm|send it|send summary|book slot|yes send|yes please|correct|looks good|right|"
    r"haan|ha|sahi hai|theek hai|bhej do|bhejo|pakka|ho|barobar|pathva|avunu|pampandi)\b|"
    r"(?:हाँ|हां|सही है|ठीक है|भेज दो|भेजें|हो|बरोबर|पाठवा|అవును|పంపండి|సరి)",
    re.I,
)

_APPOINTMENT_INTENT_RE = re.compile(
    r"\b(appointment|book\s+(?:a|an|my|the)?\s*(?:slot|visit|token|doctor|clinic|opd|appointment)|"
    r"schedule\s+(?:a|an|my)?\s*(?:visit|appointment|doctor|clinic)|"
    r"queue\s*(?:slot|token)|send\s+(?:this\s+|summary\s+)?to\s+(?:the\s+)?clinic|receptionist|"
    r"see\s+(?:a|the)\s+doctor|visit\s+(?:a|the)\s+(?:clinic|doctor)|"
    r"doctor\s+ko\s+dikh(?:ana|vana)|clinic\s+(?:jana|bhejo|slot|token|summary)|"
    r"token\s+(?:chahiye|book|do))\b|"
    r"(?:अपॉइंटमेंट|डॉक्टर\s+को\s+दिखाना|दिखाना\s+है|क्लिनिक\s+(?:भेज|टोकन|स्लॉट)|रिसेप्शनिस्ट|"
    r"डॉक्टरांना\s+दाखवायचे|क्लिनिकला\s+दाखवायचे|टोकन|"
    r"అపాయింట్[‌ ]?మెంట్|డాక్టర్[‌ ]?ను\s+కలవాలి|క్లినిక్\s*స్లాట్|టోకెన్)",
    re.I,
)


class ClinicIntakeService:
    @staticmethod
    def has_appointment_intent(text: str) -> bool:
        """Return True only when the user explicitly requests a clinic visit, doctor booking, or queue slot."""
        return bool(text and _APPOINTMENT_INTENT_RE.search(text))

    @staticmethod
    def build_intake_state(
        turns: List[Dict[str, str]],
        session_allergies: Optional[List[str]] = None,
        session_history: Optional[List[str]] = None,
        language: str = "hi",
        style_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Extracts structured clinic intake details only when the patient asks for
        a clinic appointment / doctor visit; otherwise returns general Q&A state.
        """
        user_texts = [t["content"] for t in turns if t.get("role") == "user" and t.get("content")]
        combined_text = " . ".join(user_texts)

        if not ClinicIntakeService.has_appointment_intent(combined_text):
            return {
                "appointment_requested": False,
                "patient_label": "Self",
                "age": None,
                "chief_complaints": "",
                "symptoms_list": [],
                "duration": None,
                "medications_mentioned": "",
                "verified_allergies": session_allergies or [],
                "session_history": session_history or [],
                "missing_fields": [],
                "intake_stage": "qa",
                "ready_for_summary": False,
                "patient_summary": "",
                "receptionist_summary": "",
            }

        patient_label = "Self"
        for pat, label in _RELATION_PATTERNS:
            if re.search(pat, combined_text, re.I):
                patient_label = label
                break

        age: Optional[str] = None
        for ut in user_texts:
            for pat in _AGE_PATTERNS:
                m = re.search(pat, ut, re.I)
                if m:
                    val = int(m.group(1))
                    if 0 < val <= 120:
                        age = f"{val} yrs"
                        break
            if age:
                break

        symptoms: List[str] = []
        for pat, label in _SYMPTOM_PATTERNS:
            if re.search(pat, combined_text, re.I) and label not in symptoms:
                symptoms.append(label)

        duration: Optional[str] = None
        for pat in _DURATION_PATTERNS:
            m = re.search(pat, combined_text, re.I)
            if m:
                duration = m.group(0).strip()
                break

        meds: List[str] = []
        for med in _MEDICATION_WORDS:
            if re.search(r"\b" + re.escape(med) + r"\b", combined_text, re.I):
                meds.append(med)

        missing_fields: List[str] = []
        if not symptoms:
            missing_fields.append("symptoms")
        if not duration:
            missing_fields.append("duration")
        if not age:
            missing_fields.append("age")
        if len(symptoms) <= 1 and len(user_texts) <= 1:
            missing_fields.append("other_symptoms")

        # Determine intake stage
        last_user = user_texts[-1] if user_texts else ""
        last_assistant = next((t["content"] for t in reversed(turns) if t.get("role") == "assistant"), "")
        asked_confirm = any(
            kw in last_assistant.lower()
            for kw in ("सही है", "बरोबर", "సరి", "confirm", "correct", "send", "summary", "बदलाव", "सुधार")
        )

        if asked_confirm and _CONFIRM_SEND_RE.search(last_user):
            stage = "confirmed"
        elif symptoms and duration and (age or len(user_texts) >= 2):
            stage = "summary_readback"
        else:
            stage = "gathering"

        complaints_text = ", ".join(symptoms) if symptoms else (user_texts[0][:100] if user_texts else "General symptoms")
        allergies = session_allergies or []
        history = session_history or []

        # Concise summary in patient's own language/words
        lang_key = (language or "en").lower().split("-")[0]
        if style_hint in ("hinglish", "marathish") or lang_key == "hinglish":
            age_part = f"{age}, " if age else ""
            if duration:
                dur_part = f"{duration} " if duration.lower().endswith("se") else f"{duration} se "
            else:
                dur_part = ""
            patient_summary = f"{patient_label} ({age_part}{dur_part}{complaints_text})."
            if allergies:
                patient_summary += f" Allergies: {', '.join(allergies)}."
        elif lang_key in ("hindi", "hi"):
            age_part = f"उम्र {age}, " if age else ""
            dur_part = f"{duration} से " if duration else ""
            patient_summary = f"{patient_label} ({age_part}{dur_part}{complaints_text})।"
            if allergies:
                patient_summary += f" एलर्जी: {', '.join(allergies)}।"
        elif lang_key in ("marathi", "mr"):
            age_part = f"वय {age}, " if age else ""
            dur_part = f"{duration} " if duration else ""
            patient_summary = f"{patient_label} ({age_part}{dur_part}{complaints_text})."
            if allergies:
                patient_summary += f" अॅलर्जी: {', '.join(allergies)}."
        elif lang_key in ("telugu", "te"):
            age_part = f"వయసు {age}, " if age else ""
            dur_part = f"{duration} నుండి " if duration else ""
            patient_summary = f"{patient_label} ({age_part}{dur_part}{complaints_text})."
            if allergies:
                patient_summary += f" అలర్జీలు: {', '.join(allergies)}."
        else:
            age_part = f"Age {age}, " if age else ""
            dur_part = f"since {duration}, " if duration else ""
            patient_summary = f"{patient_label}: {age_part}{dur_part}{complaints_text}."
            if allergies:
                patient_summary += f" Allergies: {', '.join(allergies)}."

        receptionist_parts = [
            f"Patient: {patient_label}" + (f" ({age})" if age else ""),
            f"Chief Complaints: {complaints_text}",
            f"Duration: {duration or 'Not yet specified'}",
            f"Meds Mentioned: {', '.join(meds) if meds else 'None'}",
            f"Session Allergies: {', '.join(allergies) if allergies else 'None reported'}",
        ]
        if history:
            receptionist_parts.append(f"Session History: {', '.join(history)}")
        receptionist_summary = " | ".join(receptionist_parts)

        return {
            "appointment_requested": True,
            "patient_label": patient_label,
            "age": age,
            "chief_complaints": complaints_text,
            "symptoms_list": symptoms,
            "duration": duration,
            "medications_mentioned": ", ".join(meds),
            "verified_allergies": allergies,
            "session_history": history,
            "missing_fields": missing_fields,
            "intake_stage": stage,
            "ready_for_summary": bool(symptoms and (duration or age or len(user_texts) >= 2)),
            "patient_summary": patient_summary,
            "receptionist_summary": receptionist_summary,
        }

    @staticmethod
    def build_spoken_slot_confirmation(
        lang_code: str,
        queue_token: str,
        assigned_slot: str,
        clinic_name: str,
        reminder_label: str = "30 minutes before visit",
    ) -> str:
        code = (lang_code or "en").lower().split("-")[0]
        if code in ("hi", "hinglish"):
            return (
                f"आपका नंबर {queue_token} आज {assigned_slot} पर {clinic_name} में पक्का हो गया है। "
                f"आपको विजिट से पहले रिमाइंडर कॉल मिलेगा।"
            )
        if code == "mr":
            return (
                f"तुमचा नंबर {queue_token} आज {assigned_slot} वाजता {clinic_name} येथे निश्चित झाला आहे. "
                f"भेटीपूर्वी तुम्हाला आठवण करून दिली जाईल."
            )
        if code == "te":
            return (
                f"మీ టోకెన్ {queue_token} ఈ రోజు {assigned_slot} కి {clinic_name} లో ఖరారు అయింది. "
                f"సందర్శనకు ముందు మీకు రిమైండర్ వస్తుంది."
            )
        return (
            f"Your queue token {queue_token} is confirmed at {clinic_name} for {assigned_slot}. "
            f"You will get a reminder {reminder_label}."
        )
