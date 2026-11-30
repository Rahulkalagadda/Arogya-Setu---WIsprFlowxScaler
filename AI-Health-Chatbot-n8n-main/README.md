# SevaSetu Awaaz — Frontend Application

Mobile-first, accessible, multilingual voice-first healthcare communication assistant built with React 18, Vite 5, TypeScript, and Tailwind CSS.

> **Active Application Scope:** All routes (`/`, `/voice`, `/awaaz`) render the **SevaSetu Awaaz** patient voice journey (Welcome → Language → Speaker Context → Start Method → Consent → Voice Conversation / Record Message → Emergency Override → Summary Review & Read-Aloud → Confirmation / Optional Save / Explicit Share).  
> Complete architecture, benchmark notes, security design, and 10 Mermaid diagrams live in the repository root [`../README.md`](../README.md).

---

## Local Development

### Prerequisites
- Node.js 18+ and npm
- FastAPI backend running on `http://127.0.0.1:8000` (see [`../README.md`](../README.md))

### Start Frontend

```powershell
cd AI-Health-Chatbot-n8n-main
npm install
npm run dev
```

- **Dev URL:** `http://localhost:5173` (Vite proxies `/api` and `/health` to `http://127.0.0.1:8000` automatically so `HttpOnly` cookies and streaming WebSockets stay same-origin).
- **Production Builds:** Explicitly set `VITE_API_BASE_URL` to your deployed backend `/api` URL before running `npm run build`. Builds without `VITE_API_BASE_URL` surface a clear configuration error rather than calling any legacy host.

### Quality Checks

```powershell
npm run lint
npx tsc --noEmit
npm run build
```
