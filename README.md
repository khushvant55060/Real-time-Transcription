# VaaniFlow

Accounts, the session library, and the browser screens for them. Live transcription is not in this slice.

## Run

PostgreSQL must already be running. This app does not start Docker. Use two terminals.

**API**

```powershell
python scripts/create_databases.py
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Web**

```powershell
cd apps/web
npm install
npm run dev
```

The site is `http://127.0.0.1:5173`. It calls `http://127.0.0.1:8000`. Health: `http://127.0.0.1:8000/api/v1/health`

Sign in, then use New recording for the microphone, Speech Studio to hear typed text, and a session page to edit a phrase, play it, or download TXT or PDF. Settings is in the account menu. `SPEECH_PROVIDER=auto` uses OpenAI when `OPENAI_API_KEY` is set, and a practice voice when it is not. Audio and spoken text are not stored.

Usage, from this machine only: `http://127.0.0.1:8000/api/v1/usage`

That page totals the speech calls this API records, with an estimated dollar amount from published OpenAI list prices. It does not see use of the same key by another program. The daily cap defaults to 1.00 USD.

The OpenAI key stays in the root `.env` file, which is gitignored. Do not put it in source or in `.env.example`.
