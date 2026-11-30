-- 11.15.1: coins you can take out of R-Extraction per day = 50 000
insert into public.rb_config (key, value) values ('ext_out_cap', 50000)
on conflict (key) do update set value = excluded.value;
