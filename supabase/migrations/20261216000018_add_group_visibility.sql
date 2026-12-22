-- Hiding a group is personal: it only changes the caller's own Groups list.
-- A row exists only once a person chose to hide or unhide a group.
--   hidden = true   hidden by choice, until the group has new activity
--   hidden = false  shown by choice; the 24h auto-hide of a fully settled group
--                   only applies again after new activity (later than changed_at)
-- No version trigger: hiding must not make other members refetch the group.
create table group_visibility (
  group_id uuid not null references groups on delete cascade,
  user_id uuid not null references profiles (id) on delete cascade,
  hidden boolean not null,
  changed_at timestamptz not null default now(),
  primary key (group_id, user_id)
);

-- RLS on with NO policies: deny-all, only the API reaches data.
alter table group_visibility enable row level security;
