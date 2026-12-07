-- 15.4.4: Ruben Royale shop refreshes every 2 hours; card stacks grow with the arena; free gold = 25 per arena level.
begin;
alter table public.rb_rr_player add column if not exists shop_slot text;

create or replace function public.rb_rr_shop_key() returns text
language sql stable set search_path to '' as $$
    select to_char(now() at time zone 'Europe/Paris', 'YYYYMMDD') || '-' || (extract(hour from now() at time zone 'Europe/Paris')::int / 2)::text
$$;

CREATE OR REPLACE FUNCTION public.rb_rr_shop()
 RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path TO ''
AS $function$
declare me uuid := auth.uid(); k text := public.rb_rr_shop_key(); r public.rb_rr_player%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rr_row(me);
    select * into r from public.rb_rr_player where owner = me;
    if r.shop_slot is distinct from k then
        update public.rb_rr_player set shop_slot = k, shop_day = (now() at time zone 'Europe/Paris')::date, shop_bought = '{}' where owner = me;
    end if;
    return public.rb_rr_shop_list(me);
end $function$;

CREATE OR REPLACE FUNCTION public.rb_rr_shop_list(me uuid)
 RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path TO ''
AS $function$
declare r public.rb_rr_player%rowtype; d text := public.rb_rr_shop_key(); a integer; out jsonb;
        want text[] := array['L', 'E', 'E', 'R', 'R', 'C', 'C']; picked text[] := '{}'; seen_rar text[] := '{}';
        i integer; c record; chain text[]; rr text; big boolean; n integer; price integer; mult integer;
begin
    select * into r from public.rb_rr_player where owner = me;
    a := public.rb_rr_arena(r.trophies);
    mult := 1 + a / 4;
    out := jsonb_build_array(jsonb_build_object('chest', 'royal', 'price', 5, 'cur', 'keys'));
    for i in 1..7 loop
        chain := case want[i] when 'L' then array['L', 'E', 'R', 'C'] when 'E' then array['E', 'R', 'C'] when 'R' then array['R', 'C']
                 else array['C'] end;
        c := null;
        foreach rr in array chain loop
            if (rr = 'L' and a < 5) or (rr = 'E' and a < 4) then continue; end if;
            select k.cid, k.rar into c from public.rb_rr_catalog k
              join public.rb_rr_card o on o.owner = me and o.cid = k.cid
             where k.rar = rr and not (k.cid = any(picked))
             order by md5(k.cid || me::text || d || i::text) limit 1;
            exit when c.cid is not null;
        end loop;
        if c.cid is null then
            out := out || jsonb_build_array(jsonb_build_object('none', true));
            continue;
        end if;
        picked := picked || c.cid::text;
        big := not (c.rar = any(seen_rar));
        seen_rar := seen_rar || c.rar::text;
        n := case c.rar when 'C' then case when big then 20 else 10 end when 'R' then case when big then 5 else 3 end
                        when 'E' then case when big then 2 else 1 end else 1 end;
        if c.rar <> 'L' then n := n * mult; end if;
        price := case c.rar when 'C' then 10 * n when 'R' then 100 * n when 'E' then 1000 * n when 'L' then 40000 else 60000 end;
        out := out || jsonb_build_array(jsonb_build_object('cid', c.cid, 'n', n, 'price', price, 'cur', 'gold'));
    end loop;
    out := out || jsonb_build_array(jsonb_build_object('gold', 25 * a, 'price', 0, 'cur', 'free'));
    return out;
end $function$;

CREATE OR REPLACE FUNCTION public.rb_rr_shop_buy(slot integer)
 RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path TO ''
AS $function$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; o jsonb; d date := (now() at time zone 'Europe/Paris')::date; got jsonb := '{}'::jsonb;
        k text := public.rb_rr_shop_key();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_shop', 20);
    perform public.rb_lock_me();
    r := public.rb_rr_row(me);
    if slot < 0 or slot > 8 then raise exception 'rb_bad_choice'; end if;
    if r.shop_slot is distinct from k then update public.rb_rr_player set shop_day = d, shop_slot = k, shop_bought = '{}' where owner = me; r.shop_bought := '{}'; end if;
    if slot = any(r.shop_bought) then raise exception 'rb_already_claimed'; end if;
    o := public.rb_rr_shop_offer(me, slot);
    if o ? 'none' then raise exception 'rb_bad_choice'; end if;
    if o->>'cur' = 'gold' then
        if r.gold < (o->>'price')::int then raise exception 'rb_rr_gold'; end if;
        update public.rb_rr_player set gold = gold - (o->>'price')::int where owner = me;
    elsif o->>'cur' = 'keys' then
        perform public.rb_pay(me, 0, -(o->>'price')::int, 'rr_shop', 'royal');
    elsif o->>'cur' <> 'free' then
        raise exception 'rb_bad_choice';
    end if;
    update public.rb_rr_player set shop_bought = shop_bought || slot where owner = me;
    if o ? 'cid' then
        update public.rb_rr_card set copies = copies + (o->>'n')::int, fresh = true where owner = me and cid = o->>'cid';
        got := jsonb_build_object('cards', jsonb_build_array(jsonb_build_object('cid', o->>'cid', 'n', (o->>'n')::int)));
    elsif o ? 'chest' then
        got := jsonb_build_object('chest', public.rb_rr_roll(me, o->>'chest', public.rb_rr_arena(r.trophies)));
    else
        update public.rb_rr_player set gold = gold + (o->>'gold')::int where owner = me;
        got := jsonb_build_object('gold', (o->>'gold')::int);
    end if;
    return jsonb_build_object('got', got, 'state', public.rb_rr_state(me));
end $function$;

grant execute on function public.rb_rr_shop_key() to authenticated;
commit;
