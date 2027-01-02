# Arogya Setu — Low-Level Design (LLD)

> Grounded directly in the source files under `backend/app/` and `AI-Health-Chatbot-n8n-main/src/`.

---

## 1. Module & Component Decomposition

### Backend (`backend/app/`)
| Layer | File(s) | Responsibility |
| :--- | :--- | :--- |
| **Bootstrap & Middleware** | `main.py`, `config/settings.py`, `config/db.py` | FastAPI app wiring, CORS, `RequestIDMiddleware`, resilient PG→SQLite engine, demo seed, startup RAG & TTS hooks |
| **Error & Security Cross-Cutting** | `utils/exceptions.py`, `utils/security.py` | `AppException` hierarchy, global handlers (`400/401/403/404/409/422/500/502/503`), `bcrypt` hashing, `HS256` JWT |
| **Routes (API Layer)** | `routes/{chat,voice,analysis,auth,profile,abha,blood,vitals,appointment,scheme,search,translation}_routes.py` | Pydantic validation, HTTP status mapping, dependency-injected SQLAlchemy sessions |
| **Domain Services** | `services/guardrail_service.py` | Tier-0 health-only regex firewall + multilingual **108** emergency detection |
| | `services/voice_service.py` | PCM RMS noise gate, hallucination filter, Indic language detection & Marathi/Hindi disambiguation, phonetic drug cleanup, TTS routing & spoken-reply normalization |
| | `services/intake_service.py` | Appointment intent gate, slot extraction (relation/age/symptoms/duration/meds), confirmation readback, localized spoken slot confirmation |
| | `services/memory_service.py` | 4-tier clinical memory extraction (`CONFIRMED`, `USER_REPORTED`, `INFERRED`, `TEMPORARY`) + strict `session_id` isolation |
| | `services/abha_service.py` | Aadhaar/mobile OTP validation, 14-digit ABHA minting, consent token lifecycle, HL7 FHIR R4 Bundle builder, HIP sync simulator |
| | `services/blood_service.py` | ABO/RhD PRBC & inverted Plasma compatibility, Haversine geo-distance, NBTC/NACO eligibility rules, SOS broadcast & WhatsApp link builder |
| | `services/redis_service.py` | Partial wearable telemetry fusion, clinical threshold alerts (e.g., HR > 120 BPM → `CRITICAL`), 10-min batch sync, Redis/in-memory tier |
| | `services/image_quality_service.py` | Resolution, exposure/brightness, and 2D Laplacian focus variance gate before OCR/vision calls |
| | `services/reminder_service.py` | Duration/clock-time & topic intent parser for Web Audio chime alerts |
| | `services/rag_service.py`, `qdrant_service.py` | Qdrant Cloud semantic search with automatic in-memory metadata catalog fallback |

### Frontend (`AI-Health-Chatbot-n8n-main/src/`)
| Layer | Key Files | Responsibility |
| :--- | :--- | :--- |
| **Entry & Pages** | `pages/Landing.tsx`, `Login.tsx`, `Signup.tsx`, `Dashboard.tsx`, `VoiceAwaaz.tsx`, `ReceptionistDesk.tsx`, `BloodBankFinder.tsx`, `OfflineFirstAid.tsx` | Responsive UI, routing, language switching, voice modal launcher |
| **API & Service Layer** | `services/api.ts`, `services/bloodService.ts` | Fetch wrappers handling `200/201`, surfacing `detail` on `4xx/5xx`, safe offline fallbacks |
| **Media & Offline Utils** | `utils/audioPlaybackManager.ts`, `utils/imageCompressor.ts`, `data/firstAidData.ts`, `public/sw.js` | Single-channel TTS audio guard, HTML5 Canvas image compression, multilingual emergency protocols |

---

## 2. Entity-Relationship Diagram (SQLAlchemy Models)

```mermaid
erDiagram
    USERS ||--o{ CHAT_EPISODES : starts
    USERS ||--o{ CHAT_HISTORY : sends
    CHAT_EPISODES ||--o{ CHAT_HISTORY : groups
    USERS ||--o{ HEALTH_MEMORIES : owns
    USERS ||--o{ REPORTS : uploads
    USERS ||--o{ APPOINTMENTS : books
    USERS ||--o{ CONSENT_SHARES : grants
    USERS ||--o{ CLINIC_HANDOFFS : submits
    BLOOD_BANKS ||--o{ BLOOD_STOCKS : holds

    USERS {
        string id PK
        string name
        string email UK
        string hashed_password
        string role
        string blood_group
        string district
        string abha_id
        string allergies
        string conditions
    }
    CHAT_EPISODES {
        string id PK
        string user_id FK
        string title
        text summary
        string tags
        datetime created_at
    }
    CHAT_HISTORY {
        int id PK
        string user_id FK
        string episode_id FK
        text message
        text response
        string language
    }
    HEALTH_MEMORIES {
        string id PK
        string user_id FK
        string session_id "Strict voice isolation"
        string memory_type "allergy|vital|condition|treatment|prescription"
        string key
        text value
        float confidence
        string classification
    }
    REPORTS {
        int id PK
        string user_id FK
        string title
        string category
        string facility
        text biomarkers
        text summary
        text ocr_text
        string file_url
    }
    APPOINTMENTS {
        int id PK
        string user_id FK
        string patient_name
        string facility_name
        datetime appointment_date
        string phone_number
        string status
    }
    CLINIC_HANDOFFS {
        string id PK
        string session_id UK
        string user_id FK
        string patient_label
        string patient_age
        string language
        text chief_complaints
        text verified_allergies
        string status
        string queue_token
        string assigned_slot
    }
    CONSENT_SHARES {
        string id PK
        string user_id FK
        string pass_code
        string doctor_name
        text document_ids
        text document_titles
        datetime valid_until
    }
    BLOOD_BANKS {
        string id PK
        string name
        string state
        string district
        float latitude
        float longitude
    }
    BLOOD_STOCKS {
        int id PK
        string blood_bank_id FK
        string component_type
        string blood_group
        int units_available
    }
```

---

## 3. Core Service Relationships

```mermaid
classDiagram
    class AppException {
        +int status_code
        +str error_code
        +str message
        +Any details
    }
    class BadRequestError
    class UnauthorizedError
    class ForbiddenError
    class NotFoundError
    class ConflictError
    class ExternalServiceError
    class ServiceUnavailableError

    AppException <|-- BadRequestError : 400
    AppException <|-- UnauthorizedError : 401
    AppException <|-- ForbiddenError : 403
    AppException <|-- NotFoundError : 404
    AppException <|-- ConflictError : 409
    AppException <|-- ExternalServiceError : 502
    AppException <|-- ServiceUnavailableError : 503

    class GuardrailService {
        +check_intent(query, lang_code, is_voice_mode, style_hint) dict
    }
    class IndicSTTService {
        +detect_language_code(text, whisper_lang, recent_language) str
        +has_speech_energy(pcm_bytes, min_rms) bool
        +filter_hallucination(text) str
    }
    class ClinicIntakeService {
        +has_appointment_intent(text) bool
        +build_intake_state(turns, session_allergies, ...) dict
        +build_spoken_slot_confirmation(...) str
    }
    class MemoryService {
        +extract_candidate_memory(message) dict
        +record_user_reported_memory(db, user_id, cand, session_id)
        +get_session_scoped_health_context(db, session_id) str
    }
    class BloodService {
        +haversine_distance(lat1, lon1, lat2, lon2) float
        +get_compatibility(blood_group, component_type) dict
        +calculate_donor_eligibility(gender, last_donation_date, weight_kg) dict
        +create_sos_request(payload) dict
        +fulfill_sos(sos_id) bool
    }
```

---

## 4. State Machines

### A. Clinic Intake & Receptionist Handoff Lifecycle
```mermaid
stateDiagram-v2
    [*] --> qa : General health question (no booking intent)
    [*] --> gathering : Explicit appointment / doctor-visit intent
    gathering --> summary_readback : Symptoms + duration + (age or 2nd turn)
    summary_readback --> confirmed : Patient confirms ("haan sahi hai" / "confirm")
    confirmed --> Confirmed_And_Sent : POST /api/voice/clinic-handoff (201)
    Confirmed_And_Sent --> Confirmed_And_Sent : Re-send same session_id (200 update)
    Confirmed_And_Sent --> Slot_Assigned : POST /api/voice/clinic-queue/{id}/assign-slot
    Slot_Assigned --> [*]
```

### B. Emergency Blood SOS Lifecycle
```mermaid
stateDiagram-v2
    [*] --> ACTIVE : POST /api/blood/sos (201)
    ACTIVE --> FULFILLED : POST /api/blood/sos/{id}/fulfill (200)
    FULFILLED --> [*]
```

---

## 5. Canonical Error Envelope & HTTP Status Code Contract

All non-2xx responses emitted by FastAPI (`backend/app/utils/exceptions.py`) conform to:

```json
{
  "status": "error",
  "error_code": "CONFLICT",
  "message": "User with this email already exists.",
  "detail": "User with this email already exists.",
  "request_id": "a1b2c3d4e5f6"
}
```
Validation errors (`422`) additionally include `"errors": [{"field", "message", "type"}]`. Every response (success or error) carries `X-Request-ID`.

| HTTP Code | `error_code` | Trigger / Example Endpoints |
| :--- | :--- | :--- |
| `200 OK` | — | Reads, updates, login, idempotent clinic handoff update, SOS fulfill |
| `201 Created` | — | `POST /auth/signup`, `POST /blood/sos`, `POST /blood/donors`, `POST /appointments`, `POST /reports/{userId}`, new `POST /voice/clinic-handoff` |
| `400 Bad Request` | `BAD_REQUEST` | Blank `/chat`, `/translate`, `/voice/synthesize`, or `/pmjay/check-status` ID; invalid blood group; weight ≤ 0 or invalid gender; empty uploaded audio file; malformed Aadhaar/mobile/ABHA ID |
| `401 Unauthorized` | `UNAUTHORIZED` / `INVALID_OTP` | Bad login credentials, unknown user, mismatched or expired ABHA OTP |
| `403 Forbidden` | `FORBIDDEN` / `CONSENT_DENIED` | Wrong consent pass PIN or expired doctor consent pass |
| `404 Not Found` | `NOT_FOUND` / `CONSENT_NOT_FOUND` | Missing user, memory, blood SOS, clinic handoff, or consent pass |
| `409 Conflict` | `CONFLICT` | Duplicate email on signup or SQLAlchemy `IntegrityError` |
| `422 Unprocessable Entity` | `VALIDATION_ERROR` | Pydantic schema/type violation (`RequestValidationError`) |
| `500 Internal Server Error` | `INTERNAL_SERVER_ERROR` / `DATABASE_ERROR` | Unhandled server exception (sanitized; no stack trace or connection string leaked) |
| `502 Bad Gateway` | `BAD_GATEWAY` | Upstream Groq LLM/STT provider failure |
| `503 Service Unavailable` | `LLM_NOT_CONFIGURED` / `STT_NOT_CONFIGURED` / `DATABASE_UNAVAILABLE` | Missing `GROQ_API_KEY` on `/translate` or `/voice/transcribe` (when VEXYL offline), or SQLAlchemy `OperationalError` |

*(Intentional graceful fallback: `POST /api/voice/synthesize` returns `200 {"status": "fallback"}` when server-side TTS is unavailable so the browser seamlessly switches to client Web Speech synthesis.)*

---

## 6. Key Algorithms & Thresholds

| Module | Algorithm / Rule | Complexity / Threshold |
| :--- | :--- | :--- |
| `image_quality_service.py` | Resize max dim → `1024px`, grayscale, mean brightness & 3×3 discrete Laplacian variance `[0,1,0; 1,-4,1; 0,1,0]` | $O(W \cdot H)$; rejects width/height `< 120px`, brightness `< 18`, blank (`> 245` & std `< 10`), blur (`var < 6.0`) |
| `voice_service.py` | 16-bit PCM RMS energy & modulation check | Rejects steady fan hum (`has_speech_energy(..., min_rms=95.0) == False`) and hallucinated subtitles |
| `blood_service.py` | Haversine great-circle distance ($R = 6371\,\text{km}$) | $O(1)$ per facility, $O(N \log N)$ sort by distance |
| `blood_service.py` | ABO/RhD compatibility matrix | $O(1)$ hash lookup; plasma rules **invert** PRBC (`O-` universal PRBC donor, `AB+`/`AB-` universal plasma donor) |
| `blood_service.py` | NBTC/NACO voluntary donor deferral | Men: `90 days`, Women: `120 days`, minimum weight: `45.0 kg` |
| `redis_service.py` | Partial vital fusion & safety alerts | Merges non-null fields without clearing prior readings; flags HR `> 120 BPM` as `CRITICAL` |
| `audioPlaybackManager.ts` | Single-channel active element lock | Cancels prior `HTMLAudioElement`, revokes object URL, calls `speechSynthesis.cancel()` on every play |

---

## 7. Failure Modes & Mitigations

- **DB write error during multi-step route**: `db.rollback()` executed before re-raising to `SQLAlchemyError` handlers (`409` / `503` / `500`), preventing partial commits and poisoned sessions.
- **Voice session cross-contamination**: `MemoryService.get_session_scoped_health_context(db, session_id)` filters strictly by `HealthMemory.session_id`, never mixing global demo user allergies into guest voice sessions.
- **Non-health prompt injection**: Tier-0 regex firewall runs before any LLM call across `/api/chat` and `/api/analysis/chat` while preserving health-allowlist phrases (e.g., *"recipe for a low sugar diabetes diet"*).
- **Double-voice TTS echo**: Global singleton lock in `audioPlaybackManager.ts` prevents overlapping browser audio elements.
