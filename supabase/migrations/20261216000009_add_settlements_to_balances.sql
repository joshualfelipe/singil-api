-- Settlements move balances (spec 6): paying someone reduces what you owe them.
--   net(U)      = paid(U) - owed(U) + settlements paid by U - settlements received by U
--   pairwise    = what O owes me; my payment to O counts +, O's payment to me counts -
-- (The spec text lists the settlement signs the other way round, which would make
-- the pairwise balances stop adding up to the net.)
-- get_group_overview now also returns `member_nets` (every member's net) so the API
-- can compute suggested payments; the API removes it before replying (D12), and
-- `suggested_payments` is filled in by the API.

-- What the other person owes me (positive) or I owe them (negative).
create function get_pairwise_balance(p_group_id uuid, p_user_id uuid, p_other_id uuid)
returns bigint language sql stable as $$
select coalesce(sum(amount), 0)::bigint from (
  select s.share_centavos as amount
  from expenses e join expense_splits s on s.expense_id = e.id
  where e.group_id = p_group_id and e.deleted_at is null
    and e.paid_by = p_user_id and s.user_id = p_other_id
  union all
  select -s.share_centavos
  from expenses e join expense_splits s on s.expense_id = e.id
  where e.group_id = p_group_id and e.deleted_at is null
    and e.paid_by = p_other_id and s.user_id = p_user_id
  union all
  select case when t.from_user = p_user_id then t.amount_centavos
              else -t.amount_centavos end
  from settlements t
  where t.group_id = p_group_id and t.deleted_at is null
    and ((t.from_user = p_user_id and t.to_user = p_other_id)
      or (t.from_user = p_other_id and t.to_user = p_user_id))
) pairwise
$$;

create or replace function get_group_overview(p_group_id uuid, p_user_id uuid)
returns jsonb language sql stable as $$
with
-- live expenses I paid or take part in, with my share of each
my_expenses as (
  select e.id, e.description, e.amount_centavos, e.paid_by, e.expense_date,
         e.split_type, e.note, e.created_at, e.updated_at,
         coalesce(mine.share_centavos, 0) as my_share_centavos
  from expenses e
  left join expense_splits mine
    on mine.expense_id = e.id and mine.user_id = p_user_id
  where e.group_id = p_group_id
    and e.deleted_at is null
    and (e.paid_by = p_user_id or mine.user_id is not null)
),
-- newest first; one extra row tells whether there is a next page
history_page as (
  select * from my_expenses
  order by expense_date desc, created_at desc, id desc
  limit 21
),
shown as (
  select * from history_page
  order by expense_date desc, created_at desc, id desc
  limit 20
),
-- what each other member owes me (+) or I owe them (-), per expense or settlement
pairwise as (
  select s.user_id as other_id, s.share_centavos as amount
  from expenses e
  join expense_splits s on s.expense_id = e.id
  where e.group_id = p_group_id and e.deleted_at is null
    and e.paid_by = p_user_id and s.user_id <> p_user_id
  union all
  select e.paid_by, -s.share_centavos
  from expenses e
  join expense_splits s on s.expense_id = e.id
  where e.group_id = p_group_id and e.deleted_at is null
    and e.paid_by <> p_user_id and s.user_id = p_user_id
  union all
  select case when t.from_user = p_user_id then t.to_user else t.from_user end,
         case when t.from_user = p_user_id then t.amount_centavos
              else -t.amount_centavos end
  from settlements t
  where t.group_id = p_group_id and t.deleted_at is null
    and p_user_id in (t.from_user, t.to_user)
),
pairwise_totals as (
  select other_id, sum(amount) as amount from pairwise group by other_id
),
-- every member's net over the whole group, for the suggested payments
net_parts as (
  select e.paid_by as user_id, e.amount_centavos as amount
  from expenses e where e.group_id = p_group_id and e.deleted_at is null
  union all
  select s.user_id, -s.share_centavos
  from expenses e join expense_splits s on s.expense_id = e.id
  where e.group_id = p_group_id and e.deleted_at is null
  union all
  select from_user, amount_centavos
  from settlements where group_id = p_group_id and deleted_at is null
  union all
  select to_user, -amount_centavos
  from settlements where group_id = p_group_id and deleted_at is null
)
select jsonb_build_object(
  'group', (
    select jsonb_build_object(
      'id', g.id, 'name', g.name, 'created_by', g.created_by,
      'version', g.version, 'created_at', g.created_at)
    from groups g where g.id = p_group_id),
  'members', (
    select coalesce(jsonb_agg(
      jsonb_build_object('user_id', p.id, 'name', p.name, 'avatar_url', p.avatar_url)
      order by m.joined_at, p.id), '[]'::jsonb)
    from group_members m join profiles p on p.id = m.user_id
    where m.group_id = p_group_id),
  -- the pairwise balances add up to my net
  'my_net_centavos', (select coalesce(sum(amount), 0) from pairwise),
  'my_balances', (
    select coalesce(jsonb_agg(
      jsonb_build_object('user_id', m.user_id,
                         'balance_centavos', coalesce(t.amount, 0))
      order by m.joined_at, m.user_id), '[]'::jsonb)
    from group_members m
    left join pairwise_totals t on t.other_id = m.user_id
    where m.group_id = p_group_id and m.user_id <> p_user_id),
  'member_nets', (
    select coalesce(jsonb_agg(
      jsonb_build_object('user_id', m.user_id, 'net_centavos', n.net)
      order by m.joined_at, m.user_id), '[]'::jsonb)
    from group_members m
    cross join lateral (
      select coalesce(sum(amount), 0) as net
      from net_parts where user_id = m.user_id) n
    where m.group_id = p_group_id),
  'history', (
    select coalesce(jsonb_agg(
      jsonb_build_object(
        'type', 'expense', 'id', id, 'description', description,
        'amount_centavos', amount_centavos, 'paid_by', paid_by,
        'expense_date', expense_date, 'split_type', split_type, 'note', note,
        'my_share_centavos', my_share_centavos,
        'created_at', created_at, 'updated_at', updated_at)
      order by expense_date desc, created_at desc, id desc), '[]'::jsonb)
    from shown),
  'settled_count', 0,
  -- keyset of the last shown row, only when more rows follow
  'next_cursor', (
    select jsonb_build_object(
      'expense_date', expense_date, 'created_at', created_at, 'id', id)
    from shown
    where (select count(*) from history_page) > 20
    order by expense_date asc, created_at asc, id asc
    limit 1)
);
$$;
