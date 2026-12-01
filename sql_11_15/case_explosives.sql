-- 11.15  Case Explosives, cheaper keys, no free hourly keys, better wheel and scratch key prizes.
-- Safe to run more than once.

-- ------------------------------------------------------------------ Case Explosives
-- Price = 30% of the shop price of every case you own + 60 coins per case; every donated key takes 3% off (at most 50 keys, and the discount stops at 90%).
create or replace function public.rb_explosive_quote(donate integer default 0) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); n_all integer; n_keys integer; base bigint; full_ bigint; d integer; price bigint; k integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select coalesce(sum(s.n), 0), coalesce(sum(case when public.rb_case_keyless(c) then 0 else s.n end), 0),
           coalesce(sum(s.n::bigint * c.price), 0)
      into n_all, n_keys, base
      from public.rb_case_stock s join public.rb_cases c on c.id = s.case_id where s.owner = me and s.n > 0;
    full_ := case when n_all = 0 then 0 else greatest(200, round((base * 0.30 + 60.0 * n_all) / 10) * 10) end;
    select keys into k from public.profiles where id = me;
    d := greatest(0, least(coalesce(donate, 0), 50, coalesce(k, 0)));
    price := case when n_all = 0 then 0 else greatest(200, round(full_ * (1 - least(0.9, 0.03 * d)) / 10) * 10) end;
    return jsonb_build_object('cases', n_all, 'kinds', (select count(*) from public.rb_case_stock where owner = me and n > 0),
                              'keys_saved', n_keys, 'full', full_, 'price', price, 'donated', d, 'max_donate', least(50, coalesce(k, 0)),
                              'per_key', round(full_ * 0.03), 'limit', 300);
end $$;

create or replace function public.rb_explosive_use(donate integer, req text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare p public.profiles%rowtype; res jsonb; q jsonb; price bigint; d integer; c public.rb_cases%rowtype; st record; dr record;
        left_ integer := 300; take integer; i integer; coins_total bigint := 0; cp text; coupons jsonb := '[]'::jsonb;
        groups jsonb := '[]'::jsonb; its jsonb; acc jsonb; cc bigint; opened integer := 0; worth bigint;
begin
    p := public.rb_lock_me();
    res := public.rb_done(p.id, req);
    if res is not null then return res; end if;
    perform public.rb_need_feature('cases');
    q := public.rb_explosive_quote(donate);
    if (q ->> 'cases')::int < 1 then raise exception 'rb_case_none'; end if;
    price := (q ->> 'price')::bigint; d := (q ->> 'donated')::int;
    if p.coins < price then raise exception 'rb_not_enough'; end if;
    perform public.rb_pay(p.id, -price::int, -d, 'explosive', d::text);
    for st in select s.case_id, s.n from public.rb_case_stock s join public.rb_cases cc2 on cc2.id = s.case_id
               where s.owner = p.id and s.n > 0 order by cc2.price desc, cc2.id loop
        exit when left_ < 1;
        select * into c from public.rb_cases where id = st.case_id;
        take := least(st.n, left_);
        update public.rb_case_stock set n = n - take where owner = p.id and case_id = c.id;
        left_ := left_ - take; opened := opened + take; cc := 0;
        acc := '[]'::jsonb;
        for i in 1 .. take loop
            dr := public.rb_case_drop(c);
            if dr.tier = 0 then
                cc := cc + dr.coins;
            else
                perform public.rb_give(p.id, dr.item, 'case:' || c.id);
                acc := acc || jsonb_build_object('item', dr.item, 'tier', dr.tier, 'cls', dr.klass);
            end if;
            if public.rb_rand() < 0.04 then
                cp := public.rb_coupon_pick(array[7000, 2200, 700, 100]);
                perform public.rb_give(p.id, cp, 'case:' || c.id);
                coupons := coupons || to_jsonb(cp);
            end if;
        end loop;
        if cc > 0 then perform public.rb_pay(p.id, least(cc, 2000000000)::int, 0, 'case_coins', c.id); end if;
        coins_total := coins_total + cc;
        insert into public.rb_case_stats as s2 (owner, case_id, opens) values (p.id, c.id, take)
            on conflict (owner, case_id) do update set opens = s2.opens + take;
        select coalesce(jsonb_agg(jsonb_build_object('item', x.item, 'n', x.n, 'tier', x.tier, 'cls', x.cls, 'worth', x.w)
                                  order by x.w desc, x.item), '[]'::jsonb)
          into its
          from (select r ->> 'item' item, count(*) n, max((r ->> 'tier')::int) tier, max((r ->> 'cls')::int) cls, coalesce(max(k.worth), 0) w
                  from jsonb_array_elements(acc) r left join public.rb_catalog k on k.id = r ->> 'item' group by r ->> 'item') x;
        select coalesce(sum((e ->> 'worth')::bigint * (e ->> 'n')::int), 0) into worth from jsonb_array_elements(its) e;
        insert into public.rb_rounds (owner, game, bet, secret, open, paid)
            values (p.id, 'case:' || c.id, c.price * take, jsonb_build_object('explosive', true, 'n', take), false, cc + worth);
        groups := groups || jsonb_build_object('case', c.id, 'n', take, 'price', c.price, 'coins', cc, 'items', its, 'worth', worth);
    end loop;
    select * into p from public.profiles where id = p.id;
    return public.rb_remember(p.id, req, jsonb_build_object('groups', groups, 'opened', opened, 'coins_won', coins_total,
        'paid', price, 'donated', d, 'coins', p.coins, 'keys', p.keys, 'coupons', coupons, 'left', (q ->> 'cases')::int - opened));
end $$;

revoke all on function public.rb_explosive_quote(integer) from public, anon;
revoke all on function public.rb_explosive_use(integer, text) from public, anon;
grant execute on function public.rb_explosive_quote(integer) to authenticated;
grant execute on function public.rb_explosive_use(integer, text) to authenticated;

-- ------------------------------------------------------------------ keys: forge cheaper, no free hourly keys
insert into public.rb_config (key, value) values ('forge_pct', 0.002), ('forge_min', 100)
    on conflict (key) do update set value = excluded.value;

create or replace function public.rb_hourly_keys() returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
    raise exception 'rb_too_soon';                      -- 11.15: the free hourly keys are gone
end $$;

create or replace function public.rb_forge_state(who uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
    with t as (select (public.rb_tier(who) ->> 'tier')::int as tier),
         d as (select coalesce(public.rb_cfg('forge_day_' || t.tier), public.rb_cfg('forge_day'), 5)::int as cap from t)
    select jsonb_build_object(
        'price', greatest(coalesce(public.rb_cfg('forge_min'), 100)::bigint,
                          (round(public.rb_wealth(who) * coalesce(public.rb_cfg('forge_pct'), 0.002) / 10) * 10)::bigint),
        'cap', d.cap,
        'left', greatest(0, d.cap - (select count(*)::int from public.rb_ledger l
              where l.owner = who and l.reason = 'forge' and l.at >= public.rb_forge_from())),
        'resets', greatest(0, ceil(extract(epoch from (public.rb_forge_from() + interval '12 hours' - now()))))::int)
    from d $$;

-- ------------------------------------------------------------------ wheel: more keys (the key slot now gives 2, and comes up more)
create or replace function public.rb_spin_table(m numeric) returns jsonb
language sql immutable set search_path = '' as $$
    select jsonb_build_object(
        'slots', jsonb_build_array(public.rb_scaled(250, m), public.rb_scaled(500, m), public.rb_scaled(750, m),
                                   public.rb_scaled(1000, m), public.rb_scaled(2000, m), public.rb_scaled(4000, m),
                                   public.rb_scaled(10000, m), -1, -2, -3),
        'odds', jsonb_build_array(1200, 1800, 1500, 1200, 800, 350, 100, 1900, 550, 600)) $$;

create or replace function public.rb_spin() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare p public.profiles%rowtype; r integer; prize jsonb; q public.profiles%rowtype; t jsonb; slots integer[]; odds integer[];
        last_won integer; last_slot integer;
begin
    p := public.rb_lock_me();
    perform public.rb_need_feature('wheel');
    if p.spin_prize is not null then perform public.rb_spin_pay(p, p.spin_prize); end if;
    if p.spin_at is not null and now() < p.spin_at + make_interval(hours => public.rb_cfg('spin_hours')::int) then
        raise exception 'rb_too_soon';
    end if;
    t := public.rb_spin_table(public.rb_tier_mult(p.id));
    select array_agg(x::int order by n) into slots from jsonb_array_elements_text(t -> 'slots') with ordinality a(x, n);
    select array_agg(x::int order by n) into odds from jsonb_array_elements_text(t -> 'odds') with ordinality a(x, n);
    select (s.secret ->> 'slot')::int, s.paid into last_slot, last_won
      from public.rb_rounds s where s.owner = p.id and s.game = 'spin' order by s.at desc limit 1;
    if last_slot = 0 or (last_slot is null and last_won is not null and last_won > 0 and last_won <= slots[1]) then
        odds[1] := 0;
    end if;
    r := case when p.rig_gold then 8 else public.rb_roll(odds) end;
    r := coalesce((select least(9, greatest(0, v)) from (select (public.rb_rig_take(p.id, 'wheel', '') ->> 'slot')::int v) s
                   where v is not null), r);
    if p.rig_gold then update public.profiles set rig_gold = false where id = p.id; end if;
    prize := jsonb_build_object('slot', r, 'won', greatest(slots[r + 1], 0), 'won_keys', case when slots[r + 1] = -1 then 2 else 0 end,
                                'gold', slots[r + 1] = -2,
                                'coupon', case when slots[r + 1] = -3 then public.rb_coupon_pick(array[6500, 2700, 700, 100]) end);
    update public.profiles set spin_at = now() where id = p.id;
    perform public.rb_spin_pay(p, prize);
    select * into q from public.profiles where id = p.id;
    return prize || jsonb_build_object('collected', true, 'coins', q.coins, 'keys', q.keys, 'gold_wheels', q.gold_wheels,
                                       'slots', t -> 'slots');
end $$;

-- ------------------------------------------------------------------ scratch cards: keys on most tiers
create or replace function public.rb_scratch() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare p public.profiles%rowtype; roll double precision; tier text; c integer := 0; k integer := 0; g integer := 0; cp text;
        m numeric;
begin
    p := public.rb_lock_me();
    perform public.rb_need_feature('scratch');
    if p.scratch_at is not null and now() < p.scratch_at + make_interval(hours => public.rb_cfg('scratch_hours')::int) then
        raise exception 'rb_wait';
    end if;
    m := public.rb_tier_mult(p.id);
    roll := case when p.rig_gold then 0.999 else public.rb_rand() end;
    roll := coalesce(case public.rb_rig_take(p.id, 'scratch', '') ->> 'tier' when 'standard' then 0.15 when 'rare' then 0.45
                          when 'special' then 0.65 when 'epic' then 0.85 when 'exotic' then 0.94 when 'golden' then 0.99 end, roll);
    if p.rig_gold then update public.profiles set rig_gold = false where id = p.id; end if;
    if roll < 0.30 then tier := 'standard'; k := 1; c := public.rb_scaled(150 + floor(public.rb_rand() * 151)::int, m);
    elsif roll < 0.57 then tier := 'rare'; k := 2; c := public.rb_scaled(400 + floor(public.rb_rand() * 301)::int, m);
    elsif roll < 0.77 then tier := 'special'; k := 3; c := public.rb_scaled(200, m); cp := 'coupon:common';
    elsif roll < 0.91 then tier := 'epic'; k := 4; cp := 'coupon:uncommon';
    elsif roll < 0.97 then tier := 'exotic'; k := 5; c := public.rb_scaled(3000, m); cp := 'coupon:rare';
    else tier := 'golden'; k := 8; g := 1; cp := 'coupon:epic'; end if;
    update public.profiles set scratch_at = now(), gold_wheels = gold_wheels + g where id = p.id;
    perform public.rb_pay(p.id, c, k, 'scratch', tier);
    if cp is not null then perform public.rb_give(p.id, cp, 'scratch'); end if;
    insert into public.rb_rounds (owner, game, bet, secret, open, paid)
        values (p.id, 'scratch', 0, jsonb_build_object('tier', tier, 'keys', k, 'coupon', cp), false, c);
    return jsonb_build_object('rarity', tier, 'coins_won', c, 'keys_won', k, 'coins', p.coins + c, 'keys', p.keys + k,
                              'gold_wheel', g = 1, 'coupon', cp, 'next', public.rb_cfg('scratch_hours')::int * 3600,
                              'mult', m);
end $$;

-- ------------------------------------------------------------------ golden wheel: coins are paid in one place and the answer
-- reports exactly what was paid (the old code returned coins from a stale row)
create or replace function public.rb_gold_wheel() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare p public.profiles%rowtype; q public.profiles%rowtype; r integer;
        prizes text[] := array['2500', 'shiny', '5000', 'premium', '10000', 'mythic', '25000', 'royal', '75000'];
        odds integer[] := array[26, 14, 20, 10, 12, 8, 4, 5, 1];
        what text; c integer := 0; k integer := 0;
begin
    perform public.rb_need_feature('wheel');
    p := public.rb_lock_me();
    if p.gold_wheels < 1 then raise exception 'rb_nothing_to_collect'; end if;
    r := public.rb_roll(odds);
    what := prizes[r + 1];
    update public.profiles set gold_wheels = gold_wheels - 1 where id = p.id;
    if what ~ '^[0-9]+$' then
        c := public.rb_scaled(what::int, public.rb_tier_mult(p.id));
        perform public.rb_pay(p.id, c, 0, 'gold_wheel', what);
    else
        k := 1;
        perform public.rb_stock_add(p.id, what, 1);
        perform public.rb_pay(p.id, 0, k, 'gold_wheel', what);
    end if;
    insert into public.rb_rounds (owner, game, bet, secret, open, paid) values (p.id, 'gold_wheel', 0, jsonb_build_object('prize', what), false, c);
    select * into q from public.profiles where id = p.id;
    return jsonb_build_object('slot', r, 'prize', what, 'coins_won', c, 'case', case when c = 0 then what end,
                              'coins', q.coins, 'keys', q.keys, 'left', q.gold_wheels);
end $$;
