> **[LEGACY ARCHIVE NOTICE]** This document describes the earlier multi-module *SevaSetu AI* concept (ABHA, OCR, schemes, wearable vitals, appointments) prior to the **SevaSetu Awaaz** hackathon redesign. Those unrelated modules have been removed/isolated; see [`README.md`](README.md) for the active SevaSetu Awaaz implementation and honest status matrix.

# SevaSetu AI (सेवासेतु) — Pitch Deck Master Reference Document
### *The Unified Health Access & Longitudinal Intelligence Operating System for Bharat*

---

## 1. Executive Summary & Pitch Highlights

* **Company / Product Name:** SevaSetu AI (सेवासेतु)
* **Tagline:** Empowering 1.4 Billion Citizens with Voice-First Health Intelligence, ABDM Health Locker, and Real-Time IoT Telemetry.
* **Target Audience:** Angel Investors, VC Funds, Health-Tech Accelerators, Hackathon Evaluators (BITSoM / Demo Day).
* **Core Value Proposition:** SevaSetu bridges India's massive healthcare divide by unifying **multilingual conversational triage**, **ABDM ABHA Health ID generation & time-bound doctor consent**, **AI-powered diagnostic Lab Report OCR**, **Government Scheme matching (PM-JAY, RSBY, MJPJAY)**, and **real-time smartwatch telemetry** into a single mobile-native PWA.

```
+----------------------------------------------------------------------------------------------------+
|                                      SEVASETU AI IN A NUTSHELL                                     |
+----------------------------------------------------------------------------------------------------+
|  1. Indic Voice-First AI     | Speaks Hindi, Marathi, Bengali, Tamil, Telugu, and English.         |
|  2. ABDM M1 Integration      | 2-step OTP Aadhaar/Mobile ABHA creation, verification & QR passes.  |
|  3. AI Lab OCR Engine        | Converts messy hospital paper reports into structured biomarkers.   |
|  4. Government Scheme RAG    | Matches citizens to 30+ Central & State cashless health schemes.     |
|  5. IoT Wearable Telemetry   | Redis-powered sub-millisecond telemetry with multi-modal sensor     |
|                              | fusion (Noise watch pulse + Lab OCR glucose + Manual BP cuff).      |
+----------------------------------------------------------------------------------------------------+
```

---

## 2. The Problem Statement: India's Triad of Healthcare Failure

India is the world's most populous nation, yet its healthcare delivery system suffers from three structural fractures:

### Problem 1: Catastrophic Out-of-Pocket Medical Expenditure (OOPE)
* Over **60 Million Indians are pushed below the poverty line every year** due to sudden hospitalization and diagnostic costs.
* The Government of India offers massive welfare umbrellas like **Ayushman Bharat PM-JAY** (₹5 Lakh cashless cover/family/year) and state schemes (e.g., MJPJAY in Maharashtra), but **over 70% of eligible citizens remain unaware of their eligibility or get intimidated by complex bureaucratic paperwork**.

### Problem 2: The Language & Jargon Wall
* More than **90% of India's population does not speak English**, yet medical reports, drug labels, and diagnostic panels are written in complex clinical English jargon.
* Rural and semi-urban patients cannot interpret abnormal CBC parameters, lipid panels, or imaging findings, leading to fatal delays in treatment.

### Problem 3: Fragmented Paper Records & ABDM Disconnect
* Patient health records in India are predominantly physical paper slips, easily lost, water-damaged, or unavailable during hospital emergencies.
* While the Indian government has launched the **Ayushman Bharat Digital Mission (ABDM)**, the majority of healthcare apps make ABHA creation and FHIR record sharing technical and unintuitive.

### Problem 4: The Consumer Wearable Gimmick vs. Clinical Reality
* India has become the world’s largest smartwatch market (Noise, boAt, Fire-Boltt), with millions wearing fitness bands.
* However, **smartwatch data remains siloed in consumer apps**. Worse, consumer watches cannot measure critical metrics like Blood Pressure (requires pneumatic cuff) or Blood Glucose (requires biochemical strip), leaving users with unverified approximations that doctors reject.

---

## 3. The Solution: SevaSetu AI Platform

SevaSetu AI transforms every smartphone into a **Personal Digital Health Clinic and National Health Locker**:

1. **Conversational Voice-First Interface:** Patients speak in their native tongue (Hindi, Marathi, Hinglish, etc.). SevaSetu listens, translates, analyzes symptoms via Groq-accelerated Llama 3.3 70B, and provides triage within 500 milliseconds.
2. **AI Health Vault & OCR Parser:** Users snap a photo of any crumpled hospital bill, prescription, or blood test report. SevaSetu automatically extracts key biomarkers (Hemoglobin, Fasting Sugar, WBC, Platelets, Lipid panels) and explains them in everyday language.
3. **ABDM Milestone-1 Certified Ecosystem:** Native ABHA generation via Aadhaar/Mobile OTP, instant verification, FHIR R4 Bundle export, hospital HIP sync, and time-bound Doctor Consent Passes (2h, 24h, 7d) with cryptographically verifiable QR codes.
4. **Autonomous Government Scheme Matcher:** Powered by dense vector RAG (Qdrant Cloud & FastEmbed), patients enter their demographic details or symptoms and receive a personalized breakdown of exact financial benefits, eligibility criteria, and step-by-step claim steps.
5. **Sub-Millisecond Smartwatch Telemetry (Redis Engine):** Direct Web Bluetooth (BLE) pairing with standard smartwatches (Noise ColorFit, Apple, Garmin) plus 10-minute companion batch sync.
6. **Multi-Modal Data Fusion (Edge-Case Innovation):** Solves the missing watch sensor dilemma by automatically fusing **live optical pulse from the watch**, **verified blood glucose from Health Vault Lab OCR**, and **systolic/diastolic blood pressure from clinic cuff logs** into a unified, provenance-tagged clinical record.

---

## 4. Complete Technology Stack

```
+----------------------------------------------------------------------------------------------------+
|                                    SEVASETU AI TECHNOLOGY STACK                                    |
+----------------------------------+-----------------------------------------------------------------+
| Layer                            | Technologies                                                    |
+----------------------------------+-----------------------------------------------------------------+
| Frontend Client                  | React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons,         |
|                                  | Recharts (Longitudinal Analytics), Sonner Toaster, Web Speech   |
|                                  | API, Web Bluetooth GATT API (0x180D Heart Rate Service)         |
+----------------------------------+-----------------------------------------------------------------+
| Mobile Architecture              | Progressive Web App (PWA), Touch-optimized bottom sheets,       |
|                                  | Numeric keypad inputs, iOS/Android Safe Area compliance         |
+----------------------------------+-----------------------------------------------------------------+
| Backend Microservices            | Python 3.11+, FastAPI (Async High-Throughput), Uvicorn ASGI,    |
|                                  | Pydantic v2 Settings & Validation, SQLAlchemy ORM               |
+----------------------------------+-----------------------------------------------------------------+
| Telemetry & Distributed Cache    | Redis (Dual-mode: Managed Redis on Railway / Thread-Safe        |
|                                  | In-Memory Buffer on Local Windows Dev), Sub-millisecond latency |
+----------------------------------+-----------------------------------------------------------------+
| Primary Relational Database      | PostgreSQL / Supabase (Patient profiles, Health Memories,       |
|                                  | Longitudinal vitals, Consent share passes, Encrypted sessions)  |
+----------------------------------+-----------------------------------------------------------------+
| AI & LLM Inference               | Groq LPU Cloud (Llama 3.3 70B Versatile, temperature 0.2)       |
+----------------------------------+-----------------------------------------------------------------+
| Vector Database & Neural Search  | Qdrant Cloud Cluster (HNSW Cosine Indexing), FastEmbed          |
|                                  | (BAAI/bge-small-en-v1.5 dense 384-dim embeddings), FAISS fallback|
+----------------------------------+-----------------------------------------------------------------+
| Computer Vision & Document OCR   | PyTesseract OCR, Pillow (PIL), Advanced Image Preprocessing     |
|                                  | (Binarization, Contrast enhancement, Grayscale optimization)    |
+----------------------------------+-----------------------------------------------------------------+
| Media Storage & Delivery         | Cloudinary Secure Medical Media CDN                             |
+----------------------------------+-----------------------------------------------------------------+
| Cloud Infrastructure & CI/CD     | Railway (Backend & Redis Deployment), Vercel (Frontend Hosting) |
+----------------------------------+-----------------------------------------------------------------+
```

---

## 5. End-to-End System Architecture

### Macro-System Flowchart

```mermaid
flowchart TB
    subgraph ClientLayer["Frontend Client (PWA React 18 / TypeScript)"]
        UI_Dash["Executive Dashboard (/dashboard)"]
        UI_Chat["Voice & Text AI Assistant (/chat)"]
        UI_Vault["ABDM Health Vault & OCR (/vault)"]
        UI_Vitals["Vitals Studio & Telemetry (/vitals)"]
        UI_Modals["Smartwatch BLE & ABHA Modals"]
    end

    subgraph GatewayLayer["API Gateway & Reverse Proxy (Railway Cloud)"]
        FastAPI["FastAPI Async Engine (Port 8000)"]
        CORS["CORS & Origin Security Validation"]
        AuthMiddleware["JWT & Session State Validator"]
    end

    subgraph ServiceLayer["Core Backend Engines"]
        ChatEngine["Chat & Indic Translation Service"]
        RagEngine["Neural RAG Scheme Search (Qdrant + FastEmbed)"]
        OcrEngine["Diagnostic Lab OCR & Vision Parser"]
        AbhaEngine["ABDM M1 ABHA & FHIR Bundle Service"]
        TelemetryEngine["Redis Wearable Telemetry & Fusion Service"]
    end

    subgraph DataLayer["Storage & Intelligence Layer"]
        Postgres["PostgreSQL / Supabase (Users, Records, Consents)"]
        Qdrant["Qdrant Cloud (30+ Government Schemes Vector Store)"]
        RedisCluster["Managed Redis / Local In-Memory Buffer (< 1ms)"]
        GroqCloud["Groq Cloud LPU (Llama 3.3 70B Versatile)"]
        Cloudinary["Cloudinary (Encrypted Diagnostic Scans & PDFs)"]
    end

    ClientLayer -->|REST / JSON / Multipart| GatewayLayer
    GatewayLayer --> CORS --> AuthMiddleware --> ServiceLayer
    
    ChatEngine --> GroqCloud
    RagEngine --> Qdrant
    OcrEngine --> Cloudinary
    AbhaEngine --> Postgres
    TelemetryEngine --> RedisCluster
    TelemetryEngine --> Postgres
```

---

## 6. Real-Time Telemetry & Multi-Modal Sensor Fusion Engine

### The Edge-Case Innovation: What Happens When The Watch Lacks A Sensor?

Consumer smartwatches (Noise, boAt, Apple) use optical Photoplethysmography (PPG). They can only detect volumetric changes in blood flow (Heart Rate) and light absorption reflectance (SpO₂). They **cannot** measure Blood Pressure or Blood Glucose.

SevaSetu AI is the first platform to solve this through an **authoritative Multi-Modal Data Fusion Pipeline**:

```mermaid
sequenceDiagram
    autonumber
    actor Patient as Patient (Noise Watch)
    participant BLE as Web Bluetooth / NoiseFit Sync
    participant Redis as Redis Telemetry Buffer
    participant DB as Postgres / HealthMemory
    participant UI as Vitals Studio (/vitals)

    Patient->>BLE: Trigger Continuous 10-Min Pulse or Web BLE (0x180D)
    BLE->>Redis: Ingest Heart Rate (76 BPM) & SpO2 (98%)
    Note over Redis: Sub-millisecond latency (< 1ms)<br/>Evaluates Tachycardia (>120 BPM)

    UI->>Redis: GET /api/vitals/live?user_id=rahul_mumbai_demo
    Redis->>DB: Query Missing Sensors (Blood Pressure, Blood Glucose)
    DB-->>Redis: Fuse BP ("118/78 mmHg" from Clinic Log)<br/>Fuse Glucose ("92 mg/dL" from Lab OCR)
    
    Redis-->>UI: Return Fused Telemetry Payload with Provenance Attribution
    Note over UI: Display Live Heart Rate (Noise Watch PPG)<br/>Display Blood Pressure (Clinic Cuff Log)<br/>Display Blood Glucose (Lab OCR Verified)
```

### Sensor Provenance Matrix

| Vital Metric | Smartwatch Native Sensor? | SevaSetu Authoritative Source | Provenance UI Tag | Fallback Mechanism |
| :--- | :---: | :--- | :--- | :--- |
| **Heart Rate / Pulse** | **YES** (PPG Optical) | Live BLE Stream or 10-Min NoiseFit Sync | `Noise Watch (PPG Live)` | Last known cached pulse |
| **Blood Oxygen (SpO₂)**| **YES** (Optical IR) | Watch On-Demand Sensor Test | `Noise Watch (Optical)` | Clinical Pulse Oximeter log |
| **Blood Pressure** | **NO** (Lacks pneumatic cuff) | Home Digital Cuff / Doctor Consultation Log | `Upper-Arm Cuff / Clinic Log` | 1-Tap Numeric Keypad Entry Modal |
| **Blood Glucose** | **NO** (Lacks chemical strip) | Lab Report OCR in Health Vault | `Lab OCR (Health Vault)` | Upload diagnostic panel / Glucometer log |
| **Hemoglobin (Hb)** | **NO** (Requires blood draw) | Complete Blood Count (CBC) Lab OCR | `Lab OCR (Health Vault)` | Health Vault Diagnostic Panel |
| **Chest Imaging** | **NO** | Hospital Diagnostic PACS / X-Ray OCR | `Radiology Wing` | Vault Radiology Upload |

---

## 7. ABDM (Ayushman Bharat Digital Mission) Architecture

SevaSetu AI implements the complete **ABDM Milestone-1 (M1)** compliance lifecycle:

```mermaid
graph LR
    subgraph Creation["1. ABHA ID Creation"]
        Aadhaar["Aadhaar / Mobile Number"] --> OTP1["ABDM Gateway OTP Challenge"]
        OTP1 --> GenABHA["Generate 14-digit ABHA Number<br/>& ABHA Address (@abdm)"]
    end

    subgraph Verification["2. ABHA Verification Handshake"]
        InputABHA["Enter Existing ABHA"] --> OTP2["Demographic / Mobile OTP"]
        OTP2 --> VerifiedBadge["Verified Citizen Status in DB"]
    end

    subgraph HealthLocker["3. Health Locker & Consent"]
        HealthVault["Health Vault Documents"] --> FHIR["FHIR R4 Bundle Synthesizer"]
        FHIR --> HIP["Hospital HIP Sync"]
        FHIR --> DoctorPass["Time-Bound Doctor Consent Pass<br/>(2h, 24h, 7d QR Code)"]
    end

    Creation --> HealthLocker
    Verification --> HealthLocker
```

### Key ABDM Capabilities
1. **Instant M1 Creation:** Users generate an official 14-digit ABHA ID (`91-XXXX-XXXX-XXXX`) and personalized ABHA address (`rahul.sharma@abdm`) via Aadhaar/Mobile OTP without visiting a kiosk.
2. **Existing ABHA Verification:** Instant two-step verification linking government identity with local clinical records.
3. **FHIR R4 Standardized Bundles:** Diagnostic reports, prescriptions, and lab values are automatically formatted into interoperable HL7/FHIR R4 JSON schemas.
4. **Time-Bound Doctor Consent Passes:** Patients grant doctors temporary access to their records (2 hours, 24 hours, or 7 days) via an encrypted QR code that automatically expires.

---

## 8. Detailed Page-by-Page Product Walkthrough

### 1. Executive Dashboard (`/dashboard`)
* **Hero Overview:** Patient greeting, ABHA verification badge, quick emergency trigger.
* **Biometric Health Snapshot:** Live summary of key vitals, risk bands, and upcoming doctor appointments.
* **Quick Access Grid:** Direct shortcuts to AI Consultation, Scheme Matching, Health Vault, and Doctor Passes.
* **Recent Activity Feed:** Real-time log of newly uploaded reports and synchronized wearable telemetry points.

### 2. Indic Conversational Health AI (`/chat`)
* **Voice-First Input:** Integrated speech recognition in Hindi, Marathi, Bengali, Tamil, Telugu, and English.
* **Sub-Second Groq LPU Inference:** Clinical assessment powered by Llama 3.3 70B with empathetic, safety-bounded triage advice.
* **Grounding with Vault Context:** The AI reads the patient's uploaded reports and latest vitals before answering, ensuring contextualized responses.
* **Emergency Red Flags:** Automatically detects acute chest pain, stroke symptoms, or severe hypoxia and highlights emergency numbers (108 / 112).

### 3. Government Scheme Navigator (`/schemes`)
* **Intelligent Eligibility Engine:** Evaluates user age, state, income group, caste category, and health conditions against 30+ Central and State welfare programs.
* **Scheme Breakdown:** Displays exact coverage amounts (e.g., ₹5,00,000 for PM-JAY), empaneled hospital search, document checklists, and application steps.
* **Instant Scheme Application:** Direct deep-links to official portals and downloadable application assistance guides.

### 4. ABDM Health Vault (`/vault`)
* **AI Lab Report OCR:** Users upload PDF/image blood tests or scans; the OCR engine extracts hemoglobin, blood sugar, WBC count, and flags abnormalities.
* **ABDM Health Locker Hub:** One-click FHIR R4 Bundle export and hospital record synchronization.
* **Doctor Consent Generator:** Issue 2h / 24h / 7d digital access passes with auto-generated scannable QR codes for hospital OPD visits.
* **Document Filtering & Categorization:** Search reports by Lab, Imaging, Prescription, or Discharge Summary.

### 5. Vitals & Longitudinal Studio (`/vitals`)
* **Live Wearable Telemetry Ribbon:** Real-time dark-gradient ribbon showing paired device name, Redis cache tier, `< 1ms` latency, and animated live pulse waveform.
* **6 Clinical Masterwork Cards:** Hemoglobin, Fasting Blood Sugar, Blood Pressure, Pulse Rate, Oxygen SpO₂, and Imaging Scans—each tagged with clear origin badges.
* **Interactive Longitudinal Charts:** Recharts-powered historical trajectory graphs with normal clinical reference bands.
* **Smartwatch Manager:** One-click access to Web BLE pairing, 10-minute NoiseFit sync, and manual blood pressure entry.

### 6. Digital Health Profile (`/profile`)
* **ABHA Digital Card Generator:** Visual digital card displaying ABHA Number, ABHA Address, Date of Birth, Gender, and QR code.
* **Health Memory Timeline:** Persistent clinical memory tracking confirmed allergies, chronic conditions, and long-term medications.
* **Security & Device Controls:** Manage connected wearable permissions and active doctor consent passes.

---

## 9. Comprehensive Backend Service Architecture

### 1. `chat_service.py` & `chat_routes.py`
* **Route:** `/api/chat`, `/api/chat/sessions`, `/api/chat/history`
* **Function:** Manages conversational sessions, integrates Groq Cloud Llama 3.3 70B, formats prompts with patient health memories, and handles voice audio transcripts.

### 2. `rag_service.py`, `qdrant_service.py` & `scheme_routes.py`
* **Route:** `/api/schemes`, `/api/search/schemes`
* **Function:** Neural dense retrieval over government schemes. Uses FastEmbed to compute 384-dimensional dense vectors and Qdrant Cloud HNSW indexing for sub-10ms semantic search.

### 3. `analysis_service.py` & `analysis_routes.py`
* **Route:** `/api/analysis/report`, `/api/reports/{userId}`, `/api/vitals/{userId}`
* **Function:** Diagnostic document vision pipeline. Preprocesses images with PIL, executes PyTesseract OCR, runs regex/LLM extraction to identify clinical biomarkers, and stores results in `health_memories`.

### 4. `abha_service.py` & `abha_routes.py`
* **Route:** `/api/abha/create/*`, `/api/abha/verify/*`, `/api/abha/consent/*`, `/api/abha/fhir/export`, `/api/abha/hip/sync`
* **Function:** Full ABDM Milestone-1 gateway. Implements Aadhaar/Mobile OTP challenges, FHIR R4 Bundle generation, SHA-256 consent token signing, and hospital record synchronization.

### 5. `redis_service.py` & `vitals_routes.py`
* **Route:** `/api/vitals/live-stream`, `/api/vitals/wearable-sync`, `/api/vitals/live`, `/api/vitals/manual-log`, `/api/vitals/sensors/{userId}`
* **Function:** Sub-millisecond IoT vitals engine. Ingests 1 Hz pulses and 10-minute wearable batches into Redis, runs clinical guardrails (Tachycardia >120 BPM, Hypoxia <93%), and merges missing fields with Postgres `HealthMemory`.

---

## 10. Competitive Landscape & Defensible Moats

```
+-----------------------------+---------------+-------------------+--------------------+
| Feature                     | SevaSetu AI   | Practo / Tata 1mg | Apple / Google Fit |
+-----------------------------+---------------+-------------------+--------------------+
| Multilingual Indic Voice    | YES (6+ langs)| NO (English-only) | NO (English-only)  |
| ABDM ABHA M1 Native Pass    | YES           | Partial (Read-only)| NO                |
| Govt Scheme Matching (RAG)  | YES (30+ Prog)| NO                | NO                 |
| AI Lab Report OCR Extraction| YES           | NO (Manual Upload)| NO                 |
| Sub-ms Redis Wearable Cache | YES (< 1ms)   | NO                | Proprietary OS     |
| Multi-Modal Sensor Fusion   | YES           | NO                | NO                 |
| PWA Mobile-First (No App St)| YES           | NO (App Store Req)| NO (OS Locked)     |
+-----------------------------+---------------+-------------------+--------------------+
```

### Core Moats
1. **The Bharat Accessibility Moat:** While competitors build for urban English speakers, SevaSetu is designed voice-first for tier-2/3/4 Bharat citizens.
2. **Unified Data Fusion Moat:** We do not rely solely on the watch or solely on the lab. SevaSetu fuses smartwatches, lab OCR, clinic logs, and ABDM records into one coherent patient profile.
3. **Public Health Infrastructure Alignment:** Built on India's national ABDM and Ayushman Bharat stacks, giving SevaSetu a massive distribution tailwind through public clinics and CSCs.

---

## 11. Business Model & Monetization Strategy

SevaSetu operates a high-margin **B2B2C and B2G hybrid business model**:

1. **B2G (State Health Missions & National Health Authority):**
   * Licensing SevaSetu as the digital kiosk interface at Primary Health Centres (PHCs) and Ayushman Bharat Health & Wellness Centres (AB-HWCs).
2. **B2B (Health Insurance & TPA Integration):**
   * Pre-authorization automation and verified longitudinal data sharing (with patient consent) to speed up insurance claims settlement and reduce fraud.
3. **B2B (Hospital OPD & Diagnostic Chains):**
   * SaaS subscription for diagnostic chains (Dr. Lal PathLabs, Metropolis) to offer automated AI report summaries and ABDM synchronization to their patients.
4. **B2C Freemium (SevaSetu Pro Family Plan):**
   * Free core triage and ABHA locker; premium family tier (₹49/month) for multi-member remote elderly vitals monitoring and priority doctor teleconsultations.

---

## 12. Complete 12-Slide Pitch Deck Structure

Use this slide-by-slide script when creating your pitch deck slides (in PowerPoint, Keynote, Canva, or Gamma):

* **Slide 1: Title & Vision**
  * *Headline:* SevaSetu AI — Healthcare Intelligence & Access for 1.4 Billion Citizens.
  * *Visual:* High-resolution product mockup on mobile PWA showing Indic voice triage and live vitals ribbon.
* **Slide 2: The Problem**
  * *Headline:* India's ₹60,000 Crore Medical Out-of-Pocket Crisis.
  * *Key Stats:* 60M pushed into poverty annually; 90% language disconnect; 70% unutilized government schemes.
* **Slide 3: The Solution**
  * *Headline:* One Voice-First App for Triage, ABHA Records, and Cashless Schemes.
  * *Visual:* 3 pillars: Voice AI, ABDM Health Locker, IoT Telemetry.
* **Slide 4: Market Size (Opportunity)**
  * *TAM:* $372 Billion (Indian Healthcare Market by 2025).
  * *SAM:* $21 Billion (Indian Digital Health & Health Insurance market).
  * *SOM:* $850 Million (Urban & Semi-Urban ABHA Card Holders & Wearable Users).
* **Slide 5: Live Product Demonstration**
  * *Headline:* Production-Ready, Battle-Tested Engineering.
  * *Visual:* Screenshots of Voice Chat, Health Vault OCR, and Vitals Studio.
* **Slide 6: Groundbreaking Wearable Telemetry & Fusion**
  * *Headline:* Bridging the Smartwatch Sensor Gap with Redis.
  * *Visual:* Diagram showing watch pulse merging with lab OCR glucose and clinic BP.
* **Slide 7: ABDM M1 National Health Stack**
  * *Headline:* 100% Compliant with Government of India Digital Health Standards.
  * *Visual:* ABHA Digital Card, FHIR R4 Bundle, Doctor Time-Bound QR Pass.
* **Slide 8: Technology Stack & Speed**
  * *Headline:* Sub-Second AI Inference & Sub-Millisecond IoT Caching.
  * *Badges:* React 18 PWA, FastAPI, Redis, Qdrant Cloud, Groq Llama 3.3 70B, PostgreSQL.
* **Slide 9: Competitive Advantages**
  * *Headline:* Why We Win in Bharat.
  * *Visual:* Comparison matrix against Practo, Apple Health, and Google Fit.
* **Slide 10: Business Model & Unit Economics**
  * *Headline:* Multi-Pronged Revenue Model: B2G, B2B Insurance, and B2C SaaS.
* **Slide 11: Roadmap & Milestones**
  * *Q1:* 50,00,000 ABHA IDs generated; 5 Hospital HIP pilot partnerships.
  * *Q2:* Offline PWA mode with local Indic LLM quantization; Smartwatch SDK rollout.
  * *Q3:* Integrated cashless insurance claim pre-approval engine.
* **Slide 12: The Team, The Ask & Closing**
  * *Headline:* Back the Future of Healthcare Access in India.
  * *The Ask:* Seed Funding / Strategic Partnership to scale PHC kiosk pilots and ABDM adoption.
