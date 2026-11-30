from sqlalchemy import Column, String, Text, Boolean, DateTime
from ..config.db import Base
import datetime
import uuid


class AwaazSavedSummary(Base):
    """
    Consent-gated storage for confirmed SevaSetu Awaaz health summaries.
    Written ONLY when the user explicitly opts in to save their confirmed summary,
    and scoped via `owner_token_hash` so unauthorized callers cannot read or delete it.
    """
    __tablename__ = "awaaz_saved_summaries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(100), index=True, nullable=False)
    owner_token_hash = Column(String(64), index=True, nullable=True)
    language = Column(String(20), nullable=False, default="en")
    speaker_context = Column(String(40), nullable=False, default="myself")
    subject_label = Column(String(120), nullable=True)
    confirmed_summary = Column(Text, nullable=False)
    structured_json = Column(Text, nullable=False, default="{}")
    transcript_json = Column(Text, nullable=False, default="[]")
    user_confirmed = Column(Boolean, nullable=False, default=True)
    consent_saved_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
