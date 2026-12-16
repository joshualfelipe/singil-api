create table groups (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 1 and 80),
  created_by uuid not null references profiles (id),
  -- Bumped by triggers on every change; used as the overview ETag.
  version bigint not null default 0,
  created_at timestamptz not null default now()
);

create table group_members (
  group_id uuid not null references groups on delete cascade,
  user_id uuid not null references profiles on delete cascade,
  joined_at timestamptz not null default now(),
  primary key (group_id, user_id)
);

-- "My groups" looks members up by user.
create index group_members_user_id_idx on group_members (user_id);

-- RLS on with NO policies: deny-all, only the API reaches data.
alter table groups enable row level security;
alter table group_members enable row level security;
