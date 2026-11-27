# VaaniFlow — Engineering standards

*For review · 27 November 2026 · No application code until the architecture and this file are approved.*

Product behaviour and speech design stay in [vaaniflow-architecture.md](vaaniflow-architecture.md). Screen layout stays in [vaaniflow-review.html](vaaniflow-review.html). This file is how the code, the database, and the local run are built.

The `quality-gates/` folder is the lifecycle checklist. It is useful, and this file follows it. Where a gate is generic, this file makes the rule specific to VaaniFlow. Where this file and the architecture disagree on how to start the app, this file wins: **local run is the terminal. Docker is not used.**

---

## 1. What the quality gates contributed

| Gate | Used here |
|---|---|
| `10-lifecycle-master.md` | Three phases: before, during, after. A slice of work is not started by opening an editor. |
| `11`, `12`, `13` | Before coding: requirements, blast radius, test plan. |
| `14-coding-standards.md` | Naming, layout, formatting, imports, small functions, docstrings on public functions. |
| `15-design-patterns.md` | Thin routes, services, repositories, one speech interface. SOLID is applied where there is a real second implementation. |
| `16-security-first.md` | Validate at the boundary, parameterised SQL, no secrets in source, ownership on every query. |
| `17-error-handling.md` | One error type hierarchy, problem details to the client, no swallowed failures. |
| `18-dev-workflow.md` | Small commits, tests with the change, docs updated in the same change. |
| `00` through `09` | After the slice: lint, types, security, tests, then a go or no-go. |

Left out on purpose, from the same gates:

- Docker, Redis, an event bus, and a plugin factory. None of these solve a problem this version has.
- Caching. Transcripts are the user's own fresh data. A cache would add invalidation without a measured need.
- A second database or a separate search service. PostgreSQL full text and trigram are enough.
- Copying the gate examples for payments, uploads, and Gitea. This project uses ordinary git. Commit messages follow Conventional Commits.

Added because the gates do not name them:

- Two processes started by hand: the API and the web app. PostgreSQL is a local server you already have running.
- A fake speech adapter so tests never call OpenAI.
- Log redaction: no transcript text, no audio, no API key.
- The browser audio path as its own modules, not a utility file.

---

## 2. Lifecycle

Every slice, including the first one, goes through these three phases. The build order is in section 11. A slice is one numbered step, or a smaller piece inside it that still leaves the app runnable.

### 2.1 Before implementation

Do this in writing, in the task note, before any source file changes.

1. **State the requirement.** What the user can do when the slice is done, which screen or API is involved, what goes in, what comes out, and how we will know it worked.
2. **List what is implied.** Validation, auth, the error the user sees, what is logged, whether a retry can duplicate a row, and what happens if the database or OpenAI fails halfway.
3. **Stop on ambiguity.** If a behaviour is not in the architecture, ask. Do not invent a feature to fill the gap.
4. **Map the blast radius.** Files to add, files to change, tables or columns, API or socket messages, and screens that read the same data. Mark each as none, minor, major, or breaking.
5. **Name the tests first.** Happy path, invalid input, the failure case, and a cross-user refusal when the data is owned. OpenAI is mocked. The microphone is a fixture, not a live device.
6. **Order the work.** Database change, then repository, then service, then route or socket, then UI, then the tests that prove the slice. Each step stays runnable.

A slice does not start while a required decision is still open.

### 2.2 During implementation

Rules in sections 3 to 9 apply while the code is written, not as a cleanup pass.

- Put each new file in the folder from section 3.
- Keep the dependency direction in section 4.
- Write the test with the behaviour, in the same change.
- Public Python functions and public TypeScript functions that are not React components get a short docstring: what it does, what it raises or returns.
- Configuration comes from the environment. No key, password, or database URL in source.
- A route parses and authorises, then calls a service. It does not contain a query or an OpenAI call.
- A failure the user can hit has a message from section 8. It is not an empty catch.
- Run the formatter on the files you touched before the change is called done.

### 2.3 After implementation

Run this before the slice is treated as finished. The order matches `00-master.md`, limited to this stack.

1. **Format and lint.** Ruff on the API. ESLint and Prettier on the web app.
2. **Types.** mypy on the API. `tsc --noEmit` on the web app.
3. **Secrets.** Confirm `.env` is untracked. Search the diff for keys, connection strings with passwords, and tokens.
4. **Tests.** Unit tests for the new logic. API tests against a real local PostgreSQL for any new route or query. A cross-user call must fail.
5. **UI.** For a screen change, exercise the flow in the browser: the main path, the empty state, and the error state. Keyboard access for any new control.
6. **Report.** What changed, what was verified, and what was not. Go only when the checks that apply to the slice passed.

Never delete or weaken a test to make a run pass. Never commit `.env`.

---

## 3. Repository structure

```
vaaniflow/
  apps/api/
    pyproject.toml
    alembic.ini
    alembic/versions/          one migration per change, reversible
    app/
      main.py                  process entry, router mount, exception handlers
      config.py                settings read from the environment
      errors.py                application error types
      db.py                    engine, session factory
      models/                  SQLAlchemy tables only
      schemas/                 Pydantic request and response models
      api/                     HTTP routes and the WebSocket gateway
      services/                business rules
      repositories/            queries, always scoped by user_id
      speech/                  SttSession, TtsEngine, OpenAI adapters, fake adapter
    tests/
      unit/
      api/
  apps/web/
    package.json
    src/
      main.tsx
      app/                     router, providers, theme
      features/
        auth/
        library/
        recording/             capture, turns, recorder, socket, live view
        editor/
        studio/
        settings/
      components/              shared controls only
      lib/                     HTTP client, problem-details parser, formatters
    tests/
  docs/                        architecture, this file, review HTML
  quality-gates/               lifecycle checklist, unchanged
  scripts/                     one-off local helpers, if a command is awkward to retype
  .env.example
  .gitignore
  README.md
```

Rules:

- One primary type or module per file. File name matches it: `session_repository.py`, `LiveRecording.tsx`.
- Tests mirror the source: `app/services/sessions.py` is covered by `tests/unit/test_sessions.py` and, when it is an HTTP behaviour, `tests/api/test_sessions.py`.
- React feature tests sit next to the feature: `features/editor/Editor.test.tsx`.
- No business rule in `api/` or in a component. No SQL outside `repositories/` and `models/`.
- The AudioWorklet processor is its own file under `features/recording/`. It is not inlined in a component.
- Shared UI goes in `components/` only after a second feature needs it. First use stays in the feature.

---

## 4. Patterns

### 4.1 Dependency direction

```
HTTP route or WebSocket gateway
        │  validates input, reads the current user, maps errors
        ▼
     Service
        │  rules: state changes, caps, when to save, when to call speech
        ▼
  Repository          Speech adapter
        │                    │
        ▼                    ▼
   PostgreSQL            OpenAI
```

Allowed:

- `api` → `services`, `schemas`, `errors`
- `services` → `repositories`, `speech`, `schemas`, `errors`
- `repositories` → `models`, `db`
- `speech` → `config`, `errors` (the OpenAI client). It does not import repositories. The service persists transcripts.
- `features/*` in the web app may use `lib` and `components`. Features do not import each other's internals. A shared type goes in `lib`.

Not allowed:

- A route that calls OpenAI or builds a SQL string.
- A repository that checks a business rule such as "session is too long".
- A React component that decides segment identity, sequence numbers, or ownership.
- A circular import. If two services need each other, the shared rule moves to a third module.

### 4.2 Patterns we use

| Pattern | Where | Why |
|---|---|---|
| Thin route | `app/api` | Request in, service call, response out |
| Service | `app/services` | One place for a rule such as resume, finish, or edit |
| Repository | `app/repositories` | Every query takes `user_id`. Tests can use a fake repository |
| Adapter | `app/speech` | `SttSession` and `TtsEngine`. OpenAI is one implementation. `FakeStt` and `FakeTts` are the other. Chosen in `config` |
| State machine | `features/recording` | The states in the architecture. Illegal transitions throw |
| Optimistic version | segment and session updates | The client sends `version`. A mismatch is a conflict, not a silent overwrite |
| Idempotent write | final phrases | Unique `(session_id, seq)`. A replay updates nothing and returns the existing row |

`SttSession` and `TtsEngine` exist because there are two implementations from the first slice that uses speech: OpenAI, and the fake used by tests. That is a real seam, not a future guess.

### 4.3 Patterns we do not add yet

Factory registries, an event bus, a generic unit-of-work framework, and a base class with one subclass. The quality-gate rule of three applies: write it once, tolerate a second copy, extract on the third. KISS wins over a pattern that has nothing to vary.

### 4.4 Frontend state

- Server data (sessions, segments, settings) is loaded and saved through one API client in `lib`. The screen does not assemble URLs ad hoc in five places.
- Recording state (the state machine, the open interim line, the level meter) stays in the recording feature. It is not global.
- Auth is the access token in memory and the refresh cookie the browser stores. The token is not written to `localStorage`.

---

## 5. Coding standards

Project rules override a generic style guide. These are the project rules. Formatters enforce layout. Review enforces the rest.

### 5.1 Names

- Python: `snake_case` for functions and variables, `PascalCase` for classes, `UPPER_SNAKE_CASE` for constants.
- TypeScript: `camelCase` for functions and variables, `PascalCase` for components, types, and interfaces. Event handlers start with `handle`.
- Booleans read as questions: `is_final`, `has_edits`, `can_resume`.
- Names say the role: `session_repository`, `last_seq_acked`, `interim_text`. Not `data`, `info`, `temp`, `result`, or `mgr`.
- No type prefixes (`strName`). No one-letter names except a loop index.

### 5.2 Functions

- One job. If the description needs "and", split it.
- Early return for the invalid case. Nesting stops at three levels.
- A function longer than about 50 lines, or a file longer than about 400 lines, is split before the slice is finished.
- More than four parameters becomes one typed object.
- No magic numbers. Durations, limits, and sample rate are named constants or settings: `SAMPLE_RATE_HZ = 24_000`, `VAD_SILENCE_MS`.

### 5.3 Comments

Comment why, not what. No commented-out code. A `TODO` names the follow-up, not a bare `TODO`. Public service and repository functions have a Google-style docstring in Python. TypeScript exports that are not components have a one-line description when the name is not enough.

### 5.4 Imports

Three groups, alphabetical inside each group, blank line between groups: standard library, third-party, local. No wildcard imports. No unused imports.

### 5.5 Formatting and types

| Side | Tools | Rule |
|---|---|---|
| API | Ruff format and lint, mypy | Line length 88. Python 3.12. Type hints on every public function. `strict` mypy once the package exists |
| Web | Prettier, ESLint, `tsc --strict` | Single quotes, semicolons, print width 100, 2-space indent. No `any` unless a comment says why a browser or socket type cannot be named |

Python indentation is 4 spaces. The web app indentation is 2 spaces. Do not mix them inside one file.

### 5.6 Quality bar for a change

- The new behaviour has a test that fails if the behaviour is removed.
- Invalid input is rejected at the schema, with a 4xx problem detail, before the service runs.
- A list endpoint is paginated. The default page is small. There is a maximum page size.
- An external call (OpenAI, database) has a timeout.
- Queries are not inside loops. Load the segments for a session in one query.
- Logs include `request_id` and `session_id` when they exist. They exclude transcript text, audio bytes, passwords, cookies, and the OpenAI key.
- `print` and `console.log` used for debugging do not remain.

---

## 6. Database architecture

PostgreSQL is the only datastore. The table list and columns are in the architecture, section 15. This section is how that schema is treated in code.

### 6.1 Shape

```
users
  ├── refresh_tokens
  ├── usage_events
  └── sessions
        ├── transcript_segments
        └── session_tags ── tags (owned by the user)
```

- Primary keys are UUIDs, generated in the database.
- Timestamps are `timestamptz`, stored in UTC.
- Email is unique and case-insensitive (`citext`).
- Enums are Postgres enums, matching the names in the architecture: session status, language mode, usage kind.
- `users.settings` is JSON for preferences only (language mode, theme, voice, speed). It is not a place for transcripts.
- Soft delete is `deleted_at`. List queries exclude it. Restore clears it. A later purge job deletes rows whose `deleted_at` is older than 30 days, and the database cascades segments.

### 6.2 Invariants the code must keep

| Rule | How |
|---|---|
| A user sees only their rows | Every repository method takes `user_id` and puts it in the `WHERE`. A session is loaded with `id` and `user_id` together |
| Machine text never changes | No repository method updates `original_text` |
| Edits do not clobber each other | `UPDATE ... WHERE id = :id AND version = :version`. Zero rows is a 409 |
| A replayed final is not a second row | Unique `(session_id, seq)`. Insert conflict returns the existing segment |
| Search matches original and edited text | A trigger maintains `sessions.search_vector`. The application does not hand-edit that column |
| Phrase times are ours | `start_ms` and `end_ms` come from the client audio clock, checked as `end_ms >= start_ms` and within the session |
| Usage is countable | One `usage_events` row per speech call. The text of the call is not a column |
| Audio is absent | No bytea column, no audio path, no object-storage key |

### 6.3 Indexes

- `sessions (user_id, created_at DESC)` for the library.
- `sessions (user_id, status)` for the interrupted banner.
- Unique `(session_id, seq)` on segments.
- GIN on `sessions.search_vector`.
- GIN trigram on `transcript_segments.original_text` and `edited_text`.
- Foreign keys are indexed on the child side (`session_id`, `user_id`).

Search configuration is `simple`. Hindi is not stemmed. That is a product limit, not a missing index.

### 6.4 Transactions

- One service action is one transaction: create session, save a final phrase, edit a segment, soft-delete.
- The OpenAI call sits outside the transaction. Open the transaction only to read the check and to write the result. Do not hold a row lock while waiting on the network.
- A final phrase is committed before `final` is sent to the browser. If the commit fails, the browser gets an error and keeps the phrase in memory for retry.
- Refresh-token rotation is one transaction: revoke the presented token, insert the next one. A reused revoked token revokes the whole family.

### 6.5 Migrations

- Alembic only. No hand-edited production database.
- One concern per revision. The message says why: `add session search vector`.
- `upgrade` and `downgrade` both work. A destructive downgrade is written and noted, not left as `pass`.
- A new `NOT NULL` column on a populated table is added nullable, backfilled, then set not null, in that order, if the table can already hold rows.
- Enum values are added in a migration, not by editing an old revision.
- `alembic upgrade head` on a fresh database and on the previous head must both succeed before the slice is done.

### 6.6 Local database

PostgreSQL runs as a normal local server (the Windows installer or an existing local instance). The API connects with `DATABASE_URL`. Create one database, for example `vaaniflow`, and one role used only by this app. Tests use a separate database, `vaaniflow_test`, so a test run cannot wipe the data you are looking at.

---

## 7. API and socket conventions

- Prefix `/api/v1`. JSON. Errors are problem details: `type`, `title`, `status`, `detail`, `code`.
- Routes are split by resource: `auth`, `sessions`, `segments`, `tts`, `health`. The WebSocket lives in `gateway`.
- Schemas are the contract. The service accepts the schema, not a raw `dict`.
- List endpoints use cursor pagination: `cursor` and `limit`. `limit` has a default of 20 and a maximum of 100.
- `POST /sessions` accepts `Idempotency-Key`.
- Socket messages are the set in the architecture. Unknown `type` values close the socket with an error. A frame over the size cap is rejected.
- OpenAI event names do not leak to the browser. The gateway maps them.

---

## 8. Errors and security

### 8.1 Errors

One base `AppError` with `code`, `http_status`, and a safe `message`. Specific types: validation, unauthorised, forbidden, not found, conflict, rate limited, speech unavailable.

- Catch the specific error. A bare `except` is not used.
- The HTTP layer turns `AppError` into problem details. An unexpected exception becomes a 500 with a generic message. The stack trace stays in the log.
- The browser shows `detail`. It does not show a stack trace or an OpenAI raw body.
- Speech failures leave saved phrases in place. The recording feature keeps unacknowledged audio.

### 8.2 Security rules that are part of the code, not a later pass

- Passwords hashed with Argon2id. Only the hash is stored.
- Access token is short-lived. Refresh token is an httpOnly cookie, rotated on use.
- The WebSocket ticket is random, stored hashed, single-use, bound to user and session, and expires in 30 seconds.
- `OPENAI_API_KEY` is read in `config.py` on the API only. The web build has no `VITE_` variable for it.
- SQL is SQLAlchemy expressions or bound parameters. No f-string SQL.
- React renders transcript text as text. `dangerouslySetInnerHTML` is not used for user content.
- Auth and ticket routes are rate-limited.
- Daily STT minutes, daily TTS characters, session length, and concurrent sessions are checked in the service before the external call.
- Dependencies are pinned. A later security scan (`quality-gates/02-security-scan.md`) blocks a known secret in the diff.

---

## 9. How to run

Two terminals, plus PostgreSQL already running on the machine. No Docker, no Compose.

From the repository root, after the apps exist:

**API** (PowerShell):

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy ..\..\.env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Web** (a second terminal):

```powershell
cd apps/web
npm install
npm run dev
```

The web app calls `http://127.0.0.1:8000`. The API allows that origin in `CORS_ORIGINS`. Health is `GET http://127.0.0.1:8000/api/v1/health`. The UI is the URL Vite prints, normally `http://127.0.0.1:5173`.

**Tests:**

```powershell
# API, against vaaniflow_test
cd apps/api
.\.venv\Scripts\Activate.ps1
pytest

# Web
cd apps/web
npm test
```

`.env.example` lists every variable from the architecture and leaves secrets empty. `.env` is gitignored. Create the two databases yourself once:

```sql
CREATE DATABASE vaaniflow;
CREATE DATABASE vaaniflow_test;
```

A missing tool is reported, not worked around with Docker. Expected local tools: Python 3.12, Node 22 LTS, PostgreSQL 16, and npm.

---

## 10. Git

- Branch from `main`: `feature/...`, `fix/...`, `docs/...`.
- Commits are small and follow Conventional Commits: `feat(sessions): save final phrases as they arrive`. The body says why.
- One commit leaves tests passing.
- Do not commit `.env`, audio fixtures that contain private speech, or generated WAV files.
- A pull request says what, why, how it was run, and whether a migration is included. The checklist in `quality-gates/18-dev-workflow.md` is the review list.

---

## 11. Build order

Same product order as the architecture. Step 1 does not start Compose.

1. **Foundation.** Folders in section 3, tool configs, `.env.example`, local PostgreSQL, Alembic, health route. Both terminals start. `pytest` runs an empty suite that connects to `vaaniflow_test`.
2. **Auth and library.** Register, login, refresh, session CRUD, search, dashboard.
3. **Capture and socket.** Microphone, state machine, ticket, gateway, fake speech adapter. Start, pause, resume, and stop work without an OpenAI call.
4. **Live transcription.** OpenAI adapter behind `SttSession`. Interim and final. Finals saved immediately.
5. **Edit and recovery.** Autosave, revert, reconnect, interrupted resume.
6. **Listen and Speech Studio.** `TtsEngine`, streaming playback, voice and speed.
7. **Export, settings, limits, browser pass.** TXT, PDF with a Devanagari font, rate limits, the flows in the review HTML.

Each step ends only after section 2.3 passes for the files it touched.

---

## 12. Definition of done

A slice is done when all of these are true:

- The behaviour matches the architecture, and this file's structure was followed.
- Tests named in the before-note exist and pass.
- Lint, format, and types are clean for the files in the slice.
- A migration, if any, upgrades and downgrades.
- A new environment variable is in `.env.example` and in section 9's mental list.
- The user-visible failure for that slice has a sentence, not a stack trace.
- No application source was added for a feature the architecture marks as later.
