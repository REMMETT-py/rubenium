-- 14.0.4: every card starts at level 1, whatever its rarity, and Arenas 1-2 only have Commons (the 4 Rares of
-- Arena 1 become Commons). Rares come from Arena 3, Epics from 4, Legendaries from 5, Mythics from 8.
-- Existing cards keep their place on their ladder: new level = old level - old starting level + 1. Copies, gold
-- and trophies are kept.

-- 1. existing cards, measured from the old starting levels (before the rarities change)
update public.rb_rr_card o set lvl = greatest(1, o.lvl - (case k.rar when 'C' then 1 when 'R' then 3 when 'E' then 6 when 'L' then 9 else 11 end) + 1)
  from public.rb_rr_catalog k where k.cid = o.cid;

-- 2. Arena 1 is all Commons
update public.rb_rr_catalog set rar = 'C' where cid in ('vault_giant', 'crystal_sharpshooter', 'ember_orb', 'gilded_brute');

-- 3. level 1 for every rarity, and the copies a level takes
create or replace function public.rb_rr_start_lvl(rar text) returns integer language sql immutable set search_path to '' as $f$
    select 1 $f$;

create or replace function public.rb_rr_copies(rar text, to_lvl integer) returns integer language sql immutable set search_path to '' as $f$
    select case rar
        when 'C' then (array[0,2,4,10,20,50,100,200,400,800,1000,1500])[to_lvl]
        when 'R' then (array[0,1,2,4,6,10,20,50,100,200,400,500])[to_lvl]
        when 'E' then (array[0,1,1,2,2,4,6,10,20,30,40,50])[to_lvl]
        when 'L' then (array[0,1,1,1,2,2,2,3,4,6,8,10])[to_lvl]
        else (array[0,1,1,1,1,1,2,2,2,3,3,3])[to_lvl] end $f$;

-- 4. chests: no Rares before Arena 3 (those cards are Commons instead), and a rarity with nothing to give falls back
--    to Commons instead of being lost
create or replace function public.rb_rr_roll(me uuid, kind text, arena integer) returns jsonb
language plpgsql security definer set search_path to '' as $f$
declare r public.rb_rr_player%rowtype; n integer; g integer; nr integer; ne integer; nl integer := 0; nm integer := 0; nc integer;
        out jsonb := '[]'::jsonb; c text; k integer; stacks integer; amt integer; left_ integer; pe integer; pl integer; pm integer;
        a integer := greatest(1, least(10, arena)); want text; cnt integer; got_new boolean; rar_got text;
begin
    select * into r from public.rb_rr_player where owner = me for update;
    n := case kind when 'silver' then 6 + 4 * a when 'golden' then 18 + 10 * a when 'magic' then 40 + 15 * a
                   when 'frost' then 30 + 12 * a when 'royal' then 30 + 12 * a when 'mythic' then 20 + 8 * a
                   when 'free' then 4 + 2 * a when 'crown' then 15 + 6 * a else 6 + 4 * a end;
    g := case kind when 'silver' then 20 + 15 * a when 'golden' then 60 + 40 * a when 'magic' then 120 + 80 * a
                   when 'frost' then 100 + 60 * a when 'royal' then 150 + 60 * a when 'mythic' then 200 + 80 * a
                   when 'free' then 10 + 10 * a when 'crown' then 80 + 40 * a else 20 end;
    g := round(g * (0.85 + random() * 0.3))::integer;
    nr := (case kind when 'golden' then 2 when 'magic' then 4 when 'frost' then 3 when 'royal' then 3 when 'mythic' then 3 when 'crown' then 1 else 0 end)
          + floor(n * 0.16 * (0.7 + random() * 0.6))::integer;
    if a < 3 then nr := 0; end if;
    ne := case kind when 'magic' then 1 when 'frost' then 1 when 'royal' then 1 when 'mythic' then 1 else 0 end;
    if random() < n * 0.012 then ne := ne + 1; end if;
    pe := coalesce((r.pity->>'E')::int, 0); pl := coalesce((r.pity->>'L')::int, 0); pm := coalesce((r.pity->>'M')::int, 0);
    if ne = 0 and a >= 4 and pe + 1 >= 12 then ne := 1; end if;
    if a >= 5 then
        if kind = 'mythic' or pl + 1 >= 90 or random() < n * (case kind when 'frost' then 0.0007 else 0.00035 end) then nl := 1; end if;
    end if;
    if a >= 8 then
        if pm + 1 >= 160 or random() < n * (case kind when 'mythic' then 0.004 else 0.0002 end) then nm := 1; end if;
    end if;
    if a < 4 then ne := 0; end if;
    nc := greatest(0, n - nr - ne * 2 - nl - nm);
    for want, cnt, stacks in select * from (values ('C', nc, case when nc > 30 then 3 else 2 end), ('R', nr, case when nr > 8 then 2 else 1 end),
                                                ('E', ne, 1), ('L', nl, 1), ('M', nm, 1)) v(rar, cnt, stacks) loop
        if cnt <= 0 then continue; end if;
        left_ := cnt;
        for k in 1..stacks loop
            exit when left_ <= 0;
            c := null;
            rar_got := want;
            select k2.cid into c from public.rb_rr_catalog k2 where k2.rar = want and k2.arena <= a order by random() limit 1;
            if c is null then
                rar_got := 'C';
                select k2.cid into c from public.rb_rr_catalog k2 where k2.rar = 'C' and k2.arena <= a order by random() limit 1;
            end if;
            if c is null then exit; end if;
            amt := case when k = stacks then left_ else greatest(1, round(left_ * (0.35 + random() * 0.3))::integer) end;
            left_ := left_ - amt;
            select not exists (select 1 from public.rb_rr_card o where o.owner = me and o.cid = c) into got_new;
            if got_new then
                insert into public.rb_rr_card (owner, cid, lvl, copies, fresh) values (me, c, public.rb_rr_start_lvl(rar_got), amt - 1, true);
            else
                update public.rb_rr_card o set copies = o.copies + amt, fresh = true where o.owner = me and o.cid = c;
            end if;
            out := out || jsonb_build_object('cid', c, 'n', amt, 'rar', rar_got, 'new', got_new);
        end loop;
    end loop;
    update public.rb_rr_player set gold = gold + g,
        pity = jsonb_build_object('E', case when ne > 0 then 0 else pe + 1 end, 'L', case when nl > 0 then 0 else pl + 1 end,
                                  'M', case when nm > 0 then 0 else pm + 1 end)
     where owner = me;
    return jsonb_build_object('kind', kind, 'gold', g, 'cards', out);
end $f$;
revoke all on function public.rb_rr_roll(uuid, text, integer) from public, anon, authenticated;
