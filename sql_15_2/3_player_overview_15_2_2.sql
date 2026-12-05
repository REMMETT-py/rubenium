-- 15.2.2  Player profile (Ranked tab): one call gives the rating curve and the record of a player in every ranked game.
-- Read only. Same rule as rb_ranked_player: not banned; Hoops and Karting need the placements done.
create or replace function public.rb_player_overview(name text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); pid uuid; uname text; h jsonb; k jsonb; r jsonb; rp public.rb_rr_player%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select id, username into pid, uname from public.profiles where lower(username) = lower(name) and not coalesce(banned, false);
    if pid is null then raise exception 'rb_no_such_user'; end if;

    select jsonb_build_object('mmr', x.mmr, 'best', x.best, 'wins', x.wins, 'losses', x.losses, 'streak', x.streak,
        'pts', coalesce((select jsonb_agg(jsonb_build_object('t', q.t, 'v', q.v, 'won', q.won) order by q.t)
            from (select extract(epoch from g.done_at)::bigint as t, round((g.mmr_before + coalesce(g.mmr_delta, 0))::numeric, 1) as v,
                         coalesce(g.won, false) as won
                    from public.rb_hoops_games g
                   where g.owner = pid and g.ranked and g.state in ('done', 'left') and g.mmr_before is not null and g.done_at is not null
                   order by g.done_at desc limit 30) q), '[]'::jsonb))
      into h from public.rb_hoops_rank x where x.player = pid and x.placements >= 3;

    select jsonb_build_object('mmr', x.mmr, 'best', x.best, 'wins', x.wins, 'losses', x.losses, 'streak', x.streak,
        'pts', coalesce((select jsonb_agg(jsonb_build_object('t', q.t, 'v', q.v, 'won', q.won) order by q.t)
            from (select extract(epoch from g.done_at)::bigint as t, round(g.mmr_after::numeric, 1) as v, g.place = 1 as won
                    from public.rb_kart_ranked g
                   where g.owner = pid and g.state <> 'open' and g.done_at is not null and g.mmr_after is not null
                   order by g.done_at desc limit 30) q), '[]'::jsonb))
      into k from public.rb_kart_rank x where x.player = pid and x.placements >= 3;

    select * into rp from public.rb_rr_player where owner = pid;
    if found and (rp.wins + rp.losses + rp.draws) > 0 then
        -- Ruben Royale keeps the trophy change of every match, so the curve is walked back from the trophies of today.
        r := jsonb_build_object('mmr', rp.trophies, 'best', rp.best, 'wins', rp.wins, 'losses', rp.losses, 'streak', 0,
            'pts', coalesce((select jsonb_agg(jsonb_build_object('t', z.t, 'v', z.v, 'won', z.won) order by z.t)
                from (select extract(epoch from q.at)::bigint as t,
                             rp.trophies - coalesce(sum(q.d) over (order by q.at desc rows between unbounded preceding and 1 preceding), 0) as v,
                             q.won
                        from (select m.started_at as at, case when m.p1 = pid then m.d1 else m.d2 end as d,
                                     (m.winner is not null and m.winner <> 2 and (m.winner = 0) = (m.p1 = pid)) as won
                                from public.rb_rr_match m
                               where (m.p1 = pid or m.p2 = pid) and m.state = 'done' and m.kind in ('ranked', 'placement', 'pvp')
                               order by m.started_at desc limit 30) q) z), '[]'::jsonb));
    end if;

    if h is null and k is null and r is null then raise exception 'rb_no_such_user'; end if;
    return jsonb_build_object('name', uname, 'hoops', h, 'kart', k, 'royale', r);
end $$;
revoke all on function public.rb_player_overview(text) from public, anon;
grant execute on function public.rb_player_overview(text) to authenticated;
