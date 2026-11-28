-- 10.0.3 (104): Karting: always 3 laps, only the real bot levels (World Champion at 5000), its time floor and prize,
-- time boards straight from the races (no replays kept).
begin;
update public.rb_config set value = extract(epoch from now())::bigint - 60 where key = 'board_from';   -- (made a moment ago)
do $$
declare pa uuid := t.player('KartQ', 1000, 0); pb uuid := t.player('KartR', 1000, 0); r jsonb; rid uuid; err text; c0 bigint;
begin
    -- an old app asks for 2 laps and a bot at 1100: 3 laps, Racer (1000)
    perform t.act(pa);
    r := public.rb_kart_create(1, 0, 2, 1100, true, true, true, true);
    rid := (r ->> 'id')::uuid;
    reset role;
    assert (r ->> 'laps')::int = 3, 'always 3 laps: ' || r::text;
    assert (r ->> 'bot_elo')::int = 1000, 'nearest level: ' || r::text;
    update public.rb_kart_rooms set state = 'cancelled' where id = rid;
    assert public.rb_kart_level(2400) = 2500 and public.rb_kart_level(250) = 100 and public.rb_kart_level(350) = 500
       and public.rb_kart_level(4000) = 2500 and public.rb_kart_level(9000) = 5000, 'levels';
    -- World Champion: a room with the bot at 5000
    perform t.act(pa);
    r := public.rb_kart_create(1, 0, 3, 5000, true, true, true, true);
    rid := (r ->> 'id')::uuid;
    reset role;
    assert (r ->> 'bot_elo')::int = 5000, 'world champion: ' || r::text;
    update public.rb_kart_rooms set go_at = now() - interval '200 seconds' where id = rid;
    -- its time (75.9 s on Sunset Bay) is under the other bots' floor (80 % of 3 x 31.591 = 75.8 s is close): 70 % for it
    perform t.act(pa);
    perform public.rb_kart_ping(rid, '[[0, 150.0, 1, 2, 0, 0, 0, 0, 100, 0, 0, 50, 100, 0, 0, 0]]'::jsonb);   -- still racing
    r := public.rb_kart_finish(rid, 72000, array[24000, 24000, 24000], 24000, 0, 0, 9, 0, true);
    reset role;
    assert (select bot_ms from public.rb_kart_rooms where id = rid) = 72000, 'champion time kept';
    perform t.act(pa);
    err := t.try(format('select public.rb_kart_finish(%L, 72000, array[24000,24000,24000], 24000, 0, 0, 0, 0, false)', rid));
    reset role;
    assert err like '%rb_too_fast%', 'players keep their floor: ' || err;
    perform t.act(pa);
    r := public.rb_kart_finish(rid, 95000, array[32000, 31500, 31500], 31500, 0, 0, 2, 0, false);
    reset role;
    assert r ->> 'state' = 'done', 'settled: ' || r::text;
    assert (r ->> 'bot_place')::int = 1, 'the champion wins';
    -- the board: the race is on it with nothing else sent
    perform t.act(pb);
    r := public.rb_kart_times(0);
    reset role;
    assert jsonb_array_length(r -> 'top') >= 1 and (r -> 'top' -> 0 ->> 'ms')::int = 95000, 'board from the race: ' || r::text;
    assert (r -> 'top' -> 0 ->> 'me')::boolean = false and r -> 'mine' = 'null'::jsonb, 'not mine';
    perform t.act(pa);
    r := public.rb_kart_times(0);
    assert (r -> 'mine' ->> 'rank')::int = 1 and (r -> 'mine' ->> 'ms')::int = 95000, 'mine: ' || r::text;
    r := public.rb_kart_ghost_save(rid, repeat('x', 100));
    assert (r ->> 'saved')::boolean = false, 'no replay kept';
    err := t.try(format('select public.rb_kart_ghost(%L)', rid));
    reset role;
    assert err like '%rb_duel_gone%', 'no replay to load: ' || err;
    assert to_regclass('public.rb_kart_ghosts') is null, 'replays table gone';
    -- beating the champion pays 5 000 (here: a made-up race where the player is first)
    perform t.act(pb);
    r := public.rb_kart_create(1, 1, 3, 5000, true, true, true, true);
    rid := (r ->> 'id')::uuid;
    reset role;
    update public.rb_kart_rooms set go_at = now() - interval '200 seconds' where id = rid;
    update public.rb_config set value = 100000 where key = 'kart_cap';
    c0 := t.coins(pb);
    perform t.act(pb);
    perform public.rb_kart_ping(rid, '[[0, 150.0, 1, 2, 0, 0, 0, 0, 100, 0, 0, 50, 100, 0, 0, 0]]'::jsonb);   -- still racing
    r := public.rb_kart_finish(rid, 120000, array[40000, 40000, 40000], 40000, 0, 0, 0, 0, true);
    r := public.rb_kart_finish(rid, 100000, array[34000, 33000, 33000], 33000, 0, 0, 0, 0, false);
    reset role;
    assert r ->> 'state' = 'done' and (r -> 'players' -> 0 ->> 'place')::int = 1, 'player first: ' || r::text;
    assert (r -> 'players' -> 0 ->> 'paid')::int >= 5000, 'beating the champion pays: ' || r::text;
end $$;
rollback;
