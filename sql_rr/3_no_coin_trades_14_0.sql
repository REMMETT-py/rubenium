-- 14.0: coins can no longer be moved from one player to another. Trades swap items and keys only.
-- rb_trade_offer ignores any coin amount (old versions of the app still send one), open trades lose their coins,
-- and rb_trade_confirm never moves coins, even for a trade row written before this change.

create or replace function public.rb_trade_offer(trade uuid, items uuid[], coins integer, keys integer)
 returns integer language plpgsql security definer set search_path to '' as $function$
declare me uuid := auth.uid(); t public.rb_trades%rowtype; my text; p public.profiles%rowtype; n integer;
begin
    perform public.rb_rate(auth.uid(), 'trade', 90);
    perform public.rb_need_feature('trading');
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into t from public.rb_trades where id = trade for update;
    if not found or (t.a <> me and t.b <> me) or t.state <> 'open' then raise exception 'rb_trade_gone'; end if;
    my := case when t.a = me then 'a' else 'b' end;
    items := coalesce(items, '{}');
    n := coalesce(array_length(items, 1), 0);
    if n > 8 or n <> (select count(distinct x) from unnest(items) x) then raise exception 'rb_bad_offer'; end if;
    select * into p from public.profiles where id = me;
    coins := 0;                                                   -- 14.0: no coins in trades
    keys := coalesce(keys, 0);
    if keys < 0 or keys > p.keys or keys > 99 then raise exception 'rb_not_enough'; end if;
    update public.rb_items set locked = null where owner = me and locked = 'trade:' || t.id;
    delete from public.rb_trade_items where rb_trade_items.trade = t.id and rb_trade_items.side = my;
    if n > 0 then
        perform 1 from public.rb_items where id = any (items) order by id for update;
        if (select count(*) from public.rb_items it join public.rb_catalog c on c.id = it.item
             where it.id = any (items) and it.owner = me and it.locked is null and c.tradeable) <> n then
            raise exception 'rb_item_locked';
        end if;
        update public.rb_items set locked = 'trade:' || t.id where id = any (items);
        insert into public.rb_trade_items (trade, side, item, what)
            select t.id, my, it.id, it.item from public.rb_items it where it.id = any (items);
    end if;
    update public.rb_trades set a_coins = 0, b_coins = 0,
                                a_keys = case when my = 'a' then rb_trade_offer.keys else a_keys end,
                                b_keys = case when my = 'b' then rb_trade_offer.keys else b_keys end,
           a_ready = false, b_ready = false, a_ok = false, b_ok = false, ready_at = null,
           version = version + 1, updated = now()
     where id = t.id;
    return t.version + 1;
end $function$;

create or replace function public.rb_trade_confirm(trade uuid, seen_version integer)
 returns jsonb language plpgsql security definer set search_path to '' as $function$
declare me uuid := auth.uid(); t public.rb_trades%rowtype; pa public.profiles%rowtype; pb public.profiles%rowtype;
        bad boolean;
begin
    perform public.rb_rate(auth.uid(), 'trade', 90);
    perform public.rb_need_feature('trading');
    select * into t from public.rb_trades where id = trade for update;
    if not found or me is null or (t.a <> me and t.b <> me) or t.state <> 'open' then raise exception 'rb_trade_gone'; end if;
    if t.version <> seen_version then raise exception 'rb_trade_changed'; end if;
    if not (t.a_ready and t.b_ready) or t.ready_at is null then raise exception 'rb_not_ready'; end if;
    if now() < t.ready_at + interval '5 seconds' then raise exception 'rb_wait'; end if;
    if t.a = me then t.a_ok := true; else t.b_ok := true; end if;
    update public.rb_trades set a_ok = t.a_ok, b_ok = t.b_ok, updated = now() where id = t.id;
    if not (t.a_ok and t.b_ok) then return jsonb_build_object('done', false); end if;
    perform 1 from public.profiles where id in (t.a, t.b) order by id for update;
    select * into pa from public.profiles where id = t.a;
    select * into pb from public.profiles where id = t.b;
    perform 1 from public.rb_items where id in (select item from public.rb_trade_items where rb_trade_items.trade = t.id)
      order by id for update;
    select exists (select 1 from public.rb_trade_items ti left join public.rb_items it on it.id = ti.item
                    where ti.trade = t.id
                      and (it.id is null or it.owner <> (case ti.side when 'a' then t.a else t.b end)
                           or it.locked is distinct from 'trade:' || t.id)) into bad;
    if bad or pa.keys < t.a_keys or pb.keys < t.b_keys then
        perform public.rb_trade_end(t.id, 'failed');
        return jsonb_build_object('done', false, 'failed', true);
    end if;
    update public.rb_items it set owner = case ti.side when 'a' then t.b else t.a end, locked = null, origin = 'trade'
      from public.rb_trade_items ti where ti.trade = t.id and ti.item = it.id;
    insert into public.rb_seen (owner, item)
        select case ti.side when 'a' then t.b else t.a end, ti.what from public.rb_trade_items ti where ti.trade = t.id
        on conflict do nothing;
    if t.b_keys <> t.a_keys then                                 -- 14.0: keys only, never coins
        perform public.rb_pay(t.a, 0, t.b_keys - t.a_keys, 'trade', t.id::text);
        perform public.rb_pay(t.b, 0, t.a_keys - t.b_keys, 'trade', t.id::text);
    end if;
    update public.rb_trades set a_coins = 0, b_coins = 0 where id = t.id;
    perform public.rb_fix_equip(t.a);
    perform public.rb_fix_equip(t.b);
    update public.rb_trades set state = 'done', updated = now() where id = t.id;
    return jsonb_build_object('done', true);
end $function$;

-- open trades: their coins go to zero and both sides confirm again
update public.rb_trades set a_coins = 0, b_coins = 0, a_ready = false, b_ready = false, a_ok = false, b_ok = false,
       ready_at = null, version = version + 1, updated = now()
 where state = 'open' and (a_coins <> 0 or b_coins <> 0);
