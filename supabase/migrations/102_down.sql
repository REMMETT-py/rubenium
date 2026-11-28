-- Rubenium 10.0.3 undo: the free games allowance is gone (no hourly or daily limit), the free spin and its odds are as
-- in 10.0, and titles and boards are as in 10.0 (no Hoops board). The log of free coins is dropped.
begin;
create or replace function public.rb_skill_pay(who uuid, g text, base integer)
 returns integer
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare w jsonb := public.rb_skill_window(who, g); pay integer; why text;
begin
    if coalesce(base, 0) <= 0 then return 0; end if;
    pay := public.rb_scaled(round(base * coalesce(public.rb_cfg('skill_pay_mult'), 1))::int, public.rb_tier_mult(who));
    if (w ->> 'fresh_left')::int > 0 then
        pay := round(pay * coalesce(public.rb_cfg('skill_fresh_mult'), 2))::int;        -- the fresh bonus
    end if;
    why := public.rb_integrity(who, g, base);
    insert into public.rb_skill_log (owner, game, base, pay, held) values (who, g, base, pay, why is not null);
    if pay <= 0 then return 0; end if;
    if why is not null then
        insert into public.rb_held (owner, game, coins, why) values (who, g, pay, why);
        return 0;
    end if;
    perform public.rb_pay(who, pay, 0, 'skill', g);
    perform public.rb_key_find(who, g);
    return pay;
end $function$;

create or replace function public.rb_game_pay(who uuid, g text, pay integer)
 returns integer
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare w json := public.rb_game_window(who, g); n integer := (w ->> 'rounds')::int; fr integer := (w ->> 'full')::int;
        m numeric := public.rb_level_mult(who) * public.rb_tier_mult(who); got bigint; cap bigint := (w ->> 'cap')::bigint;
begin
    pay := round(pay * coalesce(public.rb_cfg('game_pay_mult'), 1) * m);
    if n >= fr * 2 then pay := pay / 4; elsif n >= fr then pay := pay / 2; end if;
    if cap >= 1000000000 then
        got := greatest(0, pay);                                                -- 9.2.1: no daily cap (Casino Legend)
    else
        got := greatest(0, least(pay::bigint, floor(cap * m)::bigint - (w ->> 'paid')::bigint));
    end if;
    if got > 0 then perform public.rb_key_find(who, g); end if;
    return got::int;
end $function$;

-- ---------------------------------------------------------------- 2. the free spin
create or replace function public.rb_spin_table(m numeric)
 returns jsonb
 language sql
 immutable
 set search_path to ''
as $function$
    select jsonb_build_object(
        'slots', jsonb_build_array(public.rb_scaled(100, m), public.rb_scaled(200, m), public.rb_scaled(400, m),
                                   public.rb_scaled(750, m), public.rb_scaled(1500, m), public.rb_scaled(3000, m),
                                   public.rb_scaled(7500, m), -1, -2, -3),
        'odds', jsonb_build_array(1200, 1900, 1800, 1500, 900, 400, 100, 1100, 500, 600)) $function$;

create or replace function public.rb_spin_pay(p public.profiles, prize jsonb)
 returns void
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare gold boolean := coalesce((prize ->> 'gold')::boolean, false);
begin
    update public.profiles set spin_prize = null, gold_wheels = gold_wheels + case when gold then 1 else 0 end where id = p.id;
    insert into public.rb_rounds (owner, game, bet, secret, open, paid) values (p.id, 'spin', 0,
        jsonb_build_object('keys', (prize ->> 'won_keys')::int, 'gold', gold, 'coupon', prize ->> 'coupon'), false, (prize ->> 'won')::int);
    perform public.rb_pay(p.id, (prize ->> 'won')::int, (prize ->> 'won_keys')::int, 'spin', null);
    if prize ->> 'coupon' is not null then perform public.rb_give(p.id, prize ->> 'coupon', 'spin'); end if;
end $function$;

create or replace function public.rb_spin()
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare p public.profiles%rowtype; r integer; prize jsonb; q public.profiles%rowtype; t jsonb; slots integer[]; odds integer[];
begin
    p := public.rb_lock_me();
    perform public.rb_need_feature('wheel');
    if p.spin_prize is not null then perform public.rb_spin_pay(p, p.spin_prize); end if;     -- a prize from an old app: paid now
    if p.spin_at is not null and now() < p.spin_at + make_interval(hours => public.rb_cfg('spin_hours')::int) then
        raise exception 'rb_too_soon';
    end if;
    t := public.rb_spin_table(public.rb_tier_mult(p.id));
    select array_agg(x::int order by n) into slots from jsonb_array_elements_text(t -> 'slots') with ordinality a(x, n);
    select array_agg(x::int order by n) into odds from jsonb_array_elements_text(t -> 'odds') with ordinality a(x, n);
    r := case when p.rig_gold then 8 else public.rb_roll(odds) end;
    r := coalesce((select least(9, greatest(0, v)) from (select (public.rb_rig_take(p.id, 'wheel', '') ->> 'slot')::int v) s
                   where v is not null), r);
    if p.rig_gold then update public.profiles set rig_gold = false where id = p.id; end if;
    prize := jsonb_build_object('slot', r, 'won', greatest(slots[r + 1], 0), 'won_keys', case when slots[r + 1] = -1 then 1 else 0 end,
                                'gold', slots[r + 1] = -2,
                                'coupon', case when slots[r + 1] = -3 then public.rb_coupon_pick(array[6500, 2700, 700, 100]) end);
    update public.profiles set spin_at = now() where id = p.id;
    perform public.rb_spin_pay(p, prize);
    select * into q from public.profiles where id = p.id;
    return prize || jsonb_build_object('collected', true, 'coins', q.coins, 'keys', q.keys, 'gold_wheels', q.gold_wheels,
                                       'slots', t -> 'slots');
end $function$;

-- ---------------------------------------------------------------- 3. titles and boards
create or replace function public.rb_title_kinds()
 returns text[]
 language sql
 immutable
 set search_path to ''
as $function$
    select array['coins', 'worth', 'level', 'hours', 'badges', 'streak', 'blocks', 'wave', 'tap', 'park', 'memory',
                 'flip', 'golf'] $function$;

create or replace function public.rb_title_values(kind text)
 returns table(id uuid, username text, val bigint)
 language sql
 stable security definer
 set search_path to ''
as $function$
    select w.id, w.username, (case kind
        when 'coins' then w.coins
        when 'level' then w.xp
        when 'hours' then greatest(0, w.minutes - w.board_min0) / 60
        when 'streak' then (case when w.streak_day >= public.rb_today() - 1 then w.streak else 0 end)
        when 'worth' then (select coalesce(sum(public.rb_worth(it.item)), 0) from public.rb_items it where it.owner = w.id)
        when 'badges' then (select count(distinct it.item) from public.rb_items it where it.owner = w.id and it.item like 'badge:%')
        when 'tap' then (select coalesce(max((r.secret ->> 'pct')::int), 0) from public.rb_rounds r where r.owner = w.id and r.game = 'mini' and r.at >= public.rb_board_from())
        when 'park' then (select count(*) from public.rb_rounds r where r.owner = w.id and r.game = 'park' and r.at >= public.rb_board_from())
        when 'memory' then (select count(*) from public.rb_rounds r where r.owner = w.id and r.game = 'memory' and r.at >= public.rb_board_from())
        when 'blocks' then (select coalesce(max(g.score), 0) from public.rb_mg g where g.owner = w.id and g.game = 'blocks'
                              and not g.open and not g.void and g.at >= public.rb_board_from())
        when 'wave' then public.rb_wave_best_since(w.id, public.rb_board_from())
        when 'flip' then (select count(*) from public.rb_flips f where f.winner = w.id and f.state = 'done' and f.done_at >= public.rb_board_from())
        when 'golf' then (select count(*) from public.rb_golf g where g.winner = w.id and g.state = 'done' and g.b is not null
                            and g.done_at >= public.rb_board_from())
        else 0 end)::bigint
      from public.profiles w where not w.banned and not w.bot $function$;

create or replace function public.rb_leaders(kind text, friends boolean)
 returns json
 language plpgsql
 stable security definer
 set search_path to ''
as $function$
declare me uuid := auth.uid(); t0 timestamptz := public.rb_board_from();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    if kind not in ('coins', 'worth', 'badges', 'hours', 'streak', 'tap', 'park', 'memory', 'level',
                    'wave', 'flips', 'golf', 'c4', 'cups', 'trophies', 'horses', 'reversi', 'ships', 'arena',
                    'a:c4', 'a:reversi', 'a:ships', 'maze', 'a:maze', 'tri', 'a:tri', 'kart')
       and kind not in ('g:roulette', 'g:blackjack', 'g:hilo', 'g:slots', 'g:rocket', 'g:plinko', 'g:mines', 'g:tower',
                        'g:dice', 'g:timing', 'g:colour', 'g:sfx') then raise exception 'rb_bad_choice'; end if;
    return (with who as (select p.* from public.profiles p where not p.banned),          -- 9.2: one global board
            v as (select w.id, w.username, (case kind
                when 'coins' then w.coins when 'level' then w.xp
                when 'hours' then greatest(0, w.minutes - w.board_min0) / 60
                when 'streak' then (case when w.streak_day >= public.rb_today() - 1 then w.streak else 0 end)
                when 'worth' then (select coalesce(sum(public.rb_worth(c.id)), 0) from public.rb_items it join public.rb_catalog c on c.id = it.item where it.owner = w.id)
                when 'badges' then (select count(distinct it.item) from public.rb_items it where it.owner = w.id and it.item like 'badge:%')
                when 'tap' then (select coalesce(max((r.secret ->> 'pct')::int), 0) from public.rb_rounds r where r.owner = w.id and r.game = 'mini' and r.at >= t0)
                when 'park' then (select count(*) from public.rb_rounds r where r.owner = w.id and r.game = 'park' and r.at >= t0)
                when 'memory' then (select count(*) from public.rb_rounds r where r.owner = w.id and r.game = 'memory' and r.at >= t0)
                when 'wave' then greatest(public.rb_wave_best_since(w.id, t0) / 100, coalesce((w.bot_cfg -> 'stats' ->> 'wave')::bigint, 0))
                when 'flips' then (select count(*) from public.rb_flips f where f.winner = w.id and f.state = 'done' and f.done_at >= t0)
                                  + coalesce((w.bot_cfg -> 'stats' ->> 'flip')::bigint, 0)
                when 'golf' then (select count(*) from public.rb_rounds r where r.owner = w.id and r.game in ('golf', 'golf_party', 'golf_solo') and r.at >= t0)
                                 + coalesce((w.bot_cfg -> 'stats' ->> 'golf')::bigint, 0)
                when 'c4' then (select count(*) from public.rb_c4 g where g.owner = w.id and g.outcome = 'win' and g.updated_at >= t0)
                when 'cups' then (select count(*) from public.rb_rounds r where r.owner = w.id and r.game = 'cups' and r.paid > r.bet and r.at >= t0)
                when 'horses' then (select coalesce(max(b.paid - b.amount), 0) from public.rb_race_bets b where b.owner = w.id and b.paid > b.amount and b.at >= t0)
                when 'reversi' then public.rb_bg_points(w.id, 'reversi')
                when 'ships' then public.rb_bg_points(w.id, 'ships')
                when 'maze' then public.rb_bg_points(w.id, 'maze')
                when 'a:maze' then public.rb_bg_duel_wins(w.id, 'maze')
                when 'tri' then public.rb_bg_points(w.id, 'tri')
                when 'a:tri' then public.rb_bg_duel_wins(w.id, 'tri')
                when 'kart' then public.rb_kart_best(w.id, t0)
                when 'arena' then public.rb_bg_duel_wins(w.id, null)
                when 'a:c4' then public.rb_bg_duel_wins(w.id, 'c4')
                when 'a:reversi' then public.rb_bg_duel_wins(w.id, 'reversi')
                when 'a:ships' then public.rb_bg_duel_wins(w.id, 'ships')
                when 'g:roulette' then public.rb_best_win(w.id, 'roulette') when 'g:blackjack' then public.rb_best_win(w.id, 'blackjack')
                when 'g:hilo' then public.rb_best_win(w.id, 'hilo') when 'g:slots' then public.rb_best_win(w.id, 'slots')
                when 'g:rocket' then public.rb_best_win(w.id, 'rocket') when 'g:plinko' then public.rb_best_win(w.id, 'plinko')
                when 'g:mines' then public.rb_best_win(w.id, 'mines') when 'g:tower' then public.rb_best_win(w.id, 'tower')
                when 'g:dice' then public.rb_best_win(w.id, 'dice') when 'g:timing' then public.rb_best_win(w.id, 'timing')
                when 'g:colour' then public.rb_best_win(w.id, 'colour') when 'g:sfx' then public.rb_best_win(w.id, 'sfx')
                else (select count(*) from public.rb_ach a where a.owner = w.id and a.at >= t0) end)::bigint as val
                  from who w),
            ranked as (select v.*, rank() over (order by val desc) rk from v where val > 0 or v.id = me)
        select json_build_object(
            'top', coalesce((select json_agg(json_build_object('rank', rk, 'name', username, 'value', val, 'me', id = me) order by rk, username)
                               from (select * from ranked order by rk, username limit 50) t), '[]'::json),
            'me', (select json_build_object('rank', rk, 'value', val) from ranked where id = me)));
end $function$;

drop function if exists public.rb_free_state();
drop function if exists public.rb_free_take(uuid, text, integer);
drop function if exists public.rb_free_caps(uuid);
drop function if exists public.rb_hoops_points(uuid, timestamptz);
drop function if exists public.rb_c4_wins(uuid, timestamptz);
drop table if exists public.rb_free_log;
delete from public.rb_config where key in ('free_hour_cap', 'free_day_cap', 'free_cap_x_top');
commit;
