-- 11.8: leaving a ranked game costs the rating (the leave call was refused by the API: it sent a request id the
-- function did not accept) and there is no ranked ban any more; a per-game history for the graph.
-- Undo: 112_down.sql (puts the 5 minute ban back through 106/107).
drop function if exists public.rb_hoops_ranked_leave(uuid);
create or replace function public.rb_hoops_ranked_leave(gid uuid, req text default null) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; d integer; m integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me and state = 'open' and ranked for update;
    if not found then return jsonb_build_object('ok', false); end if;
    d := public.rb_hoops_rank_apply(me, false);
    update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = gid;
    select mmr into m from public.rb_hoops_rank where player = me;
    return jsonb_build_object('ok', true, 'delta', d, 'mmr', m, 'rank', public.rb_hoops_rank_index(m), 'ban_left', 0);
end $$;
revoke all on function public.rb_hoops_ranked_leave(uuid, text) from public, anon;
grant execute on function public.rb_hoops_ranked_leave(uuid, text) to authenticated;

create or replace function public.rb_hoops_forfeit(who uuid) returns void
language plpgsql security definer set search_path to '' as $$
declare g record; d integer;
begin
    for g in select id from public.rb_hoops_games where owner = who and state = 'open' and ranked for update loop
        d := public.rb_hoops_rank_apply(who, false);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
    end loop;
    update public.rb_hoops_games set state = 'left', done_at = now() where owner = who and state = 'open';
end $$;

create or replace function public.rb_hoops_ranked_info() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); r public.rb_hoops_rank%rowtype; g record; d integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    for g in select id from public.rb_hoops_games
              where owner = me and state = 'open' and ranked
                and started_at + make_interval(mins => mins + 3) < now() for update loop
        d := public.rb_hoops_rank_apply(me, false);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
    end loop;
    select * into r from public.rb_hoops_rank where player = me;
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best, 'ban_left', 0);
end $$;

create or replace function public.rb_hoops_ranked_start() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid; m integer; lv text; ct integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    perform public.rb_rate(me, 'duel', 10);
    perform public.rb_hoops_forfeit(me);
    insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
    select mmr into m from public.rb_hoops_rank where player = me;
    lv := public.rb_hoops_rank_opponent(m);
    ct := floor(random() * 3)::int;
    insert into public.rb_hoops_games (owner, level, mins, ranked, court, mmr_before)
        values (me, lv, 3, true, ct, m) returning id into gid;
    return jsonb_build_object('id', gid, 'level', lv, 'mins', 3, 'court', ct, 'mmr', m,
                              'rank', public.rb_hoops_rank_index(m));
end $$;

update public.rb_hoops_rank set ban_until = null;

-- your last 100 ranked games, oldest first: the opponent, the score, the rating before and the change
create or replace function public.rb_hoops_ranked_history() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    return coalesce((select jsonb_agg(x order by t) from (
        select done_at as t, jsonb_build_object('t', extract(epoch from done_at)::bigint, 'level', level, 'me', score_me,
               'opp', score_opp, 'ot', coalesce(ot, false), 'won', coalesce(won, false), 'state', state,
               'before', mmr_before, 'delta', coalesce(mmr_delta, 0)) as x
          from public.rb_hoops_games
         where owner = me and ranked and state in ('done', 'left') and mmr_before is not null and mmr_delta is not null
         order by done_at desc limit 100) q), '[]'::jsonb);
end $$;
revoke all on function public.rb_hoops_ranked_history() from public, anon;
grant execute on function public.rb_hoops_ranked_history() to authenticated;
