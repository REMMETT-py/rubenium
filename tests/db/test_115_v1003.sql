-- 10.0.3 (102): free games share an hourly and a daily allowance, the free spin never gives its smallest prize twice
-- in a row, the new titles can be worn, and the Hoops and Hours boards answer.
begin;
do $$
declare a uuid := t.player('Farmer', 1000, 0); b uuid := t.player('Spinner', 1000, 0); c jsonb; got integer; total bigint := 0;
        i integer; r jsonb; prev integer := -1; zeros integer := 0; err text;
begin
    -- a Poor player (cap_x 2, mult 1): 1 500 an hour, 5 000 a day
    c := public.rb_free_caps(a);
    assert (c ->> 'hour_cap')::int = 1500 and (c ->> 'day_cap')::int = 5000, 'caps for Poor: ' || c::text;
    for i in 1 .. 40 loop
        total := total + public.rb_skill_pay(a, 'timing', 120);
    end loop;
    assert total = 1500, 'the hour stops the pay at 1 500: ' || total;
    assert t.coins(a) = 2500, 'paid exactly the allowance: ' || t.coins(a);
    got := public.rb_game_pay(a, 'park', 100);
    assert got = 0, 'the other free games share it: ' || got;
    c := public.rb_free_caps(a);
    assert (c ->> 'left')::int = 0 and (c ->> 'hour_resets')::int between 3500 and 3600, 'nothing left this hour: ' || c::text;
    -- an hour later the hour is free again, the day keeps counting
    update public.rb_free_log set at = at - interval '61 minutes' where owner = a;
    c := public.rb_free_caps(a);
    assert (c ->> 'hour_left')::int = 1500 and (c ->> 'day')::int in (0, 1500), 'a new hour: ' || c::text;
    -- turned off: no limit
    update public.rb_config set value = 0 where key = 'free_hour_cap';
    update public.rb_config set value = 0 where key = 'free_day_cap';
    assert public.rb_free_take(a, 'timing', 50000) = 50000, 'off means off';
    update public.rb_config set value = 750 where key = 'free_hour_cap';
    update public.rb_config set value = 2500 where key = 'free_day_cap';

    -- the free spin: never the smallest prize twice in a row
    for i in 1 .. 150 loop
        reset role;
        update public.profiles set spin_at = null where id = b;
        perform t.act(b);
        r := public.rb_spin();
        if (r ->> 'slot')::int = 0 then
            zeros := zeros + 1;
            assert prev <> 0, 'smallest prize twice in a row';
        end if;
        prev := (r ->> 'slot')::int;
        assert jsonb_array_length(r -> 'slots') = 10 and (r -> 'slots' ->> 0)::int >= 250 and (r -> 'slots' ->> 6)::int >= 10000, 'new slices: ' || r::text;
    end loop;
    assert zeros between 3 and 45, 'the smallest prize still comes up sometimes: ' || zeros;

    -- titles and boards
    r := public.rb_titles_set(array['rank:kart', 'rank:hoops', 'rank:maze']);
    assert r -> 'titles' ? 'rank:hoops', 'new titles can be worn: ' || r::text;
    err := t.try('select public.rb_titles_set(array[''rank:league''])');
    assert err like '%rb_bad_choice%', 'unknown titles are refused: ' || err;
    if to_regclass('public.rb_ach') is not null and to_regclass('public.rb_c4') is not null then   -- live-only tables
        r := public.rb_leaders('hoops', false)::jsonb;
        assert r ? 'top', 'a Hoops board: ' || r::text;
        r := public.rb_leaders('hours', false)::jsonb;
        assert r -> 'me' ? 'mins', 'hours carry minutes: ' || r::text;
    end if;
    r := public.rb_free_state();
    assert r ? 'hour_left' and r ? 'day_left', 'the app can ask what is left: ' || r::text;
    reset role;
    assert (select count(*) from unnest(public.rb_title_kinds()) k where k = any (array['kart', 'hoops', 'maze', 'tri', 'c4'])) = 5,
           'kinds listed';
    if to_regclass('public.rb_c4') is not null then
        perform public.rb_ranks();
    end if;
end $$;
rollback;
