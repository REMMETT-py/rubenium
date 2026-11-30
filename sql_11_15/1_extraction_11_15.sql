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
