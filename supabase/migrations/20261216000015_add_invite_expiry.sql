-- An invite link works for 1 day after it is made or reset.
-- Links made before this column existed have no expiry date, so they count as expired.
alter table groups add column invite_expires_at timestamptz;
