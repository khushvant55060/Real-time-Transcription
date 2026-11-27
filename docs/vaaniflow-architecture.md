# VaaniFlow — Architecture

*For review · 27 November 2026 · No application code until this document is approved.*

Companion visual: open [vaaniflow-review.html](vaaniflow-review.html) in a browser.

This replaces the speech design in `project_plan_v1.1.md`. The product is unchanged. Speech-to-text and text-to-speech use the OpenAI API. The key stays on the server.

---

## Part 1 — High-level architecture

### 1. Product

VaaniFlow is a web app for one signed-in user at a time.

The user records from the microphone. Hindi, English, and mixed Hinglish appear as live text, then settle into saved phrases. The user edits those phrases, finds them later, exports TXT or PDF, and can hear any transcript or typed text read aloud.

A session is either a recording or a text the user typed. Both live in PostgreSQL and belong to that user.

**In this version:** account, live transcription, edit, recovery, library, TXT/PDF export, Listen, and Speech Studio.

**Later, not in this version:** speaker labels, collaboration, languages beyond Hindi and English, summaries, password reset by email, and any speech model running on our machines or in the browser.

### 2. Speech

| Job | Service | Why this one |
|---|---|---|
| Live transcription | OpenAI Realtime, model `gpt-live-transcribe` | Partial text while the person is still speaking, then a final line when the phrase ends |
| Read aloud | OpenAI Speech API, model `gpt-4o-mini-tts` | Speaks the text we send. A conversational voice model can rephrase, which is wrong for a transcript |

Audio format for both paths: mono PCM, 16-bit, 24 kHz.

The live model does not detect pauses, and it does not return word times, confidence, or a language label. VaaniFlow supplies those:

- A loudness check in the browser commits a phrase after about 700 ms of silence, or at 25 seconds, whichever comes first.
- Phrase start and end come from the browser audio clock.
- The language tag on a phrase is assigned by script: Devanagari, Latin, or mixed.

Language mode (Auto, Hindi, English, Hinglish) is sent to OpenAI as a hint (`languages`, plus a short prompt for Hinglish and any hint words). It biases the transcript. It is not a guarantee.

`gpt-4o-mini-tts` is scheduled to shut down on 6 January 2027. Application code calls a `TtsEngine` interface, so the model can change without a redesign. Voices are optimised for English. Hindi pronunciation will be tested and reported, not promised. Listen screens state that the voice is AI-generated.

### 3. System

```mermaid
flowchart LR
  browser[Browser]
  api[VaaniFlow API]
  db[(PostgreSQL)]
  oai[OpenAI]

  browser -->|"HTTPS: account, library, edits, export"| api
  browser -->|"WSS: audio in, transcript events out"| api
  api --> db
  api -->|"WSS: live transcription"| oai
  api -->|"HTTPS: speech audio"| oai
```

Three processes: the web app, the API, and PostgreSQL. No model container. `docker compose up` starts all three.

The browser never holds the OpenAI key and never opens a socket to OpenAI. The API is the only client of OpenAI.

### 4. Who does what

**Browser.** Microphone capture, 24 kHz frames, silence detection, recording state, live transcript view, reconnect buffer, editor, library, player, Speech Studio.

**API.** Authentication, ownership, sessions and segments, search, export, the WebSocket gateway, the OpenAI transcription session, and the speech stream. It translates OpenAI events into our own messages and writes each final phrase as it arrives.

**PostgreSQL.** Users, sessions, segments, tags, and usage. Full-text search lives here. No separate search engine.

**OpenAI.** Transcription and speech audio only. We send audio or text and receive text or audio. We do not send account passwords.

### 5. Privacy

Before the first recording, the user sees a notice: microphone audio is sent to OpenAI to produce the transcript, and text sent to Listen or Speech Studio is sent to OpenAI to produce the voice. VaaniFlow does not store the audio. The user can delete the account and every transcript.

Logs carry request and session ids. They do not carry transcript text, audio, or the API key.

### 6. Application flow

#### 6.1 Account

1. Landing offers Sign up, Log in, and a short product line.
2. Register and log in use email and password. Passwords are stored as Argon2id hashes.
3. Login sets a short-lived access token and a rotating refresh token in an httpOnly, Secure, SameSite cookie.
4. Logout revokes the current refresh token. Logout everywhere revokes the rest.
5. Every database query is filtered by the signed-in user. A user cannot read or change another user's session.

Delete account removes the user and their sessions, segments, tags, and usage rows.

#### 6.2 First recording

1. The dashboard empty state leads with New recording.
2. The browser asks for the microphone and shows the privacy notice.
3. The user picks Auto, Hindi, English, or Hinglish, then Start.
4. The API creates a session in status `recording` and returns a one-time socket ticket, valid for 30 seconds.
5. The browser connects with that ticket. The API opens one OpenAI transcription session and sends the language hint.
6. The browser streams 24 kHz frames, each with a sequence number. The API forwards them and answers with `ack` for the last contiguous sequence it accepted.
7. Partial text is shown lighter, as interim. It can still change.
8. On a pause, the browser commits the turn. OpenAI returns the final line. The API saves it at once and the browser shows it in normal type.
9. Pause and resume keep the same session. Stop finalises the open turn, closes both sockets, marks the session `completed`, and opens the editor.

The screen always shows one status: connecting, listening, transcribing, saving, saved, reconnecting, or error. A timer runs while recording. A level meter shows that the microphone is live.

Maximum length is 60 minutes. The UI warns before the limit, then stops and saves.

#### 6.3 Edit

1. The editor lists saved phrases in order.
2. The machine text is immutable. A change is stored in `edited_text`.
3. Edits autosave after a short pause, with a Saved indicator. The write sends the segment version. A stale version is rejected and the editor reloads that segment.
4. Show original compares the two texts. Revert on a phrase clears `edited_text`.

#### 6.4 Recovery

1. The browser keeps unacknowledged audio in memory and in IndexedDB.
2. If the socket drops, the client reconnects with backoff, obtains a new ticket, and replays from the last `ack`.
3. Writes are unique on `(session_id, seq)`, so a replay cannot insert the same phrase twice.
4. If the tab closes or the heartbeat stops, phrases already saved stay saved. The session becomes `interrupted`.
5. The next visit shows a banner: Resume or Finish. Resume continues the same session. Finish marks it `completed`.

#### 6.5 Library

The dashboard lists the user's sessions, newest first, with title, date, duration, language, and status.

The user can search text, filter by date, language, status, and tag, sort, rename, tag, archive, and soft-delete. Delete asks for confirmation and offers undo. A purge removes soft-deleted rows after 30 days.

Search covers original and edited text. PostgreSQL has no Hindi stemmer, so matching is tokens and trigrams. That limit is stated in the product.

The user can also create a text-only session without recording.

#### 6.6 Export

From the editor, export downloads TXT or PDF.

- TXT uses edited text unless the user asks for the original. Timestamps are optional.
- PDF includes the title and metadata, and embeds Noto Sans Devanagari plus a Latin font so Hindi does not render as boxes.

#### 6.7 Listen

1. In the editor the user presses Listen. Audio does not start by itself.
2. The API reads the edited text (original if asked), splits it into sentence-sized chunks under 4,096 characters, and streams speech for the first chunk immediately.
3. The browser plays that audio and highlights the phrase being spoken. Later chunks are requested while playback continues.
4. Controls: play, pause, stop, previous phrase, next phrase, speed from 0.75× to 1.5×, and a voice. The default voice and speed are saved in settings.
5. Download builds a WAV in the browser from the chunks already received. The server does not keep the audio.

#### 6.8 Speech Studio

A separate page. The user types, pastes, or imports a saved transcript, picks language mode and voice, then generates, plays, and downloads. The same speech path and the same character limit apply. A counter shows how much of the limit is used.

#### 6.9 Settings

Default language mode, theme, default voice, and speaking speed. The user can delete all data from this page.

Light and dark theme. Layout works on mobile, tablet, and desktop. Keyboard access is required, including the player. Transcript updates go through an ARIA live region.

#### 6.10 When something fails

| What happened | What the user sees | What the system does |
|---|---|---|
| Microphone blocked or missing | How to allow it, and a retry | Recording does not start |
| Browser cannot capture or play audio | A short unsupported-browser message | No socket is opened |
| Socket drops mid-recording | Status: reconnecting | Replay unacknowledged audio |
| OpenAI errors or times out | Speech service unavailable, try again | Keep saved phrases. Keep the local audio buffer until the user stops or retries |
| Daily cap or concurrency cap | The limit, and that the session was saved | Refuse the new stream. Do not drop saved text |
| Login expired during a recording | No password prompt if refresh works | Silent refresh, then a new socket ticket |
| Text over the speech limit | The limit, and an offer to read phrase by phrase | Do not send the oversized request |
| Database write fails | A warning that the last phrase is not saved yet | Retry with backoff. Do not discard the phrase |

There is no on-device speech fallback. If OpenAI is unavailable, transcription and read-aloud wait until it is.

### 7. Recording states

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> connecting: Start
  connecting --> recording: Socket ready
  connecting --> error: Mic, ticket, or OpenAI failed
  recording --> paused: Pause
  paused --> recording: Resume
  recording --> stopping: Stop
  paused --> stopping: Stop
  stopping --> completed: Finals saved, sockets closed
  recording --> interrupted: Heartbeat lost or tab closed
  paused --> interrupted: Heartbeat lost or tab closed
  interrupted --> connecting: Resume
  interrupted --> completed: Finish
  error --> idle: Dismiss
  completed --> [*]
```

---

## Part 2 — Low-level design

### 8. Repository

```
vaaniflow/
  apps/web/          React, TypeScript, Vite, Tailwind
  apps/api/          FastAPI. Auth, library, gateway, speech adapters
  infra/             Dockerfiles, Compose, environment sample
  docs/              This document and the HTML review board
  tests/             API, socket, and end-to-end fixtures
```

Speech adapters live inside `apps/api` behind two interfaces:

- `SttSession` — open a live transcription session, append audio, commit a turn, yield interim and final text.
- `TtsEngine` — list voices, stream speech for one chunk of text.

The first adapters are OpenAI. Model ids come from configuration, not from the user interface.

### 9. Processes and configuration

Compose services: `web`, `api`, `db`.

| Variable | Role |
|---|---|
| `DATABASE_URL` | PostgreSQL |
| `JWT_SECRET` | Access tokens |
| `CORS_ORIGINS` | Browser origin allow-list |
| `OPENAI_API_KEY` | Server only. Never in the frontend bundle or the repo |
| `OPENAI_STT_MODEL` | Default `gpt-live-transcribe` |
| `OPENAI_TTS_MODEL` | Default `gpt-4o-mini-tts` |
| `OPENAI_TTS_VOICE` | Default voice, overridable per user |
| `VAD_SILENCE_MS` | Default 700 |
| `MAX_UTTERANCE_S` | Default 25 |
| `MAX_SESSION_MINUTES` | Default 60 |
| `MAX_CONCURRENT_SESSIONS` | Cap on live sockets |
| `TTS_MAX_CHARS` | Default 4096, the Speech API limit |
| `DAILY_STT_MINUTES` | Per-user cap |
| `DAILY_TTS_CHARS` | Per-user cap |

A committed `.env.example` lists the names and leaves the secrets empty. `.env` stays untracked.

### 10. Browser modules

| Module | Responsibility |
|---|---|
| `capture` | `getUserMedia`, AudioWorklet, resample to 24 kHz mono PCM16, frames of about 100 ms |
| `turns` | Loudness threshold. Emit `commit` after silence or at the utterance cap. Record start and end on the audio clock |
| `recorder` | The state machine in section 7. Sequence numbers. IndexedDB buffer of unacknowledged frames |
| `socket` | Ticket connect, send, ack, reconnect with jitter |
| `transcript` | Interim line for the open turn. Replace it in place when the final arrives |
| `editor` | Inline edit, debounce, version check, revert, original toggle |
| `library` | List, search, filters, banners |
| `player` | Queue PCM chunks, highlight the active phrase, speed, download WAV |
| `studio` | Composer for typed or imported text |

Supported browsers: the latest two versions of Chrome, Edge, Firefox, and Safari, desktop and mobile, where AudioWorklet and `getUserMedia` exist. Gaps are documented when found, not assumed away.

### 11. API modules

| Module | Responsibility |
|---|---|
| `auth` | Register, login, refresh rotation, logout, account delete |
| `sessions` | Create, list, update, soft-delete, restore, resume, finish |
| `segments` | Idempotent insert of finals, edit, revert |
| `search` | Query, filters, snippet |
| `export` | TXT and PDF |
| `gateway` | Ticket check, one socket per session, heartbeat, sequencing, acks |
| `stt` | One OpenAI transcription socket per live session. Map events. Persist finals |
| `tts` | Validate, split, stream, record usage. Do not store audio |
| `usage` | Enforce daily caps before a stream starts |

### 12. WebSocket between browser and API

URL: `wss://<api>/ws/transcribe?ticket=<one-time>`.

The ticket is single-use, bound to the user and the session, and dies after 30 seconds. The access token is not put in the URL.

**Browser to API**

| Message | Payload |
|---|---|
| `start` | `sessionId`, `languageMode`, optional `hintWords`, optional `resumeFromSeq` |
| `audio` | Binary: sequence number, then PCM16 bytes |
| `commit` | End of a phrase. Includes `startMs` and `endMs` from the audio clock |
| `pause`, `resume`, `stop` | Control |
| `ping` | Every 10 seconds |

**API to browser**

| Message | Payload |
|---|---|
| `ready` | Protocol version and limits |
| `status` | `connecting`, `listening`, `transcribing`, `saving`, `saved`, `reconnecting` |
| `interim` | `turnId`, `text` |
| `final` | `segmentId`, `seq`, `text`, `startMs`, `endMs`, `language` |
| `ack` | `lastSeq`. The browser may drop audio up to that sequence |
| `error` | `code`, `message`, `recoverable` |
| `closed` | `reason` |

Frames over the size limit are rejected. A session over the concurrency cap is refused before the OpenAI socket opens.

### 13. Mapping to OpenAI transcription

On `start`, the API connects to:

`wss://api.openai.com/v1/realtime?intent=transcription`

It sends `session.update` with type `transcription`, PCM at 24 kHz, model `gpt-live-transcribe`, and `turn_detection` null. Language mode becomes:

| Mode | `languages` | Prompt |
|---|---|---|
| Auto | `hi`, `en` | None |
| Hindi | `hi` | None |
| English | `en` | None |
| Hinglish | `hi`, `en` | Short note that speech mixes Hindi and English. Hint words, if any, go in `keywords` |

Each audio frame is forwarded as `input_audio_buffer.append`.

`commit` from the browser becomes `input_audio_buffer.commit`.

| OpenAI event | Our action |
|---|---|
| `conversation.item.input_audio_transcription.delta` | Append into the open turn and send `interim`. Match on `item_id` |
| `input_audio_buffer.committed` | Remember `item_id` for this turn |
| `conversation.item.input_audio_transcription.completed` | If `item_id` matches, save the final and send `final` |
| `conversation.item.input_audio_transcription.failed` or `error` | Send `error`. Leave already saved phrases in place |

Completion events are matched by `item_id`, not by arrival order.

`delay` starts at `low` so partial text appears while the person is speaking. It is a configuration value. It will be tuned against real recordings, and the measured latency will be published. No latency figure is claimed here.

The API forwards audio only while the session is `recording`. Pause stops forwarding and does not commit a silent turn. Resume continues the same OpenAI session when it is still open. If OpenAI has closed it, the API opens a new one and the browser replays from the last ack.

### 14. Text to speech

`POST /api/v1/tts/stream`

Body: either `text`, or `sessionId` plus an optional segment range. Also `voice`, `speed` (0.75–1.5), and `version` (`edited` or `original`).

The API:

1. Loads text the user owns, or accepts typed text under the same cap.
2. Normalises whitespace. Splits on sentence boundaries, then splits any piece still over `TTS_MAX_CHARS`.
3. Calls `POST /v1/audio/speech` with `gpt-4o-mini-tts`, `response_format: pcm`, and `stream_format: audio`.
4. Streams length-prefixed frames to the browser: sequence, sample rate 24000, the text span, then PCM16. The last frame sets `done`.
5. Writes one usage row: user, model, voice, character count. Not the text.

`POST /api/v1/tts/synthesize` returns one WAV for a short request, for Speech Studio download when the user wants a file from the server in a single response. The same cap applies. The file is not stored.

`GET /api/v1/tts/voices` returns the voices we expose (starting with `marin` and `cedar`, plus the others the Speech API lists) and the AI-generated disclosure string the UI must show.

Playback speed is applied in the Web Audio player so we do not regenerate audio to change speed. The `speed` field on the OpenAI request stays at 1.

### 15. Data model

PostgreSQL 16. Identifiers are UUIDs. Migrations are Alembic.

**users** — `id`, unique `email`, `password_hash`, `display_name`, `settings` (jsonb: language mode, theme, voice, speed), timestamps, `deleted_at`.

**refresh_tokens** — `id`, `user_id`, `token_hash`, `family_id`, `expires_at`, `revoked_at`, `created_at`, `user_agent`.

**sessions** — `id`, `user_id`, `title`, `status` (`recording`, `paused`, `interrupted`, `completed`, `failed`), `language_mode` (`auto`, `hi`, `en`, `hinglish`), `engine` (the STT model id), `started_at`, `ended_at`, `duration_ms`, `last_seq_acked`, `notes`, `is_pinned`, `archived_at`, `deleted_at`, `search_vector`, `version`, timestamps.

**transcript_segments** — `id`, `session_id`, `seq`, `start_ms`, `end_ms`, `original_text`, `edited_text` null, `language` (`devanagari`, `latin`, `mixed`), `is_final` true for every stored row, `edited_at`, `version`. Unique `(session_id, seq)`.

**tags** — `id`, `user_id`, `name`, unique per user. **session_tags** — `session_id`, `tag_id`.

**usage_events** — `id`, `user_id`, `session_id` null, `kind` (`stt` or `tts`), `model`, `seconds` null, `char_count` null, `created_at`.

Indexes: `sessions (user_id, created_at desc)`, `sessions (user_id, status)`, unique `transcript_segments (session_id, seq)`, GIN on `search_vector`, GIN trigram on segment text. The search configuration is `simple`.

Rules:

- Repository methods take `user_id` and apply it on every query. Tests call each route as a different user and expect refusal.
- Deleting a session cascades to its segments. Soft-delete hides the row first.
- A database trigger maintains `search_vector` from original and edited text.
- `original_text` has no update path in the application.

### 16. HTTP API

Prefix `/api/v1`. JSON. Errors use problem details: `type`, `title`, `status`, `detail`, `code`.

| Method and path | Purpose |
|---|---|
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/logout-all` | Account |
| `GET /me`, `PATCH /me`, `DELETE /me` | Profile, settings, delete account |
| `POST /sessions` | Start a recording, or create a text-only session |
| `GET /sessions` | List. Query: `q`, `status`, `language`, `tag`, `from`, `to`, `sort`, `cursor`, `limit` |
| `GET /sessions/{id}` | Session plus segments |
| `PATCH /sessions/{id}` | Title, notes, tags, archive, pin |
| `DELETE /sessions/{id}` | Soft-delete. `POST /sessions/{id}/restore` undoes it |
| `POST /sessions/{id}/resume`, `POST /sessions/{id}/finish` | Interrupted session |
| `POST /sessions/{id}/ws-ticket` | One-time socket ticket |
| `PATCH /segments/{id}` | Edit. Body includes `version` |
| `POST /segments/{id}/revert` | Clear `edited_text` |
| `GET /sessions/{id}/export` | Query: `format` txt or pdf, `version` edited or original, `timestamps` |
| `GET /tts/voices`, `POST /tts/stream`, `POST /tts/synthesize` | Speech |
| `GET /health`, `GET /ready` | Process up, database reachable |

Create session accepts `Idempotency-Key`. List uses cursor pagination. Auth and ticket routes are rate-limited per IP and per account.

### 17. Phrase language tag

After the final text arrives, the API sets `language`:

- Devanagari letters and no Latin letters → `devanagari`
- Latin letters and no Devanagari → `latin`
- Both → `mixed`
- Neither → `latin`

This is a display and filter tag. It is not a claim about the language the model detected.

### 18. Security

- HTTPS and WSS only.
- Argon2id, short access tokens, rotating refresh cookies, one-time socket tickets.
- Login rate limit with backoff.
- Ownership checks in the repository layer.
- Pydantic validation, parameterised queries, a maximum frame size, CSRF protection on cookie routes.
- Secrets in environment variables only. Secret scanning in CI.
- Per-user and per-IP rate limits. Session length cap. Daily speech caps. Concurrency cap.
- No third-party analytics.

### 19. Screens

| Screen | What it contains |
|---|---|
| Landing | One-line pitch, Log in, Sign up |
| Login and Register | Fields, errors, link between the two |
| Dashboard | Search, filters, session rows, empty state, interrupted banner, New recording |
| Live recording | Language mode, Start / Pause / Stop, timer, level, status, interim and final text |
| Editor | Title, phrases, inline edit, original toggle, revert, Saved, export, delete |
| Listen | Docked on the editor: play, pause, stop, previous, next, speed, voice, highlight, download, AI disclosure |
| Speech Studio | Text, import, language, voice, character count, generate, play, download |
| Export | Format, version, timestamps |
| Settings | Defaults, theme, voice, speed, delete account |
| System states | Mic help, offline, reconnecting, limit reached, session expired, unsupported browser |

The HTML review board draws these screens. It is the visual to approve before implementation. A Figma file can be traced from it later. This review does not depend on a Figma account.

### 20. Build order, after approval

Documents first, then code, in this order. Each step stays runnable.

1. Repo, Compose, database migrations, health checks.
2. Auth and session library, including the dashboard.
3. Capture, socket, and a fake speech adapter, so the state machine works without spending API calls.
4. OpenAI transcription adapter, live text, and immediate save.
5. Editing and recovery.
6. Listen and Speech Studio.
7. Export, settings, accessibility, rate limits, and end-to-end tests.

The fake adapter in step 3 returns scripted interim and final lines. Tests use it. The OpenAI adapters are covered by a small number of recorded contract tests, not by the whole suite.

### 21. Limits to state in the product

- Quality of Hindi, English, and Hinglish transcripts will be measured on a fixed clip set and published. It is not promised here.
- Hindi speech quality of the English-optimised voices will be measured the same way.
- The Speech API shutdown date of 6 January 2027 is a scheduled dependency change. The `TtsEngine` interface is the mitigation.
- Search does not stem Hindi.
- Audio is not kept, so a lost phrase that never reached `final` cannot be transcribed again unless it is still in the browser buffer.
- Free or cheap hosting can still cold-start the API process. That is a host limit, separate from OpenAI.
