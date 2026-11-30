# SevaSetu Awaaz — Multilingual Voice-First Health Communication Assistant

> **Speak naturally. Be understood. Share your concern clearly.**  
> Built for the **Scaler × Wispr Flow Hackathon** on branch `feat/sevasetu-awaaz-redesign`.

SevaSetu Awaaz is a mobile-first, accessible, multilingual voice healthcare communication assistant designed for patients, elderly users, rural/small-town speakers, family caregivers, and ASHA/community helpers across India. It lets people describe symptoms naturally in **Marathi (`mr`)**, **Hindi (`hi`)**, **Hinglish (Roman Hindi-English)**, or **Indian English (`en`)**, catches danger signs immediately, asks gentle clarifying questions (capped at 4 turns), organizes **only user-stated facts** into a plain-language summary, reads the summary aloud for verification, and lets the user confirm, replay, save with separate explicit consent, or share/print the summary.

> **Medical Safety Boundary:** SevaSetu Awaaz is strictly a **communication and pre-visit organization assistant**. It never provides a medical diagnosis, never prescribes treatments or medicine dosages, and cannot detect every emergency—if symptoms feel serious at any point, users must call **112** (National Emergency) or **108** (Ambulance) immediately.

> **Clinic Coordination Scope Notice:** Unrelated hospital/clinic booking, receptionist workflows, ABHA, blood bank, lab analysis, and government scheme modules were removed from the active user journey. Optional clinic coordination (Steps 10–11) remains **isolated, unapproved, and not implemented**.

---

## 1. Key Capabilities

- **End-to-End Voice-First Journey:**  
  `Welcome` → `Language Selection (Auto / Marathi / Hindi / Hinglish / Indian English)` → `Speaker Context (Myself / Family Member / Helping Someone)` → `Start Method (Speak Live / Record Message)` → `Explicit Privacy & Consent Gate` → `Voice Conversation or Single-Turn Recording` → `Transcript Verification & Editing` → `Emergency Screening` → `Intelligent Clarification (max 4 questions)` → `Summary Review, Edit & Audio Read-Aloud` → `User Confirmation` → `Replay / Optional Token-Scoped Save / Explicit Copy-Share-Download-Print`.
- **True Multilingual & Code-Switching Pipeline:**
  - **Auto-detect honesty:** Starts in `"undetermined"` until meaningful patient speech arrives—never defaults to English prematurely.
  - **Session language stability:** Locks onto detected Marathi/Hindi/Hinglish/English across turns while supporting intentional mid-conversation language switches.
  - **Zero Urdu leakage:** Explicitly separates `"ur"` (`[\u0600-\u06FF]`) from `"hi"`, performs automatic `hi` Devanagari rescue re-decoding when Whisper mis-emits Urdu script for Hindi audio, and asks the speaker to repeat if unrecoverable.
  - **Akṣara-aware Hinglish transliteration:** Preserves raw original ASR transcripts while letting users toggle `Auto` / `Devanagari` / `Hinglish` display preferences.
  - **Localized extraction & first-person summaries:** Symptom tags (`ताप`, `बुखार`, `Fever`), field labels (`कालावधी`, `अवधि`, `Duration`, `वय`, `उम्र`, `Age`), and patient-owned narrative summaries all match the active conversation language and speaker perspective.
- **Speech Provider Abstraction & Honest Telemetry:**
  - Primary server STT: `GroqWhisperSTTProvider` (`whisper-large-v3` with medical/Indic prompt + PCM16 silence trimming) behind `SpeechProviderRegistry`, alongside optional `VexylIndicSTTProvider` (`VEXYL IndicConformer`) when self-hosted.
  - Separate client fallback: Browser `Web Speech API` fallback, explicitly labeled in the UI (never disguised as Wispr Flow).
  - Primary TTS: `IndicNeuralTTSProvider` using neural Indian voices (`hi-IN-SwaraNeural`, `mr-IN-AarohiNeural`, `en-IN-NeerjaExpressiveNeural` and male counterparts) with optional Svara / Kokoro adapters.
  - Confidence-gated normalization (`ConfidenceGatedNormalizer`): Normalizes high-confidence medication spellings and flags ambiguous phonetic matches in `uncertain_terms` rather than silently altering clinical terms.
- **Emergency Screening & Interruption:**
  - Deterministic multilingual keyword/phrase screening across English, Hindi, Hinglish, and Marathi (`chest pain`, `breathing difficulty`, `unconscious`, `heavy bleeding`, `stroke signs`, `severe pediatric distress`, etc.) runs synchronously before summarization on every turn and immediately overrides normal flow with `112` / `108` guidance, voice readout, and an explicit non-guarantee disclaimer.
- **Security & Privacy Hardening:**
  - Separate explicit consents for AI voice processing (`consent_granted`) vs optional database saving (`save_consent`).
  - **Cookie + CSRF Ownership Isolation:** Cryptographic owner tokens are issued as `HttpOnly`, `SameSite=Lax` (or `None` + `Secure` in cross-origin prod) cookies (`awaaz_owner`), hashed via SHA-256 into `owner_token_hash`, paired with HMAC-signed CSRF validation (`GET /api/awaaz/csrf` + `X-Awaaz-CSRF`), with one-time migration (`POST /api/awaaz/migrate-legacy-tokens`) from legacy `localStorage` tokens. Raw owner tokens are never returned in JSON or placed in URLs/logs.
  - **Category-Scoped Rate Limiting & Proxy Safety:** Redis-backed shared sliding-window rate limiter (`REDIS_URL`) with safe fallback to single-worker dev memory (`stt: 30/min`, `conversation: 45/min`, `tts: 60/min`, `summary_save: 30/min`, `general: 120/min`), counting even failed requests, ignoring unverified `X-Forwarded-For` headers unless `TRUSTED_PROXY_IPS` matches, plus `10 MB` audio upload cap, `max_length=2000` input bounds, and HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`).
  - **Strict Production Startup Guards:** In `ENVIRONMENT=production`, `Settings.validate_runtime_security()` fails cleanly on startup if `SECRET_KEY` (no weak default!), `DATABASE_URL`, `GROQ_API_KEY`, or explicit `ALLOWED_ORIGINS` are missing; Vite production builds fail clearly if `VITE_API_BASE_URL` is unset (no legacy fallback host).

---

## 2. Preliminary Synthetic STT Benchmark (Limited Scope)

> **Scope Warning:** The benchmark below uses **only 8 clean synthetic `edge-tts` audio clips**. It is a **preliminary synthetic sanity benchmark**, **not** a real-world human speech accuracy benchmark, and must not be cited as clinical or field STT accuracy.

Measured on 8 synthetic non-patient Indian healthcare utterances (`hi_01`–`hi_02`, `hg_01`–`hg_02`, `mr_01`–`mr_02`, `en_01`–`en_02`) synthesized with `edge-tts` (`hi-IN-SwaraNeural`, `hi-IN-MadhurNeural`, `mr-IN-AarohiNeural`, `mr-IN-ManoharNeural`, `en-IN-NeerjaExpressiveNeural`, `en-IN-PrabhatNeural`) and evaluated via [`backend/tests/benchmark_stt.py`](backend/tests/benchmark_stt.py) against live `Groq whisper-large-v3` (raw outputs saved in [`backend/tests/benchmark_results.json`](backend/tests/benchmark_results.json)):

| Pipeline Configuration | Clips | Avg WER | Avg CER | Avg Latency (ms) | Lang Detection Accuracy | Urdu-Script Leakage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Raw Groq `whisper-large-v3` Baseline** (direct API, no prompt/rescue) | 8 | `0.4949` | `0.3379` | `1938.0` | `N/A` *(Marathi mislabeled as `hindi` on 2/2 clips)* | `0 / 8` |
| **SevaSetu Awaaz Auto-Detect** (`/api/voice/transcribe`, `auto`) | 8 | `0.3978` | `0.2708` | `2912.1` | `100%` (`8 / 8` synthetic) | `0 / 8` |
| **SevaSetu Awaaz Language-Hinted** (`/api/voice/transcribe`, `hi`/`mr`/`en`) | 8 | `0.3806` | `0.2985` | `2794.8` | `100%` (`8 / 8` synthetic) | `0 / 8` |

### Methodology Notes & Known Measurement Distortions

- **Hinglish Script Distortion (`hg_01`, `hg_02`):** Reference strings in `BENCHMARK_CORPUS` are Roman script (`"Mujhe kal se high fever aur weakness lag rahi hai"`), whereas Whisper outputs Hindi+English code-switching primarily in Devanagari/mixed script (`"मुझे कल से high fever और weakness लग रही है।"`). That cross-script mismatch inflates `hg_01`/`hg_02` WER to `0.70–1.00` even when spoken words are recognized accurately.
- **Number Formatting Distortion (`en_02`):** `"seventy"` transcribed as `"70"` counted as `0.1000` WER because text normalization does not canonicalize spoken number words.
- **Latency Comparison Caveat:** `raw_groq_baseline` calls the Groq SDK directly, whereas `awaaz_auto_detect` and `awaaz_hint_locked` run through FastAPI `TestClient` → `/api/voice/transcribe` (adding normalization + two-pass Marathi/rescue logic overhead plus Groq Cloud network variance).
- **Zero Acoustic Realism:** `edge-tts` clips have no background noise, room reverberation, microphone clipping, dialectal pronunciation, hesitations, or natural multi-second breathing pauses.
- **Plan for Natural-Speech Evaluation:** Before field deployment, collect consented non-patient recordings (with institutional/participant opt-in and local/approved-only storage) spanning Pune/Vidarbha/Konkan Marathi accents, UP/Bihar/MP/Delhi Hindi accents, urban Hinglish, Marathish (`मराठी`+English), Indian English, natural pauses, domestic/clinic background noise, fast/slow speech rates, and short (1–3 word) vs long (30+ sec) turns.

---

## 3. Architecture & System Diagrams (10 Mermaid Views)

### 3.1 Complete System Architecture

```mermaid
flowchart TB
    User["Patient / Caregiver / Helper (Mobile or Desktop Browser)"]
    UI["React + Vite PWA Frontend (/AI-Health-Chatbot-n8n-main)"]
    BrowserFallback["Browser Web Speech API Fallback (Explicitly Labeled)"]

    subgraph Backend["FastAPI Backend (/backend)"]
        Middleware["Rate Limit Middleware (Redis / Dev Fallback) + Security Headers"]
        AwaazRouter["/api/awaaz/* Routes (Turns, Verify, Summarize, Cookie + CSRF Save)"]
        VoiceRouter["/api/voice/* REST + /stream-stt /stream-tts WebSockets"]
        Guardrails["Emergency Screening & Non-Diagnosis Guardrails"]
        AwaazSvc["AwaazService (Lang State, Clarification Cap, Extraction, Summary)"]
        VoiceSvc["IndicSTTService + IndicTTSService + ConfidenceGatedNormalizer"]
        Translit["Devanagari <-> Hinglish Akṣara Transliterator"]
    end

    GroqSTT["Groq Cloud API (whisper-large-v3 STT + gpt-oss-20b)"]
    VexylSTT["Optional Self-Hosted VEXYL IndicConformer STT"]
    EdgeTTS["Microsoft Edge Neural Indic TTS (hi-IN / mr-IN / en-IN)"]
    DB["SQLAlchemy Store (PostgreSQL Primary / SQLite sevasetu_local.db Fallback)"]

    User --> UI
    UI -.->|"Fallback only when backend stream unavailable"| BrowserFallback
    UI -->|"HTTPS REST + WSS Audio/TTS"| Middleware
    Middleware --> AwaazRouter
    Middleware --> VoiceRouter
    AwaazRouter --> Guardrails
    AwaazRouter --> AwaazSvc
    AwaazSvc --> Translit
    VoiceRouter --> VoiceSvc
    VoiceSvc --> Translit
    VoiceSvc -->|"Primary active STT"| GroqSTT
    VoiceSvc -.->|"Optional when online"| VexylSTT
    VoiceSvc -->|"Neural TTS audio"| EdgeTTS
    AwaazSvc -->|"Structured JSON + Summary"| GroqSTT
    AwaazRouter -->|"Consent-gated SHA-256 owner-scoped summaries"| DB
```

### 3.2 Patient User Journey Flow

```mermaid
flowchart LR
    S1["1. Welcome Screen"] --> S2["2. Language Selection (Auto / MR / HI / Hinglish / EN)"]
    S2 --> S3["3. Speaker Context (Myself / Family / Helping)"]
    S3 --> S4["4. Start Method (Live Voice / Record Message)"]
    S4 --> S5["5. Explicit Privacy & AI Consent Gate"]
    S5 -->|"Agreed"| S6["6. Voice Input & Transcript Verification"]
    S5 -->|"Cancelled"| S4
    S6 --> S7["7. Emergency Screening (Every Turn)"]
    S7 -->|"Red Flag Detected"| E["Emergency Override Screen (112 / 108 + Voice Guidance)"]
    S7 -->|"Safe"| S8["8. Gentle Clarification (Max 4 Questions)"]
    S8 -->|"Needs More Context"| S6
    S8 -->|"Ready or Turn Cap Reached"| S9["9. Summary Review, Edit & Auto Read-Aloud"]
    S9 --> S10["10. User Confirmation, Replay, Optional Save & Share"]
```

### 3.3 Voice Conversation Sequence Diagram

```mermaid
sequenceDiagram
    actor Patient
    participant UI as "React VoiceConversationStage"
    participant WS as "/api/voice/stream-stt (WebSocket)"
    participant STT as "IndicSTTService (Whisper / VEXYL)"
    participant API as "POST /api/awaaz/process-turn"
    participant Guard as "GuardrailService"
    participant LLM as "AwaazService + Groq LLM"
    participant TTS as "/api/voice/synthesize (Edge Neural TTS)"

    Patient->>UI: Grants consent & speaks concern
    UI->>WS: Streams PCM16 audio frames + session_lang_state
    WS->>WS: trim_silence_pcm16 + speech energy check
    WS->>STT: Transcribe (language=auto/locked, Urdu rescue if needed)
    STT-->>WS: Final transcript + detected_language + confidence_flags
    WS-->>UI: JSON transcript event (original + display script)
    UI->>API: transcript + session_language_state + speaker_context + history
    API->>Guard: Screen text for localized emergency signs
    alt Emergency Triggered
        Guard-->>API: is_emergency=true (112/108 guidance)
        API-->>UI: Stop clarifying & open EmergencyScreen
    else Safe Turn
        API->>LLM: Extract symptoms/duration/severity/age & check <=4 question cap
        LLM-->>API: assistant_reply + structured_extraction + summary_text
        API-->>UI: Localized reply + tts_voice + tts_language
        UI->>TTS: Synthesize assistant_reply in active voice
        TTS-->>UI: MP3 audio stream played to Patient
    end
```

### 3.4 STT Pipeline (Audio Capture to Normalized Transcript)

```mermaid
flowchart TD
    Mic["Browser Mic (AudioWorklet / MediaRecorder)"] -->|"PCM16 / WebM / MP3"| Check{"Backend STT Streaming Available?"}
    Check -->|"Yes"| Route["/api/voice/stream-stt or /api/voice/transcribe"]
    Check -->|"No (Explicit Fallback)"| WebSpeech["Browser Web Speech API (Labeled Fallback)"]
    Route --> Trim["trim_silence_pcm16 + RMS Energy Gate"]
    Trim --> Provider{"Provider Selection"}
    Provider -->|"When configured & online"| Vexyl["VEXYL IndicConformer STT"]
    Provider -->|"Default / Fallback"| Whisper["Groq whisper-large-v3 (Indic Medical Prompt)"]
    Whisper --> ScriptChk{"Contains Urdu Script (U+0600..U+06FF)?"}
    ScriptChk -->|"Yes"| Rescue["Re-decode with language='hi' Devanagari Rescue"]
    ScriptChk -->|"No"| LowConf["Inspect Segment avg_logprob / no_speech_prob"]
    Rescue -->|"Still Urdu"| Reject["Reject Urdu as urdu_rejected=true & Request Repeat"]
    Rescue -->|"Rescued Devanagari"| LowConf
    LowConf --> Norm["ConfidenceGatedNormalizer (Exact/Safe Meds Only; Flag Uncertain)"]
    Norm --> Disp["TransliterationService (Auto / Devanagari / Hinglish Display)"]
```

### 3.5 AI Processing, State Management & Clarification Pipeline

```mermaid
flowchart TD
    TurnIn["Verified Transcript Turn + History"] --> LangState["resolve_session_language_state (Undetermined -> Locked / Switch)"]
    LangState --> Det["Deterministic Multilingual Symptom, Duration, Severity & Age Extractor"]
    Det --> Unc{"Uncertain Medication or Low Speech Clarity?"}
    Unc -->|"Unclear Utterance"| AskRepeat["Return Polite Localized Repeat Prompt"]
    Unc -->|"Valid Utterance"| Count{"User Turns >= 4 (and no uncertain med)?"}
    Count -->|"No & Missing Key Context"| Clarify["Groq gpt-oss-20b / Template Single Focused Follow-Up Question"]
    Count -->|"Yes or Key Fields Present"| Ready["Mark ready_for_summary=true"]
    Clarify --> Merge["Merge Deterministic + LLM Facts (Evidence-Gated; No Diagnosis)"]
    Ready --> Merge
    Merge --> Build["Generate First-Person / Caregiver Narrative in Active Language & Script"]
```

### 3.6 Emergency Screening & Interruption Flow

```mermaid
flowchart TD
    Text["Every User Input / Record Upload / Final Summarize"] --> NormTxt["Normalize Script & Romanized Hinglish/Marathi Variants"]
    NormTxt --> Match{"Matches Critical Pattern? (Chest pain, dyspnoea, stroke, unconscious, heavy bleed, self-harm, pediatric red flags)"}
    Match -->|"No"| NormalFlow["Continue Normal Clarification or Summary"]
    Match -->|"Yes"| Override["Set is_emergency=true & stage='emergency'"]
    Override --> ClearFollowup["Suppress Normal Follow-Up & Summary Readiness"]
    ClearFollowup --> PlayAudio["Play Immediate Localized Voice Warning (EN / HI / MR)"]
    PlayAudio --> ShowCard["Render EmergencyScreen (112 / 108 Call Actions + Immediate Steps + Non-Guarantee Disclaimer)"]
```

### 3.7 Summary Review, Confirmation, Replay & Sharing Flow

```mermaid
flowchart TD
    Enter["Enter SummaryReviewStage"] --> AutoRead["Auto Read-Aloud Summary Once (Repeat / Stop Audio Controls)"]
    AutoRead --> Inspect["Patient Inspects Narrative, Symptom Pills, Duration, Severity, Age & Uncertain/Missing Notices"]
    Inspect --> Edit{"Needs Corrections?"}
    Edit -->|"Yes"| InlineEdit["Edit Text, Add/Remove Symptom Tags, Update Duration / Severity / Age"]
    InlineEdit --> Inspect
    Edit -->|"No"| Confirm["Click Confirm Summary (All Fields Marked user_confirmed)"]
    Confirm --> DoneStage["ConfirmedSummaryStage"]
    DoneStage --> Replay["Replay Audio Summary"]
    DoneStage --> Share["Explicit User Action: Copy / Web Share / Download .txt / Print"]
    DoneStage --> SaveChk{"Separate Explicit Save Consent Checked?"}
    SaveChk -->|"No"| Ephemeral["Keep Ephemeral Only (Cleared on Restart)"]
    SaveChk -->|"Yes"| TokenSave["POST /api/awaaz/save-summary (X-Awaaz-CSRF) -> HttpOnly Cookie (awaaz_owner)"]
```

### 3.8 Optional / Isolated Clinic Handoff Architecture (NOT APPROVED / NOT IMPLEMENTED)

```mermaid
flowchart LR
    Done["ConfirmedSummaryStage (Patient-Owned Summary)"] -.->|"ISOLATED SCOPE BOUNDARY (Not Approved in Current Build)"| OptGate["Future Explicit Clinic Handoff Consent (Unimplemented)"]
    OptGate -.->|"Would Send User-Confirmed JSON Only"| ClinicAPI["Future Clinic Intake Endpoint (Removed from Active Product)"]
    ClinicAPI -.->|"Would Route to Queue"| Reception["Future Receptionist / Doctor Triage View (Not Implemented)"]
```

### 3.9 Database Schema ER Diagram

```mermaid
erDiagram
    AWAAZ_SAVED_SUMMARIES {
        string id PK "UUID string"
        string session_id UK "Indexed unique session ID"
        string owner_token_hash "Indexed SHA-256 hash of HttpOnly owner token"
        string language "mr | hi | hinglish | en"
        string speaker_context "myself | family_member | helping_someone"
        string subject_label "Optional caregiver subject relation"
        text confirmed_summary "User-confirmed narrative text"
        json structured_extraction "Reported symptoms, duration, severity, age"
        json transcript "Transcript turns"
        boolean user_confirmed "Must be true to save"
        boolean save_consent "Explicit separate consent flag"
        datetime created_at "UTC creation timestamp"
    }
```

### 3.10 API & Frontend Interaction Diagram

```mermaid
flowchart LR
    FE["Frontend awaazApi.ts & useAwaazVoice.ts"]
    H["GET /health (Status & Languages)"]
    P["GET /api/awaaz/providers (Honest STT/TTS/Wispr Capabilities)"]
    V["POST /api/awaaz/verify-transcript (Consent + Normalize)"]
    F["POST /api/awaaz/format-transcript (Original / Devanagari / Hinglish View)"]
    T["POST /api/awaaz/process-turn (Guardrail + Language State + Clarification + Summary)"]
    S["POST /api/awaaz/summarize (Final Confirmation Refresh)"]
    SV["POST / GET / DELETE /api/awaaz/save[d]-summar[ies] + /csrf + /migrate-legacy-tokens (HttpOnly Cookie + CSRF)"]
    VS["POST /api/voice/transcribe & /synthesize & WS /stream-stt & /stream-tts"]

    FE --> H
    FE --> P
    FE --> V
    FE --> F
    FE --> T
    FE --> S
    FE --> SV
    FE --> VS
```

---

## 4. Technology Stack & Folder Structure

- **Frontend (`AI-Health-Chatbot-n8n-main/`):** React 18, TypeScript, Vite 5, Tailwind CSS, Lucide Icons, Web Audio API + WebSocket STT/TTS client ([`src/pages/VoiceAwaaz.tsx`](AI-Health-Chatbot-n8n-main/src/pages/VoiceAwaaz.tsx), [`src/hooks/useAwaazVoice.ts`](AI-Health-Chatbot-n8n-main/src/hooks/useAwaazVoice.ts), [`src/services/awaazApi.ts`](AI-Health-Chatbot-n8n-main/src/services/awaazApi.ts)).
- **Backend (`backend/`):** Python, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy (PostgreSQL primary + resilient local SQLite `sevasetu_local.db`), Groq SDK (`whisper-large-v3` + `openai/gpt-oss-20b`), `edge-tts`, `numpy`.
- **Tests & Benchmarks (`backend/tests/`):**
  - [`backend/tests/test_awaaz_flow.py`](backend/tests/test_awaaz_flow.py) — 18 end-to-end & security tests covering `'undetermined'` auto-detect init, consent gates, `HttpOnly` cookie + CSRF + legacy token migration isolation, production secret validation, category rate limiting + proxy isolation, confidence-gated meds, unclear speech repeat, multilingual emergencies, 3-turn HI/Hinglish/MR flows, code-switching, Urdu rejection, clarification cap, `age` extraction, `max_length=2000` validation, security headers, and TTS→STT→LLM→TTS round trips.
  - [`backend/tests/benchmark_stt.py`](backend/tests/benchmark_stt.py) — Preliminary 8-clip synthetic Edge-TTS STT sanity benchmark generating [`backend/tests/benchmark_results.json`](backend/tests/benchmark_results.json).
  - [`backend/tests/natural_speech_eval.py`](backend/tests/natural_speech_eval.py) & [`backend/tests/natural_speech_manifest.example.json`](backend/tests/natural_speech_manifest.example.json) — Reproducible evaluation harness for consented natural-speech audio (regional Marathi/Hindi accents, Hinglish script-aware WER, Marathish, Indian English, pauses, speeds, and noise) with strict consent & external-upload authorization guards.

---

## 5. Local Setup & Verification

### 5.1 Backend Setup

```powershell
cd backend
.\venv\Scripts\activate          # or create venv & pip install -r requirements.txt
# Configure backend/.env with GROQ_API_KEY (and optional DATABASE_URL / VEXYL_* / SVARA_TTS_URL)
uvicorn app.main:app --reload --port 8000
```

> If `DATABASE_URL` is unset or unreachable locally, the backend automatically falls back to [`backend/sevasetu_local.db`](backend/sevasetu_local.db) and runs schema column migrations (`owner_token_hash`) safely on startup.

### 5.2 Frontend Setup

```powershell
cd AI-Health-Chatbot-n8n-main
npm install
npm run dev
```

Open `http://localhost:5173` (or `/voice`) in Chrome/Edge with microphone permissions enabled.

### 5.3 Running Tests & Quality Checks

```powershell
# Backend test suite (Awaaz + Medora booking)
cd backend
.\venv\Scripts\python.exe -m unittest discover -s tests -v

# Re-run preliminary 8-clip synthetic STT benchmark
.\venv\Scripts\python.exe tests/benchmark_stt.py

# Validate consented natural-speech evaluation manifest locally (dry-run; never uploads audio without --allow-external-upload)
.\venv\Scripts\python.exe tests/natural_speech_eval.py --manifest <your_local_manifest.json> --dry-run

# Full-repo frontend ESLint, TypeScript check & production bundle
cd ..\AI-Health-Chatbot-n8n-main
npm run lint
npx tsc --noEmit
npm run build
```

---

## 6. Feature Status Matrix & Readiness Classification

> **Classification:** **`Hackathon demo ready`** *(NOT yet Pre-production ready or Production ready).*  
> All 18 backend/security/multilingual tests pass, full-repo `npm run lint` (`0` errors), `npx tsc --noEmit`, and `vite build` pass, and live API/cookie endpoints are verified. Live interactive Chrome/Edge microphone & UI playback walkthrough remains **Implemented but manually unverified**, and consented natural-speech field benchmarks have not yet been executed on real human recordings.

| Area | Status | Evidence & Notes |
| --- | --- | --- |
| Backend API & Voice Processing (`process-turn`, `summarize`, `verify-transcript`, `format-transcript`) | **Implemented and tested** | Verified via `unittest` + live Groq/Edge-TTS calls |
| Multilingual Emergency Screening & `112`/`108` Override | **Implemented and tested** | EN/HI/MR emergency tests pass in `test_awaaz_flow.py` |
| Clarification Cap (max 4 questions) & `age` Extraction | **Implemented and tested** | Covered by `test_clarification_question_cap_and_age_extraction` |
| `HttpOnly` Cookie + CSRF Auth, Legacy Migration, Consent & Security Headers | **Implemented and tested** | Verified via `unittest` + live HTTP cookie/CSRF smoke test |
| Category Rate Limiting (Redis + Dev Fallback) & Trusted Proxy Isolation | **Implemented and tested** | Quota limits, failed-request counting, Redis fallback & spoof protection tested |
| Speech Pipeline (`GroqWhisperSTTProvider`, Silence Trim, Urdu Rescue, `EdgeNeuralTTS`) | **Implemented and tested** | Synthetic TTS→STT→LLM→TTS round trips + 8-clip preliminary benchmark |
| Natural-Speech Evaluation Framework (`natural_speech_eval.py`) | **Implemented and tested** | Consent/external-upload guards + script-aware Hinglish scoring verified; awaiting consented human recordings |
| Onboarding, Summary Review/Edit/Read-Aloud, Live Mic & Record UI | **Implemented but manually unverified** | `npm run lint` (`0` errors), `tsc` & `vite build` pass; live Chrome/Edge mic/playback QA pending |
| Browser `Web Speech API` Fallback & Wispr-Style Clean Toggle | **Simulated** | Separate local fallback / deterministic clean demo toggle (honestly labeled) |
| Official Wispr Flow SDK/API, VEXYL-STT & Svara-TTS Containers | **External integration pending** | Provider adapters exist; `WISPR_FLOW_API_KEY` absent and VEXYL/Svara offline locally |
| Medora 2.0 Voice Hospital Discovery & Booking (`medora_service.py`, `booking_orchestrator.py`, `/api/medora/*`) | **External integration pending** *(Code implemented & unit-tested with mocked Medora DTOs)* | Exact OpenAPI `/api/v1/*` client, idempotency, slot revalidation & MR/HI/EN voice flow ready; live end-to-end booking awaits `MEDORA_SERVICE_EMAIL` + `MEDORA_SERVICE_PASSWORD` in `backend/.env` |
| Optional Internal Clinic Coordination & Receptionist Queue | **Not implemented** | Internal clinic module removed/isolated; hospital discovery & booking delegates exclusively to Medora 2.0 |

### Production Deployment Checklist

- Provision managed PostgreSQL (`DATABASE_URL`) and set `ENVIRONMENT=production`, `DEBUG=False`, strong `SECRET_KEY`, and explicit HTTPS `ALLOWED_ORIGINS` (startup fails cleanly if missing).
- Configure backend-only Medora service credentials (`MEDORA_API_BASE_URL`, `MEDORA_SERVICE_EMAIL`, `MEDORA_SERVICE_PASSWORD` or `MEDORA_ACCESS_TOKEN`; keep `MEDORA_DEMO_FALLBACK=false` and never expose Medora credentials to frontend).
- Set `COOKIE_SECURE=true` (and `COOKIE_SAMESITE=none` if frontend & backend are deployed on separate origins).
- Provision managed Redis (`REDIS_URL`) for multi-worker shared rate limiting and set `TRUSTED_PROXY_IPS` cleanly for your load balancer/reverse proxy.
- Build frontend with explicit `VITE_API_BASE_URL=https://<api-domain>/api` (builds without it surface a clear configuration error and refuse legacy fallbacks).
- Complete live Chrome/Edge microphone QA, consented natural-speech evaluation, and live end-to-end Medora booking test with controlled test credentials before opening to real patients.
