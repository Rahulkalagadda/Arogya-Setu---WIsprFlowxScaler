# Deploying SevaSetu Awaaz Backend (Render / Railway / Cloud Containers)

Checklist for deploying the FastAPI **SevaSetu Awaaz** backend safely in `ENVIRONMENT=production`.

## 1. Required Configuration
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:$PORT`

## 2. Required Production Environment Variables

| Variable | Description |
| :--- | :--- |
| `ENVIRONMENT` | Set to `production` (enforces startup checks for secrets, DB, and CORS) |
| `DEBUG` | Set to `False` |
| `DATABASE_URL` | Managed PostgreSQL URL (`postgresql://...`) |
| `GROQ_API_KEY` | Groq Cloud API Key for Whisper STT & LLM extraction |
| `SECRET_KEY` | Long random secret (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `ALLOWED_ORIGINS` | Comma-separated exact HTTPS frontend origins (never `*`) |
| `COOKIE_SECURE` | `true` (required over HTTPS) |
| `COOKIE_SAMESITE` | `none` if frontend & backend are on separate domains, else `lax` |
| `REDIS_URL` | Managed Redis URL for shared multi-worker rate limiting |
| `TRUSTED_PROXY_IPS` | Comma-separated trusted reverse-proxy IPs for `X-Forwarded-For` |

> **Frontend Build Note:** Always set `VITE_API_BASE_URL=https://<your-backend-domain>/api` when building `AI-Health-Chatbot-n8n-main/`.
