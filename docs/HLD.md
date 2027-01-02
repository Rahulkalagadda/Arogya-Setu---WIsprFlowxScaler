# Arogya Setu — High-Level Design (HLD)

> This document reflects the **actual implemented architecture** in this repository (`AI-Health-Chatbot-n8n-main/` + `backend/` + `docker-compose.yml`). Legacy internal IDs (`sevasetu-*`) remain only where required for backward compatibility.

---

## 1. Purpose & Scope

**Arogya Setu** is a low-bandwidth, voice-first AI healthcare access platform for citizens in India. It combines:
- Multilingual voice & text triage (English, Hinglish, Hindi, Marathi, Telugu, plus Indic script bridging for Odia/Punjabi),
- Health-only safety guardrails & immediate **108** emergency SOS bypass,
- Structured clinic intake with receptionist queue handoff & token assignment,
- Medical report upload (client-side compression + Laplacian blur gate + OCR/vision analysis),
- Ayushman Bharat / ABDM (ABHA) identity workflows, time-bound doctor consent passes, and HL7 FHIR R4 bundle export,
- Government welfare scheme discovery & PM-JAY status check,
- Blood bank availability, ABO/RhD compatibility matrix, NBTC eligibility calculator, and emergency blood SOS broadcasts,
- Wearable vitals telemetry with in-memory/Redis fallback and clinical threshold alerts,
- 100% offline emergency first-aid pocketbook via Service Worker.

**Non-Goals (Explicit Clinical Boundary):** Arogya Setu does not diagnose diseases, prescribe medication, or replace emergency medical care.

---

## 2. Requirements

### Functional Requirements
| ID | Capability | Primary Endpoint / Module |
| :--- | :--- | :--- |
| FR-1 | Health-only chat & voice triage with 108 emergency bypass | `POST /api/chat`, `guardrail_service.py` |
| FR-2 | Streaming speech-to-text & phonetic medical normalization | `WS /api/voice/stream-stt`, `POST /api/voice/wispr-clean` |
| FR-3 | Clinic intake summary & receptionist slot/token assignment | `POST /api/voice/clinic-handoff`, `GET /api/voice/clinic-queue`, `POST /api/voice/clinic-queue/{id}/assign-slot` |
| FR-4 | Auth (signup/login/OAuth sync), profile & health memory CRUD | `/api/auth/*`, `/api/profile/*` |
| FR-5 | Lab report clarity gate, OCR/vision analysis & Health Vault | `POST /api/analysis`, `/api/reports/*` |
| FR-6 | ABHA enrollment/verification, consent passes & FHIR R4 export | `/api/abha/*` |
| FR-7 | Blood bank search, ABO/RhD compatibility, donor eligibility & SOS | `/api/blood/*` |
| FR-8 | Vitals streaming, batch sync, manual override & alerts | `/api/vitals/*` |
| FR-9 | Healthcare directory, Jan Aushadhi & welfare schemes RAG | `/api/search`, `/api/directory`, `/api/schemes`, `/api/pmjay/check-status` |
| FR-10 | Offline emergency first-aid protocols | `public/sw.js`, `src/data/firstAidData.ts` |

### Non-Functional Requirements
- **Keyless / Resilient Boot**: Starts locally via `docker compose up --build` with zero `.env` or API keys; optional LLM/STT endpoints return explicit `503 SERVICE_UNAVAILABLE` rather than crashing or hanging.
- **Offline Tolerance**: Automatic PostgreSQL → SQLite DB fallback, Redis → in-memory telemetry buffer, Qdrant → in-memory scheme metadata catalog, Service Worker cached emergency first-aid guides.
- **Safety & Privacy**: Health-only Tier-0 regex firewall before LLM calls; strict `session_id` scoping prevents allergy/symptom bleed across guest voice consultations; sanitized error envelopes (`X-Request-ID`, no leaked stack traces or SQL strings).
- **Predictable Error Semantics**: Standardized JSON error contract across `400`, `401`, `403`, `404`, `409`, `422`, `500`, `502`, and `503`.
- **Portability & CI**: Multi-stage Docker builds (non-root backend runtime, Nginx reverse proxy) + GitHub Actions verification.

---

## 3. System Architecture

```mermaid
flowchart TD
    User([Citizen / Receptionist]) -->|HTTPS / Audio / Upload| PWA["React 18 + Vite PWA\n(Vercel or Nginx :3000)"]
    PWA -.->|Offline Fallback| SW["Service Worker\n(sw.js + firstAidData.ts)"]
    PWA -->|"REST /api/* & WS /api/voice/stream-stt"| Gateway["Nginx Reverse Proxy (:3000)\n(local Docker)"]
    Gateway --> API["FastAPI Gateway (:8000)\nRequestIDMiddleware + Global Exception Handlers"]

    subgraph CoreServices["Domain Services Layer (backend/app/services/)"]
        Guardrail["GuardrailService\n(Tier-0 Health Firewall + 108 SOS)"]
        Voice["IndicSTTService / IndicTTSService\nWisprMedicalCleaner"]
        Intake["ClinicIntakeService\n& MemoryService"]
        Clinical["AbhaService / BloodService\nImageQualityService / ReminderService"]
        Search["RAGService / QdrantService"]
        Telemetry["RedisVitalsService"]
        AI["AIService / OCRService"]
    end

    API --> Guardrail
    API --> Voice
    API --> Intake
    API --> Clinical
    API --> Search
    API --> Telemetry
    API --> AI

    subgraph DataAndExternal["Persistence & External Providers (with Graceful Fallbacks)"]
        DB[("PostgreSQL (Supabase)\nFallback: Local SQLite")]
        Redis[("Redis Cache (optional)\nFallback: In-Memory Buffer")]
        Qdrant[("Qdrant Cloud Vector DB\nFallback: In-Memory Catalog")]
        Groq["Groq LPU API\n(LLM + Whisper STT, optional)"]
        TTS["Edge Neural TTS / Svara-TTS\n(Fallback: Browser Speech)"]
        Cloud["Cloudinary CDN\n(Optional Scan Storage)"]
    end

    Intake --> DB
    Clinical --> DB
    Telemetry --> Redis
    Search --> Qdrant
    AI --> Groq
    Voice --> Groq
    Voice --> TTS
    AI --> Cloud
```

---

## 4. Voice & Clinical Safety Request Flow

```mermaid
sequenceDiagram
    actor U as Citizen
    participant UI as React Voice Modal
    participant WS as WS /api/voice/stream-stt
    participant Chat as POST /api/chat
    participant G as GuardrailService
    participant M as MemoryService (session_id)
    participant I as ClinicIntakeService
    participant LLM as AIService (Groq optional)
    participant TTS as IndicTTSService

    U->>UI: Speaks (16 kHz PCM audio)
    UI->>WS: Binary PCM chunks + finish frame
    WS->>WS: RMS speech-energy & fan-hum gate
    WS->>WS: Whisper STT (or interim fallback) + Wispr phonetic cleanup
    WS->>WS: Marathi/Hindi disambiguation + unsupported-language check
    WS-->>UI: final transcript + detected_language

    UI->>Chat: message + session_id + is_voice_mode
    Chat->>G: Tier-0 health-only firewall & 108 SOS check
    alt Off-topic query
        G-->>Chat: OUT_OF_DOMAIN localized refusal
    else Life-threatening emergency
        G-->>Chat: Emergency 108 bypass response (no LLM latency)
    else Valid health query
        Chat->>M: Load strictly session-scoped allergies/context
        Chat->>I: Update intake stage if appointment intent detected
        Chat->>LLM: Clinical guidance (when GROQ_API_KEY configured)
    end
    Chat->>TTS: Synthesize spoken reply (or graceful fallback)
    Chat-->>UI: Structured JSON response + inline audio + X-Request-ID
```

---

## 5. Deployment Topology

| Environment | Frontend | Backend | Database | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Local Docker Compose** | `nginx:1.27-alpine` on `:3000` (proxies `/api/` & WS) | `python:3.11-slim` non-root `appuser` on `:8000` | Named volume `sevasetu_data:/app/data/sevasetu_local.db` | Keyless boot; healthcheck-gated `depends_on` |
| **Production (Cloud)** | Vercel Edge CDN (`VITE_API_BASE_URL`) | Railway containerized FastAPI (`$PORT`) | Supabase PostgreSQL (`ap-south-1` pooler) | Qdrant Cloud, Groq LPU, Cloudinary via env vars |
| **CI (`GitHub Actions`)** | Node 20 (`tsc`, ESLint, Vitest, `vite build`) | Python 3.11 (`ruff`, `pytest -m unit/integration`, `pytest-cov`) | Isolated temp SQLite per run | `docker compose config`, image builds, secret hygiene |

---

## 6. Reliability, Security & Observability

1. **Graceful Degradation Matrix**
   - Unreachable PostgreSQL → automatic local SQLite store (`app/config/db.py`).
   - Missing `GROQ_API_KEY` → deterministic triage, guardrails, phonetic cleanup, ABHA, Blood Bank, Reminders, and Clinic Handoff stay online; LLM-only endpoints (`/api/translate`, `/api/voice/transcribe`) fail honestly with `503 SERVICE_UNAVAILABLE`.
   - Unreachable Qdrant Cloud → `RAGService` falls back to its synchronized in-memory scheme catalog.
   - Missing Redis → `RedisVitalsService` seamlessly uses an in-process dictionary buffer.
2. **Security Controls**
   - Passwords hashed with `bcrypt` directly (`app/utils/security.py`, `app/services/auth_service.py`; fixed `passlib` + `bcrypt 5.0` incompatibility).
   - JWT tokens signed via `HS256` with configurable `SECRET_KEY` and expiration.
   - Doctor consent passes enforce time-bound expiry (`valid_until`) + PIN validation (`403 CONSENT_DENIED`).
   - Docker backend runs as non-root `appuser`.
   - `.gitignore` and CI hygiene job block `.env`, `*.pem`, `*.key`, `credentials*.json`, and `*.db`.
3. **Observability**
   - `RequestIDMiddleware` attaches/echoes `X-Request-ID` on every response and includes `request_id` in every JSON error payload.
   - `GET /health` endpoint powers both Docker `HEALTHCHECK` and orchestrator readiness checks.
   - Automated coverage (`backend/coverage.xml`, frontend `coverage-summary.json`) uploaded as CI artifacts and summarized via `scripts/quality_report.py`.

---

## 7. Known Scaling Limits & Evolution Roadmap

Being transparent about current trade-offs:
- **In-memory state in `BloodService` / `AbhaService._ABHA_OTP_SESSIONS` / `RedisVitalsService` fallback**: Single-process safe today; multi-replica horizontal scaling requires moving active SOS, donor lists, and OTP sessions into PostgreSQL/Redis.
- **No distributed rate limiting or auth middleware on every route**: Adding API rate limiting (e.g., SlowAPI + Redis) and enforcing JWT bearer auth across mutating `/profile`, `/reports`, and `/appointments` routes is the highest-priority production hardening step.
- **TTS Naturalness**: Edge neural TTS works zero-cost, while optional Svara-TTS / Sarvam AI Bulbul endpoints provide more natural Indic prosody when deployed.
- **Lint & Coverage Debt**: Pre-existing frontend ESLint warnings/errors and backend unused imports are tracked advisories in CI; migrating legacy modules incrementally raises strict quality gates.
