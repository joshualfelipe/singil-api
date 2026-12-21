-- Every group has one currency for all of its amounts (stored in minor units x100,
-- as before). Changing it later only changes the label, never the numbers.
alter table groups
  add column currency text not null default 'PHP'
  check (currency in ('PHP', 'USD', 'JPY', 'SGD', 'TWD', 'THB'));
