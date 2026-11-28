# Vercel production setup

## Deployed internal console

The stable console URL is `https://frontend-ai-107f.vercel.app` and the backend
URL is `https://disputeflow-backend.vercel.app`. Frontend production access is
protected by Vercel Authentication; API credentials remain server-side.

This release runs explicitly labeled demo heuristics, not a validated XGBoost
model. Filing is simulated. A live financial-decision release still requires a
validated outcome model and a real filing integration.

Release verification: 50 backend tests passed, one skipped, two frontend tests
passed, and the production frontend build succeeded. Live smoke checks verified
database readiness, model metadata, GitHub status, authenticated case listing,
HTTP 401 for unauthenticated case listing, and the protected frontend API proxy.
No production case was submitted or filed by these smoke checks.

## Explicit demo mode

Set `DEMO_MODE=true` and `ALLOW_HEURISTIC_MODEL=true` on the backend to run
the demonstration without a trained artifact. The UI labels estimates as demo
heuristics. Human review is required, filing remains simulated, and demo
outcomes are not added to the real training table. Keep
`AUTO_APPROVE_HUMAN_REVIEW=false`. LLM evidence/drafting calls still use the
configured provider and may incur provider usage charges. For a validated
release set `DEMO_MODE=false` and `ALLOW_HEURISTIC_MODEL=false`.

The recommended layout is:

- Vercel `frontend` project: React static assets plus the server-side `/api/*`
  proxy in `frontend/api/[...path].ts`.
- Vercel `disputeflow-backend` project: FastAPI function in `api/index.py`.
- Managed PostgreSQL: Neon, Supabase, Railway Postgres, or another provider.

## Backend environment variables

Set these on the backend project for Production:

```text
APP_ENV=production
DATABASE_URL=postgresql+asyncpg://...
API_KEY=<long-random-value>
SECRET_KEY=<different-long-random-value>
ALLOW_HEURISTIC_MODEL=false
CORS_ORIGINS=https://<frontend-domain>
DISPUTE_SOURCE=github
GITHUB_OWNER=<owner>
GITHUB_REPO=<repository>
GITHUB_REF=main
GITHUB_INPUT_PATH=disputes/input
GITHUB_TOKEN=<server-side-token>
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=<server-side-key>
```

The backend refuses production startup with SQLite, weak secrets, or heuristic
model fallback enabled.

## Frontend environment variables

Set these on the frontend project for Production:

```text
BACKEND_URL=https://disputeflow-backend.vercel.app
API_KEY=<same-value-as-backend>
```

`API_KEY` is stored only in the Vercel server-side proxy environment and is not
compiled into the browser bundle.

## Database and model notes

Run the existing Alembic migrations against PostgreSQL before production use.
Vercel functions are stateless, so SQLite files and locally trained model files
must not be treated as durable production storage. Train the model in a worker
or local/CI job from validated real outcomes, then publish the resulting model
artifact through a deliberate release process.

The dashboard polls persisted progress through `/api/disputes/{id}/events`.
The frontend routing configuration resolves API functions before the SPA fallback.
The proxy strips `/api` before forwarding because the FastAPI routes are at the
backend root. Use the stable frontend alias instead of an older deployment URL.

Supabase transaction-pooler connections use NullPool, disabled statement caches,
and unique prepared-statement names. Database passwords containing special
characters are URL-encoded by settings validation. Apply migrations with
`python -m alembic upgrade head`; production requests do not create tables.
Verify the connection without exposing credentials with
`python scripts/check_database.py`.

Analysis returns HTTP 503 until a trained model is released; case synchronization
and review can operate without it. `ALLOW_HEURISTIC_MODEL=false` stays enabled in
production. The slim deployment does not include XGBoost/sklearn inference
dependencies: release a separately hosted inference service or add and measure
the inference dependencies with the model artifact before enabling analysis.
Automatic review approval is disabled by default. Training outcomes remain in
PostgreSQL; Vercel never writes training CSVs or retrains in its function filesystem.

The frontend proxy is an operations console with a shared server-side API key.
Protect frontend access with Vercel Authentication for internal use. A public
multi-user launch also requires application login and per-user case authorization.
Backend Vercel Authentication must permit the proxy's server-to-server requests
(through a configured bypass or an unprotected backend with API-key authentication).
