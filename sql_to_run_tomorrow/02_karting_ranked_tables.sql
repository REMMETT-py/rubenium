-- 115 · karting ranked: the rank table and the game table (run 2nd, after 114). Safe to re-run.
-- Rank MMR is decimal (4 places). Checkpoints: 500 (Challenger 1) and 1150 (Master 1); you cannot fall below one you reached.

create table if not exists public.rb_kart_rank (
    player uuid primary key references public.profiles (id) on delete cascade,
    mmr numeric(12,4) not null default 0 check (mmr >= 0),
    best numeric(12,4) not null default 0,
    checkpoint integer not null default 0 check (checkpoint in (0, 500, 1150)),
    wins integer not null default 0 check (wins >= 0),
    losses integer not null default 0 check (losses >= 0),
    streak integer not null default 0,
    placements integer not null default 0 check (placements between 0 and 3),
    games integer not null default 0 check (games >= 0),
    updated_at timestamptz not null default now()
);
alter table public.rb_kart_rank enable row level security;

create table if not exists public.rb_kart_ranked (
    id uuid primary key default gen_random_uuid(),
    owner uuid not null references public.profiles (id) on delete cascade,
    track integer not null check (track between 0 and 2),
    laps integer not null default 3 check (laps = 3),
    slow_elo integer not null check (public.rb_kart_level_ok(slow_elo)),
    fast_elo integer not null check (public.rb_kart_level_ok(fast_elo)),
    placement integer not null default 0 check (placement between 0 and 3),
    wc_ms integer not null check (wc_ms > 0),
    state text not null default 'open' check (state in ('open', 'done', 'left', 'expired')),
    my_ms integer,
    slow_ms integer,
    fast_ms integer,
    place integer check (place between 1 and 3),
    mmr_before numeric(12,4),
    delta numeric(12,4),
    mmr_after numeric(12,4),
    started_at timestamptz not null default now(),
    done_at timestamptz,
    req text
);
create index if not exists rb_kart_ranked_owner_idx on public.rb_kart_ranked (owner, state, started_at desc);
alter table public.rb_kart_ranked enable row level security;
