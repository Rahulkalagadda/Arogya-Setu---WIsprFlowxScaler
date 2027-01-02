import sys
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .config.db import engine, Base, get_db, SessionLocal, IS_SQLITE
from .routes import chat_routes, analysis_routes, scheme_routes, translation_routes, search_routes, auth_routes, profile_routes, appointment_routes, voice_routes, abha_routes, vitals_routes, blood_routes
from .models import blood_model, user_model, chat_model, memory_model, report_model, appointment_model, alert_model, clinic_handoff_model
from .models.consent_model import ConsentShare
from .services.rag_service import rag_service
from .models.search_model import Base as SearchBase
from .models.scheme_model import SchemeCache
from .config.settings import get_settings
from .utils.exceptions import RequestIDMiddleware, register_exception_handlers
from sqlalchemy import text
import datetime
import uvicorn

def _ensure_demo_seed():
    """Auto-seed demo profile & baseline health records when using fresh SQLite/DB."""
    db = SessionLocal()
    try:
        demo_user = db.query(user_model.User).filter(user_model.User.id == "rahul_mumbai_demo").first()
        if not demo_user:
            demo_user = user_model.User(
                id="rahul_mumbai_demo",
                name="Rahul Sharma",
                email="rahul@sevasetu.in",
                hashed_password="$2b$12$e80yq13Qk3/XoD82fW6F.OqYw3qP9Q3dJk82eP9Q3dJk82eP9Q3dJ",
                bio="Student in Mumbai. Focused on preventive fitness & family care.",
                blood_group="O+",
                weight="68 kg",
                height="174 cm",
                age="21",
                gender="Male",
                primary_condition="None",
                allergies='["Penicillin"]',
                conditions="[]",
                medications="[]",
                emergency_contacts='[{"name": "Anita Sharma (Mother)", "phone": "+91 98201 44521"}]',
                surgeries="[]",
                abha_id="91-8273-4920-1124",
                profile_completion_pct=82,
                language="en",
                district="Mumbai",
                role="user",
            )
            db.add(demo_user)
            db.flush()

            db.add_all([
                memory_model.HealthMemory(
                    id="mem_penicillin_confirmed",
                    user_id="rahul_mumbai_demo",
                    memory_type="allergy",
                    key="penicillin",
                    value="Severe hives, cutaneous rash, and potential anaphylaxis to penicillin and beta-lactam antibiotics.",
                    confidence=0.98,
                    classification="CONFIRMED",
                    source_context="Confirmed by Rahul during onboarding.",
                    confirmed_at=datetime.datetime.utcnow(),
                ),
                memory_model.HealthMemory(
                    id="mem_bp_confirmed",
                    user_id="rahul_mumbai_demo",
                    memory_type="vital",
                    key="blood_pressure",
                    value="118/78 mmHg",
                    confidence=0.98,
                    classification="CONFIRMED",
                    source_context="Measured at Diagnostic Wing Consultation",
                    confirmed_at=datetime.datetime.utcnow(),
                ),
                memory_model.HealthMemory(
                    id="mem_pulse_confirmed",
                    user_id="rahul_mumbai_demo",
                    memory_type="vital",
                    key="pulse",
                    value="72 bpm",
                    confidence=0.98,
                    classification="CONFIRMED",
                    source_context="Cardiovascular resting pulse rhythm",
                    confirmed_at=datetime.datetime.utcnow(),
                ),
                memory_model.HealthMemory(
                    id="mem_nebulisation_confirmed",
                    user_id="rahul_mumbai_demo",
                    memory_type="treatment",
                    key="budesal_nebulisation",
                    value="Budesal (Budesonide) nebulisation taken for cold and fever.",
                    confidence=0.95,
                    classification="CONFIRMED",
                    source_context="Logged on 22 Sep 2026",
                    confirmed_at=datetime.datetime.utcnow(),
                ),
                report_model.Report(
                    user_id="rahul_mumbai_demo",
                    file_url="#",
                    title="Complete Blood Count (CBC)",
                    category="lab",
                    facility="KEM Hospital Mumbai",
                    summary="Hemoglobin recovered to 13.1 g/dL (within healthy range 13.0-17.0 g/dL).",
                    ocr_text="Hemoglobin: 13.1 g/dL, WBC: 7.4 thou/uL, Platelets: 245 thou/uL",
                    biomarkers='{"hemoglobin": 13.1, "blood_sugar": 92}',
                ),
                chat_model.ChatEpisode(
                    id="ep_nebulisation_log",
                    user_id="rahul_mumbai_demo",
                    title="Nebulisation & Cold Recovery",
                    summary="Logged Budesal nebulisation for cold and fever relief.",
                    tags="Nebulisation, Budesal, Respiratory",
                ),
            ])
            db.commit()
            print("[DB] Auto-seeded demo profile 'rahul_mumbai_demo' & baseline clinical memories.")
    except Exception as e:
        print(f"⚠️ Auto-seed notice: {e}")
        db.rollback()
    finally:
        db.close()

# Initialize database tables
try:
    Base.metadata.create_all(bind=engine)
    if IS_SQLITE:
        with engine.connect() as conn:
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(health_memories);")).fetchall()]
            if "session_id" not in cols:
                conn.execute(text("ALTER TABLE health_memories ADD COLUMN session_id VARCHAR(255);"))
                conn.commit()
    else:
        with engine.connect() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS is_abha_verified INT DEFAULT 1;"))
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS abha_address VARCHAR(100) DEFAULT 'rahul.sharma@abdm';"))
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS abha_verified_at TIMESTAMP;"))
            conn.execute(text("ALTER TABLE health_memories ADD COLUMN IF NOT EXISTS session_id VARCHAR(255);"))
            conn.commit()
    _ensure_demo_seed()
except Exception as e:
    print(f"⚠️ Notice: DB initialization notice: {e}")

app = FastAPI(title="Arogya Setu AI Health Chatbot Backend")
app.add_middleware(RequestIDMiddleware)
register_exception_handlers(app)
print("[INFO] Backend service is initializing...")

# Middleware
settings = get_settings()
allowed_origins = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]
for extra_origin in [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8080",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://arogyasetu-zeta.vercel.app",
    "https://arogya-setu-wisprflowxscaler-production.up.railway.app",
    "https://aihealthsolution-leadsphere-production.up.railway.app",
    "https://aihealthsolution-leadsphere.vercel.app",
    "https://ai-health-solution-leadsphere.vercel.app",
    "https://ai-health-solution-lead-sphere.vercel.app",
]:
    if extra_origin not in allowed_origins:
        allowed_origins.append(extra_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"^https?:\/\/([a-zA-Z0-9_\-]+\.)*(vercel\.app|railway\.app|localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup event to load RAG index
@app.on_event("startup")
def startup_event():
    # 1. Fetch schemes from DB
    schemes_list = []
    try:
        db = next(get_db())
        schemes = db.query(SchemeCache).all()
        # 2. Convert to list
        schemes_list = [
            {
                "title": s.name or "Untitled Scheme",
                "eligibility": s.eligibility or "Contact department for eligibility",
                "description": s.benefits or "Details pending",
                "benefits": (s.benefits or "").split(",") if s.benefits else ["Comprehensive Care"],
                "steps": (s.steps or "").split(",") if s.steps else ["Contact department"],
                "documents": (s.documents or "").split(",") if s.documents else ["Aadhaar Card"],
                "timeline": s.timeline or "Variable",
                "apply_url": getattr(s, 'official_link', "https://www.india.gov.in/my-government/schemes")
            } for s in schemes
        ]
    except Exception as e:
        print(f"⚠️ Notice: Remote DB scheme query fallback: {e}")
    
    # 3. If DB is empty, use sample data for initial indexing
    if not schemes_list:
        schemes_list = [
            {
                "title": "Ayushman Bharat Pradhan Mantri Jan Arogya Yojana (PM-JAY)",
                "eligibility": "BPL card holders, low-income families",
                "description": "Rs 5 Lakh per family per year coverage",
                "benefits": ["Rs 5 Lakh Coverage", "Cashless Hospitalization"],
                "steps": ["Apply at CSC center", "Verify Aadhar"],
                "documents": ["Aadhar Card", "Ration Card"],
                "timeline": "Instant after verification",
                "apply_url": "https://pmjay.gov.in/"
            },
            {
                "title": "Long Term Fellowship under the Human Resource Development Programme for Health Research",
                "eligibility": "Indian citizens with MD/MS/MDS/PhD degree and below 45 years of age.",
                "description": "Financial support for research and training in India or abroad.",
                "benefits": ["Stipend", "Research Grant"],
                "steps": ["Register on the portal", "Upload research proposal", "Submit recommendation letters", "Online interview"],
                "documents": ["Academic Certificates", "Research Abstract", "NO Objection Certificate", "Aadhaar Card"],
                "timeline": "3-6 Months after application",
                "apply_url": "https://dhr.gov.in/fellowship/long-term-fellowship"
            }
        ]
    
    # 4. Initialize FAISS index
    rag_service.initialize_index(schemes_list)

    # 5. Warm up FastEmbed model only when Qdrant Cloud is configured
    try:
        from .services.qdrant_service import qdrant_service
        if qdrant_service.client is not None:
            qdrant_service._load_embedder()
            print(" FastEmbed model warmed up successfully.")
    except Exception as e:
        print(f"⚠️ FastEmbed warmup notice: {e}")

    # 6. Pre-warm authentic Indian neural voice greetings asynchronously for instant Voice AI startup
    try:
        import asyncio
        from .services.voice_service import IndicTTSService
        asyncio.create_task(IndicTTSService.warmup_indian_greetings())
    except Exception as e:
        print(f"⚠️ Indian TTS greeting warmup notice: {e}")

# Include Routers with /api prefix as expected by frontend
app.include_router(chat_routes.router, prefix="/api", tags=["Chat"])
app.include_router(vitals_routes.router, prefix="/api", tags=["Vitals"])
app.include_router(analysis_routes.router, prefix="/api", tags=["Analysis"])
app.include_router(scheme_routes.router, prefix="/api", tags=["Schemes"])
app.include_router(search_routes.router, prefix="/api", tags=["Search"])
app.include_router(voice_routes.router, prefix="/api", tags=["Voice"])
app.include_router(translation_routes.router, prefix="/api", tags=["Translation"])
app.include_router(auth_routes.router, prefix="/api", tags=["Auth"])
app.include_router(profile_routes.router, prefix="/api", tags=["Profile"])
app.include_router(appointment_routes.router, prefix="/api", tags=["Appointments"])
app.include_router(abha_routes.router, prefix="/api", tags=["ABDM"])
app.include_router(blood_routes.router, prefix="/api", tags=["Blood Accessibility"])

@app.get("/")
@app.get("/health")
def health_check():
    return {"status": "ok", "service": "SevaSetu Backend"}

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)


# reloading...
