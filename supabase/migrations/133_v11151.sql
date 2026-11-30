-- 11.15.1: coins you can take out of R-Extraction per day = 50 000
insert into public.rb_config (key, value) values ('ext_out_cap', 50000)
on conflict (key) do update set value = excluded.value;

-- 11.15.1/2: a player can hold up to 50 keys (every tier)
update public.rb_config set value = 50 where key in ('key_cap', 'key_cap_0', 'key_cap_1', 'key_cap_2', 'key_cap_3', 'key_cap_4');
