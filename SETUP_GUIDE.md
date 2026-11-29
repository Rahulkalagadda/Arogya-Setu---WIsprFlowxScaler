# SevaSetu Awaaz — Setup Guide, Docker Compose & Package Versions

This guide explains how to launch **SevaSetu AI / SevaSetu Awaaz** with **one command using Docker Compose** (no `.env` file or secret keys required) or locally from source, along with the full verified package & version matrix.

---

## 1. One-Command Startup with Docker Compose (Recommended)

### Prerequisites
- **Docker** (`24.0+`) & **Docker Compose v2** (`docker compose`)

### Launch Command
From the repository root:

```bash
docker compose up --build
```

### Exposed Ports & URLs
| Service | Container | Port Mapping | URL | Notes |
|---|---|---|---|---|
| **Frontend + Reverse Proxy** | `sevasetu-frontend` | `3000:3000` | `http://localhost:3000` | Serves the React SPA via Nginx `1.27-alpine` and proxies `/api/*` + WebSockets to `backend:8000`. |
| **Voice AI (No Login)** | `sevasetu-frontend` | `3000:3000` | `http://localhost:3000/voice` | Full-screen SevaSetu Awaaz dark glass voice modal. |
| **Clinic Receptionist Desk** | `sevasetu-frontend` | `3000:3000` | `http://localhost:3000/receptionist` | Receptionist queue for patient symptom summaries and slot/token assignment. |
| **Backend API Gateway** | `sevasetu-backend` | `8000:8000` | `http://localhost:8000/docs` | FastAPI + Uvicorn ASGI server (`GET /health` healthcheck). |

### Keyless & Zero-`.env` Behavior
- **No `.env` file is required**: `docker-compose.yml` uses safe `${VAR:-default}` fallbacks and stores SQLite data in a persistent named Docker volume (`sevasetu_data:/app/data`).
- **No secret keys are required**: If `GROQ_API_KEY` is omitted or empty:
  - Both containers start cleanly and render the full landing page (`http://localhost:3000`), Voice AI modal (`/voice`), Clinic Receptionist Desk (`/receptionist`), Offline First-Aid Pocketbook (`/offline-first-aid`), and Demo Login (`/login` → `rahul@sevasetu.in`).
  - Deterministic features continue working locally without keys: phonetic medication cleanup (`budesel` → `Budesal`, `paracitamol` → `Paracetamol`), Marathi/Hindi marker disambiguation, multilingual **108** emergency bypass, `< 2` meaningful-word clarification prompts, strict active-session isolation, and clinic receptionist handoffs.
  - Endpoints/UI requiring `GROQ_API_KEY` (LLM conversational reasoning, Whisper cloud STT, vision scan analysis) display a clear **`"GROQ_API_KEY not set"`** notice instead of crashing.
- **Optional keys**: Copy [`.env.example`](.env.example) to `.env` (or pass environment variables inline, e.g. `GROQ_API_KEY=... docker compose up --build`) to enable Groq LLM inference (`openai/gpt-oss-20b`), Groq Whisper STT (`whisper-large-v3`), Qdrant Cloud, or PostgreSQL.

---

## 2. Environment Variables Reference (`.env.example`)

| Variable | Default / Placeholder | Required? | Purpose |
|---|---|---|---|
| `GROQ_API_KEY` | `""` (`your_groq_api_key_here`) | Optional | Enables Groq LPU LLM responses and Groq Whisper STT. App runs in keyless mode when unset. |
| `AI_MODEL` | `openai/gpt-oss-20b` | Optional | Primary Groq LLM model ID. |
| `VISION_MODEL` | `qwen/qwen3.8-27b` | Optional | Multimodal vision model ID for diagnostic image scans. |
| `DATABASE_URL` | `sqlite:////app/data/sevasetu_local.db` | Optional | PostgreSQL/MySQL/SQLite URL; falls back to SQLite automatically if unreachable. |
| `SECRET_KEY` | `sevasetu-local-dev-secret-change-in-prod` | Optional | JWT signing key. |
| `ALLOWED_ORIGINS` | `http://localhost:3000,...` | Optional | Comma-separated CORS origins. |
| `VOICE_ENABLE_INDIC_AI` | `false` (Compose) / `true` (local) | Optional | Enables optional self-hosted VEXYL-STT (`:8002`) and Svara-TTS (`:8001`) probes. |
| `VOICE_FALLBACK_TO_GROQ` | `true` | Optional | Falls back to Groq Whisper STT when VEXYL-STT is offline. |
| `QDRANT_URL` / `QDRANT_API_KEY` | `""` | Optional | Enables Qdrant Cloud semantic hospital/scheme/Jan Aushadhi search. |
| `CLOUDINARY_*` | `""` | Optional | Enables cloud upload for medical scan images. |
| `VITE_API_BASE_URL` | `/api` | Optional | Frontend API base URL (built into Vite bundle; `/api` works seamlessly behind Nginx on `:3000`). |

---

## 3. Local Bare-Metal Development Setup (Without Docker)

### Prerequisites
- **Python**: `3.11+` (tested with `3.13` locally and `3.11-slim` in Docker)
- **Node.js**: `20+` (tested with `v24.21.0` locally and `node:20-alpine` in Docker) & **npm**

### Backend (`http://127.0.0.1:8000`)
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend (`http://localhost:5173`)
```powershell
cd AI-Health-Chatbot-n8n-main
npm ci
npm run dev -- --host 0.0.0.0 --port 5173
```

---

## 4. Verified Packages & Versions

### Docker Runtime Images
| Image | Version / Tag | Role |
|---|---|---|
| `python` | `3.11-slim` | Backend builder & runtime container (with `libpq5`, `tesseract-ocr`) |
| `node` | `20-alpine` | Frontend Vite production build stage |
| `nginx` | `1.27-alpine` | Production static SPA server & `/api/` + WebSocket reverse proxy on port `3000` |

### Backend Python Packages (`backend/requirements.txt`, verified in `venv`)
| Package | Verified Version | Purpose |
|---|---|---|
| `fastapi` | `0.141.1` | REST & WebSocket API framework |
| `uvicorn` | `0.53.0` | ASGI server with WebSocket support |
| `gunicorn` | `23.x` / latest | Optional multi-worker WSGI/ASGI process manager |
| `SQLAlchemy` | `2.0.54` | ORM & SQLite/PostgreSQL persistence (`HealthMemory`, `ClinicHandoff`, `ChatEpisode`, `User`) |
| `alembic` | latest | Database schema migrations |
| `psycopg2-binary` | `2.9.13` | PostgreSQL driver |
| `pydantic` | `2.13.5` | Request/response validation (`pydantic-settings 2.15.0`, `email-validator 2.3.0`) |
| `python-dotenv` | `1.2.3` | `.env` file loading |
| `groq` | `1.7.0` | Groq LPU chat & Whisper STT client (lazily initialized) |
| `edge-tts` | `7.3.1` | Indian neural TTS streaming (`Swara`, `Aarohi`, `Shruti`, `NeerjaExpressive`, `Prabhat`, `Madhur`) |
| `websockets` | `17.4` | WebSocket bridge for streaming STT |
| `kokoro-onnx` | `0.6.1` | Optional local ONNX voice synthesis fallback (`onnxruntime 1.32.0`) |
| `aiohttp` | `3.14.5` | Persistent Edge TTS WebSocket connection pool |
| `httpx` | `0.28.1` | Async HTTP client & FastAPI TestClient |
| `certifi` | `2026.7.22` | TLS root CA bundle for streaming TTS |
| `qdrant-client` | `1.19.1` | Optional Qdrant Cloud vector database client |
| `fastembed` | latest | Optional dense embeddings for semantic search |
| `numpy` | `2.5.3` | Audio/numeric processing |
| `pypdf` | `6.19.0` | PDF lab report text extraction |
| `pytesseract` | `0.3.13` | Image OCR wrapper (`pillow 12.3.0`) |
| `cloudinary` | `1.46.2` | Optional medical image storage |
| `python-multipart` | `0.0.32` | Multipart audio/file uploads |
| `python-jose` | `3.5.0` | JWT auth tokens (`cryptography 50.0.1`, `passlib 1.7.4`, `bcrypt 5.0.0`) |
| `redis` | `8.1.0` | Optional vitals telemetry cache |

### Frontend Node Packages (`AI-Health-Chatbot-n8n-main/package.json`)
| Package | Declared Range | Purpose |
|---|---|---|
| `react` / `react-dom` | `^18.3.1` | Core UI runtime |
| `react-router-dom` | `^6.30.1` | Client routing (`/`, `/voice`, `/receptionist`, `/chat`, `/dashboard`, `/appointment`, etc.) |
| `typescript` | `^5.8.3` | Static type checking |
| `vite` | `^5.4.19` | Bundler (`@vitejs/plugin-react-swc ^3.11.0`) |
| `tailwindcss` | `^3.4.17` | Utility styling (`tailwindcss-animate ^1.0.7`, `@tailwindcss/typography ^0.5.16`) |
| `lucide-react` | `^0.462.0` | UI icon system |
| `@tanstack/react-query` | `^5.83.0` | Async state caching |
| `recharts` | `^2.15.4` | Vitals & biomarker charts |
| `@supabase/supabase-js` | `^2.117.1` | Optional OAuth/auth client |
| `react-markdown` / `remark-gfm` | `^10.1.0` / `^4.0.1` | Clinical chat markdown rendering |
| `react-hook-form` / `zod` | `^7.61.1` / `^3.25.76` | Form validation (`@hookform/resolvers ^3.10.0`) |
| `sonner` | `^1.7.4` | Toast & alert chimes |
| `@radix-ui/*` | `^1.1.x`–`^2.2.x` | Accessible UI primitives (`dialog`, `select`, `tabs`, `tooltip`, etc.) |

---

## 5. Verification Commands

Run backend automated tests (works even without `GROQ_API_KEY` for deterministic/keyless tests, and runs live LLM intake checks when `GROQ_API_KEY` is set):

```powershell
# Test keyless startup (empty GROQ_API_KEY, no .env)
$env:GROQ_API_KEY=""
backend\venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from fastapi.testclient import TestClient; from app.main import app; c = TestClient(app); print(c.get('/health').json()); print(c.get('/api/voice/status').json())"

# Run full voice & clinic pipeline test suite
backend\venv\Scripts\python.exe backend\test_voice_pipeline.py

# Typecheck & build frontend
cd AI-Health-Chatbot-n8n-main
npx tsc --noEmit
npm run build
```
