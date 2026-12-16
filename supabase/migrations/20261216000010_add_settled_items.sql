-- Settled items (spec 6, D14): an item leaves History once the balance with
-- everyone it touches has been brought back to exactly zero. Nothing is stored:
-- it is computed from the rows on every read, so adding, editing, deleting or
-- undoing anything re-opens or re-closes items by itself.
--
-- For each other member O, the items I share with O are ordered by
-- (created_at, id) and a running balance is kept (positive = O owes me). The last
-- point where that balance is exactly 0 is the "settled-through" point; every
-- item up to it is settled for that pair. An item is settled for me when it is
-- settled for every person it touches: the payer if I only took part, every
-- participant with a share if I paid, the other party of a settlement.
-- An item that touches nobody (I paid and only I took part) stays active.

create function get_user_items(p_group_id uuid, p_user_id uuid)
returns table (
  item_type text, item_id uuid, item_date date, item_created_at timestamptz,
  is_settled boolean, payload jsonb)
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
my_settlements as (
  select t.* from settlements t
  where t.group_id = p_group_id and t.deleted_at is null
    and p_user_id in (t.from_user, t.to_user)
),
-- one row per (item, person it touches); delta > 0 means that person owes me
touches as (
  select 'expense'::text as item_type, e.id as item_id, e.created_at,
         s.user_id as other_id, s.share_centavos as delta
  from my_expenses e join expense_splits s on s.expense_id = e.id
  where e.paid_by = p_user_id and s.user_id <> p_user_id and s.share_centavos > 0
  union all
  select 'expense', e.id, e.created_at, e.paid_by, -e.my_share_centavos
  from my_expenses e where e.paid_by <> p_user_id
  union all
  select 'settlement', t.id, t.created_at,
         case when t.from_user = p_user_id then t.to_user else t.from_user end,
         case when t.from_user = p_user_id then t.amount_centavos
              else -t.amount_centavos end
  from my_settlements t
),
running as (
  select *,
         row_number() over w as rn,
         sum(delta) over (w rows between unbounded preceding and current row) as balance
  from touches
  window w as (partition by other_id order by created_at, item_id)
),
with_settled_through as (
  select *,
         coalesce(max(rn) filter (where balance = 0) over (partition by other_id), 0)
           as settled_through
  from running
),
settled as (
  select item_type, item_id, bool_and(rn <= settled_through) as is_settled
  from with_settled_through
  group by item_type, item_id
)
select 'expense', e.id, e.expense_date, e.created_at,
       coalesce(f.is_settled, false),
       jsonb_build_object(
         'type', 'expense', 'id', e.id, 'description', e.description,
         'amount_centavos', e.amount_centavos, 'paid_by', e.paid_by,
         'expense_date', e.expense_date, 'split_type', e.split_type, 'note', e.note,
         'my_share_centavos', e.my_share_centavos,
         'created_at', e.created_at, 'updated_at', e.updated_at)
from my_expenses e
left join settled f on f.item_type = 'expense' and f.item_id = e.id
union all
select 'settlement', t.id, t.settled_on, t.created_at,
       coalesce(f.is_settled, false),
       jsonb_build_object(
         'type', 'settlement', 'id', t.id, 'from_user', t.from_user,
         'to_user', t.to_user, 'amount_centavos', t.amount_centavos,
         'settled_on', t.settled_on, 'created_by', t.created_by,
         'created_at', t.created_at)
from my_settlements t
left join settled f on f.item_type = 'settlement' and f.item_id = t.id
$$;

-- One page of History: p_settled false = active items, true = Settled history.
-- Newest first, keyset paginated; p_cursor is the previous page's next_cursor
-- ({item_date, created_at, id}) or null for the first page.
create function get_history_page(
  p_group_id uuid, p_user_id uuid, p_settled boolean, p_cursor jsonb, p_limit int)
returns jsonb language sql stable as $$
with
filtered as (
  select * from get_user_items(p_group_id, p_user_id)
  where is_settled = p_settled
    and (p_cursor is null
         or (item_date, item_created_at, item_id) < (
              (p_cursor->>'item_date')::date,
              (p_cursor->>'created_at')::timestamptz,
              (p_cursor->>'id')::uuid))
),
-- one extra row tells whether there is a next page
page as (
  select * from filtered
  order by item_date desc, item_created_at desc, item_id desc
  limit p_limit + 1
),
shown as (
  select * from page
  order by item_date desc, item_created_at desc, item_id desc
  limit p_limit
)
select jsonb_build_object(
  'items', (
    select coalesce(jsonb_agg(payload
      order by item_date desc, item_created_at desc, item_id desc), '[]'::jsonb)
    from shown),
  'next_cursor', (
    select jsonb_build_object(
      'item_date', item_date, 'created_at', item_created_at, 'id', item_id)
    from shown
    where (select count(*) from page) > p_limit
    order by item_date asc, item_created_at asc, item_id asc
    limit 1)
);
$$;

create or replace function get_group_overview(p_group_id uuid, p_user_id uuid)
returns jsonb language sql stable as $$
with
items as (select * from get_user_items(p_group_id, p_user_id)),
history_page as (
  select * from items where not is_settled
  order by item_date desc, item_created_at desc, item_id desc
  limit 21
),
shown as (
  select * from history_page
  order by item_date desc, item_created_at desc, item_id desc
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
    select coalesce(jsonb_agg(payload
      order by item_date desc, item_created_at desc, item_id desc), '[]'::jsonb)
    from shown),
  'settled_count', (select count(*) from items where is_settled),
  -- keyset of the last shown row, only when more rows follow
  'next_cursor', (
    select jsonb_build_object(
      'item_date', item_date, 'created_at', item_created_at, 'id', item_id)
    from shown
    where (select count(*) from history_page) > 20
    order by item_date asc, item_created_at asc, item_id asc
    limit 1)
);
$$;
