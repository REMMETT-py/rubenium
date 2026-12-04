-- 13.15 advent calendar: any missed door can be opened any time up to today, and every prize after day 5 is bigger.
create or replace function public.rb_advent_claim(which integer)
returns json language plpgsql security definer set search_path to '' as $f$
declare p public.profiles%rowtype; d public.rb_advent%rowtype; today integer := public.rb_advent_day(); it text; cs text;
        given jsonb := '[]'::jsonb; new_id uuid;
begin
    p := public.rb_lock_me();
    perform public.rb_need_feature('advent');
    select * into d from public.rb_advent where day = which;
    if not found then raise exception 'rb_bad_choice'; end if;
    if today = 0 or which > today then          -- 13.15: a missed door can be opened later (no more "this door was for ...")
        raise exception 'rb_too_soon';
    end if;
    insert into public.rb_advent_claims (owner, day) values (p.id, which) on conflict do nothing;
    if not found then raise exception 'rb_already_claimed'; end if;
    perform public.rb_pay(p.id, d.coins, d.keys, 'advent', which::text);
    foreach it in array d.items loop
        new_id := public.rb_give(p.id, it, 'advent');
        given := given || jsonb_build_object('id', new_id, 'item', it);
    end loop;
    foreach cs in array d.cases loop
        perform public.rb_stock_add(p.id, cs, 1);
    end loop;
    perform public.rb_xp_add(p.id, case when d.big then 500 else 100 end, 'advent', which::text, false);
    return json_build_object('reward', public.rb_advent_reward(d), 'given', given, 'coins', p.coins + d.coins, 'keys', p.keys + d.keys);
end $f$;

create or replace function public.rb_advent()
returns json language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); p public.profiles%rowtype; today integer := public.rb_advent_day();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into p from public.profiles where id = me;
    return json_build_object('today', today, 'admin', p.admin,
        'open', p.admin or now() < timestamp '2027-01-01 00:00' at time zone 'Europe/Paris',
        'locked', not public.rb_feature_open('advent'),
        'catchup', true,
        'starts_in', case when today = 0 and now() < timestamp '2026-12-01 00:00' at time zone 'Europe/Paris'
                          then ceil(extract(epoch from (timestamp '2026-12-01 00:00' at time zone 'Europe/Paris' - now())))::int end,
        'days', (select json_agg(json_build_object('day', a.day, 'big', a.big,
                    'claimed', exists (select 1 from public.rb_advent_claims c where c.owner = me and c.day = a.day),
                    'reward', case when p.admin or a.day = 1
                                     or exists (select 1 from public.rb_advent_claims c where c.owner = me and c.day = a.day)
                                   then public.rb_advent_reward(a) end) order by a.day)
                 from public.rb_advent a));
end $f$;

-- bigger prizes from day 6 (days 1-5 stay as they are)
update public.rb_advent set coins = case day
    when 6 then 2500  when 9 then 3500  when 13 then 5000 when 16 then 7000 when 20 then 10000 when 24 then 15000
    when 7 then 1500  when 10 then 2000 when 12 then 2500 when 14 then 3000 when 17 then 3500 when 19 then 4000 when 21 then 5000
    when 11 then 3000 when 18 then 4000 when 23 then 6000
    when 25 then 50000 else coins end,
  keys = case day when 8 then 8 when 15 then 12 when 22 then 15 when 25 then 15 when 23 then 2 else keys end,
  cases = case day when 11 then array['giftbox','giftbox','giftbox'] when 18 then array['winter','winter','winter']
                   when 23 then array['giftbox','giftbox','giftbox','giftbox','giftbox'] when 25 then array['winter','winter','winter','winter','winter'] else cases end
where day >= 6;

-- 13.15 karting: the bots at each rank are tougher (no rank reset, no threshold change). The opponents sit above you by
-- an offset that grows with your rating (0 at the start, +450 from 1 285): at Master 1 you now face Level 1500 and 2000.
create or replace function public.rb_kart_pick_bots(m numeric)
returns integer[] language plpgsql immutable set search_path to '' as $f$
declare slow integer; fast integer; base numeric;
begin
    if m is null or m < 150 then return array[300, 750]; end if;
    if m >= 2000 then return array[2750, 3000]; end if;
    base := m + least(450, m * 0.35);
    select max(l.v) into slow from (select unnest(array[100, 300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750]) as v) l
     where l.v <= least(base, 2750);
    select min(l.v) into fast from (select unnest(array[300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750, 3000]) as v) l
     where l.v >= base + 300;
    return array[coalesce(slow, 300), coalesce(fast, 3000)];
end $f$;
