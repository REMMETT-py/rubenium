-- 13.8: remove the old backup tables (rb_bak*: copies made before past updates, never read by the game) and check
-- ranked karting times harder on the server.
do $$
declare t record;
begin
    for t in select tablename from pg_tables where schemaname = 'public' and tablename like 'rb\_bak%' loop
        execute format('drop table if exists public.%I cascade', t.tablename);
    end loop;
end $$;

-- Ranked karting: a race can't be much faster than the World Champion bot (8 % at most), and no lap can be faster than
-- 85 % of the World Champion's average lap. The checks that were there stay.
CREATE OR REPLACE FUNCTION public.rb_kart_ranked_finish(gid uuid, my_ms integer, my_laps integer[], bot_ms integer[], req text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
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
    if my_ms is null then
        pl := 3;
    else
        if my_laps is null or cardinality(my_laps) <> 3 then raise exception 'rb_bad_time'; end if;
        if my_ms > 600000 or my_ms < round(g.wc_ms * 0.92) then raise exception 'rb_glitch'; end if;       -- 13.8: was 0.85
        if abs((my_laps[1] + my_laps[2] + my_laps[3]) - my_ms) > 2 then raise exception 'rb_bad_time'; end if;
        foreach lap in array my_laps loop
            if lap < 10000 or lap > 120000 or lap < round(g.wc_ms / 3.0 * 0.85) then raise exception 'rb_bad_time'; end if;   -- 13.8
        end loop;
        if extract(epoch from (now() - g.started_at)) * 1000 < my_ms - 1000 then raise exception 'rb_glitch'; end if;
        pl := 1 + (case when not s_dnf and s_ms < my_ms then 1 else 0 end)
                + (case when not f_dnf and f_ms < my_ms then 1 else 0 end);
    end if;
    res := public.rb_kart_ranked_apply(g, my_ms, s_ms, f_ms, pl, false, 'done');
    return public.rb_remember(me, req, res);
end $function$;
