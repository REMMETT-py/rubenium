-- 15.2: Parking paid 12 to 50 coins a puzzle, far below the other free games (Timing ~115, Cups ~300 a round).
-- Three times more now: Easy 36-75, Medium 54-115, Hard 90-150. The daily cap per game still applies.
CREATE OR REPLACE FUNCTION public.rb_park_finish(round uuid, moves jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare p public.profiles%rowtype; r public.rb_park%rowtype; l public.rb_park_levels%rowtype; n integer;
        secs double precision; pay integer := 0; base integer; top integer;
begin
    perform public.rb_need_feature('minigames');
    p := public.rb_lock_me();
    select * into r from public.rb_park where id = round and owner = p.id for update;
    if not found or not r.open then raise exception 'rb_round_gone'; end if;
    update public.rb_park set open = false where id = r.id;
    select * into l from public.rb_park_levels where id = r.level;
    n := public.rb_park_play(l.layout, moves);
    secs := extract(epoch from (clock_timestamp() - r.at));
    if n < 0 then
        if r.duel is not null then perform public.rb_duel_score(r.duel, p.id, 9999, secs); end if;
        return jsonb_build_object('paid', 0, 'why', 'moves', 'coins', p.coins);
    end if;
    if secs < 2 + 0.3 * n or secs > 3600 then
        update public.rb_park set moves = n where id = r.id;
        if r.duel is not null then perform public.rb_duel_score(r.duel, p.id, 9999, secs); end if;
        return jsonb_build_object('paid', 0, 'why', 'time', 'moves', n, 'coins', p.coins);
    end if;
    if r.duel is not null then
        update public.rb_park set moves = n where id = r.id;
        perform public.rb_duel_score(r.duel, p.id, n, secs);
        return jsonb_build_object('paid', 0, 'moves', n, 'best', l.best, 'duel', r.duel, 'coins', p.coins,
                                  'secs', round(secs::numeric, 1));
    end if;
    base := (array[36, 54, 90])[l.tier]; top := (array[75, 115, 150])[l.tier];
    pay := base + round((top - base) * least(1.0, l.best::numeric / greatest(n, 1)));
    pay := public.rb_game_pay(p.id, 'park', pay);
    update public.rb_park set moves = n, paid = pay where id = r.id;
    insert into public.rb_rounds (owner, game, bet, secret, open, paid)
        values (p.id, 'park', 0, jsonb_build_object('moves', n, 'best', l.best), false, pay);
    perform public.rb_pay(p.id, pay, 0, 'park', l.id::text);
    return jsonb_build_object('paid', pay, 'moves', n, 'best', l.best, 'coins', p.coins + pay,
                              'secs', round(secs::numeric, 1), 'day', public.rb_park_day(p.id));
end $function$;
