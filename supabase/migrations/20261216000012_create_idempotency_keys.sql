-- Replies to create requests that carried an Idempotency-Key header, so a retry or a
-- double-tap returns the first reply instead of creating a second item.
-- The API ignores keys older than 24 hours.
create table idempotency_keys (
  user_id uuid not null references profiles (id) on delete cascade,
  key text not null check (length(key) between 1 and 200),
  response jsonb not null,
  created_at timestamptz not null default now(),
  primary key (user_id, key)
);

-- RLS on with NO policies: deny-all, only the API reaches data.
alter table idempotency_keys enable row level security;
