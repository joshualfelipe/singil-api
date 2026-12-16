-- One query for the group screen (spec 7.1): everything is computed here, from
-- stored rows, and only for what p_user_id is involved in (D12).
-- Positive amounts mean "they owe me"; amounts are integer centavos.
-- Settlements, suggested payments and settled items are added by later migrations
-- (create or replace); until then suggested_payments is [] and settled_count is 0.
create function get_group_overview(p_group_id uuid, p_user_id uuid) returns jsonb
language sql stable as $$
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
-- what each other member owes me (+) or I owe them (-), per expense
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
),
pairwise_totals as (
  select other_id, sum(amount) as amount from pairwise group by other_id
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
  -- paid(me) - owed(me)
  'my_net_centavos', (
    select coalesce(sum(
      case when paid_by = p_user_id then amount_centavos else 0 end
      - my_share_centavos), 0)
    from my_expenses),
  'my_balances', (
    select coalesce(jsonb_agg(
      jsonb_build_object('user_id', m.user_id,
                         'balance_centavos', coalesce(t.amount, 0))
      order by m.joined_at, m.user_id), '[]'::jsonb)
    from group_members m
    left join pairwise_totals t on t.other_id = m.user_id
    where m.group_id = p_group_id and m.user_id <> p_user_id),
  'suggested_payments', '[]'::jsonb,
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
