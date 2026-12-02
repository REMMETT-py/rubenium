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
