-- 11.15.6: new gear, found-only items, the metal bars, and the Rookie Kit without a cooldown. Run the whole file once.
insert into public.rb_ext_items (item, kind, tier, price, sell, lvl, stack) values
    ('scrapvest', 'body', 'standard', 280, 100, 0, 1),
    ('stormcoat', 'body', 'special', 1700, 650, 1, 1),
    ('hardhat', 'head', 'standard', 120, 42, 0, 1),
    ('ballhelm', 'head', 'epic', 3400, 1300, 3, 1),
    ('rock_cloak', 'cloak', 'rare', 600, 220, 1, 1),
    ('pine_cloak', 'cloak', 'special', 950, 360, 2, 1),
    ('waders', 'feet', 'rare', 600, 220, 1, 1),
    ('runners', 'feet', 'rare', 700, 260, 1, 1),
    ('bar_bronze', 'valuable', 'rare', 0, 320, 0, 3),
    ('bar_silver', 'valuable', 'special', 0, 900, 2, 3),
    ('bar_gold', 'valuable', 'epic', 0, 2400, 3, 3)
on conflict (item) do update set kind = excluded.kind, tier = excluded.tier, price = excluded.price, sell = excluded.sell,
    lvl = excluded.lvl, stack = excluded.stack;

-- found in raids only: price 0 means the shop will not sell them
update public.rb_ext_items set price = 0 where item in ('springs', 'skates', 'hover');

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
    -- the free Rookie Kit (starter): Plains only, a fixed kit that costs nothing and never comes back; no cooldown
    if coalesce(starter, false) then
        if biome <> 0 then raise exception 'rb_ext_starter'; end if;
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
