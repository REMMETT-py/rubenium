-- 15.3.2
-- (1) Admins may finish a ranked game against a BOT faster than real time (the admin speed buttons 2x / 5x / 10x).
--     Players are checked exactly as before. Real-player (pvp) games use rb_rr_pvp_settle, which is not touched.
-- (2) rb_kart_times: one row per player (their best), so the same player is no longer 1st, 2nd and 3rd.

create or replace function public.rb_rr_finish(mid uuid, res jsonb, req text)
 returns jsonb language plpgsql security definer set search_path to ''
as $function$
declare me uuid := auth.uid(); prev jsonb; g public.rb_rr_match%rowtype; ticks integer; w integer; cm integer; co integer;
        out jsonb; secs numeric; n_played integer; mem jsonb; pl jsonb; trade numeric;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    prev := public.rb_done(me, req);
    if prev is not null then return prev; end if;
    perform public.rb_rate(me, 'rr_finish', 10);
    select * into g from public.rb_rr_match where id = mid and p1 = me and p2 is null for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if g.state <> 'open' then raise exception 'rb_ranked_closed'; end if;
    ticks := coalesce((res->>'ticks')::int, 0);
    w := coalesce((res->>'winner')::int, -1);
    cm := coalesce((res->>'c_me')::int, 0);
    co := coalesce((res->>'c_op')::int, 0);
    n_played := coalesce((res->>'played')::int, 0);
    secs := extract(epoch from (now() - g.started_at));
    if ticks < 100 or ticks > 6001 or cm not between 0 and 3 or co not between 0 and 3 or w not in (0, 1, 2) then raise exception 'rb_glitch'; end if;
    if secs < ticks * 0.05 * 0.85 - 5 and not public.rb_is_admin_now() then raise exception 'rb_glitch'; end if;
    if (w = 0 and cm <= co and ticks < 6000) or (w = 1 and co <= cm and ticks < 6000) then raise exception 'rb_glitch'; end if;
    if n_played > ticks / 8 + 4 then raise exception 'rb_glitch'; end if;
    if g.kind = 'practice' then
        update public.rb_rr_match set state = 'done', ended_at = now(), c1 = cm, c2 = co, winner = w,
            log = left(res->>'log', 60000), hash = (res->>'hash')::bigint where id = mid;
        return public.rb_remember(me, req, jsonb_build_object('delta', 0, 'kind', 'practice'));
    end if;
    if jsonb_typeof(res->'botinfo') = 'object' then
        update public.rb_rr_match set bot = coalesce(bot, '{}'::jsonb) || (res->'botinfo') where id = mid;
    end if;
    out := public.rb_rr_close(mid, 1, case w when 0 then 1 when 1 then 0 else 0.5 end, cm, co, left(res->>'log', 60000),
                              (res->>'hash')::bigint, coalesce(res->>'reason', 'done'));
    perform public.rb_rr_quest_add(me, 'play', n_played);
    perform public.rb_rr_quest_add(me, 'spells', coalesce((res->>'spells')::int, 0));
    perform public.rb_rr_quest_add(me, 'surge', case when (res->>'surge')::boolean then 1 else 0 end);
    trade := coalesce((res->>'kills')::numeric, 0) - coalesce((res->>'lost')::numeric, 0);
    if w = 0 and trade >= 10 then perform public.rb_rr_quest_add(me, 'trade', 1); end if;
    mem := coalesce(res->'bot', 'null'::jsonb);
    pl := coalesce(res->'cards', '[]'::jsonb);
    update public.rb_rr_player set
        bot_mem = case when mem = 'null'::jsonb then bot_mem
                       else (select coalesce(jsonb_agg(x order by i), '[]'::jsonb) from (select x, i from jsonb_array_elements(bot_mem || jsonb_build_array(mem)) with ordinality t(x, i)
                              order by i desc limit 10) q) end,
        played = (select coalesce(jsonb_object_agg(k2, v2), '{}'::jsonb) from (
                    select k2, sum(v2)::int v2 from (
                        select key k2, value::int v2 from jsonb_each_text(rb_rr_player.played)
                        union all select x, 1 from jsonb_array_elements_text(pl) x) u group by k2) z)
     where owner = me;
    return public.rb_remember(me, req, out);
end $function$;

create or replace function public.rb_kart_times(track integer) returns jsonb
language plpgsql stable security definer set search_path to ''
as $function$
declare me uuid := auth.uid(); t0 timestamptz := public.rb_board_from();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    return jsonb_build_object(
        'track', track,
        'top', coalesce((select jsonb_agg(jsonb_build_object('id', z.id, 'rank', z.rk, 'name', z.username, 'ms', z.ms,
                                                             'me', z.owner = me) order by z.rk)
                           from (select b.id, b.owner, b.ms, b.username, row_number() over (order by b.ms, b.at) rk
                                   from (select distinct on (g.owner) g.id, g.owner, g.ms, g.at, p.username
                                           from public.rb_kart_ghosts g join public.profiles p on p.id = g.owner
                                          where g.track = rb_kart_times.track and g.at >= t0 and not p.banned
                                          order by g.owner, g.ms, g.at) b
                                  order by b.ms, b.at limit 10) z), '[]'::jsonb),
        'mine', (select jsonb_build_object('id', g.id, 'ms', g.ms,
                                           'rank', (select count(*) + 1 from (select distinct on (o.owner) o.owner, o.ms, o.at
                                                                                from public.rb_kart_ghosts o join public.profiles q on q.id = o.owner
                                                                               where o.track = g.track and o.at >= t0 and not q.banned
                                                                               order by o.owner, o.ms, o.at) bo
                                                     where bo.ms < g.ms or (bo.ms = g.ms and bo.at < g.at)))
                   from public.rb_kart_ghosts g where g.owner = me and g.track = rb_kart_times.track and g.at >= t0
                  order by g.ms, g.at limit 1));
end $function$;
