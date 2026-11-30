> **[LEGACY ARCHIVE NOTICE]** Legacy pitch-deck generator prompt from the pre-redesign multi-module project. The active application is **SevaSetu Awaaz** documented in [`README.md`](README.md).

# ChatGPT PPTX Pitch Deck Generator Prompt
### *Turnkey Prompts to Generate a Downloadable PowerPoint (.pptx) via ChatGPT*

This file contains ready-to-copy prompts designed for ChatGPT (GPT-4o, ChatGPT Plus, or standard ChatGPT) to automatically generate a professionally formatted **.pptx PowerPoint presentation** for **SevaSetu AI**.

---

## Instructions: How to Use These Prompts

You have **two easy methods** to get your PowerPoint presentation:

* **Method A (Easiest — Direct Download):** Copy **Prompt 1** into ChatGPT Plus / GPT-4o. ChatGPT will run Python in its sandbox and give you a clickable **"Download sevasetu_pitch_deck.pptx"** link in 30 seconds.
* **Method B (PowerPoint VBA Macro):** Copy **Prompt 2** into any version of ChatGPT. It will give you a VBA script. In PowerPoint, press `Alt + F11`, paste the script, and press `F5` to instantly generate all 12 slides.
* **Method C (Gamma.app / Beautiful.ai / SlidesGPT):** Copy **Prompt 3** directly into AI presentation builders like [Gamma.app](https://gamma.app) to get modern visual slides with layouts and icons.

---

## Prompt 1: Direct Python `python-pptx` Generator (For ChatGPT Plus / Code Interpreter)

> **Copy everything inside the box below and paste it into ChatGPT:**

```markdown
You are an elite Silicon Valley venture capital pitch deck designer and expert Python developer. 

Write and immediately execute a Python script using the `python-pptx` library to create and provide a downloadable 16:9 widescreen PowerPoint presentation (.pptx) titled "SevaSetu_AI_Pitch_Deck.pptx".

### Design & Visual Guidelines:
1. **Aspect Ratio:** 16:9 Widescreen (13.333 x 7.5 inches).
2. **Color Palette:**
   - Primary Dark: Deep Navy / Midnight Blue (`#0F172A`)
   - Primary Accent: Medical Emerald Green (`#059669`)
   - Secondary Accent: Electric Teal / Cyan (`#0EA5E9`)
   - Alert / Accent: Coral Rose (`#E11D48`)
   - Backgrounds: Clean Pearl White (`#F8FAFC`) with dark navy contrast slides for Title and Conclusion.
3. **Typography:**
   - Headers: Clean Sans-Serif (Arial or Trebuchet MS, Bold, Navy `#0F172A`).
   - Body: High-readability Sans-Serif (Calibri or Segoe UI, `#334155`).
4. **Slide Layouts:** Avoid boring walls of text. Use structured cards, KPI callout numbers, comparison tables, and highlighted metric badges.

---

### Slide-by-Slide Content:

#### Slide 1: Title Slide (Dark Navy Background `#0F172A`)
- Title: **SevaSetu AI (सेवासेतु)**
- Subtitle: The Unified Health Access & Longitudinal Intelligence Operating System for Bharat
- Key Highlights: Voice-First Indic Triage • ABDM M1 Health Locker • Real-Time IoT Telemetry
- Presenter Info: BITSoM Demo Day | Confidential Investor Pitch

#### Slide 2: The Problem (India's Healthcare Crisis)
- Headline: **India's ₹60,000 Crore Medical Out-of-Pocket Crisis**
- 3 Visual Metric Cards:
  1. **60 Million Indians / Year:** Pushed below the poverty line due to catastrophic out-of-pocket medical bills.
  2. **90% Language Barrier:** Bharat speaks 22+ languages, but all medical reports and drug labels are in English jargon.
  3. **70% Scheme Underutilization:** Over ₹5 Lakh/family cashless covers (Ayushman Bharat PM-JAY) go unclaimed due to paperwork fear.
- Footer Callout: *Paper medical slips are lost, damaged, and disconnected from emergency doctors.*

#### Slide 3: The Solution (SevaSetu AI)
- Headline: **A Personal Digital Clinic & National Health Locker in Every Pocket**
- 3 Core Pillars:
  1. **Voice-First Indic AI:** Conversational triage in Hindi, Marathi, Bengali, Tamil, Telugu, and English via Groq LPU (Llama 3.3 70B, < 500ms).
  2. **AI Diagnostic OCR & Vault:** Snap photo of any blood test/bill; extracts biomarkers (Hb, Sugar, WBC) with zero medical jargon.
  3. **ABDM M1 & IoT Telemetry:** Native Aadhaar/Mobile ABHA creation, doctor QR passes, and sub-millisecond smartwatch vitals sync.

#### Slide 4: Market Opportunity (Massive TAM)
- Headline: **Capturing the World's Fastest Growing Digital Health Market**
- 3 Big Stat Callouts:
  - **TAM: $372 Billion** — Total Indian Healthcare Market by 2025.
  - **SAM: $21 Billion** — Indian Digital Health & Health Insurance market.
  - **SOM: $850 Million** — 500M+ ABHA card holders & wearable fitness users in Tier-2/3/4 Bharat.
- Market Tailwinds: National Digital Health Mission (ABDM) government push + 800M smartphone users.

#### Slide 5: Real-Time Smartwatch Telemetry & Missing Sensor Fusion
- Headline: **Bridging the Smartwatch Reality: Multi-Modal Data Fusion**
- The Industry Problem: Optical smartwatches (Noise, boAt, Apple) measure pulse and oxygen, but CANNOT measure Blood Pressure (lacks cuff) or Blood Glucose (lacks strip).
- SevaSetu's Fusion Solution:
  - **Pulse Rate (76 BPM):** Optical PPG streamed from Noise Watch via Web BLE / 10-Min sync.
  - **Blood Pressure (118/78 mmHg):** Fused from clinic consult logs or digital upper-arm cuff.
  - **Blood Glucose (92 mg/dL):** Automatically extracted from Health Vault Lab OCR.
- Tech Stack: Sub-millisecond Redis distributed cache (< 1ms latency) with clinical safety guardrails (Tachycardia alert >120 BPM).

#### Slide 6: ABDM M1 National Stack & Doctor Consent Pass
- Headline: **100% Compliant with Government of India Digital Health Standards**
- Feature Matrix:
  - **Instant ABHA Generation:** 2-step Aadhaar/Mobile OTP creates official 14-digit ABHA ID & `@abdm` address.
  - **FHIR R4 Interoperability:** Diagnostic tests automatically converted to HL7/FHIR R4 JSON bundles.
  - **Time-Bound Doctor Consent Pass:** Patients issue 2h, 24h, or 7d encrypted QR passes for OPD hospital visits.
  - **Hospital HIP Sync:** 1-click sync with public and private hospital chains.

#### Slide 7: Government Health Scheme Navigator
- Headline: **Unlocking ₹5,00,000 Cashless Cover for Every Family**
- AI Scheme Matching Engine:
  - Evaluates user demographics, state, income, and chronic conditions.
  - RAG Neural Vector Search over 30+ Central and State welfare programs (PM-JAY, MJPJAY, CGHS, ESIC).
  - Provides step-by-step application guidance, empaneled hospital locator, and document checklists.

#### Slide 8: Technical Architecture & Speed Moat
- Headline: **Enterprise-Grade, Scalable Health Infrastructure**
- Architecture Layers:
  - **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Mobile-First PWA (Bottom sheet drawer, numeric keypad).
  - **Backend:** Python 3.11+, FastAPI (Async high-throughput), SQLAlchemy, Pydantic v2.
  - **AI & Vector DB:** Groq Cloud LPU (Llama 3.3 70B), Qdrant Cloud HNSW Indexing, FastEmbed (384-dim).
  - **Storage & Cloud:** Redis Telemetry Cache, PostgreSQL/Supabase, PyTesseract OCR, Railway, Vercel.

#### Slide 9: Competitive Landscape & Moat
- Headline: **Why Competitors Cannot Solve This for Bharat**
- Comparison Table:
  - *Feature* | *SevaSetu AI* | *Practo / 1mg* | *Apple / Google Fit*
  - Multilingual Indic Voice | **YES (6+ Langs)** | NO (English only) | NO (English only)
  - ABDM M1 Native Creation | **YES** | Partial (Read-only) | NO
  - Govt Scheme Matching | **YES (30+ Schemes)** | NO | NO
  - Lab OCR Biomarker Extraction | **YES (Automated)** | NO | NO
  - Sub-ms Redis Wearable Cache | **YES (< 1ms)** | NO | Proprietary
  - Multi-Modal Sensor Fusion | **YES** | NO | NO

#### Slide 10: Business Model & Monetization
- Headline: **High-Margin B2G, B2B, and B2C Revenue Streams**
- 4 Clear Revenue Engines:
  1. **B2G Kiosk Licensing:** Deploying SevaSetu at Primary Health Centres (PHCs) and Ayushman Bharat Centres.
  2. **B2B Insurance & TPA:** Pre-authorization automation and verified longitudinal data sharing to reduce claim fraud.
  3. **B2B Diagnostic Chains:** SaaS subscription for automated AI patient report summaries and ABDM synchronization.
  4. **B2C SevaSetu Pro (₹49/mo):** Multi-member family plan for remote elderly vitals tracking and teleconsultations.

#### Slide 11: Traction & Roadmap
- Headline: **Execution Milestones & Go-To-Market Execution**
- Roadmap Milestones:
  - **Phase 1 (Completed):** ABDM M1 certification, Groq Indic voice triage, Redis wearable fusion engine live on Railway.
  - **Phase 2 (Next 6 Months):** 100,000 ABHA IDs generated, pilot rollout across 20 district PHC kiosks in Maharashtra.
  - **Phase 3 (Next 12 Months):** Smartwatch OEM partnership (Noise/boAt pre-install) + Cashless insurance pre-approval.

#### Slide 12: The Ask & Vision (Dark Navy Background `#0F172A`)
- Headline: **Empowering Bharat's Health Journey**
- The Ask: Seeking Seed Capital / Strategic Health-Tech Partnerships
- Use of Funds: 40% Indic Voice & Vision Engineering • 35% Ground Distribution & PHC Kiosks • 25% Regulatory & Clinical Validation
- Contact & Demo: SevaSetu AI | Live Demo at `aihealthsolution-leadsphere.vercel.app`

---

Execute the code, create the presentation file, save it as `SevaSetu_AI_Pitch_Deck.pptx`, and provide the download link.
```

---

## Prompt 2: PowerPoint VBA Macro (Instant Generation in Microsoft PowerPoint)

> **If you don't have ChatGPT Plus or want to generate the slides directly inside Microsoft PowerPoint on your computer, paste this prompt into ChatGPT:**

```markdown
Write a complete, ready-to-run Microsoft PowerPoint VBA macro subroutine named `CreateSevaSetuPitchDeck()` that automatically builds a professional 12-slide 16:9 pitch deck presentation for "SevaSetu AI".

Requirements for the VBA code:
1. Set presentation slide width to 16:9 widescreen (960 x 540 pt or 13.33 x 7.5 in).
2. Use modern colors:
   - Navy Blue: RGB(15, 23, 42)
   - Emerald Green: RGB(5, 150, 105)
   - Sky Cyan: RGB(14, 165, 233)
   - Card Background: RGB(241, 245, 249)
   - White: RGB(255, 255, 255)
3. Generate all 12 slides:
   - Slide 1: Title (Dark Navy, Emerald Tag, Subtitle)
   - Slide 2: Problem (₹60k Cr OOPE Crisis, 3 Callout Cards)
   - Slide 3: Solution (Voice AI, ABDM Locker, Telemetry)
   - Slide 4: Market Size ($372B TAM, $21B SAM, $850M SOM)
   - Slide 5: Smartwatch Telemetry & Multi-Modal Sensor Fusion (Noise Watch + Lab OCR + Cuff BP)
   - Slide 6: ABDM M1 National Health Stack (ABHA, FHIR R4, Doctor Consent Pass)
   - Slide 7: Government Health Scheme Navigator (RAG Search, PM-JAY)
   - Slide 8: Technology Stack (React 18 PWA, FastAPI, Redis, Qdrant, Groq Llama 3.3)
   - Slide 9: Competitive Moat & Comparison Table
   - Slide 10: Business Model (B2G, B2B Insurance, B2C SaaS)
   - Slide 11: Roadmap & 12-Month Milestones
   - Slide 12: The Ask & Closing Contact
4. Format all text boxes, bold headers, and font sizes cleanly with no overlapping elements.
```

---

## Prompt 3: AI Presentation Generator Format (For Gamma.app / Beautiful.ai / Tome)

> **If you use Gamma.app (Free & 1-click modern visual slides), paste this text directly into Gamma's "Paste in text" prompt box:**

```markdown
Create a modern, visual 12-slide pitch deck for an Indian health-tech startup named "SevaSetu AI". Use a clean medical theme with deep navy and vibrant emerald green accents.

Slide 1: SevaSetu AI — Healthcare Intelligence & Access for 1.4 Billion Citizens
The Voice-First Indic Health Assistant, ABDM Health Locker, and Real-Time IoT Telemetry Platform. BITSoM Demo Day.

Slide 2: The Healthcare Crisis in Bharat
- 60 Million Indians fall into poverty each year due to catastrophic out-of-pocket medical bills.
- 90% Language Barrier: Diagnostic reports and doctor prescriptions are in complex English medical jargon.
- 70% Welfare Underutilization: Over ₹5 Lakh/family cashless covers (Ayushman Bharat PM-JAY) go unutilized due to paperwork friction.
- Fragmented paper slips are lost or damaged before hospital emergencies.

Slide 3: The Solution — SevaSetu AI
- Voice-First Indic AI: Triage in Hindi, Marathi, Bengali, Tamil, Telugu, and English via Groq LPU (Llama 3.3 70B, < 500ms).
- AI Diagnostic OCR: Converts messy blood test reports into clear biomarkers and plain-language explanations.
- ABDM M1 National Stack: Instant Aadhaar/Mobile ABHA ID generation, verification, and time-bound Doctor Consent Passes.

Slide 4: Market Opportunity (India's Digital Health Revolution)
- TAM: $372 Billion (Total Indian Healthcare Market by 2025).
- SAM: $21 Billion (Indian Digital Health, Telemedicine & Health Insurance).
- SOM: $850 Million (500M+ ABHA card holders & wearable fitness users in Tier-2/3/4 cities).
- Catalyzed by Ayushman Bharat Digital Mission (ABDM) and 800M+ smartphone users.

Slide 5: Telemetry Innovation — Multi-Modal Sensor Fusion
- The Reality: Consumer smartwatches (Noise, boAt, Apple) measure pulse, but cannot measure Blood Pressure or Blood Glucose.
- SevaSetu's Fusion Engine:
  * Optical Pulse (76 BPM): Pulled live from Noise Watch via Web Bluetooth / 10-Min sync.
  * Blood Pressure (118/78 mmHg): Fused from verified clinic records or digital upper-arm cuff.
  * Blood Glucose (92 mg/dL): Fused from diagnostic Lab OCR in Health Vault.
- Redis-powered sub-millisecond caching (< 1ms) with automatic tachycardia alerts.

Slide 6: ABDM M1 Certified Health Locker
- Instant 2-step OTP ABHA generation with `@abdm` address.
- Standardized FHIR R4 Bundle exports for national health record interoperability.
- Time-bound Doctor Consent Passes (2h, 24h, 7d) with cryptographically verifiable QR codes.
- 1-click synchronization with hospital HIP systems.

Slide 7: Government Health Scheme Navigator
- AI-driven eligibility matching for 30+ Central and State welfare programs (PM-JAY, MJPJAY, CGHS, ESIC).
- Dense vector RAG search via Qdrant Cloud and FastEmbed embeddings.
- Step-by-step cashless claim guides and empaneled hospital locator.

Slide 8: Scalable Technology Architecture
- Frontend: React 18, TypeScript, Tailwind CSS, Mobile-First PWA with bottom sheets and numeric keypad inputs.
- Backend: Python 3.11+, FastAPI (Async High-Throughput), SQLAlchemy, Pydantic v2.
- Data & Caching: Redis IoT Telemetry Cache, PostgreSQL/Supabase, Qdrant Cloud Vector Store.
- AI & Vision: Groq Cloud LPU (Llama 3.3 70B), FastEmbed embeddings, PyTesseract OCR.
- Infrastructure: Railway (Backend & Redis) and Vercel (Frontend).

Slide 9: Competitive Advantage & Moat
- Voice-First Bharat focus vs. English-only competitors (Practo, Tata 1mg).
- Native ABDM M1 creation and QR doctor passes vs. closed proprietary systems (Apple Health).
- Unified multi-modal data fusion vs. raw uncalibrated smartwatch sensors.
- Zero-install mobile PWA accessible on any smartphone browser.

Slide 10: Multi-Pronged Business Model
- B2G Kiosks: Licensing SevaSetu to State Health Missions for Primary Health Centres (PHCs).
- B2B Health Insurance: Pre-authorization automation and verified longitudinal data sharing to reduce claims fraud.
- B2B Diagnostic Chains: SaaS subscriptions for automated AI lab report summaries.
- B2C Freemium: SevaSetu Pro Family Plan (₹49/month) for remote elderly vitals monitoring.

Slide 11: Traction & 12-Month Roadmap
- Milestone 1: Full ABDM M1 implementation, Groq Indic voice triage, and Redis IoT telemetry live on Railway.
- Milestone 2: 100,000 ABHA IDs generated and pilot rollout across 20 district PHC kiosks in Maharashtra.
- Milestone 3: Smartwatch OEM companion app integration and integrated cashless insurance pre-approval.

Slide 12: The Vision & The Ask
- Backing the Future of Healthcare Access in Bharat.
- Seeking Seed Investment & Strategic Healthcare Partnerships.
- Live Web Application: aihealthsolution-leadsphere.vercel.app
```

---

## Summary of Files in Workspace

* **[`CHATGPT_PPTX_GENERATOR_PROMPT.md`](file:///c:/Users/Dell/Downloads/HealthAIChatbot-LeadSphere-main/CHATGPT_PPTX_GENERATOR_PROMPT.md)**: The ready-to-copy prompts above.
* **[`PITCH_DECK_MASTER_DOCUMENT.md`](file:///c:/Users/Dell/Downloads/HealthAIChatbot-LeadSphere-main/PITCH_DECK_MASTER_DOCUMENT.md)**: The comprehensive 370-line technical reference document with all architecture diagrams and feature specs.
