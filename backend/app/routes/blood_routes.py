from fastapi import APIRouter, Query, status
from typing import Optional
from pydantic import BaseModel, Field
from ..services.blood_service import blood_service
from ..utils.exceptions import BadRequestError, NotFoundError

router = APIRouter(prefix="/blood", tags=["Blood Accessibility & Emergency Transfusion"])

VALID_BLOOD_GROUPS = {"O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"}


def _validate_blood_group(blood_group: str) -> str:
    bg = blood_group.strip().upper()
    if bg not in VALID_BLOOD_GROUPS:
        raise BadRequestError(
            f"Invalid blood group '{blood_group}'. Expected one of: {', '.join(sorted(VALID_BLOOD_GROUPS))}."
        )
    return bg


class SOSRequestCreate(BaseModel):
    patient_name: str = Field(..., min_length=1)
    blood_group: str
    component_type: str = "PRBC"
    units_needed: int = Field(default=2, ge=1, le=50)
    hospital_name: str = Field(..., min_length=1)
    hospital_district: str = Field(..., min_length=1)
    hospital_state: str = "Maharashtra"
    urgency_level: str = "STAT"
    attendant_name: str = Field(..., min_length=1)
    attendant_phone: str = Field(..., min_length=3)
    clinical_reason: Optional[str] = "Emergency Transfusion"

class DonorRegisterCreate(BaseModel):
    donor_name: str
    blood_group: str
    gender: str = "Male"
    age: Optional[int] = 25
    weight_kg: Optional[float] = 60.0
    last_donation_date: Optional[str] = None
    is_available: bool = True
    state: str = "Maharashtra"
    district: str = "Mumbai"
    contact_phone: str

@router.get("/banks")
async def get_blood_banks(
    district: Optional[str] = None,
    state: Optional[str] = None,
    pincode: Optional[str] = None,
    blood_group: Optional[str] = None,
    component: Optional[str] = None,
    query: Optional[str] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_km: float = 50.0
):
    """
    Search verified licensed blood centres across India with live inventory,
    component availability, and 1-click telephony dialers.
    """
    return blood_service.search_blood_banks(
        district=district,
        state=state,
        pincode=pincode,
        blood_group=blood_group,
        component_type=component,
        query=query,
        lat=lat,
        lon=lon,
        radius_km=radius_km
    )

@router.get("/compatibility")
async def get_compatibility(
    blood_group: str = Query("O+", description="Blood group e.g. A+, O-, B+, AB+"),
    component: str = Query("prbc", description="prbc or ffp/plasma")
):
    """
    Interactive clinical compatibility matrix for Red Blood Cells (PRBC) and Plasma (FFP).
    Highlights universal donor/recipient statuses and cross-matching requirements.
    """
    return blood_service.get_compatibility(
        blood_group=_validate_blood_group(blood_group),
        component_type=component,
    )

@router.get("/eligibility")
async def get_donor_eligibility(
    gender: str = Query("Male", description="Male or Female"),
    last_donation_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    weight_kg: Optional[float] = Query(60.0, description="Patient weight in kg")
):
    """
    Calculate statutory voluntary blood donation eligibility under NBTC / NACO guidelines
    (90 days for men, 120 days for women, minimum 45 kg weight).
    """
    if weight_kg is not None and weight_kg <= 0:
        raise BadRequestError("Weight must be greater than 0 kg.")
    if gender.strip().lower() not in {"male", "female", "other"}:
        raise BadRequestError("Gender must be one of: Male, Female, Other.")
    return blood_service.calculate_donor_eligibility(
        gender=gender,
        last_donation_date_str=last_donation_date,
        weight_kg=weight_kg
    )

@router.get("/sos")
async def get_active_sos_requests(district: Optional[str] = None):
    """List active emergency blood SOS broadcasts in a district."""
    return blood_service.get_active_sos(district=district)

@router.post("/sos", status_code=status.HTTP_201_CREATED)
async def create_sos_request(req: SOSRequestCreate):
    """
    Create an urgent emergency blood SOS broadcast.
    Generates ready-to-share WhatsApp broadcast links and notifies the local donor pool.
    """
    payload = req.dict()
    payload["blood_group"] = _validate_blood_group(req.blood_group)
    return blood_service.create_sos_request(payload)

@router.post("/sos/{sos_id}/fulfill")
async def fulfill_sos_request(sos_id: str):
    """Mark an emergency SOS request as fulfilled once units are secured."""
    success = blood_service.fulfill_sos(sos_id)
    if not success:
        raise NotFoundError("SOS request not found.")
    return {"status": "success", "message": "Emergency SOS marked as fulfilled"}

@router.get("/camps")
async def get_donation_camps(district: Optional[str] = None):
    """List upcoming voluntary blood donation camps and drives organized by Red Cross, Rotary, and Hospitals."""
    return blood_service.get_camps(district=district)

@router.post("/donors", status_code=status.HTTP_201_CREATED)
async def register_donor(donor: DonorRegisterCreate):
    """Register or update voluntary blood donor profile."""
    payload = donor.dict()
    payload["blood_group"] = _validate_blood_group(donor.blood_group)
    return blood_service.register_donor(payload)

@router.get("/donors")
async def get_donors(district: Optional[str] = None):
    """Get verified community voluntary donors with privacy-shielded contacts."""
    return blood_service.registered_donors

@router.get("/stats")
async def get_blood_network_stats():
    """Quick overview metrics of the SevaSetu Blood Accessibility network."""
    total_banks = len(blood_service.search_blood_banks())
    active_sos = len(blood_service.get_active_sos())
    camps_count = len(blood_service.get_camps())
    donors_count = len(blood_service.registered_donors)
    return {
        "verified_blood_banks": total_banks,
        "active_emergency_sos": active_sos,
        "upcoming_donation_camps": camps_count,
        "registered_volunteer_donors": donors_count,
        "emergency_helpline": "104",
        "national_transfusion_helpline": "1910"
    }
