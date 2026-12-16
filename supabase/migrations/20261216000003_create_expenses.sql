-- Amounts are integer centavos (PHP). Deleting an expense is a soft delete (deleted_at).
create table expenses (
  id uuid primary key default gen_random_uuid(),
  group_id uuid not null references groups on delete cascade,
  description text not null check (length(description) between 1 and 200),
  amount_centavos bigint not null check (amount_centavos > 0),
  paid_by uuid not null references profiles (id),
  expense_date date not null,
  split_type text not null check (split_type in ('equal', 'exact', 'percent', 'shares')),
  created_by uuid not null references profiles (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  deleted_at timestamptz
);

-- Only exact amounts are stored; percent and shares are converted by the API.
-- The API keeps sum(share_centavos) = expenses.amount_centavos.
create table expense_splits (
  expense_id uuid not null references expenses on delete cascade,
  user_id uuid not null references profiles (id),
  share_centavos bigint not null check (share_centavos >= 0),
  primary key (expense_id, user_id)
);

-- History: newest first within a group, keyset paginated.
create index expenses_group_date_idx on expenses (group_id, expense_date desc, id desc);
-- "Expenses I take part in" looks splits up by user.
create index expense_splits_user_id_idx on expense_splits (user_id);

-- RLS on with NO policies: deny-all, only the API reaches data.
alter table expenses enable row level security;
alter table expense_splits enable row level security;
