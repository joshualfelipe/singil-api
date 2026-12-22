# Singil API

A backend service for Singil, an expense splitting app, built with FastAPI.
It covers groups, expenses, settlements, members, invite links and an activity log.

## Project Structure

```plaintext
singil-api/
├── main.py                      # FastAPI application entry point
├── config.py                    # Settings (reads .env.<ENV> from project root)
├── error_handlers.py            # Error response shape
├── controller/                  # HTTP routes and router registration
├── handler/                     # Application/business logic
├── repository/                  # Data access layer (SQL)
├── service/                     # Database pool, auth and security middleware
├── dto/                         # Request and response models
├── supabase/migrations/         # SQL migrations, run in filename order
├── tests/                       # API and unit tests
├── render.yaml                  # Render deployment
└── requirements.txt             # Python dependencies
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
ADMIN_EMAILS=<comma-separated emails that get admin access, optional>
```

Run the files in `supabase/migrations/` one at a time, in filename order, in the Supabase SQL Editor.

## Admin Access

`ADMIN_EMAILS` is a comma-separated, case-insensitive list (empty by default). Set it in `.env.development` and on Render for dev and prod. Admins are managers only: they never belong to a group and cannot create, join or be added to one.

Routes under `/api/v1/admin`:

- `GET /admin/groups?q=` lists and searches all groups
- `GET /admin/groups/{id}` returns the whole-group ledger (`?page=`)
- `GET /admin/groups/{id}/activity`
- `GET /admin/groups/{id}/as/{member_id}/overview` and `/history` show a member's view

Admins can also use the normal write routes (expenses, settlements, members, group rename, delete and transfer) for any group. Their actions show an Admin badge in Activity (`by_admin`).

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

Tests mock the database, so they never touch Supabase.
