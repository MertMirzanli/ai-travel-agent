-- Run once in the Supabase SQL Editor. Adds one new table and leaves the
-- existing ones as they are. Without it the app works, but friends cannot
-- leave their opinion on a shared plan.
create table if not exists trip_opinions (
  trip_id uuid not null references trips (id) on delete cascade,
  visitor text not null,
  author text not null check (char_length(author) between 1 and 40),
  votes jsonb not null default '{}'::jsonb,
  comment text not null default '' check (char_length(comment) <= 500),
  applied boolean not null default false,
  updated_at timestamptz not null default now(),
  primary key (trip_id, visitor)
);
-- Only the app's server key can read or write it.
alter table trip_opinions enable row level security;
