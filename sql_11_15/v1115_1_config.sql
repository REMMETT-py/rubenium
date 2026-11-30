-- 11.15.1: coins you can take out of R-Extraction per day = 50 000
insert into public.rb_config (key, value) values ('ext_out_cap', 50000)
on conflict (key) do update set value = excluded.value;

-- 11.15.1/2: a player can hold up to 50 keys (every tier)
update public.rb_config set value = 50 where key in ('key_cap', 'key_cap_0', 'key_cap_1', 'key_cap_2', 'key_cap_3', 'key_cap_4');

-- 11.15.2: new items: a Chronometer (exact time, utility) and three mobility items (a short burst of speed)
insert into public.rb_ext_items (item, kind, tier, price, sell, lvl, stack) values
    ('chrono', 'tool', 'rare', 240, 80, 0, 1),
    ('springs', 'boost', 'rare', 420, 140, 0, 1),
    ('skates', 'boost', 'special', 900, 300, 1, 1),
    ('hover', 'boost', 'epic', 1800, 600, 2, 1)
on conflict (item) do update set kind = excluded.kind, tier = excluded.tier, price = excluded.price, sell = excluded.sell, lvl = excluded.lvl, stack = excluded.stack;
