# VaaniFlow — Continue from here

*27 November 2026. Give this file to the next agent. Do not re-plan the product.*

The product design is already approved. This file is enough to continue. Open one of the documents below only when the task needs that detail. Do not read the whole set, and do not read every file in `quality-gates/`.

1. [vaaniflow-architecture.md](vaaniflow-architecture.md) — behaviour, speech, data, API, screens
2. [vaaniflow-engineering.md](vaaniflow-engineering.md) — folders, layers, standards, terminal run
3. [vaaniflow-review.html](vaaniflow-review.html) — screen wireframes
4. `quality-gates/10-lifecycle-master.md` — slice checklist, only while starting a new slice

Speech is OpenAI only. Live transcription is `gpt-live-transcribe`. Read-aloud is `gpt-4o-mini-tts`. The key stays on the server. There is no local Whisper, Kokoro, Piper, or in-browser model. Docker is not used. Run the API and, once it exists, the web app from two terminals.

## Rules for the next agent

- Do not `git add`, commit, or push unless the user asks in that chat.
- Do not print, copy, or commit `.env`. The OpenAI key and the database password stay there. `.env.example` has empty placeholders only.
- Do not connect to or migrate any database other than `vaaniflow` and `vaaniflow_test` on `localhost:5432`.
- Do not invent features that the architecture marks as later (summaries, diarization, collaboration, password reset by email, on-device speech).
- One slice at a time. Each slice stays runnable and has tests. Follow `quality-gates/` for that slice: plan, then code, then lint and tests.
- When speech calls are added, record them through `UsageService.record` in `apps/api/app/services/usage.py` before the OpenAI call is allowed to proceed. That is how the shared key is metered.

## What is already done

Slices 1 through 6 are in the app: accounts, the library, live capture, OpenAI transcription, phrase edit and recovery, read-aloud, TXT and PDF export, settings, and rate limits.

| Item | State |
|---|---|
| Databases | `vaaniflow` and `vaaniflow_test` on localhost:5432, Alembic head `20261127_0004` |
| Accounts and library | Unchanged from slice 1. Text notes remain |
| Live socket | `POST /api/v1/sessions/{id}/ws-ticket`, `ws://127.0.0.1:8000/ws/transcribe`. Messages: start, audio, commit, pause, resume, stop, ping, ready, status, interim, final, ack, error, closed |
| Speech | `SPEECH_PROVIDER=auto` uses OpenAI when `OPENAI_API_KEY` is set, otherwise `FakeStt` / `FakeTts`. Tests force `fake`. Model ids: `gpt-live-transcribe`, `gpt-4o-mini-tts` |
| Phrases | Finals save immediately. `PATCH /segments/{id}` and `POST /segments/{id}/revert`. Stale version is 409. Heartbeat timeout marks the session interrupted |
| Read-aloud | `GET /tts/voices`, `POST /tts/stream`, `POST /tts/synthesize`. Usage is recorded before an OpenAI speech call. Audio is not stored |
| Export | `GET /api/v1/sessions/{id}/export?format=txt\|pdf&version=edited\|original&timestamps`. PDF embeds Noto Sans and Noto Sans Devanagari |
| Settings | `/settings` saves language mode, theme, voice, and speed through `PATCH /me`. Dark theme uses `data-theme`. Delete account is on this screen |
| Rate limits | Register, login, refresh, and socket tickets. 429 includes `Retry-After`. Tests raise the caps so the suite can register many accounts |
| Web | Library, `/record/:id`, session editor with Listen and export, `/studio`, `/settings` |
| Tests | API 46 passing, mypy and ruff clean. Web 9 Vitest tests, `tsc` clean |

`JWT_SECRET` is already in `.env`. Do not print it. Keep the site and the API on `127.0.0.1`. The folder name contains `&`, so `apps/web` scripts call `node ./node_modules/...`. `npx` still breaks on this path.

## What is still pending

The approved screens through settings are built. Two checks remain outside this slice:

- A pass with a real microphone: allow the mic, speak, confirm a final phrase, then try mic blocked, a dropped socket, speech service down, and the daily limit. Saved phrases must stay saved.
- Listen still has play, stop, speed, voice, and download. Previous phrase and next phrase from the architecture are not on the bar yet.

Do not rebuild auth, the library, the socket, the speech adapters, export, or settings.

## Frontend shape

`apps/web` already exists. Add later screens inside it.

Match [vaaniflow-engineering.md](vaaniflow-engineering.md) section 3:

```
apps/web/
  src/main.tsx
  src/app/                 router, providers, theme
  src/features/auth/
  src/features/library/
  src/features/recording/
  src/features/editor/
  src/features/studio/
  src/features/settings/
  src/components/          only after a second feature needs the control
  src/lib/                 one API client, problem-details parser
```

Stack: React, TypeScript, Vite, Tailwind. `tsc --strict`. No `VITE_` variable for the OpenAI key. Access token in memory. Refresh cookie is httpOnly. Server data goes through `src/lib`. Recording state stays inside `features/recording`.

Run it from a second terminal with `npm run dev`. It calls `http://127.0.0.1:8000`. CORS already allows `http://127.0.0.1:5173`.

## First task for the new agent

The product slices in this file are built. The next check is a real microphone pass, then previous and next phrase on Listen if that is still missing.

Do not restart the architecture. Do not rebuild the tables. Do not switch speech providers.
