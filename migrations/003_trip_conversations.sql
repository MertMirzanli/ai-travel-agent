-- Run once in the Supabase SQL Editor. Adds one new table and leaves the
-- existing ones as they are. Without it the app works, but after a restart the
-- agent only knows the plan itself, not the conversation that led to it.
create table if not exists trip_conversations (
  trip_id uuid primary key references trips (id) on delete cascade,
  messages jsonb not null,
  updated_at timestamptz not null default now()
);
-- Only the app's server key can read or write it.
alter table trip_conversations enable row level security;
