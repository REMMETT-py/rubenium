-- 11.11 (8 of 8): Admin > Balance: how the ranked games are going over the last N days (win rates by circuit, by
-- bot level and by rank, how close players get to the World Champion, how people set up their garage). Admins only.
-- Safe to run twice.

create or replace function public.rb_admin_balance(days integer default 30)
returns jsonb language plpgsql stable security definer set search_path to ''
as $$
declare since timestamptz;
begin
    perform public.rb_need_admin();
    since := now() - make_interval(days => greatest(1, least(coalesce(days, 30), 365)));
    return jsonb_build_object(
        'days', days,
        'kart_tracks', coalesce((select jsonb_agg(jsonb_build_object('track', track, 'races', n, 'win', win, 'avg_place', ap,
                                   'vs_wc', vw) order by track) from (
            select track, count(*) n, round(100.0 * count(*) filter (where place = 1) / count(*), 1) win,
                   round(avg(place), 2) ap,
                   round(avg(my_ms::numeric / nullif(wc_ms, 0)) filter (where my_ms is not null), 3) vw
              from public.rb_kart_ranked where state in ('done', 'left') and done_at >= since group by track) z), '[]'::jsonb),
        'kart_bots', coalesce((select jsonb_agg(jsonb_build_object('slow', slow_elo, 'fast', fast_elo, 'races', n,
                                   'beat_slow', bs, 'beat_fast', bf) order by slow_elo) from (
            select slow_elo, fast_elo, count(*) n,
                   round(100.0 * count(*) filter (where place <= 2) / count(*), 1) bs,
                   round(100.0 * count(*) filter (where place = 1) / count(*), 1) bf
              from public.rb_kart_ranked where state in ('done', 'left') and done_at >= since group by slow_elo, fast_elo) z), '[]'::jsonb),
        'hoops_levels', coalesce((select jsonb_agg(jsonb_build_object('level', level, 'games', n, 'win', win, 'margin', mg)
                                   order by array_position(array['Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'], level)) from (
            select level, count(*) n, round(100.0 * count(*) filter (where won) / count(*), 1) win,
                   round(avg(score_me - score_opp), 1) mg
              from public.rb_hoops_games where ranked and state in ('done', 'left') and done_at >= since group by level) z), '[]'::jsonb),
        'kart_ranks', coalesce((select jsonb_agg(jsonb_build_object('floor', f, 'players', n) order by f) from (
            select (select max(x) from unnest(array[0, 150, 300, 500, 700, 925, 1150, 1400, 1675, 2000]) x where x <= r.mmr) f, count(*) n
              from public.rb_kart_rank r where placements >= 3 group by 1) z), '[]'::jsonb),
        'hoops_ranks', coalesce((select jsonb_agg(jsonb_build_object('floor', f, 'players', n) order by f) from (
            select (select max(x) from unnest(array[0, 150, 300, 500, 700, 925, 1150, 1400, 1675, 2000]) x where x <= r.mmr) f, count(*) n
              from public.rb_hoops_rank r where placements >= 3 group by 1) z), '[]'::jsonb),
        'leaves', jsonb_build_object(
            'kart', (select count(*) from public.rb_kart_ranked where state = 'left' and done_at >= since),
            'hoops', (select count(*) from public.rb_hoops_games where ranked and state = 'left' and done_at >= since)),
        'garage', jsonb_build_object(
            'kart_players', (select count(*) from public.profiles where garage ? 'kart'),
            'kart_avg', (select jsonb_build_object('grip', round(avg((garage -> 'kart' ->> 'grip')::numeric), 1),
                                                   'top', round(avg((garage -> 'kart' ->> 'top')::numeric), 1),
                                                   'accel', round(avg((garage -> 'kart' ->> 'accel')::numeric), 1),
                                                   'brake', round(avg((garage -> 'kart' ->> 'brake')::numeric), 1))
                           from public.profiles where garage ? 'kart'),
            'hoops_players', (select count(*) from public.profiles where garage ? 'hoops'),
            'hoops_avg', (select jsonb_build_object('speed', round(avg((garage -> 'hoops' ->> 'speed')::numeric), 1),
                                                    'aim', round(avg((garage -> 'hoops' ->> 'aim')::numeric), 1))
                            from public.profiles where garage ? 'hoops')));
end $$;

grant execute on function public.rb_admin_balance(integer) to authenticated;
