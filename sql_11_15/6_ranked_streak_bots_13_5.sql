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
