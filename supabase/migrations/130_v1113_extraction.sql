-- Rubenium 11.13: R-Extraction.
-- R-Dollars (a wallet of their own), the stash, the shop, the bank between coins and R-Dollars, and raids the
-- server opens and closes. The server owns every R-Dollar: a raid's haul is checked against what the run could
-- possibly hold before anything is paid. Bank limits (rates, fee, daily cap) are rb_config keys, live-editable.

insert into public.rb_features (name, parent) values ('extraction', 'online') on conflict (name) do nothing;

insert into public.rb_config (key, value) values
    ('ext_in_rate', 1.0),          -- R$ you get for 1 coin
    ('ext_out_rate', 1.25),        -- R$ it takes to get 1 coin back
    ('ext_out_fee', 0.04),         -- share of the coins kept as a fee when you sell R$
    ('ext_out_cap', 2500),         -- coins you can take out per rolling 24 hours
    ('ext_max_dollars', 250000),
    ('ext_stash_slots', 80)
on conflict (key) do nothing;

create table if not exists public.rb_ext_items (
    item text primary key, kind text not null, tier text not null, price integer not null, sell integer not null,
    lvl integer not null, stack integer not null
);
alter table public.rb_ext_items enable row level security;
delete from public.rb_ext_items;
insert into public.rb_ext_items (item, kind, tier, price, sell, lvl, stack) values
    ('p9', 'gun', 'standard', 150, 60, 0, 1),
    ('scout', 'gun', 'rare', 650, 260, 0, 1),
    ('breacher', 'gun', 'rare', 900, 360, 1, 1),
    ('ranger', 'gun', 'special', 1700, 680, 1, 1),
    ('longbow', 'gun', 'epic', 3300, 1300, 2, 1),
    ('warden', 'gun', 'exotic', 6800, 2700, 3, 1),
    ('ammo', 'ammo', 'standard', 2, 1, 0, 150),
    ('rod', 'rod', 'standard', 120, 45, 0, 1),
    ('bandage', 'heal', 'standard', 45, 15, 0, 5),
    ('medkit', 'heal', 'rare', 170, 60, 0, 3),
    ('trauma', 'heal', 'special', 450, 160, 2, 2),
    ('cell', 'shield', 'rare', 180, 60, 0, 4),
    ('shieldpack', 'shield', 'special', 480, 170, 1, 2),
    ('warmers', 'warm', 'standard', 60, 20, 0, 4),
    ('tea', 'warm', 'rare', 160, 55, 1, 3),
    ('wood', 'wood', 'standard', 0, 8, 0, 6),
    ('cash', 'cash', 'standard', 0, 1, 0, 5000),
    ('vest_f', 'body', 'standard', 220, 80, 0, 1),
    ('sweater', 'body', 'standard', 160, 55, 0, 1),
    ('vest_k', 'body', 'rare', 750, 280, 0, 1),
    ('fleece', 'body', 'rare', 520, 190, 0, 1),
    ('hunter', 'body', 'rare', 680, 250, 1, 1),
    ('carrier', 'body', 'special', 1850, 700, 1, 1),
    ('parka', 'body', 'special', 1550, 590, 1, 1),
    ('alpine', 'body', 'special', 2100, 800, 2, 1),
    ('jugger', 'body', 'epic', 4300, 1650, 2, 1),
    ('expedition', 'body', 'epic', 3900, 1500, 3, 1),
    ('arctic', 'body', 'epic', 5300, 2050, 3, 1),
    ('exo', 'body', 'exotic', 9800, 3800, 4, 1),
    ('beanie', 'head', 'standard', 60, 20, 0, 1),
    ('helmet', 'head', 'rare', 420, 150, 0, 1),
    ('furhat', 'head', 'rare', 360, 130, 1, 1),
    ('goggles', 'head', 'special', 950, 360, 2, 1),
    ('insul_helm', 'head', 'special', 1250, 470, 2, 1),
    ('summit_hood', 'head', 'epic', 2600, 1000, 3, 1),
    ('crop_suit', 'cloak', 'rare', 520, 190, 1, 1),
    ('ghillie', 'cloak', 'rare', 540, 200, 0, 1),
    ('snow_cloak', 'cloak', 'special', 1150, 430, 3, 1),
    ('sneakers', 'feet', 'standard', 90, 30, 0, 1),
    ('rubber', 'feet', 'standard', 130, 45, 0, 1),
    ('hiking', 'feet', 'rare', 480, 170, 0, 1),
    ('mudboots', 'feet', 'rare', 520, 190, 1, 1),
    ('snowboots', 'feet', 'special', 1350, 500, 2, 1),
    ('crampons', 'feet', 'special', 1450, 540, 2, 1),
    ('expboots', 'feet', 'epic', 3100, 1180, 3, 1),
    ('treads', 'feet', 'exotic', 6600, 2550, 4, 1),
    ('scrap', 'valuable', 'standard', 0, 18, 0, 5),
    ('wire', 'valuable', 'standard', 0, 35, 0, 5),
    ('watch', 'valuable', 'rare', 0, 90, 1, 5),
    ('lens', 'valuable', 'rare', 0, 140, 1, 5),
    ('ring', 'valuable', 'special', 0, 320, 2, 5),
    ('map', 'valuable', 'special', 0, 420, 2, 5),
    ('chip', 'valuable', 'epic', 0, 900, 3, 5),
    ('idol', 'valuable', 'epic', 0, 1300, 3, 5),
    ('relic', 'valuable', 'exotic', 0, 2600, 4, 5),
    ('minnow', 'fish', 'standard', 0, 12, 0, 5),
    ('perch', 'fish', 'standard', 0, 26, 0, 5),
    ('trout', 'fish', 'rare', 0, 60, 1, 5),
    ('salmon', 'fish', 'special', 0, 140, 2, 5),
    ('char', 'fish', 'epic', 0, 320, 3, 5),
    ('tk_steady', 'token', 'standard', 300, 0, 99, 1),
    ('tk_step', 'token', 'standard', 300, 0, 99, 1),
    ('tk_socks', 'token', 'standard', 300, 0, 99, 1),
    ('tk_loot', 'token', 'standard', 300, 0, 99, 1),
    ('tk_lungs', 'token', 'standard', 300, 0, 99, 1),
    ('tk_mule', 'token', 'rare', 700, 0, 99, 1),
    ('tk_medic', 'token', 'rare', 700, 0, 99, 1),
    ('tk_eye', 'token', 'rare', 700, 0, 99, 1),
    ('tk_blood', 'token', 'rare', 700, 0, 99, 1),
    ('tk_reload', 'token', 'rare', 700, 0, 99, 1),
    ('tk_ghost', 'token', 'special', 1500, 0, 99, 1),
    ('tk_skin', 'token', 'special', 1500, 0, 99, 1),
    ('tk_fire', 'token', 'special', 1500, 0, 99, 1),
    ('tk_lucky', 'token', 'special', 1500, 0, 99, 1),
    ('tk_angler', 'token', 'special', 1500, 0, 99, 1),
    ('tk_adren', 'token', 'epic', 3200, 0, 99, 1),
    ('tk_thermal', 'token', 'epic', 3200, 0, 99, 1),
    ('tk_sense', 'token', 'epic', 3200, 0, 99, 1),
    ('tk_sharp', 'token', 'epic', 3200, 0, 99, 1),
    ('tk_second', 'token', 'exotic', 6500, 0, 99, 1),
    ('tk_fortune', 'token', 'exotic', 6500, 0, 99, 1);

create table if not exists public.rb_ext_wallet (
    owner uuid primary key references public.profiles(id) on delete cascade,
    dollars bigint not null default 0 check (dollars >= 0),
    raids integer not null default 0, extracts integer not null default 0,
    created timestamptz not null default now()
);
alter table public.rb_ext_wallet enable row level security;

create table if not exists public.rb_ext_stash (
    owner uuid not null references public.profiles(id) on delete cascade,
    item text not null,
    n integer not null check (n > 0),
    primary key (owner, item)
);
alter table public.rb_ext_stash enable row level security;

create table if not exists public.rb_ext_runs (
    id uuid primary key default gen_random_uuid(),
    owner uuid not null references public.profiles(id) on delete cascade,
    seed bigint not null, biome integer not null, loadout jsonb not null, tokens jsonb not null,
    state text not null default 'live', result jsonb,
    started timestamptz not null default now(), ended timestamptz
);
alter table public.rb_ext_runs enable row level security;
create index if not exists rb_ext_runs_owner on public.rb_ext_runs (owner, started desc);

create table if not exists public.rb_ext_bank (
    id bigserial primary key,
    owner uuid not null references public.profiles(id) on delete cascade,
    dir text not null, coins integer not null, dollars integer not null, at timestamptz not null default now()
);
alter table public.rb_ext_bank enable row level security;
create index if not exists rb_ext_bank_owner on public.rb_ext_bank (owner, at desc);

-- helpers ---------------------------------------------------------------------------------------------------------
create or replace function public.rb_ext_me() returns public.rb_ext_wallet
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; fresh uuid;
begin
    if auth.uid() is null then raise exception 'rb_not_logged_in'; end if;
    insert into public.rb_ext_wallet (owner, dollars) values (auth.uid(), 500) on conflict (owner) do nothing
        returning owner into fresh;
    if fresh is not null then
        -- a starter kit, once: a pistol, ammo, three bandages and a sweater
        insert into public.rb_ext_stash (owner, item, n) values
            (auth.uid(), 'p9', 1), (auth.uid(), 'ammo', 90), (auth.uid(), 'bandage', 3), (auth.uid(), 'sweater', 1)
        on conflict do nothing;
    end if;
    select * into w from public.rb_ext_wallet where owner = auth.uid() for update;
    return w;
end $$;
revoke all on function public.rb_ext_me() from public, anon, authenticated;

create or replace function public.rb_ext_stash_add(who uuid, it text, k integer) returns void
language plpgsql security definer set search_path = '' as $$
begin
    if k <= 0 then return; end if;
    insert into public.rb_ext_stash (owner, item, n) values (who, it, k)
        on conflict (owner, item) do update set n = public.rb_ext_stash.n + excluded.n;
end $$;
revoke all on function public.rb_ext_stash_add(uuid, text, integer) from public, anon, authenticated;

create or replace function public.rb_ext_stash_take(who uuid, it text, k integer) returns void
language plpgsql security definer set search_path = '' as $$
declare have integer;
begin
    if k <= 0 then return; end if;
    select n into have from public.rb_ext_stash where owner = who and item = it for update;
    if have is null or have < k then raise exception 'rb_ext_missing'; end if;
    if have = k then delete from public.rb_ext_stash where owner = who and item = it;
    else update public.rb_ext_stash set n = n - k where owner = who and item = it; end if;
end $$;
revoke all on function public.rb_ext_stash_take(uuid, text, integer) from public, anon, authenticated;

create or replace function public.rb_ext_out_used(who uuid) returns integer
language sql stable security definer set search_path = '' as $$
    select coalesce(sum(coins), 0)::int from public.rb_ext_bank where owner = who and dir = 'out' and at > now() - interval '24 hours' $$;
revoke all on function public.rb_ext_out_used(uuid) from public, anon, authenticated;

-- a raid left open too long counts as lost
create or replace function public.rb_ext_expire(who uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
    update public.rb_ext_runs set state = 'dead', ended = now(), result = jsonb_build_object('why', 'expired')
     where owner = who and state = 'live' and started < now() - interval '28 minutes';
end $$;
revoke all on function public.rb_ext_expire(uuid) from public, anon, authenticated;

create or replace function public.rb_ext_view(who uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
    select jsonb_build_object(
        'dollars', (select dollars from public.rb_ext_wallet where owner = who),
        'raids', (select raids from public.rb_ext_wallet where owner = who),
        'extracts', (select extracts from public.rb_ext_wallet where owner = who),
        'stash', coalesce((select jsonb_agg(jsonb_build_array(item, n) order by item) from public.rb_ext_stash where owner = who), '[]'::jsonb),
        'coins', (select coins from public.profiles where id = who),
        'in_rate', public.rb_cfg('ext_in_rate'), 'out_rate', public.rb_cfg('ext_out_rate'),
        'out_fee', public.rb_cfg('ext_out_fee'), 'out_cap', public.rb_cfg('ext_out_cap'),
        'out_used', public.rb_ext_out_used(who), 'slots', public.rb_cfg('ext_stash_slots'),
        'live', (select jsonb_build_object('id', id, 'biome', biome, 'started', started) from public.rb_ext_runs
                  where owner = who and state = 'live' order by started desc limit 1)) $$;
revoke all on function public.rb_ext_view(uuid) from public, anon, authenticated;

-- what the app calls -------------------------------------------------------------------------------------------------
create or replace function public.rb_ext_state() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype;
begin
    w := public.rb_ext_me();
    perform public.rb_ext_expire(w.owner);
    return public.rb_ext_view(w.owner);
end $$;

-- coins <-> R-Dollars. Going in is cheap, coming out costs a fee and is capped per day: the bank can't print coins.
create or replace function public.rb_ext_bank(dir text, amount integer) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; p public.profiles%rowtype; d integer; c integer; fee integer; left_ integer;
begin
    perform public.rb_need_feature('extraction');
    p := public.rb_lock_me();
    w := public.rb_ext_me();
    perform public.rb_rate(p.id, 'ext_bank', 20);
    if amount is null or amount <= 0 or amount > 1000000 then raise exception 'rb_bad_amount'; end if;
    if dir = 'in' then                                  -- amount = coins
        d := floor(amount * public.rb_cfg('ext_in_rate'));
        if w.dollars + d > public.rb_cfg('ext_max_dollars') then raise exception 'rb_ext_full'; end if;
        perform public.rb_pay(p.id, -amount, 0, 'ext_bank_in', null);
        update public.rb_ext_wallet set dollars = dollars + d where owner = p.id;
        insert into public.rb_ext_bank (owner, dir, coins, dollars) values (p.id, 'in', amount, d);
    elsif dir = 'out' then                              -- amount = R-Dollars
        if w.dollars < amount then raise exception 'rb_not_enough'; end if;
        c := floor(amount / public.rb_cfg('ext_out_rate'));
        fee := ceil(c * public.rb_cfg('ext_out_fee'));
        c := c - fee;
        left_ := public.rb_cfg('ext_out_cap')::int - public.rb_ext_out_used(p.id);
        if c <= 0 then raise exception 'rb_bad_amount'; end if;
        if c > left_ then raise exception 'rb_ext_cap'; end if;
        update public.rb_ext_wallet set dollars = dollars - amount where owner = p.id;
        perform public.rb_pay(p.id, c, 0, 'ext_bank_out', null);
        insert into public.rb_ext_bank (owner, dir, coins, dollars) values (p.id, 'out', c, amount);
    else
        raise exception 'rb_bad_choice';
    end if;
    return public.rb_ext_view(p.id);
end $$;

create or replace function public.rb_ext_buy(item text, n integer) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; it public.rb_ext_items%rowtype; cost integer;
begin
    perform public.rb_need_feature('extraction');
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_shop', 60);
    select * into it from public.rb_ext_items x where x.item = rb_ext_buy.item;
    if not found or it.price <= 0 then raise exception 'rb_bad_choice'; end if;
    if n is null or n <= 0 or n > 500 then raise exception 'rb_bad_amount'; end if;
    cost := it.price * n;
    if w.dollars < cost then raise exception 'rb_not_enough'; end if;
    if (select count(*) from public.rb_ext_stash where owner = w.owner and item <> it.item) >= public.rb_cfg('ext_stash_slots')
       and not exists (select 1 from public.rb_ext_stash where owner = w.owner and item = it.item) then
        raise exception 'rb_ext_stash_full';
    end if;
    update public.rb_ext_wallet set dollars = dollars - cost where owner = w.owner;
    perform public.rb_ext_stash_add(w.owner, it.item, n);
    return public.rb_ext_view(w.owner);
end $$;

create or replace function public.rb_ext_sell(item text, n integer) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; it public.rb_ext_items%rowtype;
begin
    perform public.rb_need_feature('extraction');
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_shop', 60);
    select * into it from public.rb_ext_items x where x.item = rb_ext_sell.item;
    if not found or it.kind = 'token' then raise exception 'rb_bad_choice'; end if;
    if n is null or n <= 0 then raise exception 'rb_bad_amount'; end if;
    perform public.rb_ext_stash_take(w.owner, it.item, n);
    update public.rb_ext_wallet set dollars = least(public.rb_cfg('ext_max_dollars')::bigint, dollars + it.sell::bigint * n)
     where owner = w.owner;
    return public.rb_ext_view(w.owner);
end $$;

-- start a raid: the loadout and tokens leave the stash now (they come back only if you extract)
create or replace function public.rb_ext_deploy(biome integer, loadout jsonb, tokens jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; e jsonb; k text; cnt integer; need jsonb := '{}'::jsonb; r public.rb_ext_runs%rowtype;
        slots integer := 0; it public.rb_ext_items%rowtype; t text; kit integer;
begin
    perform public.rb_need_feature('extraction');
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_run', 6);
    perform public.rb_ext_expire(w.owner);
    update public.rb_ext_runs set state = 'dead', ended = now(), result = jsonb_build_object('why', 'abandoned')
     where owner = w.owner and state = 'live';
    if biome is null or biome < 0 or biome > 4 then raise exception 'rb_bad_choice'; end if;
    -- count what the loadout holds
    foreach k in array array['body', 'head', 'cloak', 'feet'] loop
        if coalesce(loadout ->> k, '') <> '' then
            select * into it from public.rb_ext_items x where x.item = loadout ->> k;
            if not found or it.kind <> k then raise exception 'rb_bad_choice'; end if;
            need := jsonb_set(need, array[it.item], to_jsonb(coalesce((need ->> it.item)::int, 0) + 1));
        end if;
    end loop;
    for e in select * from jsonb_array_elements(coalesce(loadout -> 'hot', '[]'::jsonb) || coalesce(loadout -> 'inv', '[]'::jsonb)) loop
        if e is null or jsonb_typeof(e) = 'null' then continue; end if;
        k := e ->> 0; cnt := (e ->> 1)::int;
        select * into it from public.rb_ext_items x where x.item = k;
        if not found or cnt is null or cnt <= 0 or cnt > it.stack then raise exception 'rb_bad_choice'; end if;
        slots := slots + 1;
        need := jsonb_set(need, array[k], to_jsonb(coalesce((need ->> k)::int, 0) + cnt));
    end loop;
    if slots > 15 then raise exception 'rb_bad_choice'; end if;
    -- the higher biomes need a real loadout (shop prices; tokens and the safe pocket don't count)
    select coalesce(sum(x.price * (n.value #>> '{}')::int), 0) into kit
      from jsonb_each(need) n join public.rb_ext_items x on x.item = n.key where x.kind <> 'token';
    if kit < (array[0, 300, 1200, 2800, 5500])[biome + 1] then raise exception 'rb_ext_kit'; end if;
    -- the golden safe pocket: one stack, taken from the stash like the rest
    e := loadout -> 'pocket';
    if e is not null and jsonb_typeof(e) = 'array' then
        k := e ->> 0; cnt := (e ->> 1)::int;
        select * into it from public.rb_ext_items x where x.item = k;
        if not found or it.kind = 'token' or cnt is null or cnt <= 0 or cnt > it.stack then raise exception 'rb_bad_choice'; end if;
        need := jsonb_set(need, array[k], to_jsonb(coalesce((need ->> k)::int, 0) + cnt));
    end if;
    if jsonb_array_length(coalesce(tokens, '[]'::jsonb)) > 2 then raise exception 'rb_bad_choice'; end if;
    for t in select jsonb_array_elements_text(coalesce(tokens, '[]'::jsonb)) loop
        if not exists (select 1 from public.rb_ext_items x where x.item = t and x.kind = 'token') then raise exception 'rb_bad_choice'; end if;
        need := jsonb_set(need, array[t], to_jsonb(coalesce((need ->> t)::int, 0) + 1));
    end loop;
    for k, e in select * from jsonb_each(need) loop
        perform public.rb_ext_stash_take(w.owner, k, (e #>> '{}')::int);
    end loop;
    insert into public.rb_ext_runs (owner, seed, biome, loadout, tokens)
        values (w.owner, floor(random() * 2000000000)::bigint, biome, loadout, coalesce(tokens, '[]'::jsonb))
        returning * into r;
    update public.rb_ext_wallet set raids = raids + 1 where owner = w.owner;
    return public.rb_ext_view(w.owner) || jsonb_build_object('run', r.id, 'seed', r.seed);
end $$;

-- end a raid. Extracted: the haul is checked, then cash goes to the wallet and items to the stash. Dead: nothing.
create or replace function public.rb_ext_finish(run uuid, outcome text, haul jsonb, deepest integer, kills integer) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; r public.rb_ext_runs%rowtype; secs numeric; e jsonb; k text; cnt integer;
        have jsonb := '{}'::jsonb; brought jsonb := '{}'::jsonb; gained integer := 0; it public.rb_ext_items%rowtype;
        caps integer[] := array[1500, 3000, 5000, 8000, 12000]; cash integer := 0; bonus integer := 0; slots integer := 0;
        reach integer;
begin
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_run', 12);
    select * into r from public.rb_ext_runs x where x.id = run and x.owner = w.owner for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if r.state <> 'live' then return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'already', true); end if;
    secs := extract(epoch from now() - r.started);
    if outcome <> 'extract' then
        -- dead: only the locked safe pocket comes home (one stack, worth at most 2,500 R$, found where you went)
        cash := 0;
        if jsonb_array_length(coalesce(haul, '[]'::jsonb)) = 1 then
            e := haul -> 0; k := e ->> 0; cnt := (e ->> 1)::int;
            select * into it from public.rb_ext_items x where x.item = k;
            if found and it.kind <> 'token' and cnt > 0 and cnt <= it.stack and it.sell * cnt <= 2500
               and (it.lvl <= least(4, r.biome + floor(greatest(secs - 30, 0) / 80)::int)
                    or coalesce(r.loadout -> 'pocket' ->> 0, '') = k) then
                if k = 'cash' then
                    update public.rb_ext_wallet set dollars = dollars + cnt where owner = w.owner;
                else
                    perform public.rb_ext_stash_add(w.owner, k, cnt);
                end if;
                cash := 1;
            end if;
        end if;
        update public.rb_ext_runs set state = 'dead', ended = now(),
               result = jsonb_build_object('why', outcome, 'kills', kills, 'kept', case when cash = 1 then haul else null end) where id = r.id;
        return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'kept', cash = 1);
    end if;
    -- extraction never opens before 3 minutes (plus the flight); a raid lasts at most 20 minutes
    if secs < 170 or secs > 1680 then
        update public.rb_ext_runs set state = 'void', ended = now(), result = jsonb_build_object('why', 'time', 'secs', secs) where id = r.id;
        return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'rejected', true);
    end if;
    reach := least(4, r.biome + floor(greatest(secs - 30, 0) / 80)::int);
    deepest := least(coalesce(deepest, r.biome), reach);
    deepest := greatest(deepest, r.biome);
    -- what came in
    foreach k in array array['body', 'head', 'cloak', 'feet'] loop
        if coalesce(r.loadout ->> k, '') <> '' then
            brought := jsonb_set(brought, array[r.loadout ->> k], to_jsonb(coalesce((brought ->> (r.loadout ->> k))::int, 0) + 1));
        end if;
    end loop;
    for e in select * from jsonb_array_elements(coalesce(r.loadout -> 'hot', '[]'::jsonb) || coalesce(r.loadout -> 'inv', '[]'::jsonb)
                                                 || case when jsonb_typeof(r.loadout -> 'pocket') = 'array' then jsonb_build_array(r.loadout -> 'pocket') else '[]'::jsonb end) loop
        if e is null or jsonb_typeof(e) = 'null' then continue; end if;
        brought := jsonb_set(brought, array[e ->> 0], to_jsonb(coalesce((brought ->> (e ->> 0))::int, 0) + (e ->> 1)::int));
    end loop;
    -- what goes out
    for e in select * from jsonb_array_elements(coalesce(haul, '[]'::jsonb)) loop
        k := e ->> 0; cnt := (e ->> 1)::int;
        select * into it from public.rb_ext_items x where x.item = k;
        if not found or it.kind = 'token' or cnt is null or cnt <= 0 or cnt > it.stack * 2 then
            update public.rb_ext_runs set state = 'void', ended = now(), result = jsonb_build_object('why', 'item', 'item', k) where id = r.id;
            return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'rejected', true);
        end if;
        slots := slots + 1;
        have := jsonb_set(have, array[k], to_jsonb(coalesce((have ->> k)::int, 0) + cnt));
    end loop;
    if slots > 19 then
        update public.rb_ext_runs set state = 'void', ended = now(), result = jsonb_build_object('why', 'slots') where id = r.id;
        return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'rejected', true);
    end if;
    for k, e in select * from jsonb_each(have) loop
        cnt := (e #>> '{}')::int - coalesce((brought ->> k)::int, 0);
        if cnt > 0 then
            select * into it from public.rb_ext_items x where x.item = k;
            if it.lvl > deepest then
                update public.rb_ext_runs set state = 'void', ended = now(), result = jsonb_build_object('why', 'level', 'item', k) where id = r.id;
                return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'rejected', true);
            end if;
            gained := gained + it.sell * cnt;
        end if;
    end loop;
    if gained > caps[deepest + 1] then
        update public.rb_ext_runs set state = 'void', ended = now(), result = jsonb_build_object('why', 'value', 'gained', gained) where id = r.id;
        return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'rejected', true);
    end if;
    -- pay: cash to the wallet, the rest to the stash
    for k, e in select * from jsonb_each(have) loop
        cnt := (e #>> '{}')::int;
        if k = 'cash' then cash := cash + cnt;
        else perform public.rb_ext_stash_add(w.owner, k, cnt); end if;
    end loop;
    if r.tokens ? 'tk_fortune' then bonus := floor(gained * 0.15); end if;
    update public.rb_ext_wallet set dollars = least(public.rb_cfg('ext_max_dollars')::bigint, dollars + cash + bonus),
           extracts = extracts + 1 where owner = w.owner;
    update public.rb_ext_runs set state = 'extract', ended = now(),
           result = jsonb_build_object('gained', gained, 'cash', cash, 'bonus', bonus, 'deepest', deepest, 'kills', kills, 'secs', secs)
     where id = r.id;
    return public.rb_ext_view(w.owner) || jsonb_build_object('paid', cash + bonus, 'gained', gained, 'bonus', bonus);
end $$;

revoke all on function public.rb_ext_state(), public.rb_ext_bank(text, integer), public.rb_ext_buy(text, integer),
    public.rb_ext_sell(text, integer), public.rb_ext_deploy(integer, jsonb, jsonb),
    public.rb_ext_finish(uuid, text, jsonb, integer, integer) from public, anon;
grant execute on function public.rb_ext_state(), public.rb_ext_bank(text, integer), public.rb_ext_buy(text, integer),
    public.rb_ext_sell(text, integer), public.rb_ext_deploy(integer, jsonb, jsonb),
    public.rb_ext_finish(uuid, text, jsonb, integer, integer) to authenticated;
