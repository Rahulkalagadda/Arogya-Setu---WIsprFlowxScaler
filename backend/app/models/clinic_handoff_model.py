import uuid
import datetime
from sqlalchemy import Column, String, Text, DateTime
from ..config.db import Base


class ClinicHandoff(Base):
    """
    SevaSetu Awaaz Clinic Receptionist Handoff & Queue Record.
    Stores verified patient symptom summaries in the patient's own words + structured
    clinic receptionist intake notes (never diagnoses or prescribes).
    """
    __tablename__ = "clinic_handoffs"

    id = Column(String(255), primary_key=True, default=lambda: f"handoff_{uuid.uuid4().hex[:10]}")
    session_id = Column(String(255), index=True, nullable=False)
    user_id = Column(String(255), index=True, default="guest_patient")
    patient_label = Column(String(120), default="Patient")
    patient_age = Column(String(40), nullable=True)
    language = Column(String(32), default="hi")
    chief_complaints = Column(Text, nullable=False)
    duration = Column(String(120), nullable=True)
    other_symptoms = Column(Text, nullable=True)
    medications_mentioned = Column(Text, nullable=True)
    verified_allergies = Column(Text, default="[]")  # JSON list scoped to active session
    session_history = Column(Text, default="[]")     # JSON list scoped to active session
    patient_summary = Column(Text, nullable=False)   # Short summary in patient's language & own words
    receptionist_summary = Column(Text, nullable=False)  # Clear structured brief for clinic desk
    clinic_name = Column(String(255), default="Primary Health Centre (PHC)")
    phone_number = Column(String(32), nullable=True)

    status = Column(String(40), default="Confirmed & Sent")  # Pending Confirmation -> Confirmed & Sent -> Slot Assigned
    queue_token = Column(String(40), nullable=True)
    assigned_slot = Column(String(80), nullable=True)
    spoken_confirmation = Column(Text, nullable=True)
    reminder_label = Column(String(120), nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow)
