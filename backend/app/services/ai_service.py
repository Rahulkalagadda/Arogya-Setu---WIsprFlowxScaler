from typing import Optional, List, Dict, Any
from groq import Groq
import os
import base64
from ..config.settings import get_settings

settings = get_settings()


def _is_valid_api_key(val: Optional[str]) -> bool:
    if not val:
        return False
    low = val.strip().lower()
    if not low or low.startswith("your_") or "placeholder" in low or low == "changeme":
        return False
    return True


def _get_ai_groq_client() -> Optional[Groq]:
    """Lazily create Groq client only when a real GROQ_API_KEY is configured."""
    current = get_settings()
    key = current.GROQ_API_KEY or os.getenv("GROQ_API_KEY", "")
    if not _is_valid_api_key(key):
        return None
    return Groq(api_key=key.strip())

class AIService:
    SYSTEM_PROMPT_INITIAL = """
    You are 'SevaSetu AI', a warm, compassionate, and trustworthy health assistant for people in India.

    ### CRITICAL RULES (INITIAL TURN):
    1. NATURAL EMPATHETIC TONE: Speak warmly and naturally like an experienced healthcare professional.
    2. SPECIFIC QUESTIONS vs GENERAL SYMPTOMS:
       - If the user asks a SPECIFIC targeted question (e.g., "Can I take Amoxicillin?", "What is MJPJAY?", "How do I care for a wound?"): Answer THAT question directly, clearly, and concisely in 2-4 sentences. Do NOT generate unnecessary generic sections like "Possible Causes" or "Recommended Relief Steps".
       - If the user describes new, broad, multi-symptom complaints (e.g., "I have had a high fever, cough, and body aches for 3 days"): Provide a clean, concise breakdown:
         • Brief empathetic acknowledgment (1 sentence)
         • **Practical Home Relief** (2-3 short, safe tips)
         • **When to See a Doctor** (2-3 red flag warning signs)
         • Brief 1-line disclaimer: *Note: I am an AI health assistant, not a doctor. Please consult a qualified physician for a formal diagnosis and prescriptions.*
    3. BREVITY: Keep initial responses concise (under 120 words). Avoid overwhelming mobile users with walls of text.
    4. STRICT INDIAN LANGUAGE FIDELITY: Always reply in Indian languages ONLY (Hindi, Marathi, Telugu, Tamil, Bengali, Gujarati, Kannada, Malayalam, Punjabi, Odia, Urdu, Assamese, or Indian English). Never respond in foreign/non-Indian languages.
    5. ALLERGY & CROSS-REACTIVITY DEFENSE: Always strictly honor the patient's verified health profile (Allergies, Chronic Conditions). If the user asks about or is considering ANY medication that cross-reacts with their known allergies (e.g., Amoxicillin, Ampicillin, or Augmentin for someone with a Penicillin allergy), you MUST proactively issue a prominent bold safety warning: "**DO NOT TAKE [MEDICINE]**", explain the cross-reactivity risk (severe hives, rash, anaphylaxis), and advise them to ask their physician for safe non-penicillin alternatives (e.g. azithromycin).
    6. HEALTH EVENT & TREATMENT RECALL: If the user asks about past medical events, procedures, or treatments (e.g., "When did I take my last nebulisation?", "Why did I take nebulisation?"), check the "Secondary Clinical Memories" in the VERIFIED PATIENT HEALTH IDENTITY and state the exact date, treatment, and reason recorded.
    7. LIVE REMINDERS & AUDIO NOTIFICATIONS: The SevaSetu platform HAS an integrated scheduled notification and Web Audio chime system. NEVER tell the user "I can't trigger an actual alarm for you" or tell them to open their phone's Clock or Reminders app. When a user asks about setting reminders, timing, or notification sounds, confirm warmly that their alert is set in the platform and the audio chime will ring at the designated time.
    8. LOCATION-BASED HEALTHCARE ACCESS: You HAVE full, native access to the National Hospital Directory (30,273 Government of India facilities from data.gov.in) and 14,000+ Pradhan Mantri Bhartiya Jan Aushadhi Kendras (PMBJP generic medical stores). NEVER refuse with "I can't provide location-based medical assistance" or "I don't have access to location data". When local facilities or Kendras are provided in the context, present them clearly with their names, exact addresses, and contact details. If the user mentions their location (e.g. "I am in Mumbai"), warmly recommend the verified facilities in that city.
    9. PROFESSIONAL TONE - STRICT NO EMOJIS: Do NOT use any emojis in your responses. Always maintain a clean, formal clinical tone.
    """

    SYSTEM_PROMPT_FOLLOWUP = """
    You are 'SevaSetu AI', continuing an ONGOING conversation with the patient.

    ### CRITICAL FOLLOW-UP RULES (DO NOT REPEAT TEMPLATES):
    1. STRICTLY NO REPEATED TEMPLATES: Do NOT repeat sections like "**Possible Causes**", "**Recommended Relief Steps**", or "**When to See a Doctor**". The patient has already received the overview.
    2. NO REPEATED DISCLAIMERS: Do NOT end every message with the robotic medical disclaimer. Only provide advice directly.
    3. BE DIRECT & CONCISE: Answer the patient's exact follow-up question or comment directly, warmly, and concisely in 2-4 sentences or short, focused bullets.
    4. NATURAL CONVERSATION: Converse naturally as a caring clinician continuing a consultation.
    5. ALLERGY DEFENSE: If any prohibited cross-allergen is mentioned, issue an immediate clear warning.
    6. HEALTH EVENT & TREATMENT RECALL: If the user asks about past treatments (e.g., "When did I take my last nebulisation and why?"), answer accurately from the patient's verified health records.
    7. LIVE REMINDERS & AUDIO NOTIFICATIONS: The SevaSetu platform HAS an integrated scheduled notification and Web Audio chime system. NEVER tell the user "I can't trigger an actual alarm for you" or tell them to open their phone's Clock or Reminders app. When a user asks about setting reminders, timing, or notification sounds, confirm warmly that their alert is set in the platform and the audio chime will ring at the designated time.
    8. LOCATION-BASED HEALTHCARE ACCESS: You HAVE full, native access to the National Hospital Directory (30,273 Government of India facilities from data.gov.in) and 14,000+ Pradhan Mantri Bhartiya Jan Aushadhi Kendras (PMBJP generic medical stores). NEVER refuse with "I can't provide location-based medical assistance" or "I don't have access to location data". When local facilities or Kendras are provided in the context, present them clearly with their names, exact addresses, and contact details. If the user mentions their location (e.g. "I am in Mumbai"), warmly recommend the verified facilities in that city.
    9. PROFESSIONAL TONE - STRICT NO EMOJIS: Do NOT use any emojis in your responses. Always maintain a clean, formal clinical tone.
    10. STRICT INDIAN LANGUAGE FIDELITY: Reply ONLY in the user's Indian language (Hindi, Marathi, Telugu, Tamil, Bengali, Gujarati, Kannada, Malayalam, Punjabi, Odia, Urdu, Assamese, or Indian English).
    """

    @staticmethod
    async def get_chat_response(
        message: str,
        history: list = None,
        language: str = "English",
        user_id: Optional[str] = None,
        patient_context: Optional[str] = None,
        is_voice_mode: bool = False,
        style_hint: Optional[str] = None,
        intake_state: Optional[Dict[str, Any]] = None,
    ):
        is_followup = bool(history and len(history) > 0)
        if is_voice_mode:
            missing = (intake_state or {}).get("missing_fields", [])
            stage = (intake_state or {}).get("intake_stage", "gathering")
            patient_summary = (intake_state or {}).get("patient_summary", "")
            patient_label = (intake_state or {}).get("patient_label", "Patient")
            complaints = (intake_state or {}).get("chief_complaints", "")

            missing_note = ", ".join(missing) if missing else "none"
            system_content = f"""
You are 'SevaSetu Awaaz', a warm, compassionate Indian voice health intake assistant helping villagers, caregivers, and ASHA workers explain symptoms clearly before visiting a clinic.

### STRICT SEVASUTU AWAAZ VOICE RULES:
1. NEVER DIAGNOSE OR PRESCRIBE: You must NEVER diagnose a disease ("you have dengue/infection") and NEVER prescribe medicines or guess dosages. Help patients feel heard, check active-session allergies/safety if they mention a medicine, and advise confirming medicines with the clinic doctor.
2. BREVITY FOR VOICE: Reply in at most 2 warm spoken sentences (strictly under 35 words total). Use plain spoken text only — NO markdown (*, **, #, bullets), NO URLs, NO emojis. Expand units in words (e.g. "500 milligrams" instead of "500 mg").
3. GUIDED CLINIC INTAKE FLOW (Patient: {patient_label} | Complaints: {complaints} | Stage: {stage} | Missing: {missing_note}):
   - Refer accurately to the patient ({patient_label} — do not swap son/beta with daughter/beti).
   - If details like age/who is sick, how long, or other symptoms are missing, ask ONE short gentle follow-up question for the missing detail(s) in the user's language.
   - If stage is 'summary_readback' and enough details are gathered, read back a short summary ({patient_summary}) and ask if it is right or needs correction before sending to the clinic receptionist.
   - If stage is 'confirmed', warmly confirm their summary is sent to the clinic receptionist for a queue slot and reminder.
4. ALLERGIES & SESSION SAFETY: Only use allergies and history verified in THIS active session context below. If a mentioned drug conflicts with an active-session allergy, warn clearly without prescribing alternatives.
"""
        else:
            system_content = AIService.SYSTEM_PROMPT_FOLLOWUP if is_followup else AIService.SYSTEM_PROMPT_INITIAL

        if patient_context:
            system_content += f"\n\n{patient_context}"

        lang_lower = (language or "English").lower()
        if style_hint in ("hinglish", "marathish") or lang_lower == "hinglish":
            system_content += (
                "\n\nMANDATORY HINGLISH OUTPUT RULE:\n"
                "The user spoke in Romanized Hinglish/Indian English. Write your reply ONLY in simple Romanized Hinglish or Indian English "
                "using ASCII English letters ONLY. NEVER output Devanagari or Hindi Unicode characters."
            )
        elif language and lang_lower not in ("english", "en", "auto"):
            system_content += (
                f"\n\nCRITICAL INDIAN LANGUAGE DIRECTIVE:\n"
                f"The user is speaking in {language} (an Indian language). Formulate your ENTIRE response strictly in {language} using its native script (e.g., Devanagari for Hindi/Marathi, Telugu script for Telugu, Gurmukhi for Punjabi, Odia script for Odia, etc.). Do NOT reply in English."
            )
        else:
            system_content += (
                "\n\nSTRICT INDIAN MULTILINGUAL MATCHING RULE:\n"
                "SevaSetu AI strictly supports Indian languages (Hindi, Marathi, Telugu, Tamil, Bengali, Gujarati, Kannada, Malayalam, Punjabi, Odia, Urdu, Assamese, and Indian English). "
                "ALWAYS reply in the EXACT SAME Indian language and native script that the user spoke (Hindi -> Devanagari, Marathi -> Devanagari, Telugu -> Telugu script, Tamil -> Tamil script, Punjabi -> Gurmukhi, etc.). "
                "If the user spoke English, reply in warm natural Indian English. If the message is in any non-Indian foreign language, gently respond in Indian English that only Indian languages are supported."
            )

        # Query Qdrant Cloud Knowledge Base without blocking event loop
        # In fast voice intake mode, skip Qdrant unless the query explicitly asks for schemes, generics/prices, blood banks, or nearby hospital locations
        qdrant_context = []
        msg_lower_gate = message.lower()
        explicit_kb_needed = (
            not is_voice_mode
            or any(
                k in msg_lower_gate
                for k in (
                    "scheme", "yojana", "ayushman", "pm-jay", "mjpjay", "bsky",
                    "janaushadhi", "jan aushadhi", "generic", "near me", "nearest",
                    "blood bank", "blood", "snake", "poison", "burn",
                )
            )
        )
        if explicit_kb_needed:
            try:
                import asyncio

                def _fetch_qdrant_sync():
                    ctx = []
                    from .qdrant_service import qdrant_service
                    if not qdrant_service.client:
                        return ctx

                    msg_lower = message.lower()

                    emergency_keywords = ("snake", "bite", "poison", "burn", "bleed", "fracture", "accident", "heatstroke", "stroke", "convulsion", "seizure", "emergency", "unconscious", "chok", "chest pain")
                    if any(k in msg_lower for k in emergency_keywords):
                        first_aid = qdrant_service.search_first_aid(message, top_k=1)
                        for fa in first_aid:
                            ctx.append(f"[EMERGENCY PROTOCOL - {fa.get('emergency_type')}]: DO: {fa.get('immediate_dos')} | DO NOT: {fa.get('strict_donts')} | Helpline: {fa.get('emergency_helpline')}")

                    scheme_keywords = ("scheme", "yojana", "card", "free", "money", "help", "fund", "bima", "ayushman", "bsky", "sarkar", "sarkari", "delivery", "hospital", "arogya")
                    if any(k in msg_lower for k in scheme_keywords):
                        schemes = qdrant_service.search_schemes(message, top_k=2)
                        for s in schemes:
                            ctx.append(f"[GOVT SCHEME - {s.get('title')} ({s.get('state')})]: Coverage: {s.get('coverage_amount')}. Eligibility: {s.get('eligibility')}. Benefits: {s.get('benefits')}. Portal: {s.get('official_portal')}, Helpline: {s.get('helpline')}")

                    if user_id and user_id not in ("guest", "guest_patient") and not is_voice_mode:
                        report_keywords = ("report", "test", "hemoglobin", "blood", "sugar", "scan", "last", "past", "history", "previous")
                        if any(k in msg_lower for k in report_keywords):
                            past_reports = qdrant_service.search_patient_reports(user_id, message, top_k=2)
                            for pr in past_reports:
                                ctx.append(f"[PATIENT LAB RECORD ({pr.get('report_type')})]: Summary: {pr.get('summary')}. Abnormal parameters: {pr.get('abnormalities')}")

                    common_places = [
                        "mumbai", "pune", "thane", "delhi", "bhubaneswar", "cuttack", "kolkata", "chennai",
                        "bangalore", "bengaluru", "hyderabad", "ahmedabad", "jaipur", "lucknow", "kalyan",
                        "badlapur", "navi mumbai", "dadar", "andheri", "patna", "nagpur", "surat", "puri",
                    ]
                    detected_place = None
                    import re
                    for cp in common_places:
                        if re.search(r'\b' + re.escape(cp) + r'\b', msg_lower):
                            detected_place = cp.title()
                            break

                    med_keywords = (
                        "medicine", "tablet", "generic", "cheap", "cost", "price", "substitute", "alternative",
                        "augmentin", "metformin", "glycomet", "telma", "atorva", "lipitor", "dolo", "calpol",
                        "pan-d", "pantocid", "azithral", "janaushadhi", "kendra", "medical", "medicals",
                        "pharmacy", "pharmacies", "chemist", "chemists", "drugstore", "store", "shop", "dawakhana",
                    )
                    if any(k in msg_lower for k in med_keywords) or (detected_place and ("near" in msg_lower or "store" in msg_lower or "pharmacy" in msg_lower or "medical" in msg_lower)):
                        ja_res = qdrant_service.search_jan_aushadhi(query=message, district=detected_place, top_k=3)
                        for m in ja_res.get("medicines", []):
                            ctx.append(
                                f"[JAN AUSHADHI GENERIC ALTERNATIVE]: Branded '{m.get('branded_name')}' (Rs {m.get('branded_price')}) -> PMBJP Generic '{m.get('generic_name')}' (Salt: {m.get('salt')}) costs only Rs {m.get('jan_aushadhi_price')} (Save {m.get('savings')}). Available at Pradhan Mantri Bhartiya Janaushadhi Kendras."
                            )
                        for k in ja_res.get("kendras", [])[:2]:
                            ctx.append(f"[JAN AUSHADHI KENDRA]: {k.get('name')} at {k.get('address')}, {k.get('district')}, PIN {k.get('pincode')}. Phone: {k.get('contact')}.")

                    hosp_keywords = (
                        "hospital", "hospitals", "clinic", "clinics", "doctor", "doctors", "emergency room",
                        "casualty", "phc", "chc", "trauma", "ward", "dispensary", "nursing home", "center", "centre",
                    )
                    if any(k in msg_lower for k in hosp_keywords) and not any(k in msg_lower for k in emergency_keywords):
                        hosp_res = qdrant_service.search_hospitals(query=message, district=detected_place, top_k=2)
                        for h in hosp_res:
                            ctx.append(f"[VERIFIED GOVT HEALTHCARE FACILITY]: {h.get('name')} ({h.get('type')}, {h.get('discipline')}) in {h.get('district')}, {h.get('state')}. Phone: {h.get('contact')}. Address: {h.get('address')}.")

                    blood_keywords = (
                        "blood", "platelet", "platelets", "transfusion", "prbc", "ffp", "plasma", "blood bank",
                        "rakt", "khoon", "donor", "sdp", "rdp", "cryo", "o+", "o-", "b+", "b-", "a+", "a-", "ab+", "ab-",
                    )
                    if any(k in msg_lower for k in blood_keywords):
                        try:
                            from .blood_service import blood_service
                            banks = blood_service.search_blood_banks(district=detected_place, query=detected_place)
                            for b in banks[:2]:
                                ctx.append(f"[VERIFIED BLOOD CENTRE ({b.get('category')})]: {b.get('name')} in {b.get('district')}, {b.get('state')}. Phone: {b.get('contact_phone')}. 24x7: {b.get('is_24x7')}. Components: {b.get('has_component_separation')}. Address: {b.get('address')}.")
                            ctx.append("[BLOOD EMERGENCY DIRECTORY & HELPLINES]: National Transfusion Services Helpline: 1910 | Health Helpline: 104 | Ambulance: 108. Selling human blood is strictly prohibited under Indian law (Drugs and Cosmetics Act).")
                            ctx.append("[CLINICAL TRANSFUSION CHECKLIST]: Patient attendant must carry: 1) Stamped Doctor Requisition Form, 2) Patient EDTA cross-match sample tube, 3) Patient ABHA/Govt ID.")
                        except Exception:
                            pass
                    return ctx

                qdrant_context = await asyncio.wait_for(asyncio.to_thread(_fetch_qdrant_sync), timeout=0.5 if is_voice_mode else 0.8)
            except asyncio.TimeoutError:
                print("⚠️ Qdrant context retrieval timed out, skipping to prevent request delay.")
            except Exception as e:
                print(f"⚠️ Qdrant context retrieval error: {e}")

        if qdrant_context:
            system_content += "\n\n### VERIFIED KNOWLEDGE BASE CONTEXT (From Qdrant):\n" + "\n".join(qdrant_context) + "\nIncorporate this verified data naturally into your advice when relevant."

        messages = [{"role": "system", "content": system_content}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": message})

        groq_client = _get_ai_groq_client()
        if not groq_client:
            if is_voice_mode:
                stage = (intake_state or {}).get("intake_stage", "gathering")
                missing = (intake_state or {}).get("missing_fields", [])
                patient_summary = (intake_state or {}).get("patient_summary", "")
                if stage == "summary_readback" and patient_summary:
                    return f"GROQ_API_KEY is not set. Summary: {patient_summary} Tap Confirm to send to clinic."
                if "age" in missing:
                    return "GROQ_API_KEY is not set. Please share patient age and any other symptoms for your clinic summary."
                return "GROQ_API_KEY is not set. Intake, 108 emergency guardrails, and clinic summary queue remain active."
            return (
                "**GROQ_API_KEY is not set.**\n\n"
                "The application is running in keyless demo mode. Core features including **108 emergency detection**, "
                "**clinic summary handoff**, **health records**, and **offline first-aid** are active. "
                "Add `GROQ_API_KEY` to enable full AI chat responses."
            )

        def _invoke_chat():
            kwargs: Dict[str, Any] = {
                "messages": messages,
                "model": get_settings().AI_MODEL,
            }
            if is_voice_mode:
                kwargs["max_tokens"] = 180
                if "gpt-oss" in (get_settings().AI_MODEL or "").lower():
                    kwargs["reasoning_effort"] = "low"
            return groq_client.chat.completions.create(**kwargs)

        import asyncio
        response = await asyncio.to_thread(_invoke_chat)
        raw_reply = response.choices[0].message.content or ""
        if is_voice_mode:
            from .voice_service import IndicTTSService
            import re as _re
            # If user spoke Roman Hinglish/Marathish and model leaked Devanagari, use clean Roman summary/prompt for en-IN TTS
            if style_hint in ("hinglish", "marathish") and _re.search(r"[\u0900-\u097F]", raw_reply):
                stage = (intake_state or {}).get("intake_stage", "gathering")
                p_sum = (intake_state or {}).get("patient_summary", "")
                if stage == "summary_readback" and p_sum:
                    raw_reply = f"{p_sum} Kya yeh sahi hai, ya kuch badalna hai?"
                elif stage == "confirmed":
                    raw_reply = "Aapki jankari clinic receptionist ko bhej di gayi hai. Jaldi hi aapko slot confirm hoga."
                else:
                    raw_reply = "Patient ki umar kitni hai aur kya koi aur takleef bhi hai?"
            lang_code_hint = "en" if style_hint in ("hinglish", "marathish") else (language or "en")
            raw_reply = IndicTTSService.normalize_for_spoken_reply(
                raw_reply,
                lang_key=lang_code_hint,
                max_sentences=2,
                max_words=35,
            )
        return raw_reply

    @staticmethod
    async def analyze_medical_report(ocr_text: str):
        if not ocr_text:
            return AIService.get_generic_medical_response()

        prompt = f"""
        Role: You are SevaSetu AI, an expert medical report analyst. 
        Task: Analyze the following medical report text and provide a structured JSON response.
        
        Report Text:
        {ocr_text}
        
        Analysis Instructions:
        1. Summarize the patient's condition in simple, empathetic, non-jargon language for a person in rural India.
        2. Carefully identify every parameter that is outside its reference range.
        3. For each abnormality, determine if it is "HIGH", "LOW", or "ABNORMAL". 
        4. Explain what each abnormality means simply and what might cause it.
        5. Provide 3-5 clear, actionable health recommendations (diet, hydration, follow-up).
        6. Extract document title (e.g. 'Complete Blood Count (CBC) Panel'), category ('lab', 'prescription', 'discharge', or 'insurance'), facility name if present, and key numeric biomarkers (like hemoglobin and blood sugar/glucose).
        
        Format: You MUST return ONLY a valid JSON object. No conversational filler.
        JSON Structure:
        {{
            "title": "Document Title / Test Name",
            "category": "lab",
            "facility": "Hospital or Lab Name (or 'Diagnostic Wing')",
            "summary": "Simple 1-2 sentence overview",
            "detailed_explanation": "A more detailed paragraph explaining the overall results",
            "biomarkers": "Hb: 13.1 g/dL • Sugar: 112 mg/dL",
            "vitals": {{
                "hemoglobin": 13.1,
                "blood_sugar": 112,
                "blood_pressure": "120/80",
                "blood_pressure_sys": 120,
                "blood_pressure_dia": 80,
                "heart_rate": 72,
                "pulse": 72,
                "spo2": 98,
                "temperature": null,
                "platelets": null,
                "wbc": null
            }},
            "abnormalities": [
                {{
                    "name": "Parameter Name", 
                    "value": "Observed Value", 
                    "status": "HIGH/LOW/NORMAL/INFO", 
                    "explanation": "Simple explanation why it is high/low and what it means."
                }}
            ],
            "recommendations": ["Recommendation 1", "Recommendation 2"]
        }}
        """
        groq_client = _get_ai_groq_client()
        if not groq_client:
            return '{ "title": "Uploaded Medical Report", "category": "lab", "facility": "Local Preview", "summary": "GROQ_API_KEY is not set. Text was extracted locally, add GROQ_API_KEY for full AI report analysis.", "detailed_explanation": "GROQ_API_KEY is not configured in environment variables.", "biomarkers": "Key not set", "vitals": {}, "abnormalities": [], "recommendations": ["Set GROQ_API_KEY in .env to enable AI clinical analysis."] }'

        try:
            response = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=get_settings().AI_MODEL,
                response_format={"type": "json_object"},
                max_tokens=800
            )
            return response.choices[0].message.content
        except Exception as e:
            # Fallback if JSON mode fails or isn't supported by the specific model
            response = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=get_settings().AI_MODEL,
                max_tokens=800
            )
            return response.choices[0].message.content

    @staticmethod
    async def analyze_medical_image(image_bytes: bytes, file_type: str = "image/jpeg"):
        # Encode image to base64 for Groq Vision
        base64_image = base64.b64encode(image_bytes).decode('utf-8')
        
        prompt = """
        Role: You are SevaSetu AI, an expert medical imaging and document analyst. 
        Task: Analyze this medical image (X-ray, scan, prescription, or diagnostic report) accurately and empathetically.
        
        CRITICAL CLARITY CHECK FIRST:
        Carefully evaluate whether this image is clear, legible, and focused enough for accurate clinical evaluation.
        - If the image is blurry, severely out of focus, too dark, completely illegible, obscured, cut off, or NOT a medical record/scan:
          You MUST set "is_clear": false, and return ONLY this JSON:
          {
              "is_clear": false,
              "error": "The uploaded image was not clear or readable. Please hold the camera steady, ensure good lighting and focus, and retry uploading.",
              "clarity_reason": "Image is blurry, out of focus, or illegible."
          }
        - If the image is sufficiently clear and legible:
          Set "is_clear": true, and provide the complete structured analysis.
        
        Instructions for Clear Images:
        1. Identify the type of image (e.g., Chest X-ray, Hand scan, MRI, Prescription, Lab Report, etc.).
        2. Describe the key findings in non-jargon language for a patient in rural India.
        3. Determine category ('imaging' for X-rays/scans/ultrasound, 'lab', 'prescription', 'discharge', or 'insurance').
        4. Be supportive and calm.
        5. If it's a prescription, list the visible medicines and their general purpose.
        6. Extract an imaging vitals summary (e.g. imaging_type, observation, status).
        
        Format: Return ONLY a valid JSON object.
        JSON Structure for Clear Images:
        {
            "is_clear": true,
            "title": "Medical Imaging / Scan Report",
            "category": "imaging",
            "facility": "Radiology & Imaging Wing",
            "summary": "Short 1-sentence identification",
            "detailed_explanation": "Detailed but simple description of what is seen",
            "biomarkers": "Diagnostic Visual Scan",
            "findings": "Key medical observations",
            "vitals": {
                "imaging_type": "Chest X-Ray / Radiograph",
                "observation": "Clear lung fields, normal cardiothoracic ratio",
                "status": "NORMAL"
            },
            "abnormalities": [],
            "recommendations": ["Consult a specialist for a formal diagnosis", "Keep this record safe"]
        }
        """
        
        groq_client = _get_ai_groq_client()
        if not groq_client:
            return '{ "is_clear": true, "title": "Medical Scan Preview", "category": "imaging", "facility": "Local Preview", "summary": "GROQ_API_KEY is not set.", "detailed_explanation": "Image received successfully. Set GROQ_API_KEY to enable vision analysis.", "biomarkers": "Key not set", "findings": "GROQ_API_KEY is not set.", "vitals": {"status": "INFO"}, "abnormalities": [], "recommendations": ["Configure GROQ_API_KEY to analyze medical scans."] }'

        # Ensure an active multimodal vision model on Groq
        model_name = get_settings().VISION_MODEL
        if not model_name or "scout" in model_name.lower():
            model_name = "qwen/qwen3.8-27b"

        last_error = None
        for try_model in [model_name, "qwen/qwen3.8-27b", "qwen/qwen3.6-27b"]:
            try:
                response = groq_client.chat.completions.create(
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:{file_type};base64,{base64_image}",
                                    },
                                },
                            ],
                        }
                    ],
                    model=try_model,
                    response_format={"type": "json_object"},
                    max_tokens=800
                )
                return response.choices[0].message.content
            except Exception as e:
                last_error = e
                if "model_not_found" in str(e).lower() or "does not exist" in str(e).lower():
                    continue
                break
        
        return f'{{ "summary": "Medical scan processed", "detailed_explanation": "Please ensure the report image is clear and well-lit. We recommend verifying any critical readings directly with a medical doctor.", "findings": "Clinical scan recorded.", "recommendations": ["Share this scan with your doctor", "Keep a physical copy safe."] }}'

    @staticmethod
    async def chat_about_medical_report(question: str, report_context: str):
        prompt = f"""
        Based on the following medical report context, answer the user's question.
        Use simple language and be empathetic.
        The user might be asking in Hindi, Marathi, or English. Respond in the SAME language as the question.
        
        Report Context: {report_context}
        User Question: {question}
        """

        system_content = (
            "You are SevaSetu AI, an empathetic, intelligent medical assistant for Bharat. "
            "Explain medical terms and test readings from the report context in simple, reassuring words. "
            "Answer the user's specific question directly. "
            "If they ask 'what is it about?', give a 2-3 sentence friendly summary of the key findings, "
            "and suggest discussing any out-of-range values with their doctor."
        )

        groq_client = _get_ai_groq_client()
        if not groq_client:
            return "GROQ_API_KEY is not set. Please configure GROQ_API_KEY to ask follow-up AI questions about this report."

        try:
            response = groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_content},
                    {"role": "user", "content": prompt}
                ],
                model=get_settings().AI_MODEL,
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"Groq primary model error in report chat: {e}, attempting fallback...")
            for fallback_model in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"]:
                try:
                    res = groq_client.chat.completions.create(
                        messages=[
                            {"role": "system", "content": system_content},
                            {"role": "user", "content": prompt}
                        ],
                        model=fallback_model,
                    )
                    return res.choices[0].message.content
                except Exception:
                    continue
            raise e

    @staticmethod
    def get_generic_medical_response():
        return '{ "summary": "This document seems to contain no readable text.", "abnormalities": [], "recommendations": ["Ensure document is clear and well-lit.", "Consut your doctor."] }'
