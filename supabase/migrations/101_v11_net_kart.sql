-- Rubenium 11.0: smoother online games and the World Champion kart bot. Undo: 101_down.sql.
-- 1. Karting and Hoops online: the app now has two messages on their way at once, so an older one can arrive after a
--    newer one. The server keeps only the newest (karting by its race time, hoops by its send number "q"; an app
--    without "q" is stored as before).
-- 2. Karting: every race is 3 laps; the bot levels are the real ones only, plus the World Champion (5000). Apps from
--    before 11.0 may still send any level from 100 to 2500 (kept working until they update).
-- 3. The bots' fastest allowed time goes from 80% to 70% of the circuit's calibrated lap (the World Champion is
--    faster than the old floor); beating the World Champion pays 5 000 (still inside the daily cap).
begin;

create or replace function public.rb_kart_ping(rid uuid, snaps jsonb)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype; my integer; e jsonb; seat_ integer; t_ real; now_t real;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_kart_rooms where id = rid;
    select seat into my from public.rb_kart_seats where room = rid and owner = me and not gone;
    if not found or my is null then raise exception 'rb_duel_gone'; end if;
    if r.state = 'live' and jsonb_typeof(snaps) = 'array' and jsonb_array_length(snaps) <= 2 and length(snaps::text) < 2000 then
        now_t := extract(epoch from (now() - r.go_at));
        for e in select * from jsonb_array_elements(snaps) loop
            seat_ := (e ->> 0)::int;
            t_ := least((e ->> 1)::real, now_t + 1.0);
            if seat_ = my or (seat_ = 3 and r.bot and r.bot_driver = me) then
                insert into public.rb_kart_live (room, seat, snap, t, at) values (rid, seat_, e, t_, now())
                    on conflict (room, seat) do update set snap = excluded.snap, t = excluded.t, at = excluded.at
                    where excluded.t >= public.rb_kart_live.t or public.rb_kart_live.at < now() - interval '3 seconds';
            end if;
        end loop;
    end if;
    return jsonb_build_object('state', r.state, 'now', round(extract(epoch from (now() - r.go_at))::numeric, 3),
        'bot_here', r.bot and r.bot_driver = me,
        'gone', coalesce((select jsonb_agg(seat) from public.rb_kart_seats where room = rid and gone), '[]'::jsonb),
        'karts', coalesce((select jsonb_agg(l.snap) from public.rb_kart_live l where l.room = rid and l.seat <> my
                              and not (l.seat = 3 and r.bot_driver = me)), '[]'::jsonb));
end $function$;

create or replace function public.rb_hoops_ping(rid uuid, data jsonb)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare me uuid := auth.uid(); r public.rb_hoops_rooms%rowtype; side_ integer; o public.rb_hoops_live%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_hoops_rooms where id = rid;
    if not found or me not in (r.host, coalesce(r.guest, r.host)) then raise exception 'rb_duel_gone'; end if;
    side_ := case when me = r.host then 0 else 1 end;
    -- the host keeps sending for a few seconds after the final whistle, so the guest sees the end too
    if (r.state = 'live' or (r.state = 'done' and r.why = 'over' and r.done_at > now() - interval '20 seconds'))
       and data is not null and length(data::text) < 16000 then
        insert into public.rb_hoops_live (room, side, data, at) values (rid, side_, data, now())
            on conflict (room, side) do update set data = excluded.data, at = excluded.at
            where jsonb_typeof(excluded.data -> 'q') is distinct from 'number'
               or jsonb_typeof(public.rb_hoops_live.data -> 'q') is distinct from 'number'
               or (excluded.data ->> 'q')::bigint > (public.rb_hoops_live.data ->> 'q')::bigint
               or public.rb_hoops_live.at < now() - interval '3 seconds';
    end if;
    select * into o from public.rb_hoops_live where room = rid and side = 1 - side_;
    return jsonb_build_object('state', r.state, 'why', r.why, 'other', o.data,
                              'age', case when o.at is not null then extract(epoch from (now() - o.at)) end,
                              'go_in', case when r.go_at is not null then extract(epoch from (r.go_at - now())) end);
end $function$;

create or replace function public.rb_kart_create(size integer, track integer, laps integer, bot_elo integer, bot boolean, collide boolean, boost boolean, damage boolean)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare p public.profiles%rowtype; rid uuid; old record;
begin
    perform public.rb_rate(auth.uid(), 'duel', 10);
    perform public.rb_need_feature('kart');
    p := public.rb_lock_me();
    for old in select s.room from public.rb_kart_seats s where s.owner = p.id loop perform public.rb_kart_tick(old.room); end loop;
    if public.rb_kart_busy(p.id) then raise exception 'rb_one_lobby'; end if;
    if size is null or size not between 1 and 3 or track is null or track not between 0 and 2
       or bot_elo is null or not (bot_elo between 100 and 2500 or bot_elo = 5000) then raise exception 'rb_bad_choice'; end if;
    laps := 3;                                                     -- 11.0: every race is 3 laps
    bot := coalesce(bot, true) or size > 1;                       -- with other players there is always exactly one bot
    insert into public.rb_kart_rooms (host, size, track, laps, bot_elo, bot, collide, boost, damage)
         values (p.id, size, track, laps, bot_elo, bot, coalesce(collide, true), coalesce(boost, true), coalesce(damage, true))
      returning id into rid;
    insert into public.rb_kart_seats (room, owner, seat) values (rid, p.id, 0);
    if size = 1 then perform public.rb_kart_go(rid); end if;     -- alone: straight to the lights
    return public.rb_kart_json(rid, p.id);
end $function$;

create or replace function public.rb_kart_finish(rid uuid, ms integer, laps integer[], best integer, blowups integer, hits integer, turbos integer, prog real, is_bot boolean)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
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
        -- 11.0: the World Champion is faster still (70%)
        least_ms := floor((public.rb_kart_cal(r.track) ->> 'min')::float8 * r.laps * 1000
                          * case when coalesce(is_bot, false) then 0.70 else 0.94 end)::int;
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
end $function$;

create or replace function public.rb_kart_settle(rid uuid)
 returns void
 language plpgsql
 security definer
 set search_path to ''
as $function$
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
              + case when beat_bot then (case when r.bot_elo >= 5000 then 5000
                                              else floor(20 + 1480 * power(least(r.bot_elo, 2500) / 2500.0, 3))::int end)
                     else 0 end
              + case when s.place = 1 and n_h + (case when r.bot then 1 else 0 end) > 1 then 40 else 0 end
              + case when coalesce(s.blowups, 0) = 0 then 20 else 0 end;
        pr := floor(pr * least(1.0, r.laps / 3.0))::int;                       -- shorter races pay less
        cap := public.rb_kart_cap(s.owner);                                     -- 9.2.1: by tier, null = no cap
        if cap is not null then
            pr := greatest(0, least(pr::bigint, cap - public.rb_kart_paid_today(s.owner)))::int;
        end if;
        xp_ := 20 + 10 * beat_h + case when beat_bot then (case when r.bot_elo >= 5000 then 100 else 10 end) else 0 end;
        if pr > 0 then perform public.rb_pay(s.owner, pr, 0, 'kart', rid::text); end if;
        perform public.rb_xp_add(s.owner, xp_, 'kart', rid::text);
        update public.rb_kart_seats set paid = pr, xp = xp_ where room = rid and owner = s.owner;
    end loop;
    update public.rb_kart_rooms set state = 'done', done_at = now(), why = coalesce(why, 'finished') where id = rid;
    delete from public.rb_kart_live where room = rid;
end $function$;

commit;
