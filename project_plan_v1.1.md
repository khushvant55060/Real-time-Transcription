# VaaniFlow — Full Project Plan (Pre-Implementation)

*Version 1.1 · 25 November 2026 · Status: for review. No code has been written.*

**Revision 1.1 (25 Nov 2026):** text-to-speech (TTS) is now a core feature with the same standing as speech-to-text (STT). Added: one Speech worker that hosts both engines, section 8.4 with the STT and TTS engine decisions (checked against current sources on 25 Nov 2026), TTS requirements (FR-V), TTS API contract, TTS screens, a dedicated TTS phase, and updated risks, tests and decisions. The earlier schedule of 6–7 weeks understated the phase total, so section 16 now carries a corrected estimate.

This plan follows your Master Project Instruction. It covers requirements, architecture, data model, contracts, screens, roadmap and acceptance criteria. Implementation starts only after you approve it.

## 1. Product summary

**VaaniFlow** is a web application that captures microphone audio, transcribes it progressively in real time (Hindi, English and mixed Hinglish speech), lets the user edit the transcript, reads any transcript or typed text aloud with natural text-to-speech (TTS), and stores every session in PostgreSQL with full CRUD, search, filtering and TXT/PDF export.

**Positioning:** a production-minded, privacy-friendly, fully open-source transcription product built for a technical hiring assessment. The core workflow (record, transcribe, edit, save, find, export) must be complete and reliable before any optional feature is started.

## 2. Binding constraints (from your brief and your last note)

| # | Constraint | Consequence for the plan |
|---|---|---|
| C1 | Open-source, free STT and TTS only | faster-whisper and Silero VAD for STT, Kokoro-82M (primary) and Piper (alternative) for TTS. No paid APIs. |
| C2 | You cannot run heavy models on your own system | Models run **remotely on a free host**, or **on the end user’s device**, never required on your machine. Local development uses a tiny model or the deployed Speech worker. |
| C3 | No paid dependencies without approval | Free tiers only. Every limit is documented in the README. |
| C4 | STT and TTS engines must be replaceable | One `SttEngine` interface with multiple adapters. A matching TtsEngine interface covers speech output. |
| C5 | Never invent features or performance numbers | All benchmarks are measured and published. Unmeasured items are labelled “not measured”. |
| C6 | Work phase by phase, keep it runnable | Every phase ends with a working, tested build. |

## 3. Goals, non-goals and success metrics

**Goals**

1. Live transcription with visible interim text that becomes final text.
2. First-class Hindi-English code-switching.
3. Natural-sounding read-aloud of transcripts and typed text in Hindi, English and mixed text, using open-source TTS only.
4. No transcript loss if the tab, network or server fails.
5. Original machine transcript and user edits are both preserved.
6. A deployed public demo, Docker one-command local setup, and professional documentation.

**Non-goals (v1)**

- Speaker diarization, multi-user live collaboration, mobile native apps, languages beyond Hindi and English, storing raw audio on the server by default, voice cloning, speech-to-speech translation, training or fine-tuning models.

**Success metrics (targets to measure, not claims)**

| Metric | Target | How measured |
|---|---|---|
| Interim text latency (speech to first visible words) | under 2 s on the deployed host | Client timestamps vs. server timestamps, logged per session |
| Final segment latency after a pause | under 3 s | Same |
| Real-time factor (RTF) of the chosen STT model on the host | under 1.0 | Benchmark script, published in docs |
| Word error rate on a small Hindi, English and Hinglish test set | Report honestly per language | Script with a labelled test set |
| TTS time to first audio (text submitted to first sound) | under 2 s for a typical sentence | Client timestamps, logged per request |
| TTS real-time factor | under 1.0 on the chosen engine and host | Benchmark script, published in docs |
| TTS quality for Hindi, English and Hinglish | Report honestly per language | Round-trip check (TTS then STT, compare WER) plus a small blind listening test |
| Transcript loss on forced disconnect | 0 finalized segments lost | Automated recovery test |
| Core flow completion by a new user | under 60 s from sign-up to first recording | Manual usability check |

## 4. Personas and user journeys

**Personas**

- **Meera, a student** who records lectures in Hinglish and wants searchable notes.
- **Arjun, a journalist** who records interviews, edits the text and exports PDF.
- **Reviewer, a hiring evaluator** who opens the demo URL, tests the flow and reads the repo.

**Journey 1: First recording**

1. Sign up or log in.
2. Dashboard shows an empty state with a prominent “New recording” button.
3. Microphone permission prompt with a privacy notice.
4. User picks language mode (Auto, Hindi, English, Hinglish) and clicks Start.
5. Live view shows waveform, timer, interim text in a lighter style, and finalized text in normal style.
6. User pauses and resumes. On Stop the session is finalized and saved.
7. The editor opens with the transcript.

**Journey 2: Edit and export**

1. Open a session from History.
2. Edit segment text inline. Changes autosave (debounced) and show a “Saved” indicator.
3. Toggle “Show original” to compare with the machine text. Restore any segment to original.
4. Export as TXT or PDF.

**Journey 3: Interrupted recording recovery**

1. The network drops or the tab closes mid-recording.
2. Finalized segments are already saved. The session is marked `interrupted`.
3. On the next visit a banner says “Recording interrupted. Resume or finish.”
4. Resume continues the same session. Finish closes it.

**Journey 4: Find and manage**

1. Search by text across all sessions, filter by date, language and status, sort.
2. Rename, tag, archive or delete (with confirmation and soft-delete undo).

**Journey 5: Cold start**

If the free STT host is asleep, the UI shows “Waking up the transcription engine (about 30–60 s)” with a progress state, then proceeds automatically.

**Journey 6: Listen to a transcript**

1. Open a session and press Listen.
2. The player starts speaking the first segment within about 2 s while later segments are still being generated.
3. The current segment is highlighted. The user can pause, skip by segment and change speed.
4. Mixed Hindi and English text is split by language and spoken with the matching voice.
5. The user can download the audio as a WAV file.

**Journey 7: Speech Studio (text to speech)**

1. Open Speech Studio from the navigation.
2. Type or paste text, or import a saved transcript. Pick language mode and voice, then preview.
3. Generate, play and download.
4. If the server engine is busy or asleep, the app offers to run the voice on the user’s device instead.

## 5. Functional requirements

Priority: **M** = must, **S** = should, **C** = could. Every requirement has an ID used in tests and acceptance criteria.

### 5.1 Authentication and accounts

| ID | Requirement | Pri |
|---|---|---|
| FR-A1 | Register and log in with email and password (Argon2id hashing). | M |
| FR-A2 | Access token (short-lived) plus refresh token in an httpOnly, secure, SameSite cookie, with rotation. | M |
| FR-A3 | Logout and logout-everywhere (revoke refresh tokens). | M |
| FR-A4 | Every data query is scoped to the authenticated user. | M |
| FR-A5 | Delete account and all data. | S |
| FR-A6 | Guest demo mode with a pre-seeded read-only account for reviewers. | S |
| FR-A7 | Password reset by email. Needs a free SMTP option, so it is deferred to the roadmap. | C |

### 5.2 Audio capture and recording control

| ID | Requirement | Pri |
|---|---|---|
| FR-R1 | Capture microphone audio with `getUserMedia` and an AudioWorklet producing 16 kHz mono PCM16 frames. | M |
| FR-R2 | Start, pause, resume and stop, with explicit state machine: `idle, connecting, recording, paused, stopping, completed, interrupted, error`. | M |
| FR-R3 | Live level meter and waveform. | S |
| FR-R4 | Microphone selection and permission-denied guidance. | S |
| FR-R5 | Browser capability check with a clear message for unsupported browsers. | M |
| FR-R6 | Maximum session duration (default 60 min, configurable) with a warning before the limit. | M |
| FR-R7 | Keyboard shortcuts (Space to pause or resume, Esc to stop with confirmation). | C |

### 5.3 Transcription

| ID | Requirement | Pri |
|---|---|---|
| FR-T1 | Stream audio over a secure WebSocket (WSS) to the server. | M |
| FR-T2 | Return **interim** segments (revisable) and **final** segments (stable) with timestamps and confidence. | M |
| FR-T3 | Server-side voice activity detection (Silero VAD) to cut segments at pauses and skip silence. | M |
| FR-T4 | Language modes: Auto, Hindi, English, Hinglish. Detected language is stored per segment. | M |
| FR-T5 | Hinglish handling: fixed language hint plus an initial prompt that biases toward mixed speech. Evaluated against a test set. | M |
| FR-T6 | Output script preference for Hindi words: Devanagari, Roman (transliterated), or as-recognised. Default is as-recognised. | S |
| FR-T7 | Smart formatting: punctuation, capitalisation, paragraph breaks at long pauses, number and filler-word normalisation (toggle). | S |
| FR-T8 | Custom vocabulary or hint words per session (names, jargon) passed as the prompt. | C |
| FR-T9 | Processing status always visible: `connecting, engine waking, listening, transcribing, saving, saved, reconnecting, error`. | M |
| FR-T10 | Live performance metrics panel: latency, real-time factor, dropped frames, connection quality. | S |

### 5.4 Editing and persistence

| ID | Requirement | Pri |
|---|---|---|
| FR-E1 | Finalized segments are persisted to the database as they arrive, not only at the end. | M |
| FR-E2 | Inline editing per segment. Original text is immutable; edits go to `edited_text`. | M |
| FR-E3 | Autosave edits with debounce, optimistic UI, conflict-safe version check. | M |
| FR-E4 | Per-segment revert to original, and a whole-session “show original / show edited” toggle. | M |
| FR-E5 | Segment revision history (last N edits). | C |
| FR-E6 | Undo and redo within the editor. | S |
| FR-E7 | Click a segment to see its timestamp. Search-and-replace within a transcript. | C |

### 5.5 History dashboard and CRUD

| ID | Requirement | Pri |
|---|---|---|
| FR-C1 | **Create** a session (on recording start) and manually add a text-only session. | M |
| FR-C2 | **Read** list (paginated, cursor-based) and detail. | M |
| FR-C3 | **Update** title, tags, language, notes, segment text, status. | M |
| FR-C4 | **Delete** with confirmation, soft-delete with 30-day purge and undo toast. Bulk delete. | M |
| FR-C5 | Search by full text across original and edited text. | M |
| FR-C6 | Filters: date range, language, status, tag, has-edits. Sort by date, duration, title. | M |
| FR-C7 | Highlight matched terms in results with a snippet. | S |
| FR-C8 | Archive and restore. Pin favourites. | C |

### 5.6 Export

| ID | Requirement | Pri |
|---|---|---|
| FR-X1 | TXT export (edited by default, original optional, timestamps optional). | M |
| FR-X2 | PDF export with title, metadata, and an embedded Devanagari-capable font (Noto Sans Devanagari plus a Latin font). Hindi text must not render as boxes. | M |
| FR-X3 | Bulk export of selected sessions as a ZIP. | C |
| FR-X4 | SRT/VTT subtitle export, since segment timestamps already exist. | C |

### 5.7 Error handling and recovery

| ID | Requirement | Pri |
|---|---|---|
| FR-F1 | Automatic WebSocket reconnect with exponential backoff and jitter. | M |
| FR-F2 | Client keeps unacknowledged audio chunks in memory and IndexedDB, and replays them after reconnect. | M |
| FR-F3 | Sequence numbers and acknowledgements so no segment is duplicated or lost. | M |
| FR-F4 | Server marks sessions `interrupted` after a heartbeat timeout. User can resume or finish. | M |
| FR-F5 | Clear, human-readable errors for: mic denied, no mic, unsupported browser, network lost, engine unavailable, quota reached, session expired. | M |
| FR-F6 | Graceful degradation: if streaming fails, offer to finish and re-transcribe the buffered audio in a non-streaming pass. | S |

### 5.8 Text-to-speech (TTS) and optional features

| ID | Requirement | Pri |
|---|---|---|
| FR-V1 | Read aloud any saved transcript (edited text by default, original optional). | M |
| FR-V2 | Player controls: play, pause, stop, previous and next segment, speed from 0.75x to 1.5x. | M |
| FR-V3 | Highlight the segment being spoken and scroll it into view. | S |
| FR-V4 | Hinglish-aware synthesis: split text into language runs (Devanagari and Latin), route each run to the matching voice or phonemizer, and join the audio without audible gaps. | M |
| FR-V5 | Voice picker with preview, and a saved default voice per language. | M |
| FR-V6 | Speech Studio: type or paste text, or import a transcript, then generate speech. | M |
| FR-V7 | Download generated audio as WAV. | S |
| FR-V8 | Chunked streaming synthesis: sentence-sized chunks, with playback starting after the first chunk. | M |
| FR-V9 | Two interchangeable execution modes behind the `TtsEngine` interface: server (free host) and in-browser (WASM or WebGPU), with automatic fallback when the server is busy or asleep. | M |
| FR-V10 | Generated audio is not stored server-side by default. The browser may cache chunks for the open session only. | S |
| FR-V11 | Text normalisation before synthesis: numbers, dates, abbreviations, symbols and URLs read sensibly in Hindi and English. | S |
| FR-V12 | Limits: maximum characters per request, per-user rate limit, and a concurrency cap shared with STT, with STT given priority on the free host. | M |
| FR-V13 | Keyboard-accessible controls. Audio never starts without a user action. No conflict with screen readers. | M |
| FR-S1 | Summary and action items using an **open-source model that does not need a paid API** (see section 8.3). On-demand, never automatic. | C |
| FR-S2 | “Run on my device” STT mode using Whisper in the browser (transformers.js or whisper.cpp WASM) as an alternative engine. | C |

### 5.9 Settings and general UX

| ID | Requirement | Pri |
|---|---|---|
| FR-U1 | Responsive layout (mobile, tablet, desktop). | M |
| FR-U2 | Light and dark theme. | S |
| FR-U3 | Accessibility: WCAG 2.1 AA targets, keyboard navigation, ARIA live region for transcript updates, sufficient contrast. | M |
| FR-U4 | Settings page: default language mode, script preference, formatting toggles, default voice and speaking speed, theme, data deletion. | S |
| FR-U5 | Interface language: English first, Hindi labels as a stretch. | C |

## 6. Non-functional requirements

| Area | Requirement |
|---|---|
| Performance | STT RTF and TTS RTF both under 1.0 on the chosen models and host. TTS time to first audio under 2 s. UI stays at 60 fps while recording. History list loads in under 1 s for 1,000 sessions. |
| Reliability | No finalized-segment loss on disconnect. Idempotent segment writes. Health endpoints for each service. |
| Security | HTTPS and WSS only. OWASP ASVS Level 1 as the baseline. Rate limiting. Input validation. CORS allow-list. No secrets in frontend code. |
| Privacy | Audio is **not stored server-side by default**. Transcripts are user-owned and deletable. Microphone consent notice. No third-party analytics. |
| Scalability | Designed for a small number of concurrent sessions on free hosting, with a configurable concurrency cap and a queue message when full. Horizontal scaling path documented, not built. |
| Maintainability | Modular code, typed (TypeScript and Python type hints), linters and formatters, documented environment variables. |
| Testability | Unit, integration, WebSocket, and end-to-end tests with CI. A recorded-audio fixture set replaces the microphone in tests. |
| Observability | Structured logs with request and session IDs. Basic metrics endpoint. No credentials or transcript text in logs. |
| Portability | `docker compose up` runs the whole stack locally. |
| Compatibility | Latest two versions of Chrome, Edge, Firefox, and Safari (desktop and mobile). Known gaps documented. |

## 7. System architecture

### 7.1 Component view

```
Browser (React + TypeScript)
  ├─ AudioWorklet: mic → 16 kHz PCM16 frames (~100 ms)
  ├─ Recording state machine, IndexedDB buffer, reconnect logic
  ├─ Web Audio player: queues streamed TTS chunks, speed control
  ├─ Optional in-browser engines (WASM/WebGPU): Kokoro TTS, Whisper STT
  └─ REST (HTTPS) + WebSocket (WSS)
          │
          ▼
App Backend (FastAPI)
  ├─ Auth, CRUD, search, export, settings
  ├─ WebSocket gateway for STT: auth ticket, session binding, sequencing, acks
  ├─ TTS endpoints: validate, rate-limit, chunk text, stream audio
  └─ Persistence layer (SQLAlchemy + Alembic)
          │ internal interfaces (in-process for MVP)
          ▼
Speech Worker module
  ├─ Shared scheduler: one CPU budget, live STT has priority over TTS
  ├─ STT: Silero VAD (ONNX) + SttEngine
  │    ├─ FasterWhisperEngine  (primary, CPU int8)
  │    └─ (future) other open-source engines
  └─ TTS: text normaliser → language splitter → TtsEngine
       ├─ KokoroEngine  (primary, CPU)
       ├─ PiperEngine   (alternative, separate process)
       └─ (client-side) BrowserKokoroEngine via kokoro-js
          │
          ▼
PostgreSQL
```

**Decision:** the app backend and the Speech worker (STT and TTS) ship in the same repository and container for the MVP, but are separate Python packages with a defined interface, so the worker can be split into its own service without a rewrite. This avoids unnecessary microservices (your principle) while keeping audio processing separate from application management.

### 7.2 Where models run (resolving your hosting constraint)

| Mode | Where compute happens | Your machine load | Status |
|---|---|---|---|
| **STT primary:** faster-whisper on a free remote CPU host (for example a Hugging Face Docker Space) | Remote host | None | Planned MVP |
| **TTS primary:** Kokoro-82M on the same remote host | Remote host | None | Planned MVP |
| **TTS in the browser:** Kokoro through kokoro-js (WASM or WebGPU), used as fallback or by choice | End user’s device | None | Planned, Phase 6 |
| **STT in the browser:** Whisper | End user’s device | None | Optional, Phase 9 |
| **Local dev:** `tiny` STT model and one small TTS voice, or point the dev frontend at the deployed worker | Small CPU models, or remote | Very low | Planned |

Every host and tier claim above must be verified in Phase 0 (CPU cores, RAM, sleep policy, WebSocket support, storage limits), because free tiers change.

STT and TTS share one small CPU on a free host. The Speech worker therefore runs one scheduler: live STT always has priority, TTS requests queue behind it, and the client switches to in-browser TTS when the queue is long.

### 7.3 Streaming algorithm (interim and final handling)

1. The client sends 100 ms PCM16 frames, each with a sequence number.
2. The server runs Silero VAD on incoming audio and keeps a rolling buffer for the current utterance.
3. **Interim:** while speech continues, every ~1 s the engine decodes the growing window. A **LocalAgreement-2** style policy emits only the prefix that two consecutive decodes agree on as “stable interim”. The rest is shown as tentative.
4. **Final:** when VAD detects a pause (default 600–800 ms, configurable) or the utterance reaches a maximum length (default 25 s), the segment is decoded once more and emitted as `final`, persisted, and acknowledged.
5. Context from the previous final segment is passed as the prompt to improve continuity.
6. Segment IDs are stable. An interim segment is replaced in place by its final version.

The open-source projects whisper_streaming and WhisperLive are design references only. Their licences and maintenance state must be checked in Phase 0 before any code is reused.

### 7.4 Key architectural decisions (ADR list)

| ADR | Decision | Reason |
|---|---|---|
| 1 | faster-whisper as primary STT | MIT-licensed (verify), fast CPU inference with int8, strong multilingual quality |
| 2 | Silero VAD | Small, accurate, runs on CPU, open source (verify licence) |
| 3 | WebSocket (not WebRTC) for audio | Simpler, adequate for one-way audio, easier on free hosts |
| 4 | FastAPI | Async, native WebSocket support, strong typing, same language as the speech stack |
| 5 | React + TypeScript + Vite | Mature, testable, widely understood |
| 6 | PostgreSQL with full-text search | Meets your DB requirement and avoids adding a separate search engine |
| 7 | No server-side audio storage by default (recordings and generated speech) | Privacy, free-tier storage limits |
| 8 | Web Speech API excluded for STT | It is not open-source and Chrome sends audio to a third party |
| 9 | One-time WebSocket ticket for auth | Keeps JWTs out of URLs and logs |
| 10 | Kokoro-82M as primary TTS | Apache-2.0 weights, 82M parameters, Hindi and English voices, runs on CPU and in the browser (confirmed on the model page on 25 Nov 2026) |
| 11 | Piper kept as the alternative TTS | Fast CPU voices including Hindi. The active project is GPLv3, so it runs as a separate process, and only if Kokoro’s Hindi quality is not good enough |
| 12 | One Speech worker for STT and TTS with a shared scheduler | Free hosts give little CPU. Avoids a second service. STT keeps priority |
| 13 | In-browser TTS fallback | The feature keeps working when the free server sleeps or is busy |
| 14 | No cloud or closed TTS, and no browser SpeechSynthesis unless you approve it as a labelled fallback | Keeps the project fully open source |

### 7.5 Text-to-speech flow

1. The client sends text (a transcript or typed text) with a language mode and a voice to the TTS endpoint, or runs the in-browser engine directly.
2. The server normalises the text (numbers, dates, symbols), splits it into sentences, and splits each sentence into Hindi and English runs by script.
3. Each run is synthesised with the matching voice. Very short runs are merged with their neighbours to avoid choppy audio.
4. Audio streams back as chunks, each tagged with a sequence number and the text span it covers.
5. The browser queues chunks in a Web Audio player, starts playing after the first chunk, and highlights the matching segment.
6. If the server is busy, asleep or slower than real time, the client switches to the in-browser engine for the remaining chunks.
7. Nothing is stored server-side by default. Metrics (time to first audio, RTF, character count) are logged without the text.

## 8. Technology stack (licences and versions to be verified in Phase 0)

### 8.1 Core stack

| Layer | Choice | Notes |
|---|---|---|
| Frontend | React, TypeScript, Vite, TanStack Query, Zustand (or Context), Tailwind CSS | Radix UI primitives. Web Audio API for recording and playback |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic, SQLAlchemy 2, Alembic | |
| STT | faster-whisper (CTranslate2), models `base` and `small` (int8) | Final model chosen by measured RTF and accuracy |
| VAD | Silero VAD (ONNX runtime) | |
| TTS (primary) | Kokoro-82M: the Python `kokoro` package on the server, `kokoro-js` in the browser | Apache-2.0 weights. Hindi uses an eSpeak NG based phonemizer (GPL-3.0), covered by the Phase 0 licence review |
| TTS (alternative) | Piper with Hindi and English voices | Active project is GPLv3. Voice licences differ per voice |
| TTS text processing | Script-based language splitter, sentence segmenter, number and date normaliser | Open-source libraries chosen in Phase 0 |
| Database | PostgreSQL 16 | Free managed tier for the public demo |
| PDF | WeasyPrint or ReportLab with embedded Noto fonts | Final choice depends on Devanagari shaping tests |
| Testing | Pytest, Vitest, React Testing Library, Playwright | |
| Quality | Ruff, mypy, ESLint, Prettier, pre-commit | |
| CI/CD | GitHub Actions | |
| Containers | Docker and Docker Compose | |

### 8.2 Hosting plan for the public demo (all to be verified)

| Component | Candidate free host |
|---|---|
| Frontend | Cloudflare Pages, Vercel, or Netlify |
| Backend and STT | Hugging Face Docker Space (primary candidate), with Render or Fly.io free options as alternatives |
| Database | Neon or Supabase free Postgres |

The README will state every limit honestly (sleeping instances, cold starts, concurrency, storage).

### 8.3 Optional summaries and action items

- **Summaries and action items:** a small open-source instruction model run through a free path (for example a quantised model on the host, or in-browser), or a rule-based extractive fallback. It is optional, never blocks the core flow, and is clearly labelled as machine-generated. No paid API. The result can be read aloud with the TTS player.

### 8.4 Speech engine decisions (STT and TTS)

This is the answer to “what will we use for STT and TTS”. TTS facts below were checked against the Kokoro and Piper project pages on 25 Nov 2026. Items marked “not verified” come from background knowledge and must be confirmed in Phase 0.

**Speech-to-text**

| Role | Choice | Why | Status |
|---|---|---|---|
| Primary | faster-whisper (CTranslate2), `base` or `small`, int8 | Fast on CPU, multilingual including Hindi | Licence and RTF to verify in Phase 0 |
| Voice activity detection | Silero VAD | Small, runs on CPU | Licence to verify in Phase 0 |
| Alternative (browser) | Whisper through transformers.js or whisper.cpp WASM | Runs on the user’s device | Optional, Phase 9 |
| Future | AI4Bharat Indic models | Better Hindi, but heavy for free CPU hosting | Roadmap |

**Text-to-speech candidates**

| Engine | Licence | Size and speed | Hindi and English | Role |
|---|---|---|---|---|
| Kokoro-82M (v1.0, Jan 2025) | Apache-2.0 weights | 82M parameters, CPU-friendly, runs in the browser through kokoro-js (WebGPU or WASM, quantised options) | Model page lists Hindi and English among 8 languages and 54 voices | **Primary** |
| Piper (Hindi voices such as hi_IN pratham and rohan, plus English voices) | The active project (OHF-Voice/piper1-gpl) is GPLv3 with eSpeak NG embedded. Each voice follows its own dataset licence | About 60 MB per voice, fast on CPU | Hindi and English voices exist | **Alternative**, run as a separate process |
| Goonj-1-82M (community fine-tune of Kokoro for Hindi, Indian English and Hinglish) | Apache-2.0, inherited from Kokoro | Same size as Kokoro | Built for Hinglish, with a romanised-Hinglish lookup for pronunciation | **Evaluate in Phase 0**. A young community model, so vet it carefully |
| Meta MMS-TTS Hindi | Believed non-commercial (not verified) | Small | Hindi | Excluded unless the licence is confirmed as suitable |
| Indic Parler-TTS | Not verified | Large, too heavy for free CPU hosting (not verified) | Strong Indian languages | Roadmap for a stronger host |
| Coqui XTTS | Believed non-commercial and unmaintained (not verified) | Heavy | Multilingual | Excluded |
| Browser SpeechSynthesis | Uses the operating system’s voices, not open source | None | Depends on the device | Excluded unless you approve it as a labelled fallback |

**How the final TTS choice is made (Phase 0)**

1. Build a fixed set of 20 sentences: 8 Hindi, 6 English, 6 Hinglish.
2. For each candidate, record licence fit, time to first audio, RTF on the target host, and memory use with the STT model also loaded.
3. Check pronunciation with a round trip (synthesise, transcribe with our own STT, compare word error rate) and a blind listening test with at least 3 listeners.
4. Pick the best voice per language. Different engines per language are allowed only if they stay behind the same `TtsEngine` interface through a language-to-voice map.

**Interfaces (names only, no code yet)**

- `SttEngine`: `warmup()`, `health()`, `transcribe_window(audio, language_mode, prompt)` returning text, language, confidence and word timings.
- `TtsEngine`: `warmup()`, `health()`, `list_voices()`, `synthesize_stream(text, voice, speed)` yielding audio chunks with sample rate and the text span each chunk covers.
- A configuration map selects the engine and voice per language, so changing an engine never touches application code.

**Licence handling**

A third-party notices file lists every dependency licence. eSpeak NG (GPL-3.0) sits in the Hindi path of Kokoro and inside Piper, so Phase 0 includes a licence review that fixes the project’s own licence before release. The repository is public and no closed distribution is planned.

**Free-host resource budget**

Whisper and Kokoro together may exceed what a free CPU host offers. Phase 0 measures memory and speed with both loaded. Mitigations, in order: use Whisper `base`, load TTS only on demand, and make in-browser TTS the default for long texts.

## 9. Data model (normalized PostgreSQL)

### 9.1 Tables

**users**

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | citext, unique | |
| password_hash | text | Argon2id |
| display_name | text | |
| settings | jsonb | Defaults for language mode, script preference, theme, TTS voice per language, speaking speed |
| created_at, updated_at | timestamptz | |
| deleted_at | timestamptz null | |

**refresh_tokens**: id, user_id FK, token_hash, family_id, expires_at, revoked_at, created_at, user_agent.

**sessions** (one recording or transcript)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK, indexed | Ownership |
| title | text | Auto-generated, editable |
| status | enum | `recording, paused, interrupted, completed, failed` |
| language_mode | enum | `auto, hi, en, hinglish` |
| detected_languages | text[] | |
| engine | text | Engine name and model, for reproducibility |
| started_at, ended_at | timestamptz | |
| duration_ms | integer | Recorded audio duration |
| last_seq_acked | integer | For recovery |
| notes | text | |
| is_pinned, archived_at, deleted_at | | Soft-delete and archive |
| search_vector | tsvector | Maintained by trigger |
| created_at, updated_at, version | | `version` for optimistic locking |

**transcript_segments**

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| session_id | uuid FK, indexed | ON DELETE CASCADE |
| seq | integer | Unique with session_id (idempotent writes) |
| start_ms, end_ms | integer | |
| original_text | text | Immutable machine output |
| edited_text | text null | Null means unedited |
| language | text | Per-segment detected language |
| confidence | real null | |
| is_final | boolean | Only finals are persisted |
| edited_at | timestamptz null | |
| version | integer | |

**segment_revisions** (optional): id, segment_id FK, text, created_at.

**tags** (id, user_id, name, unique per user) and **session_tags** (session_id, tag_id).

**session_summaries**: id, session_id FK, kind (`summary, action_items`), content, model, created_at.

**session_metrics**: session_id FK, avg_latency_ms, p95_latency_ms, rtf, dropped_frames, reconnect_count, engine_wake_ms.

**tts_requests** (usage and metrics, never the text): id, user_id FK, session_id FK (nullable), engine, voice, language_mode, char_count, first_audio_ms, rtf, mode (`server` or `browser`), created_at. Generated audio is not stored.

### 9.2 Indexes and search

- `sessions(user_id, created_at desc)`, `sessions(user_id, status)`.
- `transcript_segments(session_id, seq)` unique.
- GIN index on `sessions.search_vector` plus a GIN trigram index (`pg_trgm`) on segment text for fuzzy matching.
- Search configuration: the `simple` dictionary, because PostgreSQL ships no Hindi stemmer. This is a known limitation and will be documented.

### 9.3 Rules

- Every query filters by `user_id`, enforced in a repository layer and covered by tests.
- Deleting a session cascades to segments. Soft-delete hides first, and a purge job removes after 30 days.
- Migrations are managed by Alembic, with seed data for the demo account.

## 10. API and WebSocket contracts

### 10.1 REST API (versioned under `/api/v1`)

| Method and path | Purpose |
|---|---|
| POST `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Authentication |
| GET `/me`, PATCH `/me`, DELETE `/me` | Profile, settings, account deletion |
| POST `/sessions` | Create session |
| GET `/sessions` | List with `q, status, language, tag, from, to, sort, cursor, limit` |
| GET `/sessions/{id}` | Detail with segments |
| PATCH `/sessions/{id}` | Title, tags, notes, archive, pin |
| DELETE `/sessions/{id}` | Soft-delete. `POST /sessions/{id}/restore` to undo |
| POST `/sessions/bulk-delete` | Bulk delete |
| GET `/sessions/{id}/segments` | Paginated segments |
| PATCH `/segments/{id}` | Edit text (requires `version`) |
| POST `/segments/{id}/revert` | Restore original |
| POST `/sessions/{id}/ws-ticket` | One-time WebSocket ticket (30 s lifetime) |
| POST `/sessions/{id}/resume` | Resume an interrupted session |
| GET `/sessions/{id}/export` | Export. Query: `format` (txt, pdf, srt), `version` (edited, original), `timestamps` (true, false) |
| POST `/sessions/{id}/summary` | Optional summary and action items |
| GET `/health`, `/ready`, `/metrics` | Operations |

**Conventions:** JSON, RFC 7807 problem details for errors, consistent pagination, `Idempotency-Key` on create, rate limits on auth and WebSocket creation, OpenAPI documentation generated automatically.

### 10.2 WebSocket protocol (`wss://…/ws/transcribe?ticket=…`)

**Client to server**

| Message | Payload |
|---|---|
| `start` (text) | `{ type, sessionId, languageMode, hintWords?, resumeFromSeq? }` |
| `audio` (binary) | `[uint32 seq][PCM16 mono 16 kHz bytes]` |
| `pause`, `resume`, `stop` (text) | `{ type }` |
| `ping` (text) | Heartbeat every 10 s |

**Server to client**

| Message | Payload |
|---|---|
| `ready` | Engine loaded, protocol version, limits |
| `status` | `{ state: waking, listening, transcribing, saving, saved }` |
| `interim` | `{ segmentId, text, startMs, language }` |
| `final` | `{ segmentId, seq, text, startMs, endMs, language, confidence }` |
| `ack` | `{ lastSeq }` so the client can drop buffered audio |
| `metrics` | `{ latencyMs, rtf, queueDepth }` |
| `error` | `{ code, message, recoverable }` |
| `closed` | `{ reason }` |

Protocol messages carry a `v` field for versioning. Close codes are documented. The server rejects frames above a size limit and sessions above the concurrency cap.

### 10.3 Text-to-speech API

| Method and path | Purpose |
|---|---|
| GET `/tts/voices` | Voices and languages for the active engines, with each voice’s licence note |
| POST `/tts/stream` | Body: `text` or `sessionId` with an optional segment range, plus `languageMode`, `voice`, `speed`, `version` (edited or original). Streams audio chunks |
| POST `/tts/synthesize` | Same body, returns one WAV file for download (size-limited) |
| GET `/tts/status` | Engine state (`waking`, `ready`, `busy`) and queue length, so the client can fall back to the in-browser engine |

**Streaming format:** a length-prefixed binary stream. Each frame holds a small JSON header (`seq`, `sampleRate`, `textStart`, `textEnd`, `language`, `voice`) followed by PCM16 audio. The last frame carries `done: true` and the request metrics.

**Limits and errors:** maximum characters per request (default 5,000, configurable), per-user rate limit, `429` with queue information when busy, `503` with `Retry-After` while the engine wakes. Errors use the same problem-details format as the rest of the API.

## 11. Screen specifications

| Screen | Contents and behaviour |
|---|---|
| **Landing** | Product pitch, demo button, login and sign-up. |
| **Login and Register** | Validation, error states, link to demo account. |
| **Dashboard (History)** | Search bar, filter chips, sort, session cards or table (title, date, duration, languages, status badge, snippet), bulk actions, pagination, empty state, interrupted-session banner. |
| **New Recording (Live)** | Language mode selector, mic selector, big Start/Pause/Stop controls, timer, waveform and level meter, live transcript (interim styled lighter), status chip, metrics drawer, connection indicator. |
| **Session Detail and Editor** | Title edit, metadata, segment list with inline edit, original/edited toggle, per-segment revert, save indicator, Listen button, export menu, tags, notes, summary panel (optional), delete. |
| **Listen (transcript player)** | Docked player in the editor: play, pause, stop, previous and next segment, speed control, voice picker, engine badge (Server or On device), current segment highlighted, download audio. |
| **Speech Studio** | Text area (paste or import a transcript), language mode, voice picker with preview, character counter and limit, generate, play and download, engine badge and status. |
| **Export dialog** | Format, version, timestamps, preview. |
| **Settings** | Defaults, script preference, formatting toggles, default voice per language, speaking speed, theme, data export and account deletion. |
| **System states** | 404, offline banner, engine-waking overlay, session-expired modal, permission help, “voice is loading” state. |

**UX standards:** responsive grid, skeleton loaders, toast feedback, confirmation for destructive actions, keyboard accessible, consistent design tokens, English labels first.

## 12. Security and privacy plan

- **Transport:** HTTPS and WSS only. HSTS on the deployed site.
- **Auth:** Argon2id, short-lived access tokens, rotating refresh tokens in httpOnly cookies, one-time WebSocket tickets, login rate limiting and lockout backoff.
- **Authorization:** ownership checks in a single repository layer. Tests attempt cross-user access on every endpoint.
- **Input safety:** Pydantic validation, parameterized queries, output encoding, frame size limits, CSRF protection for cookie-based endpoints.
- **Secrets:** environment variables only, a committed `.env.example`, no secrets in the frontend bundle or the repo, secret scanning in CI.
- **Abuse control:** per-user and per-IP rate limits, maximum concurrent sessions, maximum session length, maximum TTS characters per request.
- **Privacy:** consent notice before the first recording, no audio retention by default (recordings and generated speech), user-controlled deletion, transcript text excluded from logs, no third-party trackers.
- **Dependencies:** pinned versions, Dependabot, licence audit documented in the repository.

## 13. Error handling and recovery design

| Failure | Behaviour |
|---|---|
| Mic denied or missing | Explanatory screen, retry button, browser-specific help |
| WebSocket drops | Auto-reconnect, replay unacked audio from the buffer, status “reconnecting” |
| Server restarts | Finalized segments are safe in the DB. Session marked `interrupted` |
| Tab closed | Same as above. Resume banner on next login |
| STT engine cold or overloaded | “Waking up” state, queue position, retry |
| DB write fails | Retry with backoff, keep segment in memory, surface a warning, never silently drop |
| Token expires mid-session | Silent refresh. A new WebSocket ticket is issued on reconnect |
| Quota or cap reached | Clear message with the limit and what to do next |
| TTS engine asleep or busy | “Voice is loading” state, queue position, automatic switch to in-browser TTS |
| TTS voice fails to load in the browser | Clear message, retry, fall back to the server voice if it is available |
| Browser blocks audio playback | Ask the user to press Play (autoplay policy) |
| Text too long for TTS | Show the limit and offer to split by segments |

Writes are idempotent on `(session_id, seq)`, so replays never create duplicates.

## 14. Testing strategy

| Level | Scope |
|---|---|
| Unit | State machine, segment stabilization logic, repositories, auth, export formatting, TTS text normaliser and language splitter |
| Integration | REST API with a real PostgreSQL container, migrations, ownership isolation, TTS streaming endpoint (chunk order, limits, cancellation) |
| WebSocket | Protocol conformance, reconnect and replay, duplicate handling, backpressure |
| STT evaluation | Fixed audio fixtures in Hindi, English and Hinglish. Reports WER and RTF. These are measurements, not pass/fail unit tests |
| TTS evaluation | Fixed 20-sentence set (Hindi, English, Hinglish). Reports time to first audio, RTF, round-trip WER and listening scores. Measurements, not pass/fail |
| End-to-end | Playwright with a fake microphone feeding recorded audio: record, edit, search, export, recover, listen to a transcript, use Speech Studio |
| Security | Authorization matrix tests, dependency and secret scanning |
| Accessibility | Automated axe checks plus a manual keyboard walkthrough, including the audio player controls |
| Load (small) | A handful of concurrent streams (STT and TTS together) on the deployed host, with results published |

CI runs lint, type checks, unit and integration tests on every pull request. Coverage targets are reported, not gamed.

## 15. DevOps and configuration

**Repository layout**

```
vaaniflow/
  apps/web/            React frontend (recorder, editor, audio player, Speech Studio)
  apps/api/            FastAPI app (routers, services, repositories)
  packages/stt/        SttEngine interface, adapters, VAD, streaming policy
  packages/tts/        TtsEngine interface, adapters, text normaliser, language splitter
  packages/speech/     Speech worker: shared scheduler for STT and TTS
  infra/               Dockerfiles, compose, deployment configs
  docs/                Architecture, ADRs, API, runbook, benchmarks, third-party notices
  tests/               e2e and fixtures (audio clips, TTS sentence set)
  .github/workflows/   CI
```

- **Docker Compose** services: `web`, `api` (with the Speech worker), `db`. A `tiny` profile uses the smallest STT model and one small TTS voice for weak machines.
- **Environment variables** (documented in README and `.env.example`): `DATABASE_URL`, `JWT_SECRET`, `COOKIE_DOMAIN`, `CORS_ORIGINS`, `STT_ENGINE`, `STT_MODEL`, `STT_COMPUTE_TYPE`, `STT_DEVICE`, `VAD_THRESHOLD`, `VAD_MIN_SILENCE_MS`, `TTS_ENGINE`, `TTS_VOICE_HI`, `TTS_VOICE_EN`, `TTS_DEVICE`, `TTS_MAX_CHARS`, `SPEECH_CPU_BUDGET`, `MAX_SESSION_MINUTES`, `MAX_CONCURRENT_SESSIONS`, `RATE_LIMIT_*`, `LOG_LEVEL`.
- **Branching:** trunk-based with short-lived feature branches and Conventional Commits. Each phase is tagged (`v0.1` and so on).
- **Environments:** local (Docker), staging (optional), production demo.
- **Runbook:** how to restart, rotate secrets, change models and voices, read logs and handle cold starts.

## 16. Delivery roadmap and acceptance criteria

Estimated for one developer working steadily. The phases total about 59 working days (about 12 weeks). The core, including TTS, is complete by the end of Phase 8.

| Phase | Scope | Exit criteria |
|---|---|---|
| **0. Validation** (about 5 days) | Verify licences, model sizes, hardware needs and free-tier limits. Benchmark STT `base` and `small` and the shortlisted TTS voices (Kokoro, Piper, Goonj) on the target free host, with STT and TTS loaded together. Create the 20-clip STT test set and the 20-sentence TTS set (Hindi, English, Hinglish). Finish the Devanagari PDF font test. Decide the project licence. | Decision log signed off. Benchmark tables published with measured numbers. Final STT model, TTS voices and host chosen. |
| **1. Foundation** (about 4 days) | Repo, tooling, Docker Compose, CI, DB schema and migrations, health checks, design tokens. | `docker compose up` runs. CI is green. Migrations apply and roll back. |
| **2. Auth and CRUD core** (about 6 days) | Register, login, refresh, ownership, session CRUD, list, search, filters, soft-delete. Dashboard UI. | All FR-A and FR-C requirements met. Cross-user access tests pass. |
| **3. Capture and streaming skeleton** (about 5 days) | AudioWorklet capture, state machine, WebSocket gateway, ticket auth, fake engine, status UI. | Audio reaches the server with sequence numbers. Start, pause, resume and stop work with the fake engine. |
| **4. Real-time STT** (about 8 days) | VAD, faster-whisper adapter, interim and final logic, per-segment persistence, language modes, Hinglish prompt, metrics. | Live Hindi, English and Hinglish clips produce interim then final text. Finals persisted. Latency and RTF reported from real runs. |
| **5. Editing and recovery** (about 6 days) | Inline editing, autosave, original versus edited, revert, reconnect and replay, interrupted-session resume. | Forced-disconnect test loses zero finals. Edits survive reload. Original text is never modified. |
| **6. Text-to-speech** (about 7 days) | Speech worker scheduler (STT priority), `TtsEngine` interface, Kokoro adapter (Piper adapter only if Phase 0 requires it), text normaliser, language splitter, streaming endpoint, Web Audio player, voice picker, Listen button with segment highlight, Speech Studio, in-browser fallback with kokoro-js, TTS metrics and limits. | Hindi, English and mixed text play with the correct voices. Time to first audio and RTF measured and reported. Playback continues in the browser when the server engine is stopped. Limits and error states tested. |
| **7. Export and polish** (about 4 days) | TXT and PDF export, formatting options, responsive and accessibility pass, settings (including voice and speed). | Hindi PDF renders correctly. Axe checks pass. Mobile layout verified. |
| **8. Hardening and testing** (about 5 days) | Rate limits, security review, e2e suite, load check (STT and TTS together), error-state polish, observability. | CI runs full suite. Security checklist complete. Small load test published. |
| **9. Optional features** (time-boxed, about 5 days) | In-browser Whisper STT mode, summaries and action items (readable aloud), SRT export. Only if Phases 1–8 are complete. | Each feature is toggleable, labelled, and does not affect the core flow. |
| **10. Deployment and documentation** (about 4 days) | Public demo, README, architecture docs, ADRs, deployment guide, demo account, short walkthrough video, third-party notices, known limitations. | Public URL works end to end. A new reader can run the project locally from the README alone. |

**Order of cuts if time is short:** drop Phase 9 first, then FR-S, FR-E5, FR-X3, FR-U5, then the TTS extras FR-V7 and FR-V11. Never cut Phases 1–8.

## 17. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Free CPU too slow for real-time `small` | High | High | Benchmark in Phase 0. Fall back to `base`, larger chunks, or the in-browser engine. Document the trade-off. |
| STT and TTS together exceed the free host’s CPU or RAM | High | High | Shared scheduler with STT priority, load TTS on demand, Whisper `base`, in-browser TTS fallback. Measure both loaded in Phase 0. |
| Free host sleeps or limits WebSockets | Medium | High | Verify early. Cold-start UX. Alternative host shortlist. |
| Hinglish STT accuracy is weak | Medium | Medium | Language hint plus prompt tuning. Report honest WER. Roadmap lists Indic-specific models. |
| Hindi or mixed-text TTS sounds unnatural or mispronounces words | Medium | Medium | Phase 0 listening test and round-trip WER, language-to-voice map, text normaliser, alternative engines behind the same interface. |
| In-browser TTS model is large and slow on weak devices | Medium | Medium | Quantised model, download progress, caching, server mode by default for short texts. |
| TTS licence issues (eSpeak NG in the Hindi path, per-voice licences) | Medium | Medium | Phase 0 licence review, third-party notices file, project licence chosen to fit. |
| Whisper hallucinates on silence | Medium | Medium | VAD gating, no-speech threshold, repetition filter. |
| Safari and mobile audio quirks (recording and playback) | Medium | Medium | Capability checks, tested fallback paths, documented gaps. |
| PDF Devanagari shaping errors | Medium | Medium | Test font and library in Phase 0. |
| Free Postgres limits or pausing | Medium | Medium | Keep data small, store no audio, document backups. |
| Library or licence change | Low | Medium | Pin versions, record licences, keep both engines replaceable. |
| Scope creep | High | High | Core-first rule and the cut order above. |

## 18. Phase 0 verification checklist

Before any code, I will confirm from official sources and record in `docs/decisions.md`:

1. Licence, current version and maintenance status of faster-whisper, CTranslate2, the Whisper model weights, Silero VAD, Kokoro (including its eSpeak NG based Hindi path), Piper and its Hindi and English voices, Goonj-1-82M, and any streaming reference projects.
2. Model sizes, memory use and measured speed for STT `tiny`, `base`, `small` (int8) and the shortlisted TTS voices on the target host, with STT and TTS loaded together.
3. Hindi and English support and known weaknesses of each Whisper size and each TTS voice.
4. TTS time to first audio in server mode and in in-browser mode (WASM and WebGPU) on a mid-range laptop and a phone.
5. Free-tier limits: CPU, RAM, sleep behaviour, WebSocket support and request timeouts for each candidate host.
6. Free Postgres limits for Neon and Supabase.
7. PDF library Devanagari shaping behaviour.
8. Browser support for AudioWorklet, `getUserMedia`, Web Audio, WebGPU and WASM on current Chrome, Firefox and Safari.
9. The project’s own licence, given the GPL components found in step 1.

## 19. Final deliverables checklist

- Working, deployed application with live transcription and text-to-speech, and a public demo URL
- Source code with a consistent structure
- Database schema, migrations and seed data
- Dockerfiles and Compose configuration
- Unit, integration, WebSocket and end-to-end tests with CI
- Architecture documentation, ADRs, API and WebSocket reference (including the TTS API)
- README with setup, environment variables, deployment and demo instructions
- Benchmark report with measured numbers only (STT and TTS)
- Third-party notices and the licence decision
- Known limitations and future roadmap

## 20. Known limitations to state up front

- Free hosting means cold starts, limited concurrency and possible latency spikes.
- Whisper-class models can mis-transcribe code-switched speech. Quality will be reported, not promised.
- Small open TTS models sound less natural than large commercial cloud voices, especially for Hindi and mixed text. Quality will be reported from tests, not promised.
- In-browser TTS needs a one-time model download and a reasonably modern device.
- STT and TTS compete for CPU on free hosting, so long texts may be spoken more slowly or from the user’s device.
- PostgreSQL full-text search has no Hindi stemming, so search is token and trigram based.
- Audio is not retained, so re-transcription needs the user to re-record unless buffered audio is still in the browser.
- English and Hindi only in v1.

## 21. Future roadmap

Indic-specific STT models (AI4Bharat) and higher-quality Indic TTS (for example Indic Parler-TTS) on a stronger host, voice cloning with consent controls, speaker diarization, more Indian languages, shared and collaborative transcripts, password reset and social login, optional encrypted audio storage, offline-first PWA, API keys for developers, and a self-hosted GPU option for teams that have one.

## 22. Decisions needed from you

1. **Primary STT mode:** remote free-host faster-whisper with an optional in-browser mode (recommended).
2. **Auth:** email and password with JWT (recommended), or add Google sign-in later.
3. **Hinglish output script:** as-recognised (recommended default), Devanagari, or Roman.
4. **Audio retention:** text only (recommended).
5. **Optional features:** TTS is now core scope (Phase 6). Choose whether summaries and the in-browser STT mode are in scope or roadmap only.
6. **Timeline:** the estimates above total about 59 working days (about 12 weeks) for one developer. Tell me if you need a shorter schedule so I can adjust the cut line.
7. **TTS engine:** Kokoro-82M as primary with Piper as the alternative, finalised by the Phase 0 benchmark and licence review (recommended).
8. **Speech Studio:** include the standalone text-to-speech page as well as the transcript player (recommended).
9. **In-browser TTS fallback:** include it in Phase 6 (recommended).

Once you approve, or change any of these, I will begin Phase 0 and report verified facts before writing any application code.