-- Notifications shown in the in-app bell. One row per person told about one event.
-- type: expense_added | payment_recorded | payment_undone | member_joined
--       | member_added | ownership_transferred
-- data: small snapshot for display (group_name, actor_name, title, amount_centavos).
-- Rows are written in the same transaction as the change that causes them. They do not
-- bump groups.version, so there is no version trigger here.
create table notifications (
  id bigserial primary key,
  user_id uuid not null references profiles (id) on delete cascade,
  group_id uuid not null references groups on delete cascade,
  actor_id uuid not null references profiles (id),
  type text not null,
  data jsonb not null default '{}',
  created_at timestamptz not null default now(),
  read_at timestamptz
);

-- The bell reads a person's newest notifications first.
create index notifications_user_id_idx on notifications (user_id, id desc);

-- The unread badge only looks at unread rows.
create index notifications_unread_idx on notifications (user_id) where read_at is null;

-- RLS on with NO policies: deny-all, only the API reaches data.
alter table notifications enable row level security;
