-- 10.0.3 (105): Hoops: Street and NBA levels; ranked against bots with an MMR the server keeps (it picks the bots and
-- the court, 4 minutes), a ranked match left counts as a loss, unranked has no MMR.
begin;
do $$
declare pa uuid := t.player('HoopQ', 1000, 0); pb uuid := t.player('HoopR', 1000, 0); r jsonb; gid uuid; err text; lv text;
        m0 integer; m1 integer; i integer; seen text[] := '{}';
begin
    -- the new levels start like the others
    perform t.act(pa);
    r := public.rb_hoops_start('NBA', 3);
    gid := (r ->> 'id')::uuid;
    reset role;
    assert (select level from public.rb_hoops_games where id = gid) = 'NBA', 'NBA match';
    perform t.act(pa);
    err := t.try('select public.rb_hoops_start(''Legend'', 3)');
    reset role;
    assert err like '%rb_bad_request%', 'unknown level: ' || err;
    -- an NBA win pays more than Professional's (3 minutes)
    update public.rb_hoops_games set started_at = now() - interval '4 minutes' where id = gid;
    perform t.act(pa);
    r := public.rb_hoops_finish(gid, 20, 18, false, '{"pts": 10, "fg": 5, "fga": 9, "three": 0, "threea": 1}'::jsonb);
    reset role;
    assert (r ->> 'paid')::int > 2500, 'NBA prize: ' || r::text;
    assert r -> 'ranked' is null or jsonb_typeof(r -> 'ranked') = 'null', 'unranked has no MMR: ' || r::text;
    assert not exists (select 1 from public.rb_hoops_rank where owner = pa and wins + losses > 0), 'no MMR from unranked';

    -- ranked: a new player is Rookie 1 at 0 and meets Club or Regional bots, 4 minutes, a court 0-2
    perform t.act(pa);
    r := public.rb_hoops_ranked_start();
    reset role;
    gid := (r ->> 'id')::uuid;
    assert (r ->> 'mins')::int = 4, 'ranked is 4 minutes: ' || r::text;
    assert r ->> 'level' in ('Club', 'Regional'), 'bottom bots: ' || r::text;
    assert (r ->> 'court')::int between 0 and 2, 'a court';
    assert r ->> 'rank' = 'Rookie 1' and (r ->> 'mmr')::int = 0, 'start: ' || r::text;
    assert (r ->> 'win')::int > 0 and (r ->> 'loss')::int < 0, 'what is at stake: ' || r::text;
    -- too early: no result
    perform t.act(pa);
    r := public.rb_hoops_finish(gid, 20, 18, false, '{"pts": 4, "fg": 2, "fga": 5}'::jsonb);
    reset role;
    assert r ->> 'why' = 'time', 'too early: ' || r::text;
    -- a win after 4 minutes moves the MMR up
    perform t.act(pa);
    r := public.rb_hoops_ranked_start();
    reset role;
    gid := (r ->> 'id')::uuid;
    lv := r ->> 'level';
    m0 := (select mmr from public.rb_hoops_rank where owner = pa);
    update public.rb_hoops_games set started_at = now() - interval '5 minutes' where id = gid;
    perform t.act(pa);
    r := public.rb_hoops_finish(gid, 22, 14, false, '{"pts": 8, "fg": 4, "fga": 7}'::jsonb);
    reset role;
    m1 := (select mmr from public.rb_hoops_rank where owner = pa);
    assert m1 > m0, 'a win goes up: ' || m0 || ' -> ' || m1;
    assert (r -> 'ranked' ->> 'd')::int = m1 - m0, 'the change is told: ' || r::text;
    assert (select mmr_after - mmr_before from public.rb_hoops_games where id = gid) = m1 - m0, 'kept on the match';
    -- leaving a ranked match is a loss (straight away)
    perform t.act(pa);
    r := public.rb_hoops_ranked_start();
    gid := (r ->> 'id')::uuid;
    r := public.rb_hoops_forfeit(gid);
    reset role;
    assert (select mmr from public.rb_hoops_rank where owner = pa) < m1, 'left: a loss';
    assert (select state from public.rb_hoops_games where id = gid) = 'left', 'closed';
    -- ... and so is closing the app (the next start closes it)
    m1 := (select mmr from public.rb_hoops_rank where owner = pa);
    update public.rb_hoops_rank set mmr = 700 where owner = pa;
    perform t.act(pa);
    r := public.rb_hoops_ranked_start();
    gid := (r ->> 'id')::uuid;
    r := public.rb_hoops_start('Club', 2);
    reset role;
    assert (select mmr from public.rb_hoops_rank where owner = pa) < 700, 'left open: a loss';
    assert (select state from public.rb_hoops_games where id = gid) = 'left', 'closed by the next start';

    -- higher up: Master mixes Professional and NBA, Rubenite is always NBA, and the MMR goes past 2 500
    for i in 1..40 loop
        seen := seen || public.rb_hoops_ranked_level(2100);
    end loop;
    assert 'NBA' = any(seen) and 'Professional' = any(seen) and not ('National' = any(seen)), 'Master 2 mix: ' || seen::text;
    for i in 1..20 loop
        assert public.rb_hoops_ranked_level(2500 + i * 37) = 'NBA', 'Rubenite: NBA';
    end loop;
    assert public.rb_hoops_rank_name(2499) = 'Master 3' and public.rb_hoops_rank_name(2500) = 'Rubenite'
       and public.rb_hoops_rank_name(299) = 'Rookie 1' and public.rb_hoops_rank_name(900) = 'Challenger 1', 'rank names';
    update public.rb_hoops_rank set mmr = 2600 where owner = pa;
    perform t.act(pa);
    r := public.rb_hoops_ranked_start();
    reset role;
    gid := (r ->> 'id')::uuid;
    assert r ->> 'level' = 'NBA', 'Rubenite plays NBA: ' || r::text;
    update public.rb_hoops_games set started_at = now() - interval '5 minutes' where id = gid;
    perform t.act(pa);
    r := public.rb_hoops_finish(gid, 22, 20, false, '{"pts": 8, "fg": 4, "fga": 7}'::jsonb);
    reset role;
    assert (select mmr from public.rb_hoops_rank where owner = pa) > 2600, 'above 2 500 it still climbs';
    assert public.rb_hoops_mmr_delta(3000, 'NBA', true) >= 6 and public.rb_hoops_mmr_delta(3000, 'NBA', false) < -30,
        'far above: small wins, big losses';
    -- never under 0
    update public.rb_hoops_rank set mmr = 3 where owner = pb;
    perform t.act(pb);
    r := public.rb_hoops_ranked_start();
    gid := (r ->> 'id')::uuid;
    perform public.rb_hoops_forfeit(gid);
    reset role;
    assert (select mmr from public.rb_hoops_rank where owner = pb) = 0, 'floor at 0';
    -- the lobby and the top list show it
    perform t.act(pa);
    r := public.rb_hoops_lobby();
    reset role;
    assert (r -> 'ranked' ->> 'mmr')::int > 2600 and r -> 'ranked' ->> 'rank' = 'Rubenite', 'lobby: ' || (r -> 'ranked')::text;
    assert jsonb_array_length(r -> 'ranked' -> 'last') >= 3, 'recent ranked matches';
    perform t.act(pa);
    r := public.rb_hoops_rank_top();
    reset role;
    assert r -> 0 ->> 'name' = 'HoopQ', 'top: ' || r::text;
    -- online rooms take the new levels
    perform t.act(pb);
    r := public.rb_hoops_room_create('coop', 'Street', 3);
    reset role;
    assert r ->> 'level' = 'Street', 'street room';
end $$;
rollback;
