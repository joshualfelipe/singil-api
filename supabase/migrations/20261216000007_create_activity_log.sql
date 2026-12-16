-- Audit log of every change in a group (spec 5, 7.4): who did what, with the
-- item before and after. Rows are only ever added.
-- action: expense.created | expense.updated | expense.deleted | expense.restored
--         | group.renamed | member.added  (settlement.* arrive with settlements)
-- Logging a change must not bump groups.version, so there is no version trigger here.
create table activity_log (
  id bigserial primary key,
  group_id uuid not null references groups on delete cascade,
  actor uuid not null references profiles (id),
  action text not null,
  entity_id uuid,
  before jsonb,
  after jsonb,
  created_at timestamptz not null default now()
);

-- The activity tab reads a group's newest entries first.
create index activity_log_group_id_idx on activity_log (group_id, id desc);

-- RLS on with NO policies: deny-all, only the API reaches data.
alter table activity_log enable row level security;
