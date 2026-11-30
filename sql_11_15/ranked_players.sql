-- 11.15  Ranked tab: click a top player to see their rating and last matches.
-- Only players who are on the public top list (placements done, not banned) can be looked up.
create or replace function public.rb_ranked_player(game text, name text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); pid uuid; out jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select id into pid from public.profiles where lower(username) = lower(name) and not coalesce(banned, false);
    if pid is null then raise exception 'rb_no_such_user'; end if;
    if game = 'hoops' then
        select jsonb_build_object('game', 'hoops', 'name', (select username from public.profiles where id = pid), 'mmr', r.mmr, 'best', r.best, 'wins', r.wins, 'losses', r.losses,
                                  'streak', r.streak, 'placements', r.placements)
          into out from public.rb_hoops_rank r where r.player = pid and r.placements >= 3;
        if out is null then raise exception 'rb_no_such_user'; end if;
        out := out || jsonb_build_object('games', coalesce((select jsonb_agg(x order by t desc) from (
            select done_at as t, jsonb_build_object('t', extract(epoch from done_at)::bigint, 'level', level, 'me', score_me, 'opp', score_opp,
                   'ot', coalesce(ot, false), 'won', coalesce(won, false), 'state', state, 'before', mmr_before,
                   'delta', coalesce(mmr_delta, 0)) as x
              from public.rb_hoops_games where owner = pid and ranked and state in ('done', 'left') and mmr_before is not null
             order by done_at desc limit 20) q), '[]'::jsonb));
    elsif game = 'kart' then
        select jsonb_build_object('game', 'kart', 'name', (select username from public.profiles where id = pid), 'mmr', r.mmr, 'best', r.best, 'wins', r.wins, 'losses', r.losses,
                                  'streak', r.streak, 'placements', r.placements, 'races', r.games)
          into out from public.rb_kart_rank r where r.player = pid and r.placements >= 3;
        if out is null then raise exception 'rb_no_such_user'; end if;
        out := out || jsonb_build_object('games', coalesce((select jsonb_agg(to_jsonb(x) order by x.t desc) from (
            select extract(epoch from g.done_at)::bigint as t, g.state, g.place, g.track, g.placement, g.my_ms,
                   g.mmr_before as before, g.delta, g.mmr_after as after, g.place = 1 as won
              from public.rb_kart_ranked g where g.owner = pid and g.state <> 'open' and g.done_at is not null
             order by g.done_at desc limit 20) x), '[]'::jsonb));
    else
        raise exception 'rb_bad_choice';
    end if;
    return out;
end $$;
revoke all on function public.rb_ranked_player(text, text) from public, anon;
grant execute on function public.rb_ranked_player(text, text) to authenticated;
