-- Rubenium 11.6: four new animations, each in Original, Gold and Prismatic.
-- Galaxy Swirl, Thunder Strike and Hologram are Legendary (epic); Blossom is Epic (special).
begin;
insert into public.rb_catalog (id, kind, base, variant, rarity, price, value, tradeable, cls, worth, weight, limited)
select 'anim:' || d.name || case when f.fin = '' then '' else '-' || f.fin end,
       'anim', d.name || case when f.fin = '' then '' else '-' || f.fin end, '', d.rarity,
       (d.price * f.mult)::int, (d.price * f.mult / 20)::int, true, 0, (d.price * f.mult)::int,
       case when f.fin = '' then 1 else 0.1 end, false
  from (values ('galaxy', 'epic', 150000), ('storm', 'epic', 60000), ('hologram', 'epic', 60000), ('sakura', 'special', 25000)) d(name, rarity, price)
  cross join (values ('', 1), ('gold', 4), ('prismatic', 8)) f(fin, mult)
on conflict (id) do nothing;
commit;
