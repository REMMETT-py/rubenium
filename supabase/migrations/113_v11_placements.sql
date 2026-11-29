-- 11.9: placement games. A player who never played Hoops ranked starts UNRANKED and plays 3 placement games; their rating
-- moves a lot, by how they played (points, shots, misses, assists, steals, blocks, rebounds, turnovers, the score).
-- Everybody who already has a rating counts as placed. Undo: 113_down.sql.
alter table public.rb_hoops_rank add column if not exists placements integer not null default 0;
update public.rb_hoops_rank set placements = 3 where placements = 0;

create or replace function public.rb_hoops_place_delta(won boolean, me_pts integer, opp_pts integer, lv text, mine jsonb)
returns integer language plpgsql immutable set search_path to '' as $$
declare s numeric; L integer; pts integer; fg integer; fga integer; th integer; ast integer; reb integer; stl integer;
        blk integer; tov integer; pf integer;
begin
    pts := least(60, greatest(0, coalesce((mine ->> 'pts')::int, 0)));
    fg := least(40, greatest(0, coalesce((mine ->> 'fg')::int, 0)));
    fga := least(80, greatest(fg, coalesce((mine ->> 'fga')::int, 0)));
    th := least(fg, greatest(0, coalesce((mine ->> 'three')::int, 0)));
    ast := least(30, greatest(0, coalesce((mine ->> 'ast')::int, 0)));
    reb := least(40, greatest(0, coalesce((mine ->> 'reb')::int, 0)));
    stl := least(30, greatest(0, coalesce((mine ->> 'stl')::int, 0)));
    blk := least(30, greatest(0, coalesce((mine ->> 'blk')::int, 0)));
    tov := least(40, greatest(0, coalesce((mine ->> 'to')::int, 0)));
    pf := least(40, greatest(0, coalesce((mine ->> 'perfect')::int, 0)));
    s := case when won then 60 else -20 end
         + greatest(-20, least(20, me_pts - opp_pts)) * 3          -- the margin
         + pts * 2.5 + th * 4 + ast * 6 + stl * 8 + blk * 8 + reb * 3 + pf * 3
         - tov * 8 - greatest(0, fga - fg) * 3                       -- turnovers and misses
         - opp_pts;                                                  -- goals conceded
    if fga >= 4 then s := s + (fg::numeric / fga - 0.4) * 60; end if;
    L := coalesce(array_position(array['Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'], lv) - 1, 2);
    if s > 0 then s := s * (0.8 + 0.1 * L); end if;
    return greatest(-60, least(240, round(s)))::int;
end $$;

create or replace function public.rb_hoops_place_apply(who uuid, d integer, won boolean) returns integer
language plpgsql security definer set search_path to '' as $$
declare r public.rb_hoops_rank%rowtype;
begin
    insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
    select * into r from public.rb_hoops_rank where player = who for update;
    d := greatest(d, -r.mmr);
    update public.rb_hoops_rank set mmr = r.mmr + d, placements = least(3, placements + 1),
           wins = wins + case when won then 1 else 0 end, losses = losses + case when won then 0 else 1 end,
           streak = case when won then greatest(streak, 0) + 1 else least(streak, 0) - 1 end,
           best = greatest(best, r.mmr + d), updated_at = now() where player = who;
    return d;
end $$;
revoke all on function public.rb_hoops_place_apply(uuid, integer, boolean) from public, anon, authenticated;

-- leaving: a loss (a placement game still counts, so leaving never resets one)
create or replace function public.rb_hoops_rank_loss(who uuid) returns integer
language plpgsql security definer set search_path to '' as $$
declare pl integer;
begin
    select placements into pl from public.rb_hoops_rank where player = who;
    if coalesce(pl, 3) < 3 then return public.rb_hoops_place_apply(who, -60, false); end if;
    return public.rb_hoops_rank_apply(who, false);
end $$;
revoke all on function public.rb_hoops_rank_loss(uuid) from public, anon, authenticated;

create or replace function public.rb_hoops_ranked_leave(gid uuid, req text default null) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; d integer; m integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me and state = 'open' and ranked for update;
    if not found then return jsonb_build_object('ok', false); end if;
    d := public.rb_hoops_rank_loss(me);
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
        d := public.rb_hoops_rank_loss(who);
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
        d := public.rb_hoops_rank_loss(me);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
    end loop;
    select * into r from public.rb_hoops_rank where player = me;
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; r.placements := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best, 'ban_left', 0,
                              'placements', r.placements);
end $$;

create or replace function public.rb_hoops_ranked_start() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid; m integer; lv text; ct integer; pl integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    perform public.rb_rate(me, 'duel', 10);
    perform public.rb_hoops_forfeit(me);
    insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
    select mmr, placements into m, pl from public.rb_hoops_rank where player = me;
    lv := public.rb_hoops_rank_opponent(case when pl < 3 then m + 400 else m end);     -- placements start in the middle
    ct := floor(random() * 3)::int;
    insert into public.rb_hoops_games (owner, level, mins, ranked, court, mmr_before)
        values (me, lv, 3, true, ct, m) returning id into gid;
    return jsonb_build_object('id', gid, 'level', lv, 'mins', 3, 'court', ct, 'mmr', m,
                              'rank', public.rb_hoops_rank_index(m), 'placements', pl);
end $$;

create or replace function public.rb_hoops_ranked_top() returns jsonb
language sql stable security definer set search_path to '' as $$
    select coalesce(jsonb_agg(jsonb_build_object('name', p.username, 'mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr),
                                                 'wins', r.wins, 'losses', r.losses) order by r.mmr desc), '[]'::jsonb)
      from (select * from public.rb_hoops_rank where wins + losses > 0 and placements >= 3 order by mmr desc limit 50) r
      join public.profiles p on p.id = r.player $$;

create or replace function public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
 returns jsonb
 language plpgsql security definer set search_path to ''
as $function$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; won_ boolean; base integer; pr integer; cap integer;
        today integer; xp_ integer; capped boolean := false; maxp integer; fg integer; fga integer; th integer; tha integer;
        pts integer; d integer; m2 integer; pl integer; mine jsonb; k text; was_pl boolean := false; pl2 integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_request'; end if;
    if g.state <> 'open' then raise exception 'rb_already_done'; end if;
    if now() < g.started_at + interval '140 seconds' or now() > g.started_at + interval '2 hours' then
        if g.ranked then d := public.rb_hoops_rank_loss(me); end if;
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
    if g.ranked then
        select placements into pl from public.rb_hoops_rank where player = me;
        if coalesce(pl, 3) < 3 then                       -- a placement game: judged on how you played
            was_pl := true;
            mine := stats -> 'mine';                      -- your own numbers (an older app sends the team's: half of it)
            if mine is null or jsonb_typeof(mine) <> 'object' then
                mine := '{}'::jsonb;
                foreach k in array array['pts', 'fg', 'fga', 'three', 'ast', 'reb', 'stl', 'blk', 'to', 'perfect'] loop
                    mine := mine || jsonb_build_object(k, floor(coalesce((stats ->> k)::int, 0) / 2.0));
                end loop;
            else
                foreach k in array array['pts', 'fg', 'fga', 'three', 'ast', 'reb', 'stl', 'blk', 'to', 'perfect'] loop
                    if coalesce((mine ->> k)::int, 0) > coalesce((stats ->> k)::int, 0) then
                        mine := mine || jsonb_build_object(k, coalesce((stats ->> k)::int, 0));       -- never more than the team
                    end if;
                end loop;
            end if;
            d := public.rb_hoops_place_apply(me, public.rb_hoops_place_delta(won_, me_pts, opp_pts, g.level, mine), won_);
        else
            d := public.rb_hoops_rank_apply(me, won_, abs(me_pts - opp_pts));
        end if;
    end if;
    update public.rb_hoops_games set state = 'done', done_at = now(), score_me = me_pts, score_opp = opp_pts, ot = rb_hoops_finish.ot,
           won = won_, paid = pr, xp = xp_, stats = rb_hoops_finish.stats, mmr_delta = d where id = gid;
    select mmr, placements into m2, pl2 from public.rb_hoops_rank where player = me;
    return jsonb_build_object('paid', pr, 'xp', xp_, 'won', won_, 'capped', capped, 'today', public.rb_hoops_paid_today(me),
                              'cap', cap, 'ranked', g.ranked, 'delta', d, 'mmr', m2,
                              'rank', case when g.ranked then public.rb_hoops_rank_index(m2) end,
                              'placements', pl2, 'placement', was_pl);
end $function$;
revoke all on function public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb) from public, anon;
grant execute on function public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb) to authenticated;

-- admin (testing): set your own number of placement games done, 0 to 3
create or replace function public.rb_admin_dev(what text, val bigint)
 returns jsonb language plpgsql security definer set search_path to ''
as $function$
declare me uuid := auth.uid(); lo bigint := 0; hi bigint := 2000000000; mid bigint; nm text;
begin
    perform public.rb_need_admin();
    select username into nm from public.profiles where id = me;
    if what = 'level' then
        if val < 1 or val > 1000 then raise exception 'rb_bad_choice'; end if;
        while lo < hi loop
            mid := (lo + hi) / 2;
            if public.rb_level_of(mid) >= val then hi := mid; else lo := mid + 1; end if;
        end loop;
        update public.profiles set xp = lo, level = public.rb_level_of(lo) where id = me;
    elsif what = 'tier' then
        if val < 0 or val > 4 then raise exception 'rb_bad_choice'; end if;
        update public.profiles set tier_floor = val, hold_tier = null, hold_since = null where id = me;
    elsif what = 'mmr' then
        if val < 0 or val > 5000 then raise exception 'rb_bad_choice'; end if;
        update public.rb_hoops_rank set mmr = val, best = greatest(best, val), placements = 3, updated_at = now() where player = me;
        if not found then
            insert into public.rb_hoops_rank (player, mmr, best, updated_at, placements) values (me, val, val, now(), 3);
        end if;
    elsif what = 'placements' then
        if val < 0 or val > 3 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
        update public.rb_hoops_rank set placements = val, updated_at = now() where player = me;
    elsif what in ('wins', 'losses') then
        if val < 0 or val > 1000000 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
        if what = 'wins' then update public.rb_hoops_rank set wins = val, updated_at = now() where player = me;
        else update public.rb_hoops_rank set losses = val, updated_at = now() where player = me; end if;
    elsif what = 'streak' then
        if val < 0 or val > 3650 then raise exception 'rb_bad_choice'; end if;
        update public.profiles set streak = val, streak_day = current_date where id = me;
    else raise exception 'rb_bad_choice'; end if;
    perform public.rb_log('dev_' || what, nm, jsonb_build_object('value', val));
    return jsonb_build_object('ok', true, 'what', what, 'value', val);
end $function$;
