-- A payment from one member to another, in integer centavos (PHP).
-- Undo is a soft delete (deleted_at); balances and History ignore deleted rows.
-- The API checks that both people are members of the group.
create table settlements (
  id uuid primary key default gen_random_uuid(),
  group_id uuid not null references groups on delete cascade,
  from_user uuid not null references profiles (id),
  to_user uuid not null references profiles (id),
  amount_centavos bigint not null check (amount_centavos > 0),
  -- The Manila calendar day (D25), not the server's UTC date.
  settled_on date not null default ((now() at time zone 'Asia/Manila')::date),
  created_by uuid not null references profiles (id),
  created_at timestamptz not null default now(),
  deleted_at timestamptz,
  check (from_user <> to_user)
);

create index settlements_group_id_idx on settlements (group_id);

-- Same ETag trigger as expenses: any insert or update (including undo) bumps
-- groups.version.
create trigger settlements_bump_group_version
  after insert or update on settlements
  for each row execute function bump_group_version();

-- RLS on with NO policies: deny-all, only the API reaches data.
alter table settlements enable row level security;
