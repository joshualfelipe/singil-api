-- A secret token in a group's invite link; null until the creator makes one.
-- Resetting the link replaces it, so the old link stops working.
alter table groups add column invite_token text unique;
