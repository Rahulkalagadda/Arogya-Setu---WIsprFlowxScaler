from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from ..config.db import get_db
from ..services import auth_service
from ..utils.exceptions import ConflictError, UnauthorizedError
from pydantic import BaseModel, EmailStr
from typing import Optional, List, Any
import json

router = APIRouter(prefix="/auth")

class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    phone: Optional[str] = None
    blood_group: Optional[str] = "O+"
    weight: Optional[str] = "68 kg"
    height: Optional[str] = "174 cm"
    age: Optional[str] = "21"
    gender: Optional[str] = "Male"
    district: Optional[str] = "Mumbai"
    primary_condition: Optional[str] = "None (Preventive Fitness)"
    allergies: Optional[List[str]] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    emergency_contact_relation: Optional[str] = "Next of Kin"
    abha_id: Optional[str] = None
    bio: Optional[str] = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

@router.post("/signup", status_code=status.HTTP_201_CREATED)
async def signup(request: SignupRequest, db: Session = Depends(get_db)):
    # Check if existing user
    existing = auth_service.get_user_by_email(db, request.email)
    if existing:
        raise ConflictError("User with this email already exists.")
        
    try:
        emergency_contacts_str = "[]"
        if request.emergency_contact_name:
            emergency_contacts_str = json.dumps([{
                "name": request.emergency_contact_name,
                "relationship": request.emergency_contact_relation or "Next of Kin",
                "phone": request.emergency_contact_phone or ""
            }])

        user = auth_service.create_user(
            db=db,
            name=request.name,
            email=request.email,
            password=request.password,
            blood_group=request.blood_group,
            weight=request.weight,
            height=request.height,
            age=request.age,
            gender=request.gender,
            district=request.district,
            primary_condition=request.primary_condition,
            allergies=request.allergies,
            emergency_contacts=emergency_contacts_str,
            abha_id=request.abha_id,
            bio=request.bio
        )

        parsed_allergies = []
        if user.allergies:
            try:
                parsed_allergies = json.loads(user.allergies) if user.allergies.startswith("[") else [user.allergies]
            except Exception:
                parsed_allergies = [user.allergies]

        return {
            "status": "success",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "district": user.district,
                "profile": {
                    "bio": user.bio,
                    "blood_group": user.blood_group,
                    "weight": user.weight,
                    "height": user.height,
                    "age": user.age,
                    "gender": user.gender,
                    "district": user.district,
                    "primary_condition": user.primary_condition,
                    "allergies": parsed_allergies,
                    "abha_id": user.abha_id,
                    "profile_completion_pct": user.profile_completion_pct or 88
                }
            }
        }
    except Exception:
        db.rollback()
        raise

@router.post("/login")
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = auth_service.get_user_by_email(db, request.email)
    if not user:
        raise UnauthorizedError("Invalid credentials.")
        
    if not auth_service.verify_password(request.password, user.hashed_password):
        raise UnauthorizedError("Invalid credentials.")

    parsed_allergies = []
    if user.allergies:
        try:
            parsed_allergies = json.loads(user.allergies) if user.allergies.startswith("[") else [user.allergies]
        except Exception:
            parsed_allergies = [user.allergies]

    return {
        "status": "success",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "district": user.district,
            "profile": {
                "bio": user.bio,
                "blood_group": user.blood_group,
                "weight": user.weight,
                "height": user.height,
                "age": user.age,
                "gender": user.gender,
                "district": user.district,
                "primary_condition": user.primary_condition,
                "allergies": parsed_allergies,
                "abha_id": user.abha_id,
                "profile_completion_pct": user.profile_completion_pct or 88
            }
        }
    }

class OAuthSyncRequest(BaseModel):
    id: str
    email: EmailStr
    name: Optional[str] = "Citizen Patient"

@router.post("/oauth-sync")
async def oauth_sync(request: OAuthSyncRequest, db: Session = Depends(get_db)):
    # 1. Look up existing user by email or by ID
    user = auth_service.get_user_by_email(db, request.email)
    if not user:
        user = auth_service.get_user_by_id(db, request.id)
    
    # 2. If not found, create new record in PostgreSQL
    if not user:
        user = auth_service.create_oauth_user(
            db=db,
            user_id=request.id,
            name=request.name or "Citizen Patient",
            email=request.email
        )
    else:
        # Update name if previously blank or placeholder
        if request.name and (not user.name or user.name == "Citizen Patient"):
            user.name = request.name
            db.commit()
            db.refresh(user)

    parsed_allergies = []
    if user.allergies:
        try:
            parsed_allergies = json.loads(user.allergies) if user.allergies.startswith("[") else [user.allergies]
        except Exception:
            parsed_allergies = [user.allergies]

    return {
        "status": "success",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "district": user.district or "Mumbai",
            "profile": {
                "bio": user.bio,
                "blood_group": user.blood_group,
                "weight": user.weight,
                "height": user.height,
                "age": user.age,
                "gender": user.gender,
                "district": user.district or "Mumbai",
                "primary_condition": user.primary_condition,
                "allergies": parsed_allergies,
                "abha_id": user.abha_id,
                "profile_completion_pct": user.profile_completion_pct or 60
            }
        }
    }
