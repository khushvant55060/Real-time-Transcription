# VaaniFlow deployment

How the live site is hosted, and how to change it later. Secrets stay in the dashboards and in the local `.env` file. They are not written here.

The owner email, usage, and switches are part of the app. Set `OWNER_EMAIL` on Render to the account that should open the Owner page. Leave it empty until you choose that address. Optional Turnstile keys stay empty until junk accounts appear.

## What runs where

| Piece | Host | Job |
| --- | --- | --- |
| Website | Vercel | The React app people open in the browser |
| API | Render | Sign-in, the library, recording, and speech |
| Database | Neon | Accounts, sessions, and usage rows |
| Speech | OpenAI | Live transcription and read-aloud. The key lives only on Render |

GitHub repo: `https://github.com/khushvant55060/Real-time-Transcription.git`  
Branch that deploys: `main`

Live addresses:

- Website: `https://real-time-transcription-black.vercel.app/`
- API: `https://vaaniflow-api.onrender.com`
- API health: `https://vaaniflow-api.onrender.com/api/v1/health`

A page load goes to Vercel. Sign-in, the library, and recording then call the Render API. Render reads and writes Neon. Recording and Listen call OpenAI from Render. The browser never sees the database password or the OpenAI key.

Vercel and Render are both connected to `main`. A push to `main` starts a new deploy on each. The website build does not update the API, and an API deploy does not rebuild the website.

## Neon (database)

Free plan. Region: AWS Asia Pacific 1 (Singapore). Database name: `neondb`.

Use the **direct** connection string. The host must not contain `-pooler`. The pooled host breaks sign-up, because sign-up runs more than one statement on the same connection.

Neon’s string can include `sslmode` and `channel_binding`. Leave the string as Neon shows it, then change only the driver prefix to `postgresql+asyncpg://`. The API rewrites the rest when it starts:

- The running API uses `ssl=require` and drops `channel_binding` (the async driver rejects that option).
- Migrations use `sslmode=require` and the sync driver.

Do not create tables by hand. Render runs the migrations on every start.

## Render (API)

Web service, free instance, region Singapore. Root directory: `apps/api`.

| Field | Value |
| --- | --- |
| Build command | `pip install .` |
| Pre-deploy command | Empty. That field is paid-only on Render |
| Start command | `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Python | `PYTHON_VERSION=3.12.8` |

The start command creates or updates tables, then starts the API. If the migration fails, the API does not start.

Environment variables on the Render service:

| Name | Value |
| --- | --- |
| `DATABASE_URL` | Neon direct string, with the prefix `postgresql+asyncpg://` |
| `OPENAI_API_KEY` | Same key as the local `.env` |
| `JWT_SECRET` | Same long random secret as the local `.env` |
| `COOKIE_SECURE` | `true` |
| `CORS_ORIGINS` | `https://real-time-transcription-black.vercel.app,http://127.0.0.1:5173` |
| `SPEECH_PROVIDER` | `auto` |
| `OWNER_EMAIL` | The email that should see the Owner page. Empty until you choose it |
| `PYTHON_VERSION` | `3.12.8` |

`CORS_ORIGINS` has no spaces and no slash at the end of the Vercel address. The local address is there so a developer machine can still call the live API.

`COOKIE_SECURE=true` is required. The site and the API are on different hosts, so the login cookie is `Secure`, `SameSite=None`, and `Partitioned`. The app adds `Partitioned` itself because Python 3.12 cannot do that through the normal cookie helper.

Other settings (token lifetime, models) use the defaults in `apps/api/app/config.py` unless you add them on Render. The speech caps start from those defaults ($1 estimated per day, 3600 seconds of transcription, and 20,000 read-aloud characters) and can then be changed on the Owner page. That page stores the caps, so a later change does not need a new deploy.

`OWNER_EMAIL` is compared without caring about capital letters. Sign in with that account after the variable is set. The first request marks it as an owner. A second owner can be added from the Owner page.

`TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET` are optional. Add them only when you turn on the bot check. The site key is public. The secret stays on Render.

`SPEECH_PROVIDER=auto` uses OpenAI when `OPENAI_API_KEY` is set.

## Vercel (website)

Root directory: `apps/web`. Framework: Vite.

| Field | Value |
| --- | --- |
| Build command | `npm run build` |
| Output directory | `dist` |
| `VITE_API_URL` | `https://vaaniflow-api.onrender.com` |

`VITE_API_URL` is baked in when Vercel builds. Changing it does nothing until the next Vercel deploy. No trailing slash.

`apps/web/vercel.json` sends every path (such as `/login`) to `index.html`, so a refresh on an inner page still opens the app.

The website has no database password and no OpenAI key.

## Local development

Copy `.env.example` to `.env` at the repo root. Fill `OPENAI_API_KEY` and `JWT_SECRET`. Point `DATABASE_URL` at local Postgres (`vaaniflow`), not at Neon.

For the site on `http://127.0.0.1:5173`, set `COOKIE_SECURE=false` in `.env`. `true` is for Render only. A secure cookie is not stored on plain HTTP, so local login would fail.

Two terminals:

```powershell
cd apps/api
.\.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

```powershell
cd apps/web
npm install
npm run dev
```

The local site is `http://127.0.0.1:5173`. It calls `http://127.0.0.1:8000` unless `VITE_API_URL` is set. Health: `http://127.0.0.1:8000/api/v1/health`.

API tests must use the local database `vaaniflow_test`. Do not point them at Neon.

## How to ship a change

1. Commit on `main` and push to GitHub. Do not commit `.env` or `.cursorignore`.
2. Wait until Render shows **Live** for API changes. The free instance is down while that deploy runs.
3. Wait until Vercel finishes for website changes. API-only pushes do not require a Vercel rebuild.
4. Open `https://vaaniflow-api.onrender.com/api/v1/health`. It should say `{"status":"ok"}`.
5. Open the website and try the flow you changed. The first request after a quiet period can take about a minute while the free API wakes.

## Free plan behavior

Vercel Hobby, Neon Free, and Render Free can stay at $0. OpenAI speech is billed separately, up to the daily cap.

Render sleeps after about 15 minutes with no traffic. The next visit wakes it, which often takes about a minute. The site says it is waking up when those tries fail. Neon can also pause after idle time. The first database call wakes it. A sleeping API is not a bad deploy.

## When something fails

| What you see | Where to look |
| --- | --- |
| Website build fails on a missing `../lib` file | `apps/web/src/lib` must be in git. The ignore rule is `/lib/`, not `lib/` |
| Render logs `invalid connection option "ssl"` during migrate | Fixed in the API by rewriting `ssl` to `sslmode` for migrations. Deploy the latest `main`. Do not hand-edit `DATABASE_URL` for this |
| Render logs `unexpected keyword argument 'channel_binding'` on login | Fixed in the API by dropping that option for the async driver. Deploy the latest `main` |
| Sign-up spins, then “The server is waking up” | Either Render is asleep or mid-deploy, or sign-up crashed and the browser hid the error. Check Render logs. Health can still be ok, because health does not open the database |
| Login says the email or password is wrong, and sign-up never finishes | The account was not saved. This happened when the login cookie crashed on Python 3.12. That is fixed on `main`. Create the account again after Render is Live |
| `/login` on Vercel is a platform 404 | `apps/web/vercel.json` must be deployed. It rewrites all paths to `index.html` |
| Login works on your PC and fails on the public site | On Render, `COOKIE_SECURE` must be `true`, and `CORS_ORIGINS` must include the exact Vercel origin |
| Speech does nothing | `OPENAI_API_KEY` and `SPEECH_PROVIDER=auto` on Render. The daily cap may also be used up |

## Do not put in git

- `.env` (keys and the database password)
- `.cursorignore` (local editor ignore list, not a git rule)
- `apps/api/.venv` and `node_modules`
