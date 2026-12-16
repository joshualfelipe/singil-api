# Singil API

FastAPI backend for Singil, a Splitwise-style expense splitting app (PHP only, Asia/Manila time).
Auth is Google sign-in through Supabase; the API verifies the Supabase JWT and talks to the
Supabase Postgres database with psycopg. The product spec is `singil-spec.md` in the `Singil/` folder.

## Layout

```
main.py             app setup (CORS, error handlers, connection pool lifespan)
config.py           settings loaded from .env.<ENV>
error_handlers.py   one error shape: {"error": {"code", "message"}}
controller/         HTTP routes only (auto-registered from this folder)
handler/            business logic
repository/         SQL (psycopg)
service/            db connection pool
dto/                pydantic request/response models (snake_case)
supabase/migrations/  forward-only SQL, applied in filename order
tests/              pytest (database is mocked; tests never touch Supabase)
```

A new controller file only needs `router = APIRouter(...)`; `controller/router_loader.py` mounts it
under `/api/v1` (except `health_controller`, which serves `/health`).

## Requirements

- Python 3.13
- A Supabase project with Google sign-in enabled (see "Supabase setup")

## Run locally

```bash
cd singil-api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

# create your env file (it is git-ignored), see "Environment variables"
touch .env.development

python3 -m uvicorn main:app --reload --port 8000
```

- Health check: http://localhost:8000/health
- Interactive docs: http://localhost:8000/docs
- `--reload` restarts on code changes only. **After editing `.env.development`, stop and restart the server.**

## Environment variables

Create `.env.development` in the project root (use `.env.test` / `.env.production` for those `ENV` values):

```
ENV=development
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:5173
APP_TIMEZONE=Asia/Manila
SUPABASE_URL=https://<your-ref>.supabase.co
DATABASE_URL=postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
```

| Variable | What it is |
|---|---|
| `ENV` | `development`, `test` or `production`; picks the `.env.<ENV>` file |
| `CORS_ORIGINS` | comma-separated frontend origins; production refuses to start if empty or if it includes localhost |
| `SUPABASE_URL` | your project URL; the API fetches the public JWKS keys from it to verify sign-in tokens |
| `DATABASE_URL` | Supabase **session pooler** connection string (use the `postgres.<ref>` user, port 5432, not the IPv6-only direct host); URL-encode special characters in the password |
| `APP_TIMEZONE` | defaults to `Asia/Manila` |

Real env files are git-ignored. Never commit keys, and never put the service-role key or DB password in the frontend.

## Supabase setup (one time)

1. Create a Supabase project (pick the region closest to your users, e.g. Singapore).
2. Open the SQL Editor and run every file in `supabase/migrations/` **one at a time, in filename order**
   (`20261216000001_...` through the latest). Each file must succeed before the next.
3. Authentication > Sign In / Providers: enable **Google** (Client ID and secret from Google Cloud Console)
   and disable **Email**. Add `https://<ref>.supabase.co/auth/v1/callback` as an authorized redirect URI in Google.
4. Authentication > URL Configuration: Site URL `http://localhost:5173`, redirect URL `http://localhost:5173/**`.

New migrations are forward-only: never edit one after it has been applied; add a new file instead.

## Tests

```bash
source .venv/bin/activate
python -m pytest tests            # all tests
python -m pytest tests/test_splits.py -k equal   # one file / one test
python -m pytest tests -q         # quiet output
ruff check .                      # lint
ruff format --check .             # formatting (use `ruff format .` to fix)
```

Tests mock the database and an autouse fixture fails any test that tries to open a real connection,
so they are safe to run without any `.env` file.

## Commits

Conventional Commits (`type(scope): subject`), one logical change per commit. A pre-commit config is included:

```bash
pip install pre-commit
pre-commit install --hook-type pre-commit --hook-type commit-msg
```

Work on the `dev` branch; `main` changes only through a pull request.
