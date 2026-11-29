-- 116 · karting ranked: the functions (run 3rd, after 115). Safe to re-run.
-- The race score is rb_kart_ranked_delta; the same numbers as /tmp/kelo/kelo.py (the spec: docs/ranked_karting_spec.md).

-- Reference time of a bot level on a track, in ms (the World Champion is level 3000).
create or replace function public.rb_kart_ref_ms(t integer, e integer)
returns integer language sql stable security definer set search_path to ''
as $$ select round(r.secs * 1000)::integer from public.rb_kart_bot_ref r where r.track = t and r.elo = e $$;

-- The two bots for a player at MMR m: [slow, fast]. Placements and new players (below 150): 100 and 300.
create or replace function public.rb_kart_pick_bots(m numeric)
returns integer[] language plpgsql immutable set search_path to ''
as $$
declare slow integer; fast integer;
begin
    if m is null or m < 150 then return array[100, 300]; end if;
    select max(l.v) into slow
      from (select unnest(array[100, 300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750]) as v) l
     where l.v <= least(m - 150, 2750);
    select min(l.v) into fast
      from (select unnest(array[300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750, 3000]) as v) l
     where l.v >= m + 150;
    return array[coalesce(slow, 100), coalesce(fast, 3000)];
end $$;

-- The change in MMR for one race (before the checkpoint floor). Pure: same inputs, same answer.
--   place: 1, 2 or 3 among you and the two bots. my_ms is null for no finish (and for leaving).
--   streak: the streak before this race (positive for wins, negative for losses).
create or replace function public.rb_kart_ranked_delta(
    m numeric, place integer, my_ms integer, slow_ms integer, fast_ms integer,
    slow_elo integer, fast_elo integer, wc_ms integer, placement boolean, streak integer, leave boolean)
returns numeric language plpgsql immutable set search_path to ''
as $$
declare
    mm float8 := coalesce(m, 0)::float8;
    e float8; s float8; k float8; d float8; t float8; band float8; wc float8; dev float8; share float8; pos float8;
    tier integer; lo integer; hi integer;
begin
    -- expected score against both bots, and the result (1st 1.0, 2nd 0.5, 3rd 0.0)
    e := (1 / (1 + power(10, (slow_elo - mm) / 400))  + 1 / (1 + power(10, (fast_elo - mm) / 400))) / 2;
    s := (3 - place) / 2.0;
    tier := case when mm < 500 then 0 when mm < 1150 then 1 when mm < 2000 then 2 else 3 end;
    k := (case when coalesce(placement, false) then 72 else 48 end)::float8
         * (array[1.15, 1.00, 0.92, 0.85]::float8[])[tier + 1];
    d := k * (s - e);
    -- 2nd place: a small tilt by where you sit between the two bots (+6 at the faster one, -6 at the slower one)
    if place = 2 and my_ms is not null then
        lo := least(slow_ms, fast_ms); hi := greatest(slow_ms, fast_ms);
        pos := case when hi > lo then greatest(0, least(1, (my_ms - lo)::float8 / (hi - lo))) else 0.5 end;
        d := d + 6 * (1 - 2 * pos);
    end if;
    -- the time against the World Champion on this track; no finish or leaving: -30
    if my_ms is null or coalesce(leave, false) then
        t := -30;
    else
        band := 0.20 + 0.25 * (1 - least(1, greatest(0, mm) / 2000));
        wc := wc_ms / 1000.0;
        dev := (my_ms / 1000.0 - wc) / wc;
        t := 30 * greatest(-1, least(1, (band - dev) / band));
        if t < 0 then
            share := case place when 1 then 0.15 when 2 then 0.25 else 1.0 end;
            t := t * share;
        end if;
    end if;
    d := d + t;
    -- streaks: a win streak makes wins bigger, a losing streak makes losses bigger (up to +20 %)
    if d > 0 and coalesce(streak, 0) > 0 then d := d * (1 + least(0.20::float8, 0.04 * streak)); end if;
    if d < 0 and coalesce(streak, 0) < 0 then d := d * (1 + least(0.20::float8, 0.04 * -streak)); end if;
    -- leaving a ranked race makes the loss 25 % bigger; one race never moves more than 90
    if coalesce(leave, false) and d < 0 then d := d * 1.25; end if;
    d := greatest(-90, least(90, d));
    return round(d::numeric, 4);
end $$;

-- A ranked game as JSON for the client.
create or replace function public.rb_kart_ranked_json(g public.rb_kart_ranked)
returns jsonb language sql immutable set search_path to ''
as $$ select jsonb_build_object('gid', g.id, 'track', g.track, 'laps', g.laps, 'slow', g.slow_elo, 'fast', g.fast_elo,
    'placement', g.placement, 'wc_ms', g.wc_ms, 'state', g.state, 'started', g.started_at, 'place', g.place,
    'delta', g.delta, 'mmr_after', g.mmr_after) $$;

-- Ends a ranked game: updates the rank and the game. Only the server calls this (revoked from the app below).
create or replace function public.rb_kart_ranked_apply(
    g public.rb_kart_ranked, p_my_ms integer, p_slow_ms integer, p_fast_ms integer,
    p_place integer, p_leave boolean, p_state text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare r public.rb_kart_rank%rowtype; d numeric; newm numeric; floor_ numeric; cp integer; pl_count integer;
begin
    insert into public.rb_kart_rank (player) values (g.owner) on conflict do nothing;
    select * into r from public.rb_kart_rank where player = g.owner for update;
    d := public.rb_kart_ranked_delta(r.mmr, p_place, p_my_ms, p_slow_ms, p_fast_ms, g.slow_elo, g.fast_elo,
                                     g.wc_ms, g.placement > 0, r.streak, p_leave);
    -- checkpoints: you cannot fall below 500 once you reached it, or below 1150 once you reached that
    floor_ := case when r.checkpoint >= 1150 then 1150 when r.checkpoint >= 500 then 500 else 0 end;
    newm := greatest(r.mmr + d, floor_, 0);
    cp := greatest(r.checkpoint, case when newm >= 1150 then 1150 when newm >= 500 then 500 else 0 end);
    pl_count := least(3, r.placements + (case when g.placement > 0 then 1 else 0 end));
    update public.rb_kart_rank set
        mmr = newm, best = greatest(best, newm), checkpoint = cp,
        wins = wins + (case when p_place = 1 then 1 else 0 end),
        losses = losses + (case when p_place = 3 then 1 else 0 end),
        games = games + 1,
        placements = pl_count,
        streak = case when p_place = 1 then greatest(r.streak, 0) + 1
                      when p_place = 3 then least(r.streak, 0) - 1
                      else 0 end,
        updated_at = now()
     where player = g.owner;
    update public.rb_kart_ranked set
        state = p_state, my_ms = p_my_ms, slow_ms = p_slow_ms, fast_ms = p_fast_ms, place = p_place,
        mmr_before = r.mmr, delta = round(newm - r.mmr, 4), mmr_after = newm, done_at = now()
     where id = g.id;
    return jsonb_build_object('gid', g.id, 'state', p_state, 'place', p_place, 'track', g.track,
        'placement', g.placement, 'my_ms', p_my_ms, 'slow_ms', p_slow_ms, 'fast_ms', p_fast_ms,
        'mmr_before', r.mmr, 'delta', round(newm - r.mmr, 4), 'mmr', newm, 'checkpoint', cp,
        'placements', pl_count);
end $$;

-- Start a ranked race: one random track, two bots from your MMR. Ends any old unfinished game as a loss first.
create or replace function public.rb_kart_ranked_start()
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_kart_rank%rowtype; g public.rb_kart_ranked%rowtype;
    bots integer[]; trk integer; pl integer; wc integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('kart');
    perform public.rb_rate(me, 'kart_ranked', 12);
    perform public.rb_lock_me();
    if public.rb_kart_busy(me) then raise exception 'rb_one_lobby'; end if;
    for g in select * from public.rb_kart_ranked where owner = me and state = 'open' for update loop
        if g.started_at < now() - interval '12 minutes' then
            perform public.rb_kart_ranked_apply(g, null, public.rb_kart_ref_ms(g.track, g.slow_elo),
                                                public.rb_kart_ref_ms(g.track, g.fast_elo), 3, true, 'expired');
        else
            raise exception 'rb_ranked_open';
        end if;
    end loop;
    insert into public.rb_kart_rank (player) values (me) on conflict do nothing;
    select * into r from public.rb_kart_rank where player = me for update;
    trk := floor(random() * 3)::integer;
    bots := public.rb_kart_pick_bots(r.mmr);
    pl := case when r.placements < 3 then r.placements + 1 else 0 end;
    wc := public.rb_kart_ref_ms(trk, 3000);
    if wc is null then raise exception 'rb_bad_choice'; end if;
    insert into public.rb_kart_ranked (owner, track, laps, slow_elo, fast_elo, placement, wc_ms)
         values (me, trk, 3, bots[1], bots[2], pl, wc)
      returning * into g;
    return public.rb_kart_ranked_json(g) || jsonb_build_object('mmr', r.mmr, 'placements', r.placements);
end $$;

-- Finish a ranked race. my_ms: your race time, my_laps: your 3 lap times, bot_ms: [slow bot, fast bot] race times.
-- The server works out the places from the times. Calling it twice with the same req gives the same answer.
create or replace function public.rb_kart_ranked_finish(gid uuid, my_ms integer, my_laps integer[], bot_ms integer[], req text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); g public.rb_kart_ranked%rowtype; prev jsonb; res jsonb;
    ref_slow integer; ref_fast integer; s_ms integer; f_ms integer; pl integer; lap integer; s_dnf boolean; f_dnf boolean;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    prev := public.rb_done(me, req);
    if prev is not null then return prev; end if;
    perform public.rb_rate(me, 'kart_ranked', 12);
    perform public.rb_need_feature('kart');
    perform public.rb_lock_me();
    select * into g from public.rb_kart_ranked where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if g.state <> 'open' then raise exception 'rb_ranked_closed'; end if;
    -- the bots: each time must be plausible for its level on this track. A null time is a bot that never finished
    -- (wrecked): it counts behind you, and its time is taken as the slowest plausible one.
    if bot_ms is null or cardinality(bot_ms) <> 2 then raise exception 'rb_bad_time'; end if;
    ref_slow := public.rb_kart_ref_ms(g.track, g.slow_elo);
    ref_fast := public.rb_kart_ref_ms(g.track, g.fast_elo);
    s_dnf := bot_ms[1] is null; f_dnf := bot_ms[2] is null;
    s_ms := coalesce(bot_ms[1], round(ref_slow * 1.40)::integer);
    f_ms := coalesce(bot_ms[2], round(ref_fast * 1.40)::integer);
    if s_ms < round(ref_slow * 0.85) or s_ms > round(ref_slow * 1.40)
       or f_ms < round(ref_fast * 0.85) or f_ms > round(ref_fast * 1.40) then
        raise exception 'rb_bad_time';
    end if;
    -- you: no finish, or a plausible time (3 laps, the laps add up, not faster than 85 % of the World Champion,
    -- and not before the race could have been driven since the game started)
    if my_ms is null then
        pl := 3;
    else
        if my_laps is null or cardinality(my_laps) <> 3 then raise exception 'rb_bad_time'; end if;
        if my_ms > 600000 or my_ms < round(g.wc_ms * 0.85) then raise exception 'rb_glitch'; end if;
        if abs((my_laps[1] + my_laps[2] + my_laps[3]) - my_ms) > 2 then raise exception 'rb_bad_time'; end if;
        foreach lap in array my_laps loop
            if lap < 10000 or lap > 120000 then raise exception 'rb_bad_time'; end if;
        end loop;
        if extract(epoch from (now() - g.started_at)) * 1000 < my_ms - 1000 then raise exception 'rb_glitch'; end if;
        pl := 1 + (case when not s_dnf and s_ms < my_ms then 1 else 0 end)
                + (case when not f_dnf and f_ms < my_ms then 1 else 0 end);
    end if;
    res := public.rb_kart_ranked_apply(g, my_ms, s_ms, f_ms, pl, false, 'done');
    return public.rb_remember(me, req, res);
end $$;

-- Leave a ranked race: an instant loss with the leave penalty. The race never restarts.
create or replace function public.rb_kart_ranked_leave(gid uuid, req text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); g public.rb_kart_ranked%rowtype; prev jsonb; res jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    prev := public.rb_done(me, req);
    if prev is not null then return prev; end if;
    perform public.rb_rate(me, 'kart_ranked', 12);
    select * into g from public.rb_kart_ranked where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if g.state <> 'open' then raise exception 'rb_ranked_closed'; end if;
    res := public.rb_kart_ranked_apply(g, null, public.rb_kart_ref_ms(g.track, g.slow_elo),
                                       public.rb_kart_ref_ms(g.track, g.fast_elo), 3, true, 'left');
    return public.rb_remember(me, req, res);
end $$;

-- Your rank for the app: MMR, checkpoint floor, tier (0 Rookie .. 3 Rubenite), placements, record, and any open game.
create or replace function public.rb_kart_ranked_info()
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_kart_rank%rowtype; g public.rb_kart_ranked%rowtype; openj jsonb := null;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_kart_rank where player = me;
    if not found then
        r.mmr := 0; r.best := 0; r.checkpoint := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.placements := 0; r.games := 0;
    end if;
    select * into g from public.rb_kart_ranked where owner = me and state = 'open' order by started_at desc limit 1;
    if found then openj := public.rb_kart_ranked_json(g); end if;
    return jsonb_build_object(
        'mmr', r.mmr, 'best', r.best, 'checkpoint', r.checkpoint,
        'floor', case when r.checkpoint >= 1150 then 1150 when r.checkpoint >= 500 then 500 else 0 end,
        'tier', case when r.mmr < 500 then 0 when r.mmr < 1150 then 1 when r.mmr < 2000 then 2 else 3 end,
        'placements', r.placements, 'placed', r.placements >= 3,
        'wins', r.wins, 'losses', r.losses, 'games', r.games, 'streak', r.streak, 'open', openj);
end $$;

-- The top placed players by MMR (25).
create or replace function public.rb_kart_ranked_top()
returns jsonb language sql stable security definer set search_path to ''
as $$
  select coalesce(jsonb_agg(to_jsonb(x) order by x.mmr desc), '[]'::jsonb) from (
    select p.username as name, r.mmr, r.wins, r.losses
      from public.rb_kart_rank r join public.profiles p on p.id = r.player
     where r.placements >= 3 and not p.banned
     order by r.mmr desc limit 25) x
$$;

-- Your last 60 finished ranked races, oldest first (the rating graph reads t, before, delta and won).
create or replace function public.rb_kart_ranked_history()
returns jsonb language sql stable security definer set search_path to ''
as $$
  select coalesce(jsonb_agg(to_jsonb(x) order by x.t), '[]'::jsonb) from (
    select extract(epoch from g.done_at)::bigint as t, g.state, g.place, g.track, g.placement, g.my_ms,
           g.mmr_before as before, g.delta, g.mmr_after as after, g.place = 1 as won,
           g.slow_elo as slow, g.fast_elo as fast
      from public.rb_kart_ranked g
     where g.owner = auth.uid() and g.state <> 'open' and g.done_at is not null
     order by g.done_at desc limit 60) x
$$;

-- Only the server may end a game: the helpers are not callable from the app.
revoke execute on function public.rb_kart_ranked_apply(public.rb_kart_ranked, integer, integer, integer, integer, boolean, text)
    from public, anon, authenticated;
revoke execute on function public.rb_kart_ranked_json(public.rb_kart_ranked) from public, anon, authenticated;
