-- Rubenium 11.4: Karting lobbies of up to 4 karts, players and bots together (2 players + 2 bots, 1 player + 3 bots, 4 players...).
-- Needs 108 (the World Champion bot's level check). Old apps keep working: they send one bot and 1 to 3 players.
-- Seats 0-3 are players, the first bot is seat 3, the next bots are seats 4 and 5 (driven by the host's PC, like the first).
begin;

alter table public.rb_kart_rooms drop constraint if exists rb_kart_rooms_size_check;
alter table public.rb_kart_rooms add constraint rb_kart_rooms_size_check check (size between 1 and 4);
alter table public.rb_kart_seats drop constraint if exists rb_kart_seats_seat_check;
alter table public.rb_kart_seats add constraint rb_kart_seats_seat_check check (seat between 0 and 3);
alter table public.rb_kart_rooms add column if not exists bot_elos integer[] not null default '{}';
alter table public.rb_kart_rooms add column if not exists extra jsonb not null default '[]'::jsonb;   -- bots 2 and 3: {slot, ms, laps, prog, score, place}

-- ---------------------------------------------------------------- create
drop function if exists public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean);
create or replace function public.rb_kart_create(size integer, track integer, laps integer, bot_elo integer, bot boolean,
                                                 collide boolean, boost boolean, damage boolean, bot_elos integer[] default null)
 returns jsonb language plpgsql security definer set search_path to '' as $function$
declare p public.profiles%rowtype; rid uuid; old record; arr integer[]; e integer; ex jsonb := '[]'::jsonb; n integer;
begin
    perform public.rb_rate(auth.uid(), 'duel', 10);
    perform public.rb_need_feature('kart');
    p := public.rb_lock_me();
    for old in select s.room from public.rb_kart_seats s where s.owner = p.id loop perform public.rb_kart_tick(old.room); end loop;
    if public.rb_kart_busy(p.id) then raise exception 'rb_one_lobby'; end if;
    if size is null or size not between 1 and 4 or track is null or track not between 0 and 2
       or bot_elo is null or not (bot_elo between 100 and 2500 or bot_elo = 5000) then raise exception 'rb_bad_choice'; end if;
    laps := 3;
    if bot_elos is null then                                      -- an app from before 11.4: one bot, up to 3 players
        if size > 3 then raise exception 'rb_bad_choice'; end if;
        arr := case when coalesce(bot, true) or size > 1 then array[bot_elo] else '{}'::integer[] end;
    else
        arr := bot_elos;
        n := coalesce(cardinality(arr), 0);
        if n > 3 or size + n > 4 then raise exception 'rb_bad_choice'; end if;
        foreach e in array arr loop
            if e is null or not (e between 100 and 2500 or e = 5000) then raise exception 'rb_bad_choice'; end if;
        end loop;
    end if;
    n := coalesce(cardinality(arr), 0);
    for e in 2..n loop ex := ex || jsonb_build_object('slot', null, 'ms', null); end loop;
    insert into public.rb_kart_rooms (host, size, track, laps, bot_elo, bot, collide, boost, damage, bot_elos, extra)
         values (p.id, size, track, laps, coalesce(arr[1], bot_elo), n > 0, coalesce(collide, true), coalesce(boost, true),
                 coalesce(damage, true), coalesce(arr, '{}'), ex)
      returning id into rid;
    insert into public.rb_kart_seats (room, owner, seat) values (rid, p.id, 0);
    if size = 1 then perform public.rb_kart_go(rid); end if;
    return public.rb_kart_json(rid, p.id);
end $function$;
revoke all on function public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean, integer[]) from public, anon;
grant execute on function public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean, integer[]) to authenticated;

-- ---------------------------------------------------------------- join: 4 seats
create or replace function public.rb_kart_join(rid uuid) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare p public.profiles%rowtype; r public.rb_kart_rooms%rowtype; n integer; seat_ integer;
begin
    perform public.rb_rate(auth.uid(), 'duel', 10);
    perform public.rb_need_feature('kart');
    p := public.rb_lock_me();
    perform public.rb_kart_tick(rid);
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found or r.state <> 'open' then raise exception 'rb_duel_gone'; end if;
    if exists (select 1 from public.rb_kart_seats where room = rid and owner = p.id) then raise exception 'rb_thats_you'; end if;
    if public.rb_kart_busy(p.id) then raise exception 'rb_one_lobby'; end if;
    select count(*) into n from public.rb_kart_seats where room = rid;
    if n >= r.size then raise exception 'rb_duel_gone'; end if;
    select min(k) into seat_ from generate_series(0, 3) k where not exists (select 1 from public.rb_kart_seats s where s.room = rid and s.seat = k);
    insert into public.rb_kart_seats (room, owner, seat) values (rid, p.id, seat_);
    perform public.rb_notice(r.host, 'kart_yes', jsonb_build_object('from', p.username, 'id', rid));
    if n + 1 >= r.size then perform public.rb_kart_go(rid); end if;
    return public.rb_kart_json(rid, p.id);
end $$;

-- ---------------------------------------------------------------- go: a grid slot for every kart
create or replace function public.rb_kart_go(rid uuid) returns void
language plpgsql security definer set search_path to '' as $$
declare r public.rb_kart_rooms%rowtype; s record; best integer; free_ integer[]; k integer := 0; nb integer; ex jsonb := '[]'::jsonb; j integer;
begin
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found or r.state <> 'open' then return; end if;
    best := (public.rb_kart_cal(r.track) ->> 'slot')::int;
    nb := coalesce(cardinality(r.bot_elos), case when r.bot then 1 else 0 end);
    free_ := array(select g from generate_series(0, 3) g where not (nb > 0 and g = best) order by abs(g - best), g);
    for s in select owner from public.rb_kart_seats where room = rid order by seat loop
        k := k + 1;
        update public.rb_kart_seats set slot = free_[k] where room = rid and owner = s.owner;
    end loop;
    for j in 2..nb loop                                           -- bots 2 and 3 take the slots after the players
        k := k + 1;
        ex := ex || (coalesce(r.extra -> (j - 2), '{}'::jsonb) || jsonb_build_object('slot', free_[k]));
    end loop;
    update public.rb_kart_rooms set state = 'live', live_at = now(), go_at = now() + interval '12.5 seconds', extra = ex,
           bot_slot = case when nb > 0 then best end, bot_driver = case when nb > 0 then r.host end where id = rid;
end $$;
revoke all on function public.rb_kart_go(uuid) from public, anon, authenticated;

-- ---------------------------------------------------------------- the live race: up to 4 snapshots, bot seats 3, 4, 5
create or replace function public.rb_kart_ping(rid uuid, snaps jsonb)
 returns jsonb language plpgsql security definer set search_path to '' as $function$
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype; my integer; e jsonb; seat_ integer; t_ real; now_t real; nb integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_kart_rooms where id = rid;
    select seat into my from public.rb_kart_seats where room = rid and owner = me and not gone;
    if not found or my is null then raise exception 'rb_duel_gone'; end if;
    nb := coalesce(cardinality(r.bot_elos), case when r.bot then 1 else 0 end);
    if r.state = 'live' and jsonb_typeof(snaps) = 'array' and jsonb_array_length(snaps) <= 4 and length(snaps::text) < 4000 then
        now_t := extract(epoch from (now() - r.go_at));
        for e in select * from jsonb_array_elements(snaps) loop
            seat_ := (e ->> 0)::int;
            t_ := least((e ->> 1)::real, now_t + 1.0);
            if seat_ = my or (nb > 0 and r.bot_driver = me and seat_ between 3 and 2 + nb) then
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
                              and not (l.seat >= 3 and r.bot and r.bot_driver = me)), '[]'::jsonb));
end $function$;

-- ---------------------------------------------------------------- finish: bot_idx says which bot (0 = the first)
drop function if exists public.rb_kart_finish(uuid, integer, integer[], integer, integer, integer, integer, real, boolean);
create or replace function public.rb_kart_finish(rid uuid, ms integer, laps integer[], best integer, blowups integer, hits integer, turbos integer, prog real, is_bot boolean, bot_idx integer default 0)
 returns jsonb language plpgsql security definer set search_path to '' as $function$
#variable_conflict use_column
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype; s public.rb_kart_seats%rowtype; least_ms integer; i integer := coalesce(bot_idx, 0);
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found then raise exception 'rb_duel_gone'; end if;
    select * into s from public.rb_kart_seats where room = rid and owner = me;
    if not found then raise exception 'rb_duel_gone'; end if;
    if r.state = 'live' then
        least_ms := floor((public.rb_kart_cal(r.track) ->> 'min')::float8 * r.laps * 1000
                          * case when coalesce(is_bot, false) then 0.70 else 0.94 end)::int;
        if ms is not null then
            if ms < least_ms or coalesce(cardinality(rb_kart_finish.laps), 0) <> r.laps
               or abs((select sum(v) from unnest(rb_kart_finish.laps) v) - ms) > 50
               or extract(epoch from (now() - r.go_at)) * 1000 < ms - 2500 then raise exception 'rb_too_fast'; end if;
        end if;
        if coalesce(is_bot, false) then
            if r.bot and r.bot_driver = me then
                if i = 0 and r.bot_ms is null then
                    update public.rb_kart_rooms set bot_ms = ms, bot_laps = rb_kart_finish.laps, bot_prog = rb_kart_finish.prog,
                           bot_score = case when ms is not null then public.rb_kart_score(r.track, r.laps, ms) end where id = rid;
                elsif i between 1 and 2 and jsonb_array_length(r.extra) >= i and (r.extra -> (i - 1) ->> 'ms') is null then
                    update public.rb_kart_rooms set extra = jsonb_set(r.extra, array[(i - 1)::text],
                        (r.extra -> (i - 1)) || jsonb_build_object('ms', ms, 'laps', to_jsonb(rb_kart_finish.laps), 'prog', rb_kart_finish.prog,
                            'score', case when ms is not null then public.rb_kart_score(r.track, r.laps, ms) end)) where id = rid;
                end if;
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
revoke all on function public.rb_kart_finish(uuid, integer, integer[], integer, integer, integer, integer, real, boolean, integer) from public, anon;
grant execute on function public.rb_kart_finish(uuid, integer, integer[], integer, integer, integer, integer, real, boolean, integer) to authenticated;

-- ---------------------------------------------------------------- tick: wait for every bot too
create or replace function public.rb_kart_tick(rid uuid) returns void
language plpgsql security definer set search_path to '' as $$
declare r public.rb_kart_rooms%rowtype; drv uuid; lim interval; bots_open boolean;
begin
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found then return; end if;
    lim := make_interval(mins => coalesce(public.rb_cfg('kart_race_min'), 9)::int);
    bots_open := r.bot and (r.bot_ms is null or exists (select 1 from jsonb_array_elements(r.extra) x where (x ->> 'ms') is null));
    if r.state = 'open' and now() - r.at > make_interval(mins => coalesce(public.rb_cfg('lobby_min'), 5)::int) then
        update public.rb_kart_rooms set state = 'cancelled', why = 'expired', done_at = now() where id = rid;
    elsif r.state = 'live' then
        update public.rb_kart_seats s set gone = true, done_at = now()
         where s.room = rid and not s.gone and s.finish_ms is null and now() > r.go_at + interval '15 seconds'
           and not exists (select 1 from public.rb_kart_live l where l.room = rid and l.seat = s.seat and l.at > now() - interval '20 seconds');
        if r.bot and bots_open and now() > r.go_at - interval '4 seconds'
           and not exists (select 1 from public.rb_kart_seats s join public.rb_kart_live l on l.room = rid and l.seat = s.seat
                            where s.room = rid and s.owner = r.bot_driver and not s.gone and l.at > now() - interval '4 seconds') then
            select s.owner into drv from public.rb_kart_seats s join public.rb_kart_live l on l.room = rid and l.seat = s.seat
             where s.room = rid and not s.gone and l.at > now() - interval '4 seconds' order by s.seat limit 1;
            if drv is not null and drv is distinct from r.bot_driver then
                update public.rb_kart_rooms set bot_driver = drv where id = rid;
            end if;
        end if;
        if now() - r.go_at > lim then
            perform public.rb_kart_settle(rid);
        elsif not exists (select 1 from public.rb_kart_seats where room = rid and not gone and finish_ms is null) then
            if not bots_open
               or not exists (select 1 from public.rb_kart_seats where room = rid and not gone)
               or now() - coalesce((select max(done_at) from public.rb_kart_seats where room = rid), now()) > interval '30 seconds' then
                perform public.rb_kart_settle(rid);
            end if;
        end if;
    end if;
end $$;
revoke all on function public.rb_kart_tick(uuid) from public, anon, authenticated;

-- ---------------------------------------------------------------- settle: every kart is placed, every bot beaten is paid by its level
create or replace function public.rb_kart_settle(rid uuid)
 returns void language plpgsql security definer set search_path to '' as $function$
declare r public.rb_kart_rooms%rowtype; s record; n_h integer; n_b integer; k integer; pr integer; xp_ integer; cap bigint;
        beat_h integer; beat_bots integer; bonus integer; bonus_xp integer; b integer; elo integer; ex jsonb; pl integer; nk integer;
begin
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found or r.state <> 'live' then return; end if;
    update public.rb_kart_seats ks set prog = coalesce(ks.prog, (select (l.snap ->> 11)::real from public.rb_kart_live l where l.room = rid and l.seat = ks.seat))
     where ks.room = rid and ks.finish_ms is null;
    n_b := case when r.bot then greatest(1, coalesce(cardinality(r.bot_elos), 1)) else 0 end;
    ex := r.extra;
    if n_b >= 1 and r.bot_ms is null then
        r.bot_prog := (select (l.snap ->> 11)::real from public.rb_kart_live l where l.room = rid and l.seat = 3);
        update public.rb_kart_rooms set bot_prog = r.bot_prog where id = rid;
    end if;
    for b in 2..n_b loop
        if (ex -> (b - 2) ->> 'ms') is null then
            ex := jsonb_set(ex, array[(b - 2)::text], (ex -> (b - 2)) || jsonb_build_object('prog',
                  (select (l.snap ->> 11)::real from public.rb_kart_live l where l.room = rid and l.seat = 2 + b)));
        end if;
    end loop;
    -- places: finished karts by time (bots too), then the rest by how far round they got. kind: 0 player, 1 bot 1, 2 bot 2, 3 bot 3
    k := 0;
    for s in with all_ as (
                select ks.owner, 0 kind, ks.finish_ms::float8 ms, coalesce(ks.prog, 0) prog, ks.gone from public.rb_kart_seats ks where ks.room = rid
                union all
                select null::uuid, 1, r.bot_ms::float8, coalesce(r.bot_prog, 0), false where n_b >= 1
                union all
                select null::uuid, 2, (ex -> 0 ->> 'ms')::float8, coalesce((ex -> 0 ->> 'prog')::real, 0), false where n_b >= 2
                union all
                select null::uuid, 3, (ex -> 1 ->> 'ms')::float8, coalesce((ex -> 1 ->> 'prog')::real, 0), false where n_b >= 3)
             select * from all_ order by (ms is null), ms, gone, prog desc loop
        k := k + 1;
        if s.owner is not null then
            update public.rb_kart_seats set place = k where room = rid and owner = s.owner;
        elsif s.kind = 1 then
            update public.rb_kart_rooms set bot_place = k where id = rid;
        else
            ex := jsonb_set(ex, array[(s.kind - 2)::text], (ex -> (s.kind - 2)) || jsonb_build_object('place', k));
        end if;
    end loop;
    update public.rb_kart_rooms set extra = ex where id = rid;
    select bot_place into r.bot_place from public.rb_kart_rooms where id = rid;
    select count(*) into n_h from public.rb_kart_seats where room = rid;
    nk := n_h + n_b;
    for s in select * from public.rb_kart_seats where room = rid order by seat loop
        if s.finish_ms is null or s.gone then continue; end if;
        beat_h := (select count(*) from public.rb_kart_seats o where o.room = rid and o.owner <> s.owner and o.place > s.place);
        bonus := 0; bonus_xp := 0; beat_bots := 0;
        for b in 1..n_b loop                                     -- every bot you finished ahead of pays by its level
            pl := case when b = 1 then r.bot_place else (ex -> (b - 2) ->> 'place')::int end;
            elo := coalesce(r.bot_elos[b], r.bot_elo);
            if pl is not null and pl > s.place then
                beat_bots := beat_bots + 1;
                bonus := bonus + case when elo >= 5000 then 5000 else floor(20 + 1480 * power(least(elo, 2500) / 2500.0, 3))::int end;
                bonus_xp := bonus_xp + case when elo >= 5000 then 100 else 10 end;
            end if;
        end loop;
        pr := 20 + floor(coalesce(s.score, 0) * 0.8)::int + 40 * beat_h + bonus
              + case when s.place = 1 and nk > 1 then 40 else 0 end
              + case when coalesce(s.blowups, 0) = 0 then 20 else 0 end;
        pr := floor(pr * least(1.0, r.laps / 3.0))::int;
        cap := public.rb_kart_cap(s.owner);
        if cap is not null then
            pr := greatest(0, least(pr::bigint, cap - public.rb_kart_paid_today(s.owner)))::int;
        end if;
        xp_ := 20 + 10 * beat_h + bonus_xp;
        if pr > 0 then perform public.rb_pay(s.owner, pr, 0, 'kart', rid::text); end if;
        perform public.rb_xp_add(s.owner, xp_, 'kart', rid::text);
        update public.rb_kart_seats set paid = pr, xp = xp_ where room = rid and owner = s.owner;
    end loop;
    update public.rb_kart_rooms set state = 'done', done_at = now(), why = coalesce(why, 'finished') where id = rid;
    delete from public.rb_kart_live where room = rid;
end $function$;
revoke all on function public.rb_kart_settle(uuid) from public, anon, authenticated;

-- ---------------------------------------------------------------- what the app reads: the bots' levels, slots and results
create or replace function public.rb_kart_json(rid uuid, me uuid) returns jsonb
language sql stable security definer set search_path to '' as $$
    select jsonb_build_object('id', r.id, 'state', r.state, 'size', r.size, 'track', r.track, 'laps', r.laps,
        'bot', r.bot, 'bot_elo', r.bot_elo, 'bot_elos', to_jsonb(r.bot_elos), 'extra_bots', r.extra,
        'collide', r.collide, 'boost', r.boost, 'damage', r.damage, 'seed', r.seed,
        'why', r.why, 'host', (select username from public.profiles where id = r.host), 'mine', r.host = me,
        'bot_here', r.bot_driver = me, 'bot_slot', r.bot_slot, 'bot_ms', r.bot_ms, 'bot_laps', to_jsonb(r.bot_laps),
        'bot_score', r.bot_score, 'bot_place', r.bot_place,
        'go_in', case when r.go_at is not null then round(extract(epoch from (r.go_at - now()))::numeric, 3) end,
        'players', coalesce((select jsonb_agg(jsonb_build_object('name', p.username, 'seat', s.seat, 'slot', s.slot,
                        'me', s.owner = me, 'ms', s.finish_ms, 'laps', to_jsonb(s.laps), 'best', s.best_ms,
                        'blowups', s.blowups, 'hits', s.hits, 'turbos', s.turbos, 'score', s.score, 'place', s.place,
                        'paid', s.paid, 'xp', s.xp, 'gone', s.gone) order by s.seat)
                   from public.rb_kart_seats s join public.profiles p on p.id = s.owner where s.room = r.id), '[]'::jsonb))
      from public.rb_kart_rooms r where r.id = rid $$;
revoke all on function public.rb_kart_json(uuid, uuid) from public, anon, authenticated;

commit;
