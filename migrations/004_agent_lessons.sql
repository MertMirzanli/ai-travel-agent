-- Run once in the Supabase SQL Editor. Adds one new table and leaves the
-- existing ones as they are. Without it the app works, but the agents forget
-- their lessons whenever the app restarts.
create table if not exists agent_lessons (
  kind text primary key,
  agent text not null,
  lesson text not null,
  version integer not null default 1,
  runs integer not null default 0,
  failures integer not null default 0
);
-- Only the app's server key can read or write it.
alter table agent_lessons enable row level security;
