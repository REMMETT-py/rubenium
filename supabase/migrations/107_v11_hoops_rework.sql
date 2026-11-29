-- 11.4: Hoops ranked rework. 2 min 30 matches, new rank thresholds, wins always +25, losses -13 (a close game) to
-- -30 (a blowout or leaving), and everybody starts again from 0. Run after 106. Undo: 107_down.sql (the reset itself
-- can not be undone).
begin;

-- rating thresholds of the 10 steps: Rookie 1-3, Challenger 1-3, Master 1-3, Rubenite
create or replace function public.rb_hoops_rank_index(m integer) returns integer
language sql immutable set search_path to '' as $$
    select case when m >= 2000 then 9 when m >= 1675 then 8 when m >= 1400 then 7 when m >= 1150 then 6
                when m >= 925 then 5 when m >= 700 then 4 when m >= 500 then 3 when m >= 300 then 2
                when m >= 150 then 1 else 0 end $$;

-- a result: a win is always +25; a loss takes 12 plus up to 18 more by how far behind you finished (leaving = the most)
drop function if exists public.rb_hoops_rank_apply(uuid, boolean);
create or replace function public.rb_hoops_rank_apply(who uuid, won boolean, margin integer default 99) returns integer
language plpgsql security definer set search_path to '' as $$
declare r public.rb_hoops_rank%rowtype; d integer;
begin
    insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
    select * into r from public.rb_hoops_rank where player = who for update;
    d := case when won then 25 else -(12 + least(18, round(greatest(1, coalesce(margin, 99)) * 0.9)::int)) end;
    d := greatest(d, -r.mmr);
    update public.rb_hoops_rank set mmr = r.mmr + d, wins = wins + case when won then 1 else 0 end,
           losses = losses + case when won then 0 else 1 end,
           streak = case when won then greatest(streak, 0) + 1 else least(streak, 0) - 1 end,
           best = greatest(best, r.mmr + d), updated_at = now() where player = who;
    return d;
end $$;
revoke all on function public.rb_hoops_rank_apply(uuid, boolean, integer) from public, anon, authenticated;

-- ranked: 2 min 30 (stored as 3), opponents and court chosen here, with the 5 minute ban from 106
create or replace function public.rb_hoops_ranked_start() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid; m integer; lv text; ct integer; bu timestamptz;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    perform public.rb_rate(me, 'duel', 10);
    perform public.rb_hoops_forfeit(me);
    insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
    select mmr, ban_until into m, bu from public.rb_hoops_rank where player = me;
    if bu is not null and bu > now() then raise exception 'rb_ranked_ban'; end if;
    lv := public.rb_hoops_rank_opponent(m);
    ct := floor(random() * 3)::int;
    insert into public.rb_hoops_games (owner, level, mins, ranked, court, mmr_before)
        values (me, lv, 3, true, ct, m) returning id into gid;
    return jsonb_build_object('id', gid, 'level', lv, 'mins', 3, 'court', ct, 'mmr', m,
                              'rank', public.rb_hoops_rank_index(m));
end $$;

-- the end of a match: it can end after 2 min 30; a ranked loss costs by the margin
create or replace function public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
 returns jsonb
 language plpgsql security definer set search_path to ''
as $function$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; won_ boolean; base integer; pr integer; cap integer;
        today integer; xp_ integer; capped boolean := false; maxp integer; fg integer; fga integer; th integer; tha integer;
        pts integer; d integer; m2 integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_request'; end if;
    if g.state <> 'open' then raise exception 'rb_already_done'; end if;
    if now() < g.started_at + interval '140 seconds' or now() > g.started_at + interval '2 hours' then
        if g.ranked then d := public.rb_hoops_rank_apply(me, false); end if;
        update public.rb_hoops_games set state = 'left', done_at = now(), won = case when g.ranked then false end,
               mmr_delta = d where id = gid;
        return jsonb_build_object('paid', 0, 'xp', 0, 'why', 'time');
    end if;
    maxp := 63;
    if me_pts not between 0 and maxp or opp_pts not between 0 and maxp or me_pts = opp_pts then
        raise exception 'rb_bad_request';
    end if;
    fg := coalesce((stats ->> 'fg')::int, 0); fga := coalesce((stats ->> 'fga')::int, 0);
    th := coalesce((stats ->> 'three')::int, 0); tha := coalesce((stats ->> 'threea')::int, 0);
    pts := coalesce((stats ->> 'pts')::int, 0);
    if fg > fga or th > tha or th > fg or tha > fga or pts <> 2 * fg + th or pts > me_pts then
        raise exception 'rb_bad_request';
    end if;
    won_ := me_pts > opp_pts;
    base := case g.level when 'Street' then case when won_ then 60 else 15 end
                         when 'Club' then case when won_ then 150 else 30 end
                         when 'Regional' then case when won_ then 350 else 50 end
                         when 'National' then case when won_ then 900 else 80 end
                         when 'Professional' then case when won_ then 2500 else 120 end
                         else case when won_ then 5000 else 150 end end;
    pr := public.rb_scaled(base, public.rb_tier_mult(me));
    cap := public.rb_hoops_cap(me);
    if cap is not null then
        today := public.rb_hoops_paid_today(me);
        if pr > cap - today then
            capped := true;
            pr := greatest(0, cap - today);
        end if;
    end if;
    xp_ := 15 + case when won_ then 15 else 0 end
           + 5 * (array_position(array['Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'], g.level) - 1);
    if pr > 0 then perform public.rb_pay(me, pr, 0, 'hoops', gid::text); end if;
    perform public.rb_xp_add(me, xp_, 'hoops', gid::text);
    if g.ranked then d := public.rb_hoops_rank_apply(me, won_, abs(me_pts - opp_pts)); end if;
    update public.rb_hoops_games set state = 'done', done_at = now(), score_me = me_pts, score_opp = opp_pts, ot = rb_hoops_finish.ot,
           won = won_, paid = pr, xp = xp_, stats = rb_hoops_finish.stats, mmr_delta = d where id = gid;
    select mmr into m2 from public.rb_hoops_rank where player = me;
    return jsonb_build_object('paid', pr, 'xp', xp_, 'won', won_, 'capped', capped, 'today', public.rb_hoops_paid_today(me),
                              'cap', cap, 'ranked', g.ranked, 'delta', d, 'mmr', m2,
                              'rank', case when g.ranked then public.rb_hoops_rank_index(m2) end);
end $function$;
revoke all on function public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb) from public, anon;
grant execute on function public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb) to authenticated;

-- everybody starts again
update public.rb_hoops_rank set mmr = 0, wins = 0, losses = 0, streak = 0, best = 0, ban_until = null, updated_at = now();

commit;
