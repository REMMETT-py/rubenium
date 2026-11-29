drop function if exists public.rb_admin_dev(text, bigint);
update public.rb_ach_defs set goal = 1500 where id = 'wave:7';
update public.rb_ach_defs set goal = 2500 where id = 'wave:9';
update public.rb_catalog set rarity = 'exotic' where kind = 'anim' and base ~ '^(blackhole|warp|shatter|eclipse)';
update public.rb_config set value = case key
  when 'tier_at_1' then 200000 when 'tier_at_2' then 1500000 when 'tier_at_3' then 10000000 when 'tier_at_4' then 60000000
  when 'tier_x_1' then 1.4 when 'tier_x_2' then 2.0 when 'tier_x_3' then 3.0 when 'tier_x_4' then 4.5 end
 where key in ('tier_at_1','tier_at_2','tier_at_3','tier_at_4','tier_x_1','tier_x_2','tier_x_3','tier_x_4');
alter table public.rb_hoops_rank drop column if exists ban_until;
