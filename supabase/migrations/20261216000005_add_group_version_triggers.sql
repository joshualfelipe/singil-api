-- groups.version (added with the groups table) is the overview ETag.
-- It goes up by one on every insert or update of a group's expenses, splits
-- and members, so an unchanged version means nothing in the group changed.
-- The settlements table gets the same trigger in its own migration.

create function bump_group_version() returns trigger
language plpgsql as $$
begin
  update groups set version = version + 1 where id = new.group_id;
  return new;
end;
$$;

create function bump_group_version_for_split() returns trigger
language plpgsql as $$
begin
  update groups set version = version + 1
  where id = (select group_id from expenses where id = new.expense_id);
  return new;
end;
$$;

create trigger expenses_bump_group_version
  after insert or update on expenses
  for each row execute function bump_group_version();

create trigger group_members_bump_group_version
  after insert or update on group_members
  for each row execute function bump_group_version();

create trigger expense_splits_bump_group_version
  after insert or update on expense_splits
  for each row execute function bump_group_version_for_split();
