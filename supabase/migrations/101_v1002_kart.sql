-- Rubenium 10.0.2: Karting. Safe to run twice. Undo: 101_down.sql.
--
-- 1. Every race is 3 laps (rb_kart_create sets it whatever an older app asks), so the bots' times, the scores and the
--    time boards always mean the same thing.
-- 2. The bot's level is one of the real levels: 100, 500, 1000, 1500, 2000, 2500, or the new World Champion at 5000.
--    Any other number (an older app's 1100, say) becomes the nearest level.
-- 3. World Champion (5000): faster than any other bot, so its time floor in rb_kart_finish is 70 % of the circuit's
--    fastest possible lap (the other bots stay at 80 %, players at 94 %). Beating it pays 5 000 (before the tier).
-- 4. Time boards without replays: rb_kart_times reads every counted 3 lap race straight from the races (a race you
--    finished is on the board even if nothing else was sent). rb_kart_ghost_save keeps nothing (older apps still call
--    it), rb_kart_ghost finds nothing, and the stored replays are deleted (table rb_kart_ghosts dropped).
-- 5. rb_kart_ping waits while a finish or a leave settles the race: the two could deadlock, and the server then
--    cancelled one of them (sometimes a player's finish).
begin;

-- ---------------------------------------------------------------- the levels
alter table public.rb_kart_rooms drop constraint if exists rb_kart_rooms_bot_elo_check;
alter table public.rb_kart_rooms add constraint rb_kart_rooms_bot_elo_check
    check (bot_elo between 100 and 2500 or bot_elo = 5000);

create or replace function public.rb_kart_level(elo integer) returns integer
language sql immutable set search_path to '' as $$
    select case when elo is null then null
                when elo >= 5000 then 5000
                else (select l from unnest(array[100, 500, 1000, 1500, 2000, 2500]) l order by abs(l - elo), l limit 1) end $$;

create or replace function public.rb_kart_create(size integer, track integer, laps integer, bot_elo integer, bot boolean,
                                                 collide boolean, boost boolean, damage boolean) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare p public.profiles%rowtype; rid uuid; old record;
begin
    perform public.rb_rate(auth.uid(), 'duel', 10);
    perform public.rb_need_feature('kart');
    p := public.rb_lock_me();
    for old in select s.room from public.rb_kart_seats s where s.owner = p.id loop perform public.rb_kart_tick(old.room); end loop;
    if public.rb_kart_busy(p.id) then raise exception 'rb_one_lobby'; end if;
    if size is null or size not between 1 and 3 or track is null or track not between 0 and 2
       or bot_elo is null or bot_elo < 100 then raise exception 'rb_bad_choice'; end if;
    laps := 3;                                                    -- 10.0.2: always 3 laps
    bot_elo := public.rb_kart_level(bot_elo);                     -- 10.0.2: a real level
    bot := coalesce(bot, true) or size > 1;                       -- with other players there is always exactly one bot
    insert into public.rb_kart_rooms (host, size, track, laps, bot_elo, bot, collide, boost, damage)
         values (p.id, size, track, laps, bot_elo, bot, coalesce(collide, true), coalesce(boost, true), coalesce(damage, true))
      returning id into rid;
    insert into public.rb_kart_seats (room, owner, seat) values (rid, p.id, 0);
    if size = 1 then perform public.rb_kart_go(rid); end if;     -- alone: straight to the lights
    return public.rb_kart_json(rid, p.id);
end $$;

-- ---------------------------------------------------------------- the finish: World Champion's floor
create or replace function public.rb_kart_finish(rid uuid, ms integer, laps integer[], best integer, blowups integer,
                                                 hits integer, turbos integer, prog real, is_bot boolean) returns jsonb
language plpgsql security definer set search_path to '' as $$
#variable_conflict use_column
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype; s public.rb_kart_seats%rowtype; least_ms integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found then raise exception 'rb_duel_gone'; end if;
    select * into s from public.rb_kart_seats where room = rid and owner = me;
    if not found then raise exception 'rb_duel_gone'; end if;
    if r.state = 'live' then
        -- 9.5: Elite and Professional bots are faster than any player (stronger engine, more grip): their floor is lower.
        -- 10.0.2: World Champion lower still
        least_ms := floor((public.rb_kart_cal(r.track) ->> 'min')::float8 * r.laps * 1000
                          * case when not coalesce(is_bot, false) then 0.94 when r.bot_elo >= 5000 then 0.70 else 0.80 end)::int;
        if ms is not null then
            if ms < least_ms or coalesce(cardinality(rb_kart_finish.laps), 0) <> r.laps
               or abs((select sum(v) from unnest(rb_kart_finish.laps) v) - ms) > 50
               or extract(epoch from (now() - r.go_at)) * 1000 < ms - 2500 then raise exception 'rb_too_fast'; end if;
        end if;
        if coalesce(is_bot, false) then
            if r.bot and r.bot_driver = me and r.bot_ms is null then
                update public.rb_kart_rooms set bot_ms = ms, bot_laps = rb_kart_finish.laps, bot_prog = rb_kart_finish.prog,
                       bot_score = case when ms is not null then public.rb_kart_score(r.track, r.laps, ms) end where id = rid;
            end if;
        elsif s.finish_ms is null and not s.gone then
            update public.rb_kart_seats set finish_ms = ms, laps = rb_kart_finish.laps, best_ms = rb_kart_finish.best, blowups = rb_kart_finish.blowups,
                   hits = rb_kart_finish.hits, turbos = rb_kart_finish.turbos, prog = rb_kart_finish.prog,
                   score = case when ms is not null then public.rb_kart_score(r.track, r.laps, ms) end,
                   gone = ms is null, done_at = now()
             where room = rid and owner = me;
        end if;
        perform public.rb_kart_tick(rid);
    end if;
    return public.rb_kart_json(rid, me);
end $$;

-- ---------------------------------------------------------------- the prize: beating World Champion pays 5 000
CREATE OR REPLACE FUNCTION public.rb_kart_settle(rid uuid)
 RETURNS void
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare r public.rb_kart_rooms%rowtype; s record; n_h integer; k integer; pr integer; xp_ integer; cap bigint;
        beat_h integer; beat_bot boolean; bot_t double precision;
begin
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found or r.state <> 'live' then return; end if;
    -- how far round the unfinished karts got (from their last live position)
    update public.rb_kart_seats ks set prog = coalesce(ks.prog, (select (l.snap ->> 11)::real from public.rb_kart_live l where l.room = rid and l.seat = ks.seat))
     where ks.room = rid and ks.finish_ms is null;
    if r.bot and r.bot_ms is null then
        r.bot_prog := (select (l.snap ->> 11)::real from public.rb_kart_live l where l.room = rid and l.seat = 3);
        update public.rb_kart_rooms set bot_prog = r.bot_prog where id = rid;
    end if;
    -- places: finished karts by time (the bot too), then the rest by how far round they got
    bot_t := case when r.bot and r.bot_ms is not null then r.bot_ms else null end;
    k := 0;
    for s in with all_ as (
                select ks.owner, ks.finish_ms::float8 ms, coalesce(ks.prog, 0) prog, ks.gone from public.rb_kart_seats ks where ks.room = rid
                union all
                select null::uuid, bot_t, coalesce(r.bot_prog, 0), false where r.bot)
             select * from all_ order by (ms is null), ms, gone, prog desc loop
        k := k + 1;
        if s.owner is null then
            update public.rb_kart_rooms set bot_place = k where id = rid;
        else
            update public.rb_kart_seats set place = k where room = rid and owner = s.owner;
        end if;
    end loop;
    select count(*) into n_h from public.rb_kart_seats where room = rid;
    select bot_place into r.bot_place from public.rb_kart_rooms where id = rid;
    for s in select * from public.rb_kart_seats where room = rid order by seat loop
        if s.finish_ms is null or s.gone then continue; end if;
        -- the prize: finishing, the score, each player and the bot beaten (the bot by its level), first place, a clean race
        beat_h := (select count(*) from public.rb_kart_seats o where o.room = rid and o.owner <> s.owner and o.place > s.place);
        beat_bot := r.bot and r.bot_place is not null and r.bot_place > s.place;
        pr := 20 + floor(coalesce(s.score, 0) * 0.8)::int + 40 * beat_h
              + case when not beat_bot then 0 when r.bot_elo >= 5000 then 5000
                     else floor(20 + 1480 * power(r.bot_elo / 2500.0, 3))::int end
              + case when s.place = 1 and n_h + (case when r.bot then 1 else 0 end) > 1 then 40 else 0 end
              + case when coalesce(s.blowups, 0) = 0 then 20 else 0 end;
        pr := floor(pr * least(1.0, r.laps / 3.0))::int;                       -- shorter races pay less
        cap := public.rb_kart_cap(s.owner);                                     -- 9.2.1: by tier, null = no cap
        if cap is not null then
            pr := greatest(0, least(pr::bigint, cap - public.rb_kart_paid_today(s.owner)))::int;
        end if;
        xp_ := 20 + 10 * beat_h + case when beat_bot then 10 else 0 end;
        if pr > 0 then perform public.rb_pay(s.owner, pr, 0, 'kart', rid::text); end if;
        perform public.rb_xp_add(s.owner, xp_, 'kart', rid::text);
        update public.rb_kart_seats set paid = pr, xp = xp_ where room = rid and owner = s.owner;
    end loop;
    update public.rb_kart_rooms set state = 'done', done_at = now(), why = coalesce(why, 'finished') where id = rid;
    delete from public.rb_kart_live where room = rid;
end $function$;

-- ---------------------------------------------------------------- the live race: no more deadlock with the finish
create or replace function public.rb_kart_ping(rid uuid, snaps jsonb) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype; my integer; e jsonb; seat_ integer; t_ real; now_t real;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    -- 10.0.2: wait for a finish or a leave on this race (they lock the room, then clear the live karts): without it
    -- the two could lock the same karts in opposite orders and the server cancelled one of them (a lost finish)
    select * into r from public.rb_kart_rooms where id = rid for share;
    select seat into my from public.rb_kart_seats where room = rid and owner = me and not gone;
    if not found or my is null then raise exception 'rb_duel_gone'; end if;
    if r.state = 'live' and jsonb_typeof(snaps) = 'array' and jsonb_array_length(snaps) <= 2 and length(snaps::text) < 2000 then
        now_t := extract(epoch from (now() - r.go_at));
        for e in select * from jsonb_array_elements(snaps) loop
            seat_ := (e ->> 0)::int;
            t_ := least((e ->> 1)::real, now_t + 1.0);
            if seat_ = my or (seat_ = 3 and r.bot and r.bot_driver = me) then
                insert into public.rb_kart_live (room, seat, snap, t, at) values (rid, seat_, e, t_, now())
                    on conflict (room, seat) do update set snap = excluded.snap, t = excluded.t, at = excluded.at;
            end if;
        end loop;
    end if;
    return jsonb_build_object('state', r.state, 'now', round(extract(epoch from (now() - r.go_at))::numeric, 3),
        'bot_here', r.bot and r.bot_driver = me,
        'gone', coalesce((select jsonb_agg(seat) from public.rb_kart_seats where room = rid and gone), '[]'::jsonb),
        'karts', coalesce((select jsonb_agg(l.snap) from public.rb_kart_live l where l.room = rid and l.seat <> my
                              and not (l.seat = 3 and r.bot_driver = me)), '[]'::jsonb));
end $$;

-- ---------------------------------------------------------------- the time boards, straight from the races
create index if not exists rb_kart_seats_times on public.rb_kart_seats (finish_ms) where finish_ms is not null and not gone;

create or replace function public.rb_kart_runs(track_ integer) returns table (id uuid, owner uuid, ms integer, at timestamptz)
language sql stable security definer set search_path to '' as $$
    select r.id, s.owner, s.finish_ms, coalesce(s.done_at, r.done_at, r.at)
      from public.rb_kart_seats s join public.rb_kart_rooms r on r.id = s.room join public.profiles p on p.id = s.owner
     where r.track = track_ and r.laps = 3 and r.state = 'done' and s.finish_ms is not null and not s.gone
       and s.score is not null and coalesce(s.done_at, r.done_at, r.at) >= public.rb_board_from() and not p.banned $$;

-- the top 10 of one circuit (several places per player), and your best
create or replace function public.rb_kart_times(track integer) returns jsonb
language plpgsql stable security definer set search_path to '' as $$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    return jsonb_build_object(
        'track', track,
        'top', coalesce((select jsonb_agg(jsonb_build_object('id', z.id, 'rank', z.rk, 'name', z.username, 'ms', z.ms,
                                                             'me', z.owner = me) order by z.rk)
                           from (select g.id, g.owner, g.ms, p.username, row_number() over (order by g.ms, g.at) rk
                                   from public.rb_kart_runs(rb_kart_times.track) g join public.profiles p on p.id = g.owner
                                  order by g.ms, g.at limit 10) z), '[]'::jsonb),
        'mine', (select jsonb_build_object('id', g.id, 'ms', g.ms,
                                           'rank', (select count(*) + 1 from public.rb_kart_runs(rb_kart_times.track) o
                                                     where o.ms < g.ms or (o.ms = g.ms and o.at < g.at)))
                   from public.rb_kart_runs(rb_kart_times.track) g where g.owner = me
                  order by g.ms, g.at limit 1));
end $$;

-- no more replays: older apps still send one after a race (kept: nothing), or ask for one (none)
create or replace function public.rb_kart_ghost_save(rid uuid, data text) returns jsonb
language plpgsql security definer set search_path to '' as $$
begin
    if auth.uid() is null then raise exception 'rb_not_logged_in'; end if;
    return jsonb_build_object('saved', false);
end $$;

create or replace function public.rb_kart_ghost(gid uuid) returns jsonb
language plpgsql stable security definer set search_path to '' as $$
begin
    if auth.uid() is null then raise exception 'rb_not_logged_in'; end if;
    raise exception 'rb_duel_gone';
end $$;

drop table if exists public.rb_kart_ghosts;

revoke all on function public.rb_kart_level(integer), public.rb_kart_runs(integer) from public, anon, authenticated;
revoke all on function public.rb_kart_ghost_save(uuid, text), public.rb_kart_times(integer), public.rb_kart_ghost(uuid),
              public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean),
              public.rb_kart_finish(uuid, integer, integer[], integer, integer, integer, integer, real, boolean)
    from public, anon;
revoke all on function public.rb_kart_settle(uuid) from public, anon, authenticated;
grant execute on function public.rb_kart_ghost_save(uuid, text), public.rb_kart_times(integer), public.rb_kart_ghost(uuid),
              public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean),
              public.rb_kart_finish(uuid, integer, integer[], integer, integer, integer, integer, real, boolean)
    to authenticated;

commit;
