-- 11.15  Ranked: a win in a placement game is worth double MMR (Hoops and Karting).
-- Safe to run more than once. Only these two functions change.

create or replace function public.rb_kart_ranked_apply(g rb_kart_ranked, p_my_ms integer, p_slow_ms integer, p_fast_ms integer, p_place integer, p_leave boolean, p_state text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare r public.rb_kart_rank%rowtype; d numeric; newm numeric; floor_ numeric; cp integer; pl_count integer;
begin
    insert into public.rb_kart_rank (player) values (g.owner) on conflict do nothing;
    select * into r from public.rb_kart_rank where player = g.owner for update;
    d := public.rb_kart_ranked_delta(r.mmr, p_place, p_my_ms, p_slow_ms, p_fast_ms, g.slow_elo, g.fast_elo,
                                     g.wc_ms, g.placement > 0, r.streak, p_leave);
    if g.placement > 0 and p_place = 1 and d > 0 then d := d * 2; end if;       -- 11.15: double for a placement win
    floor_ := case when r.checkpoint >= 1150 then 1150 when r.checkpoint >= 500 then 500 else 0 end;
    newm := greatest(r.mmr + d, floor_, 0);
    cp := greatest(r.checkpoint, case when newm >= 1150 then 1150 when newm >= 500 then 500 else 0 end);
    pl_count := least(3, r.placements + (case when g.placement > 0 then 1 else 0 end));
    update public.rb_kart_rank set
        mmr = newm, best = greatest(best, newm), checkpoint = cp,
        wins = wins + (case when p_place = 1 then 1 else 0 end),
        losses = losses + (case when p_place = 3 then 1 else 0 end),
        games = games + 1,
        placements = pl_count,
        streak = case when p_place = 1 then greatest(r.streak, 0) + 1
                      when p_place = 3 then least(r.streak, 0) - 1
                      else 0 end,
        updated_at = now()
     where player = g.owner;
    update public.rb_kart_ranked set
        state = p_state, my_ms = p_my_ms, slow_ms = p_slow_ms, fast_ms = p_fast_ms, place = p_place,
        mmr_before = r.mmr, delta = round(newm - r.mmr, 4), mmr_after = newm, done_at = now()
     where id = g.id;
    return jsonb_build_object('gid', g.id, 'state', p_state, 'place', p_place, 'track', g.track,
        'placement', g.placement, 'my_ms', p_my_ms, 'slow_ms', p_slow_ms, 'fast_ms', p_fast_ms,
        'mmr_before', r.mmr, 'delta', round(newm - r.mmr, 4), 'mmr', newm, 'checkpoint', cp,
        'placements', pl_count);
end $$;

create or replace function public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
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
        if coalesce(pl, 3) < 3 then
            was_pl := true;
            mine := stats -> 'mine';
            if mine is null or jsonb_typeof(mine) <> 'object' then
                mine := '{}'::jsonb;
                foreach k in array array['pts', 'fg', 'fga', 'three', 'ast', 'reb', 'stl', 'blk', 'to', 'perfect'] loop
                    mine := mine || jsonb_build_object(k, floor(coalesce((stats ->> k)::int, 0) / 2.0));
                end loop;
            else
                foreach k in array array['pts', 'fg', 'fga', 'three', 'ast', 'reb', 'stl', 'blk', 'to', 'perfect'] loop
                    if coalesce((mine ->> k)::int, 0) > coalesce((stats ->> k)::int, 0) then
                        mine := mine || jsonb_build_object(k, coalesce((stats ->> k)::int, 0));
                    end if;
                end loop;
            end if;
            -- 11.15: a win in a placement game moves the rating twice as far
            d := public.rb_hoops_place_apply(me, public.rb_hoops_place_delta(won_, me_pts, opp_pts, g.level, mine)
                                                  * case when won_ then 2 else 1 end, won_);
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
end $$;
