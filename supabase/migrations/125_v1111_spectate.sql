-- 11.11 (6 of 8): watching ranked games live. While you play a ranked race or match, your PC sends what it shows
-- (the karts, or the players and the ball) a few times a second; anyone can watch it from the ranked page (an eye next
-- to the players who are playing now). The watcher's PC plays it back a moment late and smooths it, so it never jumps.
-- Only the last 2 seconds are kept, and only while the game is open. Safe to run twice.

create table if not exists public.rb_live (
    owner uuid primary key references public.profiles(id) on delete cascade,
    game text not null check (game in ('kart', 'hoops')),
    gid uuid not null,
    seq integer not null default 0,
    frames jsonb not null default '[]'::jsonb,     -- [{"s": seq, "d": data}, ...] the newest last, 16 at most
    started_at timestamptz not null default now(),
    at timestamptz not null default now()
);
alter table public.rb_live enable row level security;
create index if not exists rb_live_at on public.rb_live (game, at);

-- The player's PC: one frame (about 6 a second). Only during an open ranked game of yours.
create or replace function public.rb_live_push(game text, gid uuid, seq integer, data jsonb)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); ok boolean;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'live', 600);
    if data is null or length(data::text) > 6000 or seq is null or seq < 0 then raise exception 'rb_bad_request'; end if;
    if game = 'kart' then
        select exists (select 1 from public.rb_kart_ranked where id = gid and owner = me and state = 'open') into ok;
    elsif game = 'hoops' then
        select exists (select 1 from public.rb_hoops_games where id = gid and owner = me and ranked and state = 'open') into ok;
    else
        raise exception 'rb_bad_choice';
    end if;
    if not ok then
        delete from public.rb_live where owner = me;
        return jsonb_build_object('ok', false);
    end if;
    insert into public.rb_live as l (owner, game, gid, seq, frames, started_at, at)
        values (me, game, gid, seq, jsonb_build_array(jsonb_build_object('s', seq, 'd', data)), now(), now())
    on conflict (owner) do update set
        game = excluded.game, gid = excluded.gid, seq = excluded.seq, at = now(),
        started_at = case when l.gid = excluded.gid then l.started_at else now() end,
        frames = case when l.gid <> excluded.gid then excluded.frames
                      else (select coalesce(jsonb_agg(f order by (f ->> 's')::int), '[]'::jsonb) from (
                                select f from jsonb_array_elements(l.frames || excluded.frames) f
                                 order by (f ->> 's')::int desc limit 16) z) end;
    return jsonb_build_object('ok', true);
end $$;

-- The game ended (or the player left): stop showing it.
create or replace function public.rb_live_end()
returns void language sql security definer set search_path to ''
as $$ delete from public.rb_live where owner = auth.uid() $$;

-- A watcher: the frames newer than `since` and what is needed to draw the game.
create or replace function public.rb_live_get(name text, since integer default -1)
returns jsonb language plpgsql stable security definer set search_path to ''
as $$
declare me uuid := auth.uid(); who uuid; l public.rb_live%rowtype; meta jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select id into who from public.profiles where lower(username) = lower(name) and not banned;
    if who is null then raise exception 'rb_no_user'; end if;
    select * into l from public.rb_live where owner = who;
    if not found or l.at < now() - interval '6 seconds' then
        return jsonb_build_object('live', false);
    end if;
    if l.game = 'kart' then
        select jsonb_build_object('track', g.track, 'slow', g.slow_elo, 'fast', g.fast_elo, 'wc_ms', g.wc_ms,
                                  'mmr', g.mmr_before) into meta from public.rb_kart_ranked g where g.id = l.gid;
    else
        select jsonb_build_object('level', g.level, 'court', g.court, 'mins', g.mins, 'mmr', g.mmr_before)
          into meta from public.rb_hoops_games g where g.id = l.gid;
    end if;
    return jsonb_build_object('live', true, 'game', l.game, 'gid', l.gid, 'seq', l.seq, 'meta', meta,
        'age', round(extract(epoch from (now() - l.at))::numeric, 3),
        'since_start', round(extract(epoch from (now() - l.started_at))::numeric, 1),
        'frames', coalesce((select jsonb_agg(f order by (f ->> 's')::int) from jsonb_array_elements(l.frames) f
                             where (f ->> 's')::int > coalesce(since, -1)), '[]'::jsonb));
end $$;

-- Who is playing ranked right now (for the eyes on the ranked page).
create or replace function public.rb_live_list(game text)
returns jsonb language sql stable security definer set search_path to ''
as $$
    select coalesce(jsonb_agg(jsonb_build_object('name', p.username,
               'mmr', case when l.game = 'kart' then (select round(r.mmr, 1) from public.rb_kart_rank r where r.player = l.owner)
                           else (select r.mmr from public.rb_hoops_rank r where r.player = l.owner) end,
               'for', round(extract(epoch from (now() - l.started_at)))) order by l.started_at), '[]'::jsonb)
      from public.rb_live l join public.profiles p on p.id = l.owner
     where l.game = rb_live_list.game and l.at > now() - interval '6 seconds' and not p.banned
$$;

-- old rows (a game that stopped sending) go away by themselves
create or replace function public.rb_live_clean()
returns void language sql security definer set search_path to ''
as $$ delete from public.rb_live where at < now() - interval '2 minutes' $$;

grant execute on function public.rb_live_push(text, uuid, integer, jsonb) to authenticated;
grant execute on function public.rb_live_end() to authenticated;
grant execute on function public.rb_live_get(text, integer) to authenticated;
grant execute on function public.rb_live_list(text) to authenticated;
revoke all on function public.rb_live_clean() from public, anon, authenticated;

-- the top lists say who is playing now
create or replace function public.rb_kart_ranked_top()
returns jsonb language sql stable security definer set search_path to ''
as $$
  select coalesce(jsonb_agg(to_jsonb(x) order by x.mmr desc), '[]'::jsonb) from (
    select p.username as name, r.mmr, r.wins, r.losses,
           exists (select 1 from public.rb_live l where l.owner = r.player and l.game = 'kart' and l.at > now() - interval '6 seconds') as live
      from public.rb_kart_rank r join public.profiles p on p.id = r.player
     where r.placements >= 3 and not p.banned
     order by r.mmr desc limit 25) x
$$;

create or replace function public.rb_hoops_ranked_top()
returns jsonb language sql stable security definer set search_path to ''
as $$
    select coalesce(jsonb_agg(jsonb_build_object('name', p.username, 'mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr),
                                                 'wins', r.wins, 'losses', r.losses,
                                                 'live', exists (select 1 from public.rb_live l where l.owner = r.player
                                                                   and l.game = 'hoops' and l.at > now() - interval '6 seconds'))
                              order by r.mmr desc), '[]'::jsonb)
      from (select * from public.rb_hoops_rank where wins + losses > 0 and placements >= 3 order by mmr desc limit 50) r
      join public.profiles p on p.id = r.player
$$;
