-- LOCAL TEST ONLY: the ranked flow end to end (start, finish, leave, checkpoints, admin, badges, privileges).
insert into public.profiles (id, username, admin) values
    ('00000000-0000-4000-8000-00000000000a', 'alpha', false),
    ('00000000-0000-4000-8000-00000000000b', 'bravo', false),
    ('00000000-0000-4000-8000-0000000000ad', 'admin', true);

-- 1. the first placement game: start, finish as the winner against both bots
do $$
declare g jsonb; gid uuid; res jsonb; ref_s integer; ref_f integer; trk integer; rk jsonb; me uuid := '00000000-0000-4000-8000-00000000000a';
begin
    perform set_config('test.uid', me::text, false);
    g := public.rb_kart_ranked_start();
    perform public.rb_test_check((g->>'slow')::int = 100 and (g->>'fast')::int = 300 and (g->>'placement')::int = 1,
                                 'first placement game meets the two rookie bots (100 and 300)');
    gid := (g->>'gid')::uuid; trk := (g->>'track')::int;
    ref_s := public.rb_kart_ref_ms(trk, 100); ref_f := public.rb_kart_ref_ms(trk, 300);
    update public.rb_kart_ranked set started_at = now() - interval '5 minutes' where id = gid;
    res := public.rb_kart_ranked_finish(gid, 87000, array[29000, 29000, 29000], array[ref_s, ref_f], 'req-1');
    perform public.rb_test_check(res->>'state' = 'done' and (res->>'place')::int = 1, 'the winner finishes 1st');
    perform public.rb_test_check((res->>'mmr')::numeric > 50, 'a placement win gains a lot (mmr now ' || (res->>'mmr') || ')');
    rk := public.rb_kart_ranked_info();
    perform public.rb_test_check((rk->>'placements')::int = 1 and (rk->>'wins')::int = 1 and (rk->>'games')::int = 1,
                                 'the placement is counted: 1 of 3, 1 win, 1 game');
    perform public.rb_test_check(rk->'open' = 'null'::jsonb, 'no open game after finishing');
end $$;

-- 2. the same finish again (the same req) is the same answer, nothing is paid twice
do $$
declare res1 jsonb; res2 jsonb; m1 numeric; m2 numeric; me uuid := '00000000-0000-4000-8000-00000000000a';
begin
    perform set_config('test.uid', me::text, false);
    select mmr into m1 from public.rb_kart_rank where player = me;
    res2 := public.rb_kart_ranked_finish(gen_random_uuid(), 87000, array[29000,29000,29000], array[1,1], 'req-1');
    select mmr into m2 from public.rb_kart_rank where player = me;
    perform public.rb_test_check(m1 = m2, 'a repeated finish (same req) does not move the rank again');
end $$;

-- 3. the second placement game, then the checks that must refuse
do $$
declare g jsonb; gid uuid; trk integer; rs integer; rf integer; me uuid := '00000000-0000-4000-8000-00000000000a';
begin
    perform set_config('test.uid', me::text, false);
    g := public.rb_kart_ranked_start();
    gid := (g->>'gid')::uuid; trk := (g->>'track')::int;
    rs := public.rb_kart_ref_ms(trk, (g->>'slow')::int); rf := public.rb_kart_ref_ms(trk, (g->>'fast')::int);
    perform public.rb_test_check((g->>'placement')::int = 2, 'the second game is placement 2 of 3');
    perform public.rb_test_expect(format('select public.rb_kart_ranked_start()'), 'rb_ranked_open');
    -- the race must have been driven: a finish right after the start is refused (the elapsed-time check)
    perform public.rb_test_expect(format('select public.rb_kart_ranked_finish(%L, 87000, array[29000,29000,29000], array[%s,%s], ''req-x'')', gid, rs, rf),
                                  'rb_glitch');
    update public.rb_kart_ranked set started_at = now() - interval '5 minutes' where id = gid;
    perform public.rb_test_expect(format('select public.rb_kart_ranked_finish(%L, 87000, array[29000,29000,30000], array[%s,%s], ''req-x'')', gid, rs, rf),
                                  'rb_bad_time');
    perform public.rb_test_expect(format('select public.rb_kart_ranked_finish(%L, 60000, array[20000,20000,20000], array[%s,%s], ''req-x'')', gid, rs, rf),
                                  'rb_glitch');
    perform public.rb_test_expect(format('select public.rb_kart_ranked_finish(%L, 87000, array[29000,29000,29000], array[1000,%s], ''req-x'')', gid, rf),
                                  'rb_bad_time');
    perform public.rb_test_expect(format('select public.rb_kart_ranked_finish(%L, 87000, array[29000,29000,29000], array[%s,%s,%s], ''req-x'')', gid, rs, rf, rf),
                                  'rb_bad_time');
    perform public.rb_test_expect(format('select public.rb_kart_ranked_finish(%L, 87000, array[5000,41000,41000], array[%s,%s], ''req-x'')', gid, rs, rf),
                                  'rb_bad_time');
    perform public.rb_test_check((select state from public.rb_kart_ranked where id = gid) = 'open',
                                 'refused finishes leave the game open (nothing counted)');
end $$;

-- 4. leaving is an instant loss, and the game stays left
do $$
declare gid uuid; res jsonb; m0 numeric; me uuid := '00000000-0000-4000-8000-00000000000a';
begin
    perform set_config('test.uid', me::text, false);
    select mmr into m0 from public.rb_kart_rank where player = me;
    select id into gid from public.rb_kart_ranked where owner = me and state = 'open';
    res := public.rb_kart_ranked_leave(gid, 'req-leave-1');
    perform public.rb_test_check(res->>'state' = 'left' and (res->>'place')::int = 3, 'leaving is 3rd and the game is left');
    perform public.rb_test_check((res->>'mmr')::numeric < m0 and (res->>'mmr')::numeric >= 0,
        'leaving costs MMR (' || m0 || ' -> ' || (res->>'mmr') || ')');
    perform public.rb_test_expect(format('select public.rb_kart_ranked_leave(%L, ''req-leave-2'')', gid), 'rb_ranked_closed');
end $$;

-- 5. an old unfinished game (over 12 minutes) is a loss when a new game starts
do $$
declare g1 uuid; g2 jsonb; me uuid := '00000000-0000-4000-8000-00000000000b';
begin
    perform set_config('test.uid', me::text, false);
    g2 := public.rb_kart_ranked_start();
    g1 := (g2->>'gid')::uuid;
    update public.rb_kart_ranked set started_at = now() - interval '13 minutes' where id = g1;
    g2 := public.rb_kart_ranked_start();
    perform public.rb_test_check((select state from public.rb_kart_ranked where id = g1) = 'expired',
                                 'the stale game expires as a loss');
    perform public.rb_test_check((select losses from public.rb_kart_rank where player = me) = 1,
                                 'the expired game counts as a loss');
    perform public.rb_test_check((g2->>'state') = 'open', 'a new game starts after the old one expired');
end $$;

-- 6. the checkpoint: the admin sets 1200 (the checkpoint is 500 for it, then 1150 for 1200); a leave cannot go under 1150
do $$
declare g jsonb; res jsonb; gid uuid; me uuid := '00000000-0000-4000-8000-0000000000ad';
begin
    perform set_config('test.uid', me::text, false);
    perform public.rb_admin_dev('kmmr', 1200);
    perform public.rb_test_check((select checkpoint from public.rb_kart_rank where player = me) = 1150,
                                 'admin 1200 MMR sets the checkpoint to 1150 (Master 1)');
    g := public.rb_kart_ranked_start();
    gid := (g->>'gid')::uuid;
    perform public.rb_test_check((g->>'slow')::int = 1000 and (g->>'fast')::int = 1500, 'bots for 1200 are 1000 and 1500');
    res := public.rb_kart_ranked_leave(gid, 'req-cp-1');
    perform public.rb_test_check((res->>'mmr')::numeric = 1150, 'a leave from 1200 stops at the checkpoint 1150 (' || (res->>'mmr') || ')');
end $$;

-- 7. Rubenite: uncapped above 2000, and it can fall back to 1150 (no checkpoint between Master and Rubenite)
do $$
declare g jsonb; res jsonb; gid uuid; me uuid := '00000000-0000-4000-8000-0000000000ad';
begin
    perform set_config('test.uid', me::text, false);
    perform public.rb_admin_dev('kmmr', 2600);
    g := public.rb_kart_ranked_start();
    gid := (g->>'gid')::uuid;
    update public.rb_kart_ranked set started_at = now() - interval '5 minutes' where id = gid;
    -- 1 s slower than the World Champion on this circuit (the server picks the circuit at random)
    res := public.rb_kart_ranked_finish(gid, (g->>'wc_ms')::int + 1000,
        array[((g->>'wc_ms')::int + 1000) / 3, ((g->>'wc_ms')::int + 1000) / 3,
              (g->>'wc_ms')::int + 1000 - 2 * (((g->>'wc_ms')::int + 1000) / 3)],
        array[public.rb_kart_ref_ms((g->>'track')::int, (g->>'slow')::int), public.rb_kart_ref_ms((g->>'track')::int, (g->>'fast')::int)], 'req-r-1');
    perform public.rb_test_check((res->>'mmr')::numeric > 2600, 'Rubenite can go above 2600 (' || (res->>'mmr') || ')');
    perform public.rb_admin_dev('kmmr', 1160);
    perform public.rb_test_check((select checkpoint from public.rb_kart_rank where player = me) = 1150, 'checkpoint is 1150 at 1160');
    g := public.rb_kart_ranked_start();
    res := public.rb_kart_ranked_leave((g->>'gid')::uuid, 'req-r-2');
    perform public.rb_test_check((res->>'mmr')::numeric = 1150, 'a Rubenite-level fall stops at 1150 (' || (res->>'mmr') || ')');
end $$;

-- 8. the app cannot call the helpers that end games, and the room levels are checked
do $$
begin
    perform public.rb_test_check(not has_function_privilege('authenticated',
        'public.rb_kart_ranked_apply(public.rb_kart_ranked, integer, integer, integer, integer, boolean, text)', 'EXECUTE'),
        'authenticated cannot call rb_kart_ranked_apply');
    perform public.rb_test_check(not has_function_privilege('anon',
        'public.rb_kart_ranked_apply(public.rb_kart_ranked, integer, integer, integer, integer, boolean, text)', 'EXECUTE'),
        'anon cannot call rb_kart_ranked_apply');
    perform public.rb_test_check(pg_get_functiondef('public.rb_kart_settle(uuid)'::regprocedure) like '%elo >= 3000%'
        and pg_get_functiondef('public.rb_kart_settle(uuid)'::regprocedure) not like '%elo >= 5000%',
        'the World Champion bonus in settle is 3000');
    perform public.rb_test_check(pg_get_functiondef('public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean, integer[])'::regprocedure) like '%rb_kart_level_ok%',
        'rb_kart_create checks the new level list');
    perform public.rb_test_check(public.rb_kart_ref_ms(0, 3000) = 72540 and (select count(*) from public.rb_kart_bot_ref) = 39,
        'reference times: World Champion 72.54 s on track 0, 39 rows');
end $$;

-- 9. profile badge: one choice, a rank only once placed
do $$
declare me uuid := '00000000-0000-4000-8000-00000000000a'; res json; adm uuid := '00000000-0000-4000-8000-0000000000ad';
begin
    perform set_config('test.uid', me::text, false);
    perform public.rb_test_expect('select public.rb_show_badge_set(''karting'')', 'rb_unranked');
    perform public.rb_test_expect('select public.rb_show_badge_set(''hoops'')', 'rb_unranked');
    perform public.rb_test_expect('select public.rb_show_badge_set(''gold'')', 'rb_bad_choice');
    res := public.rb_show_badge_set('xp');
    perform public.rb_test_check((res::jsonb->>'show') = 'xp', 'the XP badge can always be shown');
    perform set_config('test.uid', adm::text, false);
    perform public.rb_admin_dev('kplacements', 3);
    res := public.rb_show_badge_set('karting');
    perform public.rb_test_check((res::jsonb->>'show') = 'karting'
        and (select show_badge from public.profiles where id = adm) = 'karting', 'a placed karting rank can be shown');
    perform public.rb_test_expect('select public.rb_show_badge_set(''hoops'')', 'rb_unranked');
end $$;

-- 10. the top list, the history and the admin wins and losses
do $$
declare adm uuid := '00000000-0000-4000-8000-0000000000ad'; top jsonb; hist jsonb; info jsonb;
begin
    perform set_config('test.uid', adm::text, false);
    top := public.rb_kart_ranked_top();
    perform public.rb_test_check(jsonb_array_length(top) >= 1 and top->0->>'name' = 'admin', 'the top list shows the placed admin first');
    perform public.rb_admin_dev('kwins', 7);
    perform public.rb_admin_dev('klosses', 4);
    info := public.rb_kart_ranked_info();
    perform public.rb_test_check((info->>'wins')::int = 7 and (info->>'losses')::int = 4, 'admin sets karting wins and losses');
    perform set_config('test.uid', '00000000-0000-4000-8000-00000000000a', false);
    hist := public.rb_kart_ranked_history();
    perform public.rb_test_check(jsonb_array_length(hist) >= 2, 'history lists the finished races of alpha (' || jsonb_array_length(hist) || ')');
end $$;

-- 11. the new room levels: 300, 2750 and 3000 are accepted; 2600 and 5000 are not
do $$
declare me uuid := '00000000-0000-4000-8000-00000000000a';
begin
    perform set_config('test.uid', me::text, false);
    perform public.rb_test_check(not public.rb_kart_level_ok(2600) and not public.rb_kart_level_ok(5000)
        and public.rb_kart_level_ok(300) and public.rb_kart_level_ok(2750) and public.rb_kart_level_ok(3000),
        'the level list: 300, 2750, 3000 in; 2600, 5000 out');
end $$;

-- 12. the profile shows the chosen badge; xp when the rank is not placed
do $$
declare adm uuid := '00000000-0000-4000-8000-0000000000ad'; me uuid := '00000000-0000-4000-8000-00000000000a'; pr json; mine jsonb;
begin
    perform set_config('test.uid', me::text, false);
    pr := public.rb_profile('admin');
    perform public.rb_test_check((pr->'show'->>'kind') = 'karting' and (pr->'show'->>'mmr')::numeric > 0,
                                 'another player sees the admin karting rank on the profile');
    pr := public.rb_profile('alpha');
    perform public.rb_test_check((pr->'show'->>'kind') = 'xp', 'alpha shows the XP badge');
    mine := public.rb_show_badge_get();
    perform public.rb_test_check(mine->>'choice' = 'xp' and mine->>'kind' = 'xp', 'rb_show_badge_get returns your choice');
end $$;

-- 13. a wrecked bot (no time) counts behind you
do $$
declare g jsonb; gid uuid; res jsonb; trk integer; me uuid := '00000000-0000-4000-8000-00000000000b';
begin
    perform set_config('test.uid', me::text, false);
    select id into gid from public.rb_kart_ranked where owner = me and state = 'open';
    select track into trk from public.rb_kart_ranked where id = gid;
    update public.rb_kart_ranked set started_at = now() - interval '5 minutes' where id = gid;
    -- 6 s slower than the fast bot's reference: behind the fast bot, ahead of the wrecked one
    res := public.rb_kart_ranked_finish(gid, public.rb_kart_ref_ms(trk, 300) + 6000,
        array[(public.rb_kart_ref_ms(trk, 300) + 6000) / 3, (public.rb_kart_ref_ms(trk, 300) + 6000) / 3,
              (public.rb_kart_ref_ms(trk, 300) + 6000) - 2 * ((public.rb_kart_ref_ms(trk, 300) + 6000) / 3)],
        array[null, public.rb_kart_ref_ms(trk, 300)]::integer[], 'req-wreck');
    perform public.rb_test_check((res->>'place')::int = 2, 'a wrecked slow bot is behind you, the fast one ahead: 2nd');
    perform public.rb_test_check(jsonb_array_length(public.rb_kart_ranked_history()) >= 1
        and (public.rb_kart_ranked_history()->0 ? 'before'), 'history has the graph keys (t, before, delta, won)');
end $$;

-- 9. the admin sets a decimal karting rating (kept to 4 places); the checkpoint follows it (1234.5 is Master 1: 1150)
do $$
declare me uuid := '00000000-0000-4000-8000-0000000000ad'; m numeric; cp integer;
begin
    perform set_config('test.uid', me::text, false);
    perform public.rb_admin_kart_mmr(1234.56789);
    select mmr, checkpoint into m, cp from public.rb_kart_rank where player = me;
    perform public.rb_test_check(m = 1234.5679, 'admin decimal MMR is kept to 4 places (' || m || ')');
    perform public.rb_test_check(cp = 1150, 'the checkpoint for 1234.57 is 1150 (' || cp || ')');
    perform public.rb_admin_kart_mmr(120.5);
    select checkpoint into cp from public.rb_kart_rank where player = me;
    perform public.rb_test_check(cp = 0, 'an admin MMR of 120.5 clears the checkpoint (' || cp || ')');
end $$;
