-- ALL of today's server changes, in order. Run this one file in the Supabase SQL editor.
-- (The R-Extraction reset is separate: 5_reset_extraction_ONLY_IF_YOU_WANT.sql)

-- 1) drop anywhere + bank
-- 12.8: anyone can drop in any biome (no kit minimum), R$ -> coins only at 1000 R$ = 2500 coins, coins -> R$ removed
update public.rb_config set value = 0.4 where key in ('ext_out_rate', 'ext_in_rate');
update public.rb_config set value = 0 where key = 'ext_out_fee';

create or replace function public.rb_ext_bank(dir text, amount integer)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; p public.profiles%rowtype; c integer; left_ integer;
begin
    perform public.rb_need_feature('extraction');
    p := public.rb_lock_me();
    w := public.rb_ext_me();
    perform public.rb_rate(p.id, 'ext_bank', 20);
    if amount is null or amount <= 0 or amount > 1000000 then raise exception 'rb_bad_amount'; end if;
    if dir = 'out' then                                  -- amount = R-Dollars; 1000 R$ = 2500 coins
        if w.dollars < amount then raise exception 'rb_not_enough'; end if;
        c := floor(amount / public.rb_cfg('ext_out_rate'));
        left_ := public.rb_cfg('ext_out_cap')::int - public.rb_ext_out_used(p.id);
        if c <= 0 then raise exception 'rb_bad_amount'; end if;
        if c > left_ then raise exception 'rb_ext_cap'; end if;
        update public.rb_ext_wallet set dollars = dollars - amount where owner = p.id;
        perform public.rb_pay(p.id, c, 0, 'ext_bank_out', null);
        insert into public.rb_ext_bank (owner, dir, coins, dollars) values (p.id, 'out', c, amount);
    else
        raise exception 'rb_bad_choice';                 -- coins into R$ is closed
    end if;
    return public.rb_ext_view(p.id);
end $$;

create or replace function public.rb_ext_deploy(biome integer, loadout jsonb, tokens jsonb, starter boolean DEFAULT false)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare w public.rb_ext_wallet%rowtype; e jsonb; k text; cnt integer; need jsonb := '{}'::jsonb; r public.rb_ext_runs%rowtype;
        slots integer := 0; it public.rb_ext_items%rowtype; t text;
begin
    perform public.rb_need_feature('extraction');
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_run', 6);
    perform public.rb_ext_expire(w.owner);
    update public.rb_ext_runs set state = 'dead', ended = now(), result = jsonb_build_object('why', 'abandoned')
     where owner = w.owner and state = 'live';
    if biome is null or biome < 0 or biome > 4 then raise exception 'rb_bad_choice'; end if;
    -- the free Rookie Kit (starter): Plains only, a fixed kit that costs nothing and never comes back; no cooldown
    if coalesce(starter, false) then
        if biome <> 0 then raise exception 'rb_ext_starter'; end if;
        loadout := jsonb_build_object('body', null, 'head', 'cap', 'cloak', null, 'feet', 'sneakers', 'starter', true,
            'hot', jsonb_build_array(jsonb_build_array('bow', 1, 1, '[]'::jsonb), jsonb_build_array('knife', 1), jsonb_build_array('basic_kit', 1)),
            'inv', jsonb_build_array(jsonb_build_array('warmers', 1), null, null, null, null, null, null, null, null, null, null, null, null, null, null,
                                     null, null, null, jsonb_build_array('arrows', 24), null, jsonb_build_array('bandage', 2), null, null), 'pocket', null);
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
    -- 12.8: no kit minimum any more: anyone can drop anywhere (the game warns about the risk)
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

-- 2) items + raid caps
-- 13.4: the new R-Extraction items, and bigger limits on what one raid can bring home.
-- Until this runs, the game simply doesn't drop or sell the new items (it checks what the server knows).

insert into public.rb_ext_items (item, kind, tier, price, sell, lvl, stack) values
('old_coins','valuable','standard',0,40,0,5),('compass_b','valuable','standard',0,70,0,5),('radio','valuable','rare',0,220,1,5),
('jade','valuable','special',0,520,2,5),('diamond','valuable','epic',0,1500,3,5),('meteor','valuable','exotic',0,3200,4,5),
('painkillers','heal','standard',70,22,0,4),('adrenaline','heal','special',520,180,2,2),('blanket','warm','rare',240,80,1,2),
('nvg','head','epic',2800,1050,2,1)
on conflict (item) do nothing;

-- Two of the three Plains extractions so far were thrown out for bringing home more than 1,500 R$ (the old limit):
-- the limits per zone go up so an honest good raid is never voided.
CREATE OR REPLACE FUNCTION public.rb_ext_finish(run uuid, outcome text, haul jsonb, deepest integer, kills integer)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare w public.rb_ext_wallet%rowtype; r public.rb_ext_runs%rowtype; secs numeric; e jsonb; k text; cnt integer;
        have jsonb := '{}'::jsonb; brought jsonb := '{}'::jsonb; gained integer := 0; it public.rb_ext_items%rowtype;
        caps integer[] := array[6000, 10000, 15000, 22000, 32000]; cash integer := 0; bonus integer := 0; slots integer := 0;
        reach integer;
begin
    w := public.rb_ext_me();
    perform public.rb_rate(w.owner, 'ext_run', 12);
    select * into r from public.rb_ext_runs x where x.id = run and x.owner = w.owner for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if r.state <> 'live' then return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'already', true); end if;
    secs := extract(epoch from now() - r.started);
    if outcome <> 'extract' then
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
    if secs < 170 or secs > 1680 then
        update public.rb_ext_runs set state = 'void', ended = now(), result = jsonb_build_object('why', 'time', 'secs', secs) where id = r.id;
        return public.rb_ext_view(w.owner) || jsonb_build_object('paid', 0, 'rejected', true);
    end if;
    reach := least(4, r.biome + floor(greatest(secs - 30, 0) / 80)::int);
    deepest := least(coalesce(deepest, r.biome), reach);
    deepest := greatest(deepest, r.biome);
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
    if r.loadout ? 'starter' then
        for k, e in select * from jsonb_each(have) loop
            cnt := (e #>> '{}')::int - coalesce((brought ->> k)::int, 0);
            if cnt > 0 then have := jsonb_set(have, array[k], to_jsonb(cnt)); else have := have - k; end if;
        end loop;
        slots := 0;
        for k, e in select * from jsonb_each(have) loop
            cnt := (e #>> '{}')::int;
            select * into it from public.rb_ext_items x where x.item = k;
            if k = 'cash' then reach := cnt; elsif found then reach := it.sell * cnt; else reach := 100000; end if;
            if slots + reach > 500 then have := have - k; else slots := slots + reach; end if;
        end loop;
        slots := 0;
    end if;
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
end $function$;

-- 3) ranked streak + Rubenite bots
-- 13.5: ranked win streaks and the Rubenite karting bots.
-- A win streak pays more and more: +4 rating for the 2nd win in a row, +8 for the 3rd ... up to +30.
-- Losing a streak of 2 or more costs a little more than a normal loss: 2 + the streak length, at most 10.

-- Hoops: a win was always +25, a loss -13 to -30 by the margin.
CREATE OR REPLACE FUNCTION public.rb_hoops_rank_apply(who uuid, won boolean, margin integer DEFAULT 99)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare r public.rb_hoops_rank%rowtype; d integer; floor_ integer;
begin
    insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
    select * into r from public.rb_hoops_rank where player = who for update;
    d := case when won then 25 else -(12 + least(18, round(greatest(1, coalesce(margin, 99)) * 0.9)::int)) end;
    if won and coalesce(r.streak, 0) >= 1 then
        d := d + least(30, 4 * r.streak);                       -- 13.5: the streak bonus keeps growing
    elsif not won and coalesce(r.streak, 0) >= 2 then
        d := d - least(10, 2 + r.streak);                       -- 13.5: breaking a streak costs a little more
    end if;
    floor_ := least(r.checkpoint, r.mmr);
    d := greatest(d, floor_ - r.mmr);
    update public.rb_hoops_rank set mmr = r.mmr + d, wins = wins + case when won then 1 else 0 end,
           losses = losses + case when won then 0 else 1 end,
           streak = case when won then greatest(streak, 0) + 1 else least(streak, 0) - 1 end,
           best = greatest(best, r.mmr + d),
           checkpoint = case when r.mmr + d >= 1150 then 1150 when r.mmr < r.checkpoint then 0 else r.checkpoint end,
           updated_at = now() where player = who;
    return d;
end $function$;

-- Karting: the old +-20 % streak multiplier becomes the same growing bonus.
CREATE OR REPLACE FUNCTION public.rb_kart_ranked_delta(m numeric, place integer, my_ms integer, slow_ms integer, fast_ms integer, slow_elo integer, fast_elo integer, wc_ms integer, placement boolean, streak integer, leave boolean)
 RETURNS numeric
 LANGUAGE plpgsql
 IMMUTABLE
 SET search_path TO ''
AS $function$
declare
    mm float8 := coalesce(m, 0)::float8;
    e float8; s float8; k float8; d float8; t float8; band float8; wc float8; dev float8; share float8; pos float8;
    tier integer; lo integer; hi integer;
begin
    e := (1 / (1 + power(10, (slow_elo - mm) / 400))  + 1 / (1 + power(10, (fast_elo - mm) / 400))) / 2;
    s := (3 - place) / 2.0;
    tier := case when mm < 500 then 0 when mm < 1150 then 1 when mm < 2000 then 2 else 3 end;
    k := (case when coalesce(placement, false) then 72 else 48 end)::float8
         * (array[1.15, 1.00, 0.92, 0.85]::float8[])[tier + 1];
    d := k * (s - e);
    if place = 2 and my_ms is not null then
        lo := least(slow_ms, fast_ms); hi := greatest(slow_ms, fast_ms);
        pos := case when hi > lo then greatest(0, least(1, (my_ms - lo)::float8 / (hi - lo))) else 0.5 end;
        d := d + 6 * (1 - 2 * pos);
    end if;
    if my_ms is null or coalesce(leave, false) then
        t := -30;
    else
        band := 0.20 + 0.25 * (1 - least(1, greatest(0, mm) / 2000));
        wc := wc_ms / 1000.0;
        dev := (my_ms / 1000.0 - wc) / wc;
        t := 30 * greatest(-1, least(1, (band - dev) / band));
        if t < 0 then
            share := case place when 1 then 0.15 when 2 then 0.25 else 1.0 end;
            t := t * share;
        end if;
    end if;
    d := d + t;
    if d > 0 and coalesce(streak, 0) > 0 then d := d + least(30, 4 * streak); end if;          -- 13.5
    if d < 0 and coalesce(streak, 0) >= 2 then d := d - least(10, 2 + streak); end if;         -- 13.5
    if d < 0 and coalesce(streak, 0) < 0 then d := d * (1 + least(0.20::float8, 0.04 * -streak)); end if;
    if coalesce(leave, false) and d < 0 then d := d * 1.25; end if;
    d := greatest(-90, least(120, d));
    return round(d::numeric, 4);
end $function$;

-- Karting bots: at Rubenite (2 000+) you race the Grand Prix bot and the World Champion. Below, the bots are picked a
-- little closer above you than before, so every race is a real fight.
CREATE OR REPLACE FUNCTION public.rb_kart_pick_bots(m numeric)
 RETURNS integer[]
 LANGUAGE plpgsql
 IMMUTABLE
 SET search_path TO ''
AS $function$
declare slow integer; fast integer;
begin
    if m is null or m < 150 then return array[100, 300]; end if;
    if m >= 2000 then return array[2750, 3000]; end if;
    select max(l.v) into slow
      from (select unnest(array[100, 300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750]) as v) l
     where l.v <= least(m - 100, 2750);
    select min(l.v) into fast
      from (select unnest(array[300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750, 3000]) as v) l
     where l.v >= m + 200;
    return array[coalesce(slow, 100), coalesce(fast, 3000)];
end $function$;

-- 4) security
-- 13.5: security. Logged-out visitors (the "anon" role) could call 28 game functions directly through the API:
-- karting and hoops rooms, ranked, the garage, live spectating, badges and three admin lists. Each one still checked
-- the account inside, but there is no reason to let a logged-out visitor reach them at all. Only the functions
-- that are needed before you log in (create an account, log in, reset a password) stay open.
do $$
declare f record;
begin
    for f in
        select p.oid::regprocedure as sig
          from pg_proc p join pg_namespace n on n.oid = p.pronamespace
         where n.nspname = 'public' and p.prosecdef
           and p.proname in ('rb_admin_balance', 'rb_admin_kart_mmr', 'rb_admin_rank_list', 'rb_admin_set_rank',
                             'rb_garage_get', 'rb_garage_set', 'rb_hoops_room_invite', 'rb_hoops_room_lock',
                             'rb_kart_invite', 'rb_kart_kick', 'rb_kart_lock', 'rb_kart_ranked_finish',
                             'rb_kart_ranked_history', 'rb_kart_ranked_info', 'rb_kart_ranked_leave', 'rb_kart_ranked_start',
                             'rb_kart_ranked_top', 'rb_kart_ref_ms', 'rb_live_end', 'rb_live_get', 'rb_live_list',
                             'rb_live_push', 'rb_ranked_quest_claim', 'rb_ranked_quests', 'rb_show_badge_get',
                             'rb_show_badge_set', 'rb_show_of', 'rb_swaps_list')
    loop
        execute format('revoke execute on function %s from public, anon', f.sig);
        execute format('grant execute on function %s to authenticated', f.sig);
    end loop;
end $$;

-- Also: turn on leaked-password protection in the Supabase dashboard (Authentication > Policies / Passwords).

-- 5) cleanup + lap check
-- 13.8: remove the old backup tables (rb_bak*: copies made before past updates, never read by the game) and check
-- ranked karting times harder on the server.
do $$
declare t record;
begin
    for t in select tablename from pg_tables where schemaname = 'public' and tablename like 'rb\_bak%' loop
        execute format('drop table if exists public.%I cascade', t.tablename);
    end loop;
end $$;

-- Ranked karting: a race can't be much faster than the World Champion bot (8 % at most), and no lap can be faster than
-- 85 % of the World Champion's average lap. The checks that were there stay.
CREATE OR REPLACE FUNCTION public.rb_kart_ranked_finish(gid uuid, my_ms integer, my_laps integer[], bot_ms integer[], req text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare me uuid := auth.uid(); g public.rb_kart_ranked%rowtype; prev jsonb; res jsonb;
    ref_slow integer; ref_fast integer; s_ms integer; f_ms integer; pl integer; lap integer; s_dnf boolean; f_dnf boolean;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    prev := public.rb_done(me, req);
    if prev is not null then return prev; end if;
    perform public.rb_rate(me, 'kart_ranked', 12);
    perform public.rb_need_feature('kart');
    perform public.rb_lock_me();
    select * into g from public.rb_kart_ranked where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if g.state <> 'open' then raise exception 'rb_ranked_closed'; end if;
    if bot_ms is null or cardinality(bot_ms) <> 2 then raise exception 'rb_bad_time'; end if;
    ref_slow := public.rb_kart_ref_ms(g.track, g.slow_elo);
    ref_fast := public.rb_kart_ref_ms(g.track, g.fast_elo);
    s_dnf := bot_ms[1] is null; f_dnf := bot_ms[2] is null;
    s_ms := coalesce(bot_ms[1], round(ref_slow * 1.40)::integer);
    f_ms := coalesce(bot_ms[2], round(ref_fast * 1.40)::integer);
    if s_ms < round(ref_slow * 0.85) or s_ms > round(ref_slow * 1.40)
       or f_ms < round(ref_fast * 0.85) or f_ms > round(ref_fast * 1.40) then
        raise exception 'rb_bad_time';
    end if;
    if my_ms is null then
        pl := 3;
    else
        if my_laps is null or cardinality(my_laps) <> 3 then raise exception 'rb_bad_time'; end if;
        if my_ms > 600000 or my_ms < round(g.wc_ms * 0.92) then raise exception 'rb_glitch'; end if;       -- 13.8: was 0.85
        if abs((my_laps[1] + my_laps[2] + my_laps[3]) - my_ms) > 2 then raise exception 'rb_bad_time'; end if;
        foreach lap in array my_laps loop
            if lap < 10000 or lap > 120000 or lap < round(g.wc_ms / 3.0 * 0.85) then raise exception 'rb_bad_time'; end if;   -- 13.8
        end loop;
        if extract(epoch from (now() - g.started_at)) * 1000 < my_ms - 1000 then raise exception 'rb_glitch'; end if;
        pl := 1 + (case when not s_dnf and s_ms < my_ms then 1 else 0 end)
                + (case when not f_dnf and f_ms < my_ms then 1 else 0 end);
    end if;
    res := public.rb_kart_ranked_apply(g, my_ms, s_ms, f_ms, pl, false, 'done');
    return public.rb_remember(me, req, res);
end $function$;
