-- 114 · karting bots (run 1st). Safe to re-run.
-- The World Champion is 3000 now (same skill as the old 5000). Six new levels: 300, 750, 1250, 1750, 2250, 2750.
-- Also: reference times for every level (3 laps, alone on the circuit, 11.10 measurement), used by ranked karting.

-- A. The allowed levels, in one place (rooms and ranked both use it).
create or replace function public.rb_kart_level_ok(e integer)
returns boolean language sql immutable set search_path to ''
as $$ select e = any (array[100, 300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750, 3000]) $$;

-- B. The room column accepts any level from 100 to 3000 (rb_kart_create checks the exact list).
alter table public.rb_kart_rooms drop constraint if exists rb_kart_rooms_bot_elo_check;
alter table public.rb_kart_rooms add constraint rb_kart_rooms_bot_elo_check check (bot_elo between 100 and 3000);

-- C. Rooms that still say 5000 are the World Champion: they become 3000 (B runs first, so the new check accepts it).
update public.rb_kart_rooms set bot_elo = 3000 where bot_elo = 5000;
update public.rb_kart_rooms set bot_elos = array_replace(bot_elos, 5000, 3000)
 where bot_elos is not null and 5000 = any (bot_elos);

-- D. Reference race times per level and track (seconds, 3 laps alone on the circuit).
create table if not exists public.rb_kart_bot_ref (
    elo integer not null check (elo between 100 and 3000),
    track integer not null check (track between 0 and 2),
    secs numeric(7,2) not null check (secs > 0),
    primary key (elo, track)
);
alter table public.rb_kart_bot_ref enable row level security;
insert into public.rb_kart_bot_ref (elo, track, secs) values
  (100, 0, 125.52),
  (100, 1, 136.06),
  (100, 2, 145.12),
  (300, 0, 120.83),
  (300, 1, 131.22),
  (300, 2, 141.50),
  (500, 0, 116.22),
  (500, 1, 124.44),
  (500, 2, 135.78),
  (750, 0, 111.26),
  (750, 1, 120.73),
  (750, 2, 131.39),
  (1000, 0, 109.22),
  (1000, 1, 116.07),
  (1000, 2, 128.99),
  (1250, 0, 101.37),
  (1250, 1, 104.83),
  (1250, 2, 119.36),
  (1500, 0, 96.25),
  (1500, 1, 99.60),
  (1500, 2, 115.78),
  (1750, 0, 93.83),
  (1750, 1, 97.17),
  (1750, 2, 112.62),
  (2000, 0, 87.74),
  (2000, 1, 90.35),
  (2000, 2, 106.93),
  (2250, 0, 85.13),
  (2250, 1, 87.11),
  (2250, 2, 103.31),
  (2500, 0, 82.84),
  (2500, 1, 84.58),
  (2500, 2, 100.74),
  (2750, 0, 79.87),
  (2750, 1, 81.13),
  (2750, 2, 95.53),
  (3000, 0, 72.54),
  (3000, 1, 72.52),
  (3000, 2, 89.87)
on conflict (elo, track) do update set secs = excluded.secs;

-- E. rb_kart_create: the new levels are allowed (same function, only the level check changes).
do $$
declare src text;
begin
    select pg_get_functiondef('public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean, integer[])'::regprocedure) into src;
    if position('public.rb_kart_level_ok(bot_elo)' in src) > 0 and position('public.rb_kart_level_ok(e)' in src) > 0 then
        return;                                            -- already done (this file ran before)
    end if;
    if position('not (bot_elo between 100 and 2500 or bot_elo = 5000)' in src) = 0
       or position('not (e between 100 and 2500 or e = 5000)' in src) = 0 then
        raise exception 'rb_kart_create is not the 11.9 version: nothing was changed, send this error to Claude';
    end if;
    src := replace(src, 'not (bot_elo between 100 and 2500 or bot_elo = 5000)', 'not public.rb_kart_level_ok(bot_elo)');
    src := replace(src, 'not (e between 100 and 2500 or e = 5000)', 'not public.rb_kart_level_ok(e)');
    execute src;
end $$;

-- F. rb_kart_settle: the World Champion bonus and XP start at 3000 (the code only changes 5000 to 3000 there).
do $$
declare src text; n integer;
begin
    select pg_get_functiondef('public.rb_kart_settle(uuid)'::regprocedure) into src;
    if position('elo >= 5000' in src) = 0 and position('elo >= 3000' in src) > 0 then
        return;                                            -- already done (this file ran before)
    end if;
    n := (length(src) - length(replace(src, 'elo >= 5000', ''))) / length('elo >= 5000');
    if n <> 2 then
        raise exception 'rb_kart_settle is not the 11.9 version (found % spots): nothing was changed, send this error to Claude', n;
    end if;
    execute replace(src, 'elo >= 5000', 'elo >= 3000');
end $$;
