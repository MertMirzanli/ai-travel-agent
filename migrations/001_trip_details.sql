-- Run once in the Supabase SQL Editor. Only adds nullable columns, so the
-- currently deployed version keeps working before and after.
alter table trips
  add column if not exists travelers integer,
  add column if not exists start_date date,
  add column if not exists language text,
  add column if not exists places jsonb;
