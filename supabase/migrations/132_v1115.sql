-- 11.15 (this file replaces the 11.14 one: it already has everything in it). R-Extraction. Run the whole file once, top to bottom.
-- 11.14: R-Extraction fixes. New guns, armour, clothes and a knife; the free starter case; the Merchant keeps your deal
-- (and his offers no longer change every time you ask). Run the whole file once, top to bottom.

-- 1. the new items (the server must know them or it refuses them)
insert into public.rb_ext_items (item, kind, tier, price, sell, lvl, stack) values
    ('revolver', 'gun', 'standard', 320, 125, 0, 1),
    ('coach', 'gun', 'standard', 420, 165, 0, 1),
    ('carbine', 'gun', 'rare', 1250, 500, 1, 1),
    ('volt', 'gun', 'special', 2350, 920, 2, 1),
    ('falcon', 'gun', 'epic', 4900, 1900, 3, 1),
    ('knife', 'melee', 'standard', 40, 12, 0, 1),
    ('basic_kit', 'heal', 'standard', 85, 30, 0, 2),
    ('soup', 'warm', 'standard', 110, 38, 0, 3),
    ('poncho', 'body', 'standard', 90, 30, 0, 1),
    ('workjacket', 'body', 'standard', 330, 120, 0, 1),
    ('trekker', 'body', 'rare', 900, 340, 1, 1),
    ('tvest', 'body', 'rare', 1150, 430, 1, 1),
    ('composite', 'body', 'special', 2850, 1100, 2, 1),
    ('ridgecoat', 'body', 'epic', 3100, 1200, 2, 1),
    ('cap', 'head', 'standard', 35, 12, 0, 1),
    ('balaclava', 'head', 'standard', 190, 65, 0, 1),
    ('tachelm', 'head', 'special', 1500, 560, 1, 1),
    ('workboots', 'feet', 'standard', 260, 95, 0, 1),
    ('winterboots', 'feet', 'rare', 820, 300, 1, 1)
on conflict (item) do update set kind = excluded.kind, tier = excluded.tier, price = excluded.price, sell = excluded.sell,
    lvl = excluded.lvl, stack = excluded.stack;

-- 2. deploy now takes "starter". The old 3-argument version goes, so there is only one way in.
drop function if exists public.rb_ext_deploy(integer, jsonb, jsonb);
create or replace function public.rb_ext_deploy(biome integer, loadout jsonb, tokens jsonb, starter boolean default false) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; e jsonb; k text; cnt integer; need jsonb := '{}'::jsonb; r public.rb_ext_runs%rowtype;
        slots integer := 0; it public.rb_ext_items%rowtype; t text; kit integer; last_starter timestamptz;
begin
    perform public.rb_need_feature('extraction');
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_run', 6);
    perform public.rb_ext_expire(w.owner);
    update public.rb_ext_runs set state = 'dead', ended = now(), result = jsonb_build_object('why', 'abandoned')
     where owner = w.owner and state = 'live';
    if biome is null or biome < 0 or biome > 4 then raise exception 'rb_bad_choice'; end if;
    -- the free starter case: Plains only, a fixed kit that costs nothing and never comes back, once every 5 minutes
    if coalesce(starter, false) then
        if biome <> 0 then raise exception 'rb_ext_starter'; end if;
        select max(x.started) into last_starter from public.rb_ext_runs x where x.owner = w.owner and x.loadout ? 'starter';
        if last_starter is not null and last_starter > now() - interval '10 minutes' then raise exception 'rb_ext_starter'; end if;
        if (select count(*) from public.rb_ext_runs x where x.owner = w.owner and x.loadout ? 'starter' and x.started > now() - interval '24 hours') >= 3 then
            raise exception 'rb_ext_starter';   -- three starter cases a day
        end if;
        loadout := jsonb_build_object('body', null, 'head', 'cap', 'cloak', null, 'feet', 'sneakers', 'starter', true,
            'hot', jsonb_build_array(jsonb_build_array('bow', 1, 1, '[]'::jsonb), jsonb_build_array('knife', 1), jsonb_build_array('basic_kit', 1)),
            'inv', jsonb_build_array(jsonb_build_array('warmers', 1), null, null, null, null, null, null, null, null, null, null, null, null, null, null,
                                     jsonb_build_array('arrows', 24), null, null, jsonb_build_array('bandage', 2), null, null), 'pocket', null);
        tokens := '[]'::jsonb;
        insert into public.rb_ext_runs (owner, seed, biome, loadout, tokens)
            values (w.owner, floor(random() * 2000000000)::bigint, 0, loadout, '[]'::jsonb) returning * into r;
        update public.rb_ext_wallet set raids = raids + 1 where owner = w.owner;
        return public.rb_ext_view(w.owner) || jsonb_build_object('run', r.id, 'seed', r.seed);
    end if;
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
        -- attachments on a gun: main guns take 2, the pistol and the SMG 1, never two of a kind
        if jsonb_typeof(e -> 3) = 'array' and jsonb_array_length(e -> 3) > 0 then
            if it.kind <> 'gun' or jsonb_array_length(e -> 3) > (case when k in ('p9', 'scout') then 1 else 2 end)
               or (select count(distinct v) from jsonb_array_elements_text(e -> 3) v) <> jsonb_array_length(e -> 3)
               or exists (select 1 from jsonb_array_elements_text(e -> 3) v
                          where not exists (select 1 from public.rb_ext_items x where x.item = v and x.kind = 'mod')) then
                raise exception 'rb_bad_choice';
            end if;
            for t in select jsonb_array_elements_text(e -> 3) loop
                need := jsonb_set(need, array[t], to_jsonb(coalesce((need ->> t)::int, 0) + 1));
            end loop;
        end if;
    end loop;
    if slots > 40 then raise exception 'rb_bad_choice'; end if;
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
    if jsonb_array_length(coalesce(tokens, '[]'::jsonb)) > 3 then raise exception 'rb_bad_choice'; end if;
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

-- 3. finish: nothing from a starter case comes home with you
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
        if jsonb_typeof(e -> 3) = 'array' then
            for k in select jsonb_array_elements_text(e -> 3) loop
                brought := jsonb_set(brought, array[k], to_jsonb(coalesce((brought ->> k)::int, 0) + 1));
            end loop;
        end if;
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
    if slots > 40 then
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
    -- the starter case is a loan: what it held is not yours to keep
    if r.loadout ? 'starter' then
        for k, e in select * from jsonb_each(have) loop
            cnt := (e #>> '{}')::int - coalesce((brought ->> k)::int, 0);
            if cnt > 0 then have := jsonb_set(have, array[k], to_jsonb(cnt)); else have := have - k; end if;
        end loop;
        -- and a starter raid can bring home at most 500 R$ worth, so it is a way in, not a way to farm
        slots := 0;
        for k, e in select * from jsonb_each(have) loop
            cnt := (e #>> '{}')::int;
            select * into it from public.rb_ext_items x where x.item = k;
            if k = 'cash' then reach := cnt; elsif found then reach := it.sell * cnt; else reach := 100000; end if;
            if slots + reach > 500 then have := have - k; else slots := slots + reach; end if;
        end loop;
        slots := 0;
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

-- 4. the Merchant: the same deal while it is open, the same offers all day
create or replace function public.rb_ext_haggle(item text, n integer, ask integer) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; it public.rb_ext_items%rowtype; h public.rb_ext_haggle%rowtype; have integer;
        pay integer := null; line text; base integer; roll numeric;
begin
    perform public.rb_need_feature('extraction');
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_haggle', 40);
    select * into h from public.rb_ext_haggle x where x.owner = w.owner for update;
    if ask is null then
        if found and h.cool_until is not null and h.cool_until > now() then raise exception 'rb_ext_cool'; end if;
        select * into it from public.rb_ext_items x where x.item = rb_ext_haggle.item;
        if not found or it.sell <= 0 or it.kind = 'token' then raise exception 'rb_bad_choice'; end if;
        select s.n into have from public.rb_ext_stash s where s.owner = w.owner and s.item = it.item;
        if n is null or n <= 0 or have is null or n > have then raise exception 'rb_bad_amount'; end if;
        -- 11.14: asking again about the same thing keeps the deal you have (no more rerolling by clicking)
        if h.item is not null and h.item = it.item and h.n = n and h.created > now() - interval '3 minutes' then
            return public.rb_ext_view(w.owner) || jsonb_build_object('deal', jsonb_build_object('item', h.item, 'n', h.n,
                'offer', h.offer, 'mood', h.mood, 'tries', h.tries, 'line', 'open'));
        end if;
        base := greatest(1, round(it.sell * n * public.rb_ext_demand(it.item)));
        roll := (abs(hashtext(w.owner::text || ':' || it.item || ':' || current_date::text)) % 1000) / 1000.0;
        insert into public.rb_ext_haggle (owner, item, n, base, top, offer, tries, mood, created, cool_until)
            values (w.owner, it.item, n, base, round(base * (1.04 + roll * 0.18)), round(base * (0.78 + roll * 0.08)),
                    0, 3, now(), null)
            on conflict (owner) do update set item = excluded.item, n = excluded.n, base = excluded.base, top = excluded.top,
                offer = excluded.offer, tries = 0, mood = 3, created = now(), cool_until = null
            returning * into h;
        return public.rb_ext_view(w.owner) || jsonb_build_object('deal', jsonb_build_object('item', h.item, 'n', h.n,
            'offer', h.offer, 'mood', h.mood, 'tries', 0, 'line', 'open'));
    end if;
    if not found or h.item is null or h.item <> rb_ext_haggle.item or h.n <> rb_ext_haggle.n
       or h.created < now() - interval '3 minutes' then
        raise exception 'rb_ext_deal_gone';
    end if;
    if ask = -1 then
        update public.rb_ext_haggle set item = null where owner = w.owner;
        return public.rb_ext_view(w.owner) || jsonb_build_object('deal', jsonb_build_object('line', 'bye', 'done', true));
    elsif ask = 0 then
        pay := h.offer; line := 'deal';
    elsif ask > 0 then
        h.tries := h.tries + 1;
        if ask <= h.offer then
            pay := h.offer; line := 'deal';
        elsif ask <= h.top then
            pay := ask; line := 'fine';
        else
            h.mood := h.mood - case when ask > h.top * 1.4 then 2 else 1 end;
            if h.mood <= 0 or h.tries >= 4 then
                update public.rb_ext_haggle set item = null, cool_until = now() + interval '90 seconds' where owner = w.owner;
                return public.rb_ext_view(w.owner) || jsonb_build_object('deal', jsonb_build_object('line', 'walk', 'done', true));
            end if;
            h.offer := h.offer + ceil((h.top - h.offer) * 0.45);
            update public.rb_ext_haggle set offer = h.offer, tries = h.tries, mood = h.mood where owner = w.owner;
            return public.rb_ext_view(w.owner) || jsonb_build_object('deal', jsonb_build_object('item', h.item, 'n', h.n,
                'offer', h.offer, 'mood', h.mood, 'tries', h.tries, 'line', case when ask > h.top * 1.4 then 'insult' else 'counter' end));
        end if;
    else
        raise exception 'rb_bad_amount';
    end if;
    -- the deal is done
    if public.rb_ext_m_used(w.owner) + pay > public.rb_cfg('ext_merchant_cap') then raise exception 'rb_ext_merchant_cap'; end if;
    perform public.rb_ext_stash_take(w.owner, h.item, h.n);
    update public.rb_ext_wallet set dollars = least(public.rb_cfg('ext_max_dollars')::bigint, dollars + pay) where owner = w.owner;
    insert into public.rb_ext_merchant_log (owner, item, n, paid) values (w.owner, h.item, h.n, pay);
    update public.rb_ext_haggle set item = null where owner = w.owner;
    return public.rb_ext_view(w.owner) || jsonb_build_object('deal', jsonb_build_object('line', line, 'done', true, 'paid', pay,
        'item', h.item, 'n', h.n));
end $$;

revoke all on function public.rb_ext_deploy(integer, jsonb, jsonb, boolean),
    public.rb_ext_finish(uuid, text, jsonb, integer, integer), public.rb_ext_haggle(text, integer, integer) from public, anon;
grant execute on function public.rb_ext_deploy(integer, jsonb, jsonb, boolean),
    public.rb_ext_finish(uuid, text, jsonb, integer, integer), public.rb_ext_haggle(text, integer, integer) to authenticated;

-- 11.15: ammunition for every kind of gun, and eight more weapons
insert into public.rb_ext_items (item, kind, tier, price, sell, lvl, stack) values
    ('ammo_r', 'ammo', 'standard', 3, 1, 0, 120),
    ('shells', 'ammo', 'standard', 4, 2, 0, 48),
    ('arrows', 'ammo', 'standard', 3, 1, 0, 40),
    ('bolts', 'ammo', 'standard', 5, 2, 0, 40),
    ('bolts_m', 'ammo', 'rare', 9, 4, 1, 30),
    ('bow', 'gun', 'standard', 90, 35, 0, 1),
    ('crossbow', 'gun', 'rare', 800, 320, 1, 1),
    ('milbow', 'gun', 'epic', 3600, 1400, 3, 1),
    ('hornet', 'gun', 'rare', 520, 200, 0, 1),
    ('hammer', 'gun', 'special', 1900, 760, 2, 1),
    ('eagle', 'gun', 'epic', 5400, 2100, 3, 1),
    ('reaper', 'gun', 'exotic', 7600, 3000, 4, 1),
    ('whisper', 'gun', 'special', 2100, 820, 2, 1)
on conflict (item) do update set kind = excluded.kind, tier = excluded.tier, price = excluded.price, sell = excluded.sell,
    lvl = excluded.lvl, stack = excluded.stack;
update public.rb_ext_items set stack = 150 where item = 'ammo';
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
-- 11.15  Ranked: a win in a placement game is worth double MMR (Hoops and Karting).
-- Safe to run more than once. Only these two functions change.

create or replace function public.rb_kart_ranked_apply(g rb_kart_ranked, p_my_ms integer, p_slow_ms integer, p_fast_ms integer, p_place integer, p_leave boolean, p_state text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare r public.rb_kart_rank%rowtype; d numeric; newm numeric; floor_ numeric; cp integer; pl_count integer;
begin
    insert into public.rb_kart_rank (player) values (g.owner) on conflict do nothing;
    select * into r from public.rb_kart_rank where player = g.owner for update;
    d := public.rb_kart_ranked_delta(r.mmr, p_place, p_my_ms, p_slow_ms, p_fast_ms, g.slow_elo, g.fast_elo,
                                     g.wc_ms, g.placement > 0, r.streak, p_leave);
    if g.placement > 0 and p_place = 1 and d > 0 then d := d * 2; end if;       -- 11.15: double for a placement win
    floor_ := case when r.checkpoint >= 1150 then 1150 when r.checkpoint >= 500 then 500 else 0 end;
    newm := greatest(r.mmr + d, floor_, 0);
    cp := greatest(r.checkpoint, case when newm >= 1150 then 1150 when newm >= 500 then 500 else 0 end);
    pl_count := least(3, r.placements + (case when g.placement > 0 then 1 else 0 end));
    update public.rb_kart_rank set
        mmr = newm, best = greatest(best, newm), checkpoint = cp,
        wins = wins + (case when p_place = 1 then 1 else 0 end),
        losses = losses + (case when p_place = 3 then 1 else 0 end),
        games = games + 1,
        placements = pl_count,
        streak = case when p_place = 1 then greatest(r.streak, 0) + 1
                      when p_place = 3 then least(r.streak, 0) - 1
                      else 0 end,
        updated_at = now()
     where player = g.owner;
    update public.rb_kart_ranked set
        state = p_state, my_ms = p_my_ms, slow_ms = p_slow_ms, fast_ms = p_fast_ms, place = p_place,
        mmr_before = r.mmr, delta = round(newm - r.mmr, 4), mmr_after = newm, done_at = now()
     where id = g.id;
    return jsonb_build_object('gid', g.id, 'state', p_state, 'place', p_place, 'track', g.track,
        'placement', g.placement, 'my_ms', p_my_ms, 'slow_ms', p_slow_ms, 'fast_ms', p_fast_ms,
        'mmr_before', r.mmr, 'delta', round(newm - r.mmr, 4), 'mmr', newm, 'checkpoint', cp,
        'placements', pl_count);
end $$;

create or replace function public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; won_ boolean; base integer; pr integer; cap integer;
        today integer; xp_ integer; capped boolean := false; maxp integer; fg integer; fga integer; th integer; tha integer;
        pts integer; d integer; m2 integer; pl integer; mine jsonb; k text; was_pl boolean := false; pl2 integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_request'; end if;
    if g.state <> 'open' then raise exception 'rb_already_done'; end if;
    if now() < g.started_at + interval '140 seconds' or now() > g.started_at + interval '2 hours' then
        if g.ranked then d := public.rb_hoops_rank_loss(me); end if;
        update public.rb_hoops_games set state = 'left', done_at = now(), won = case when g.ranked then false end,
               mmr_delta = d where id = gid;
        return jsonb_build_object('paid', 0, 'xp', 0, 'why', 'time');
    end if;
    maxp := 63;
    if me_pts not between 0 and maxp or opp_pts not between 0 and maxp or me_pts = opp_pts then
        raise exception 'rb_bad_request';
    end if;
    fg := coalesce((stats ->> 'fg')::int, 0); fga := coalesce((stats ->> 'fga')::int, 0);
    th := coalesce((stats ->> 'three')::int, 0); tha := coalesce((stats ->> 'threea')::int, 0);
    pts := coalesce((stats ->> 'pts')::int, 0);
    if fg > fga or th > tha or th > fg or tha > fga or pts <> 2 * fg + th or pts > me_pts then
        raise exception 'rb_bad_request';
    end if;
    won_ := me_pts > opp_pts;
    base := case g.level when 'Street' then case when won_ then 60 else 15 end
                         when 'Club' then case when won_ then 150 else 30 end
                         when 'Regional' then case when won_ then 350 else 50 end
                         when 'National' then case when won_ then 900 else 80 end
                         when 'Professional' then case when won_ then 2500 else 120 end
                         else case when won_ then 5000 else 150 end end;
    pr := public.rb_scaled(base, public.rb_tier_mult(me));
    cap := public.rb_hoops_cap(me);
    if cap is not null then
        today := public.rb_hoops_paid_today(me);
        if pr > cap - today then
            capped := true;
            pr := greatest(0, cap - today);
        end if;
    end if;
    xp_ := 15 + case when won_ then 15 else 0 end
           + 5 * (array_position(array['Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'], g.level) - 1);
    if pr > 0 then perform public.rb_pay(me, pr, 0, 'hoops', gid::text); end if;
    perform public.rb_xp_add(me, xp_, 'hoops', gid::text);
    if g.ranked then
        select placements into pl from public.rb_hoops_rank where player = me;
        if coalesce(pl, 3) < 3 then
            was_pl := true;
            mine := stats -> 'mine';
            if mine is null or jsonb_typeof(mine) <> 'object' then
                mine := '{}'::jsonb;
                foreach k in array array['pts', 'fg', 'fga', 'three', 'ast', 'reb', 'stl', 'blk', 'to', 'perfect'] loop
                    mine := mine || jsonb_build_object(k, floor(coalesce((stats ->> k)::int, 0) / 2.0));
                end loop;
            else
                foreach k in array array['pts', 'fg', 'fga', 'three', 'ast', 'reb', 'stl', 'blk', 'to', 'perfect'] loop
                    if coalesce((mine ->> k)::int, 0) > coalesce((stats ->> k)::int, 0) then
                        mine := mine || jsonb_build_object(k, coalesce((stats ->> k)::int, 0));
                    end if;
                end loop;
            end if;
            -- 11.15: a win in a placement game moves the rating twice as far
            d := public.rb_hoops_place_apply(me, public.rb_hoops_place_delta(won_, me_pts, opp_pts, g.level, mine)
                                                  * case when won_ then 2 else 1 end, won_);
        else
            d := public.rb_hoops_rank_apply(me, won_, abs(me_pts - opp_pts));
        end if;
    end if;
    update public.rb_hoops_games set state = 'done', done_at = now(), score_me = me_pts, score_opp = opp_pts, ot = rb_hoops_finish.ot,
           won = won_, paid = pr, xp = xp_, stats = rb_hoops_finish.stats, mmr_delta = d where id = gid;
    select mmr, placements into m2, pl2 from public.rb_hoops_rank where player = me;
    return jsonb_build_object('paid', pr, 'xp', xp_, 'won', won_, 'capped', capped, 'today', public.rb_hoops_paid_today(me),
                              'cap', cap, 'ranked', g.ranked, 'delta', d, 'mmr', m2,
                              'rank', case when g.ranked then public.rb_hoops_rank_index(m2) end,
                              'placements', pl2, 'placement', was_pl);
end $$;
-- 11.15  Ranked tab: click a top player to see their rating and last matches.
-- Only players who are on the public top list (placements done, not banned) can be looked up.
create or replace function public.rb_ranked_player(game text, name text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); pid uuid; out jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select id into pid from public.profiles where lower(username) = lower(name) and not coalesce(banned, false);
    if pid is null then raise exception 'rb_no_such_user'; end if;
    if game = 'hoops' then
        select jsonb_build_object('game', 'hoops', 'name', (select username from public.profiles where id = pid), 'mmr', r.mmr, 'best', r.best, 'wins', r.wins, 'losses', r.losses,
                                  'streak', r.streak, 'placements', r.placements)
          into out from public.rb_hoops_rank r where r.player = pid and r.placements >= 3;
        if out is null then raise exception 'rb_no_such_user'; end if;
        out := out || jsonb_build_object('games', coalesce((select jsonb_agg(x order by t desc) from (
            select done_at as t, jsonb_build_object('t', extract(epoch from done_at)::bigint, 'level', level, 'me', score_me, 'opp', score_opp,
                   'ot', coalesce(ot, false), 'won', coalesce(won, false), 'state', state, 'before', mmr_before,
                   'delta', coalesce(mmr_delta, 0)) as x
              from public.rb_hoops_games where owner = pid and ranked and state in ('done', 'left') and mmr_before is not null
             order by done_at desc limit 20) q), '[]'::jsonb));
    elsif game = 'kart' then
        select jsonb_build_object('game', 'kart', 'name', (select username from public.profiles where id = pid), 'mmr', r.mmr, 'best', r.best, 'wins', r.wins, 'losses', r.losses,
                                  'streak', r.streak, 'placements', r.placements, 'races', r.games)
          into out from public.rb_kart_rank r where r.player = pid and r.placements >= 3;
        if out is null then raise exception 'rb_no_such_user'; end if;
        out := out || jsonb_build_object('games', coalesce((select jsonb_agg(to_jsonb(x) order by x.t desc) from (
            select extract(epoch from g.done_at)::bigint as t, g.state, g.place, g.track, g.placement, g.my_ms,
                   g.mmr_before as before, g.delta, g.mmr_after as after, g.place = 1 as won
              from public.rb_kart_ranked g where g.owner = pid and g.state <> 'open' and g.done_at is not null
             order by g.done_at desc limit 20) x), '[]'::jsonb));
    else
        raise exception 'rb_bad_choice';
    end if;
    return out;
end $$;
revoke all on function public.rb_ranked_player(text, text) from public, anon;
grant execute on function public.rb_ranked_player(text, text) to authenticated;
