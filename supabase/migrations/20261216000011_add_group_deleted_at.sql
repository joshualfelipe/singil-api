-- Soft delete for groups: a deleted group keeps its rows but nobody can reach it.
-- Every membership check in the API also requires groups.deleted_at is null.
alter table groups add column deleted_at timestamptz;
