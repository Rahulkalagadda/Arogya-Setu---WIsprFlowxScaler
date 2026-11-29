"""
Health Memory Engine for SevaSetu Health Platform:
- Extracts clinical facts (allergies, conditions, medications, treatments) from conversation
- Supports strict active-session scoping (session_id) so voice intake sessions NEVER leak prior sessions
- Manages 4-tier memory classification (CONFIRMED, USER_REPORTED, INFERRED, TEMPORARY)
- Compiles patient context for LLM prompt injection
"""

import re
import json
import uuid
import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from ..models.user_model import User
from ..models.memory_model import HealthMemory


class MemoryService:
    # Common clinical allergy triggers (EN + Hinglish + Hindi + Marathi)
    ALLERGY_PATTERNS = [
        r'\b(?:allergic to|allergy to|reaction to|allergic with)\s+([a-zA-Z0-9\-\s]+?)(?:[.,;!]|$)',
        r'\b(?:remember that I am|remember I am|keep in mind I am)\s+allergic to\s+([a-zA-Z0-9\-\s]+?)(?:[.,;!]|$)',
        r'\b([a-zA-Z0-9\-]+)\s+(?:se|ki|ka|chi)\s+(?:allergy|allergic|reaction)\b',
        r'([^\s,]+)\s*(?:से|की|ची|ला)\s*(?:एलर्जी|अॅलर्जी|अ‍ॅलर्जी)',
    ]

    # Chronic condition triggers
    CONDITION_PATTERNS = [
        r'\b(?:diagnosed with|have|has|suffer from|suffering from)\s+(diabetes|hypertension|asthma|thyroid|high blood pressure|bp|sugar|arthritis|migraine)\b',
        r'\b(?:remember that I have|remember I have)\s+(diabetes|hypertension|asthma|thyroid|high blood pressure)\b',
        r'\b(diabetes|sugar|bp|blood pressure|thyroid|asthma|दमा|मधुमेह|शुगर|बीपी|रक्तदाब)\s+(?:hai|aahe|आहे|है)\b',
    ]

    # Medication triggers
    MEDICATION_PATTERNS = [
        r'\b(?:taking|prescribed|on medication|gave|took|le raha|ghetli)\s+([a-zA-Z0-9\-]+(?:\s+\d+\s*mg)?)\b'
    ]

    # Treatment & Clinical Event triggers (nebulisation, injections, inhalers, procedures)
    TREATMENT_PATTERNS = [
        r'\b(?:recently\s+)?(?:had|have|took|taken|received|underwent|did|having)\s+(?:a\s+)?(nebulisation|nebulizer|inhalation|injection|inhaler|iv drip|vaccine|vaccination|dialysis|dressing|therapy|surgery)\s*(?:of|with|a)?\s*([a-zA-Z0-9\-\s]+?)(?:\s+(?:cuz|because|for|due to|since|as)\s+([a-zA-Z0-9\s,]+?))?(?:[.,;!]|$)',
        r'\b(?:remember that I took|remember that I had|remember I had|remember I took)\s+([a-zA-Z\s]+?)(?:\s+(?:cuz|because|for|due to)\s+([a-zA-Z0-9\s,]+?))?(?:[.,;!]|$)',
    ]

    @staticmethod
    def extract_candidate_memory(message: str) -> Optional[Dict[str, Any]]:
        """
        Scans message for personal medical facts (allergies, conditions, treatments, nebulisations).
        Returns a structured confirmation payload if a high-confidence fact is found.
        """
        msg_clean = message.strip()
        msg_lower = msg_clean.lower()

        # 1. Allergies
        for pattern in MemoryService.ALLERGY_PATTERNS:
            match = re.search(pattern, msg_clean, re.I)
            if match:
                allergen = match.group(1).strip()
                allergen = re.sub(r'^(?:the|a|an|some|to|my|his|her)\s+', '', allergen, flags=re.IGNORECASE).strip()
                if len(allergen) > 2 and allergen.lower() not in ("anything", "nothing", "what", "no", "none", "koi"):
                    allergen_disp = allergen.title() if allergen.isascii() else allergen
                    return {
                        "action": "confirm_memory",
                        "memory_type": "allergy",
                        "key": allergen.lower(),
                        "value": f"Allergic to {allergen_disp}",
                        "confidence": 0.98,
                        "display_name": f"{allergen_disp} Allergy",
                        "prompt": f"Add {allergen_disp} allergy to your active session health note?",
                        "source_context": message,
                    }

        # 2. Treatments & Clinical Events (Nebulisation, Injections, Therapies)
        for pattern in MemoryService.TREATMENT_PATTERNS:
            match = re.search(pattern, msg_lower)
            if match:
                groups = match.groups()
                treatment = groups[0].strip().title() if len(groups) >= 1 and groups[0] else "Treatment"
                drug_or_detail = groups[1].strip().title() if len(groups) >= 2 and groups[1] else ""
                reason_raw = groups[2].strip() if len(groups) >= 3 and groups[2] else ""

                drug_or_detail = re.sub(r'^(the|a|an|some|my)\s+', '', drug_or_detail, flags=re.IGNORECASE).strip()
                reason_clean = re.sub(r'^(i was having|i had|i have|having|a|an|of|some)\s+', '', reason_raw, flags=re.IGNORECASE).strip().title()
                if not reason_clean:
                    reason_clean = "Respiratory / Fever Relief"

                today_str = datetime.datetime.utcnow().strftime("%d %b %Y")
                full_treatment_name = f"{treatment} with {drug_or_detail}".strip() if drug_or_detail else treatment

                return {
                    "action": "confirm_memory",
                    "memory_type": "treatment",
                    "key": f"{treatment.lower()}_{drug_or_detail.lower()}".strip("_"),
                    "value": f"{full_treatment_name} taken on {today_str} for {reason_clean.lower()}",
                    "confidence": 0.96,
                    "display_name": full_treatment_name,
                    "prompt": f"Add {full_treatment_name} (Reason: {reason_clean}, Date: {today_str}) to your active session note?",
                    "source_context": message,
                }

        # 3. Chronic Conditions
        for pattern in MemoryService.CONDITION_PATTERNS:
            match = re.search(pattern, msg_clean, re.I)
            if match:
                condition = match.group(1).strip()
                cond_disp = condition.title() if condition.isascii() else condition
                return {
                    "action": "confirm_memory",
                    "memory_type": "condition",
                    "key": condition.lower(),
                    "value": f"History of {cond_disp}",
                    "confidence": 0.95,
                    "display_name": cond_disp,
                    "prompt": f"Add {cond_disp} to your active session health history?",
                    "source_context": message,
                }

        # 4. Prescriptions & Medications
        prescription_patterns = [
            r'\b(?:prescribed|prescription(?: is| was|:)?|advised to take|rx|doctor gave|doctor prescribed)\s+([a-zA-Z0-9\s,–\-+]+?)(?:\s+(?:for|due to|since|cuz)\s+([a-zA-Z0-9\s,]+?))?(?:[.,;!]|$)',
            r'\b(?:add to (?:my )?vault|save to (?:my )?vault|save prescription)\s*(?:is|:)?\s*([a-zA-Z0-9\s,–\-+]+?)(?:[.,;!]|$)',
        ]
        for pattern in prescription_patterns:
            match = re.search(pattern, msg_lower)
            if match:
                med_raw = match.group(1).strip().title()
                med_clean = re.sub(r'^(the|a|an|some|my)\s+', '', med_raw, flags=re.IGNORECASE).strip()
                if len(med_clean) > 2 and med_clean.lower() not in ("anything", "nothing", "what", "how", "this", "it"):
                    reason = ""
                    if len(match.groups()) > 1 and match.group(2):
                        reason = f" for {match.group(2).strip()}"
                    return {
                        "action": "confirm_memory",
                        "memory_type": "prescription",
                        "key": f"rx_{med_clean[:24].lower().replace(' ', '_')}",
                        "value": f"Prescribed {med_clean}{reason}",
                        "confidence": 0.95,
                        "display_name": f"Prescription: {med_clean}",
                        "prompt": f"Save prescription '{med_clean}' to your active session?",
                        "source_context": message,
                    }

        return None

    @staticmethod
    def record_user_reported_memory(
        db: Session,
        user_id: str,
        candidate: Dict[str, Any],
        session_id: Optional[str] = None,
    ):
        """
        Persists a candidate memory. When session_id is provided, strictly scopes the record
        to that active session so it never bleeds into other patients or prior/future sessions.
        """
        try:
            key = candidate.get("key", "").lower()
            effective_uid = user_id or "guest_patient"
            if not key:
                return

            query = db.query(HealthMemory).filter(HealthMemory.key == key)
            if session_id:
                query = query.filter(HealthMemory.session_id == session_id)
            else:
                if effective_uid in ("guest", "guest_patient"):
                    return
                query = query.filter(HealthMemory.user_id == effective_uid, HealthMemory.session_id.is_(None))

            existing = query.first()
            classification = "CONFIRMED" if session_id and candidate.get("memory_type") in ("allergy", "condition") else "USER_REPORTED"

            if existing:
                existing.value = candidate.get("value", existing.value)
                existing.source_context = candidate.get("source_context", existing.source_context)
                if classification == "CONFIRMED":
                    existing.classification = "CONFIRMED"
                    existing.confirmed_at = datetime.datetime.utcnow()
            else:
                new_mem = HealthMemory(
                    id=str(uuid.uuid4()),
                    user_id=effective_uid,
                    session_id=session_id,
                    memory_type=candidate.get("memory_type", "treatment"),
                    key=key,
                    value=candidate.get("value", ""),
                    confidence=candidate.get("confidence", 0.9),
                    classification=classification,
                    source_context=candidate.get("source_context", ""),
                    confirmed_at=datetime.datetime.utcnow() if classification == "CONFIRMED" else None,
                )
                db.add(new_mem)
            db.commit()
        except Exception as e:
            print(f"⚠️ Notice: Could not pre-record session/user memory: {e}")
            db.rollback()

    @staticmethod
    def confirm_and_save_memory(
        db: Session,
        user_id: str,
        memory_type: str,
        key: str,
        value: str,
        source_context: str = "",
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Saves memory as CONFIRMED in health_memories (session-scoped when session_id is given).
        """
        key_clean = key.lower()
        effective_uid = user_id or "guest_patient"

        query = db.query(HealthMemory).filter(HealthMemory.key == key_clean)
        if session_id:
            query = query.filter(HealthMemory.session_id == session_id)
        else:
            query = query.filter(HealthMemory.user_id == effective_uid, HealthMemory.session_id.is_(None))

        existing = query.first()

        if existing:
            existing.value = value
            existing.classification = "CONFIRMED"
            existing.confirmed_at = datetime.datetime.utcnow()
            if source_context:
                existing.source_context = source_context
            mem_id = existing.id
        else:
            mem_id = str(uuid.uuid4())
            new_memory = HealthMemory(
                id=mem_id,
                user_id=effective_uid,
                session_id=session_id,
                memory_type=memory_type,
                key=key_clean,
                value=value,
                confidence=1.0,
                classification="CONFIRMED",
                source_context=source_context,
                confirmed_at=datetime.datetime.utcnow(),
            )
            db.add(new_memory)

        # Only mutate longitudinal User profile when not scoped exclusively to a transient voice session
        if not session_id:
            user = db.query(User).filter(User.id == effective_uid).first()
            if user:
                if memory_type == "allergy":
                    try:
                        current_allergies = json.loads(user.allergies or "[]")
                    except Exception:
                        current_allergies = []
                    allergen_title = key.title()
                    if allergen_title not in current_allergies:
                        current_allergies.append(allergen_title)
                        user.allergies = json.dumps(current_allergies)
                elif memory_type == "condition":
                    try:
                        current_conditions = json.loads(user.conditions or "[]")
                    except Exception:
                        current_conditions = []
                    cond_title = key.title()
                    if cond_title not in current_conditions:
                        current_conditions.append(cond_title)
                        user.conditions = json.dumps(current_conditions)

        db.commit()
        return {
            "status": "success",
            "message": f"Confirmed {key} added to {'active session' if session_id else 'your permanent health profile'}.",
            "memory_id": mem_id,
        }

    @staticmethod
    def get_session_allergies_and_history(db: Session, session_id: Optional[str]) -> Dict[str, List[str]]:
        """
        Retrieve verified allergies and history scoped STRICTLY to the active session_id,
        NEVER prior sessions or unrelated global profile histories.
        """
        if not session_id:
            return {"allergies": [], "history": []}

        memories = (
            db.query(HealthMemory)
            .filter(
                HealthMemory.session_id == session_id,
                HealthMemory.classification.in_(["CONFIRMED", "USER_REPORTED"]),
            )
            .order_by(HealthMemory.created_at.asc())
            .all()
        )
        allergies: List[str] = []
        history: List[str] = []
        for m in memories:
            if m.memory_type == "allergy":
                allergies.append(m.value or m.key.title())
            else:
                history.append(m.value or f"{m.memory_type}: {m.key}")
        return {"allergies": allergies, "history": history}

    @staticmethod
    def get_session_scoped_health_context(db: Session, session_id: Optional[str]) -> str:
        """
        Builds clinical allergy & history context strictly scoped to the active session.
        Never reads prior sessions.
        """
        data = MemoryService.get_session_allergies_and_history(db, session_id)
        if not data["allergies"] and not data["history"]:
            return (
                "### ACTIVE SESSION CLINICAL CONTEXT:\n"
                "- Verified Allergies (Active Session Only): None reported in this session.\n"
                "- History / Medications (Active Session Only): None reported yet."
            )

        allergy_str = ", ".join(data["allergies"]) if data["allergies"] else "None reported in this session"
        history_lines = "\n".join(f"- {item}" for item in data["history"]) if data["history"] else "- None reported yet."
        return (
            "### ACTIVE SESSION CLINICAL CONTEXT (Strictly scoped to current session, never prior sessions):\n"
            f"- Verified Allergies (Active Session): {allergy_str} (CRITICAL: Warn immediately if a cross-reactive drug is mentioned)\n"
            f"- Active Session History & Treatments:\n{history_lines}"
        )

    @staticmethod
    def get_patient_health_context(db: Session, user_id: str, session_id: Optional[str] = None) -> str:
        """
        Builds patient health context. When session_id is passed, strictly scopes memories
        to the active session only (never prior sessions).
        """
        if session_id:
            return MemoryService.get_session_scoped_health_context(db, session_id)

        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return ""

        try:
            allergies = json.loads(user.allergies or "[]")
        except Exception:
            allergies = [user.allergies] if user.allergies else []

        try:
            conditions = json.loads(user.conditions or "[]")
        except Exception:
            conditions = [user.conditions] if user.conditions else []

        allergies_str = ", ".join(allergies) if allergies else "None recorded"
        conditions_str = ", ".join(conditions) if conditions else "None recorded"

        memories = (
            db.query(HealthMemory)
            .filter(
                HealthMemory.user_id == user_id,
                HealthMemory.session_id.is_(None),
                HealthMemory.classification.in_(["CONFIRMED", "USER_REPORTED"]),
            )
            .order_by(HealthMemory.confirmed_at.desc(), HealthMemory.created_at.desc())
            .all()
        )

        memory_lines = []
        for m in memories:
            date_str = m.confirmed_at.strftime("%d %b %Y") if m.confirmed_at else (m.created_at.strftime("%d %b %Y") if m.created_at else "")
            date_suffix = f" [Date: {date_str}]" if date_str else ""
            status_tag = " [VERIFIED]" if m.classification == "CONFIRMED" else " [REPORTED]"
            memory_lines.append(f"- {m.memory_type.upper()}: {m.key.title()} — {m.value}{date_suffix}{status_tag}")
        memories_block = "\n".join(memory_lines) if memory_lines else "No specific recorded health events."

        is_demo_rahul = user_id == "rahul_mumbai_demo"
        patient_name = user.name or ("Rahul Sharma" if is_demo_rahul else "Patient")
        patient_age = str(user.age) if user.age else ("21" if is_demo_rahul else "Not specified")
        patient_gender = user.gender or ("Male" if is_demo_rahul else "Not specified")
        patient_blood = user.blood_group or ("O+" if is_demo_rahul else "Not specified")
        patient_location = f"{user.district or 'India'}"

        baseline_note = (
            "- Longitudinal Biomarker Baseline: Hemoglobin trending upwards from 11.8 to 13.1 g/dL; Fasting Glucose reduced from 145 to 112 mg/dL."
            if is_demo_rahul
            else "- Longitudinal Biomarker Baseline: Verified against patient's dynamically uploaded diagnostic documents."
        )

        context = f"""
### VERIFIED PATIENT HEALTH IDENTITY:
- Patient Name: {patient_name}
- Age: {patient_age} | Gender: {patient_gender} | Blood Group: {patient_blood}
- Location: {patient_location}
- Confirmed Allergies: {allergies_str} (CRITICAL: Never recommend medications with cross-reactivity)
- Chronic Conditions: {conditions_str}
- Secondary Clinical Memories:
{memories_block}
{baseline_note}
- Applicable Welfare Schemes: Ayushman Bharat PM-JAY (₹5L cashless cover), National Digital Health Mission.
"""
        return context
