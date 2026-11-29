-- Undo 104_v11_economy.sql: the old levels (items count, lower thresholds). Levels stay reset.
begin;
insert into public.rb_config (key, value) values
    ('tier_at_1', 50000), ('tier_at_2', 250000), ('tier_at_3', 1000000), ('tier_at_4', 5000000),
    ('tier_x_1', 1.3), ('tier_x_2', 1.8), ('tier_x_3', 2.6), ('tier_x_4', 4.0)
on conflict (key) do update set value = excluded.value;
commit;
