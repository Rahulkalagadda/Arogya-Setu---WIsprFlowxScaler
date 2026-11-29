from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey
from ..config.db import Base
import datetime
import uuid

class BloodBank(Base):
    __tablename__ = "blood_banks"

    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False)
    category = Column(String(50), default="Government")  # 'Government', 'Red Cross / Charitable', 'Private'
    license_number = Column(String(100), nullable=True)
    state = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    subdistrict = Column(String(100), nullable=True)
    pincode = Column(String(10), nullable=True)
    address = Column(Text, nullable=False)
    contact_phone = Column(String(100), nullable=False)
    nodal_officer = Column(String(100), nullable=True)
    email = Column(String(120), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    has_component_separation = Column(Boolean, default=True)
    is_24x7 = Column(Boolean, default=True)
    helpline_104_linked = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class BloodStock(Base):
    __tablename__ = "blood_stocks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    blood_bank_id = Column(String(64), ForeignKey("blood_banks.id", ondelete="CASCADE"), index=True)
    blood_group = Column(String(10), nullable=False, index=True)  # 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'
    component_type = Column(String(50), nullable=False, index=True)  # 'Whole Blood', 'PRBC', 'Platelets', 'FFP', 'Cryoprecipitate'
    available_units = Column(Integer, default=0)
    last_verified_at = Column(DateTime, default=datetime.datetime.utcnow)

class BloodDonor(Base):
    __tablename__ = "blood_donors"

    id = Column(String(255), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(255), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    donor_name = Column(String(255), nullable=False)
    blood_group = Column(String(10), nullable=False, index=True)
    gender = Column(String(20), default="Male")
    age = Column(Integer, nullable=True)
    weight_kg = Column(Float, nullable=True)
    last_donation_date = Column(DateTime, nullable=True)
    is_available = Column(Boolean, default=True)
    donation_count = Column(Integer, default=0)
    state = Column(String(100), default="Maharashtra")
    district = Column(String(100), default="Mumbai", index=True)
    contact_phone = Column(String(50), nullable=False)
    privacy_share_consent = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class BloodRequest(Base):
    __tablename__ = "blood_requests"

    id = Column(String(64), primary_key=True, default=lambda: f"SOS-{uuid.uuid4().hex[:8].upper()}")
    user_id = Column(String(255), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    patient_name = Column(String(255), nullable=False)
    blood_group = Column(String(10), nullable=False, index=True)
    component_type = Column(String(50), default="PRBC")
    units_needed = Column(Integer, default=2)
    hospital_name = Column(String(255), nullable=False)
    hospital_district = Column(String(100), nullable=False, index=True)
    hospital_state = Column(String(100), nullable=False)
    urgency_level = Column(String(20), default="STAT")  # 'STAT' (<2h), 'URGENT' (<12h), 'PLANNED' (<48h)
    attendant_name = Column(String(255), nullable=False)
    attendant_phone = Column(String(50), nullable=False)
    clinical_reason = Column(String(255), nullable=True)
    status = Column(String(20), default="ACTIVE")  # 'ACTIVE', 'FULFILLED', 'EXPIRED', 'CANCELLED'
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class BloodDonationCamp(Base):
    __tablename__ = "blood_donation_camps"

    id = Column(String(64), primary_key=True, default=lambda: f"CAMP-{uuid.uuid4().hex[:6].upper()}")
    title = Column(String(255), nullable=False)
    organizer = Column(String(255), nullable=False)
    venue = Column(Text, nullable=False)
    district = Column(String(100), nullable=False, index=True)
    state = Column(String(100), nullable=False)
    camp_date = Column(String(50), nullable=False)
    timings = Column(String(50), default="09:00 AM - 05:00 PM")
    contact_number = Column(String(50), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
