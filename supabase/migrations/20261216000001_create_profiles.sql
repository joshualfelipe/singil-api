-- Profiles mirror auth.users with the fields the app needs.
-- The row is created by the API on first sign-in (GET /me).
create table profiles (
  id uuid primary key references auth.users on delete cascade,
  name text not null,
  email text not null unique,
  avatar_url text,
  created_at timestamptz not null default now()
);

-- RLS on with NO policies: direct access from the Supabase API is denied.
-- Only the API reaches data, through the postgres role in DATABASE_URL.
alter table profiles enable row level security;
