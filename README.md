# Singil API

A backend service for Singil, a Splitwise-style expense splitting app, built with FastAPI.
The project uses a layered architecture to separate routing, business logic, and data access.

## Project Structure

```plaintext
singil-api/
├── main.py                      # FastAPI application entry point
├── config.py                    # Settings (reads .env.<ENV> from project root)
├── error_handlers.py            # Error response shape
├── controller/                  # HTTP routes and router registration
├── handler/                     # Application/business logic
├── repository/                  # Data access layer (SQL)
├── service/                     # Database connection pool
├── dto/                         # Request and response models
├── supabase/migrations/         # SQL migrations, run in filename order
├── tests/                       # API and unit tests
├── requirements.txt             # Python dependencies
└── README.md
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Create `.env.development` in the project root:

```
ENV=development
CORS_ORIGINS=http://localhost:5173
SUPABASE_URL=https://<your-ref>.supabase.co
DATABASE_URL=<Supabase session pooler connection string>
```

Run the files in `supabase/migrations/` one at a time, in filename order, in the Supabase SQL Editor.

## Run the Server

From the project root:

```bash
python3 -m uvicorn main:app --reload
```

Server URL: `http://127.0.0.1:8000` (API docs at `/docs`; they are off when `ENV=production`)

Restart the server after editing the `.env` file.

## Run Tests

From the project root:

```bash
python -m pytest tests
```

Tests mock the database, so they never touch Supabase. They include hypothesis property tests for the split rules.

## Checks before committing

```bash
pre-commit install -t pre-commit -t commit-msg   # once; needs gitleaks (brew install gitleaks)
pip-audit -r requirements.txt                    # known vulnerabilities in dependencies
```

## Deploying

`render.yaml` describes the Render service. Set `SUPABASE_URL`, `DATABASE_URL` and `CORS_ORIGINS` in the Render dashboard. `supabase/manual/create_app_role.sql` creates an optional limited database login for the API.
