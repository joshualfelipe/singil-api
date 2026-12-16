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

Server URL: `http://127.0.0.1:8000` (API docs at `/docs`)

Restart the server after editing the `.env` file.

## Run Tests

From the project root:

```bash
python -m pytest tests
```
