-- Optional hardening, run once in the SQL Editor by hand (never commit a real password).
-- Gives the API a login that can only read and write Singil's own tables, instead of
-- the all-powerful postgres user. Then point DATABASE_URL at singil_app.
--
-- 1. Replace CHANGE_ME with a long random password.
-- 2. Run this file.
-- 3. In the Supabase pooler connection string, change the user from
--    postgres.<project-ref> to singil_app.<project-ref>.

create role singil_app login password 'CHANGE_ME' bypassrls;

grant usage on schema public to singil_app;
grant select, insert, update, delete on all tables in schema public to singil_app;
grant execute on all functions in schema public to singil_app;

-- Tables and functions added by later migrations
alter default privileges in schema public grant select, insert, update, delete on tables to singil_app;
alter default privileges in schema public grant execute on functions to singil_app;
