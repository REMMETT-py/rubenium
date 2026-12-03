-- 13.13 karting: new bot reference times + a harder, slower climb. Run the whole file in the Supabase SQL editor.
-- 1) the bot ladder was reworked in the game (human-like levels moved down, new lines/corner behaviour), re-measured:
update public.rb_kart_bot_ref r set secs = v.secs
from (values
  (100,0,125.85),
  (300,0,119.03),
  (500,0,113.44),
  (750,0,106.12),
  (1000,0,96.99),
  (1250,0,95.43),
  (1500,0,91.62),
  (1750,0,90.05),
  (2000,0,85.94),
  (2250,0,83.28),
  (2500,0,81.81),
  (2750,0,78.59),
  (3000,0,71.2),
  (100,1,134.17),
  (300,1,126.97),
  (500,1,119.74),
  (750,1,109.98),
  (1000,1,100.22),
  (1250,1,98.67),
  (1500,1,96.66),
  (1750,1,94.43),
  (2000,1,90.12),
  (2250,1,86.69),
  (2500,1,84.31),
  (2750,1,79.63),
  (3000,1,72.31),
  (100,2,146.94),
  (300,2,140.45),
  (500,2,134.96),
  (750,2,126.21),
  (1000,2,116.19),
  (1250,2,114.34),
  (1500,2,111.4),
  (1750,2,109.66),
  (2000,2,105.53),
  (2250,2,101.69),
  (2500,2,98.9),
  (2750,2,96.22),
  (3000,2,88.04)
) as v(elo, track, secs)
where r.elo = v.elo and r.track = v.track;

-- 2) the rating: no win-streak bonus, smaller K (also no doubled placement), smaller time bonus, tighter clamp,
--    and the higher tiers move slower, so Master takes real consistency instead of a lucky day
create or replace function public.rb_kart_ranked_delta(m numeric, place integer, my_ms integer, slow_ms integer, fast_ms integer, slow_elo integer, fast_elo integer, wc_ms integer, placement boolean, streak integer, leave boolean)
returns numeric language plpgsql immutable set search_path to '' as $f$
declare
    mm float8 := coalesce(m, 0)::float8;
    e float8; s float8; k float8; d float8; t float8; band float8; wc float8; dev float8; share float8; pos float8;
    tier integer; lo integer; hi integer;
begin
    e := (1 / (1 + power(10, (slow_elo - mm) / 400))  + 1 / (1 + power(10, (fast_elo - mm) / 400))) / 2;
    s := (3 - place) / 2.0;
    tier := case when mm < 500 then 0 when mm < 1150 then 1 when mm < 2000 then 2 else 3 end;
    k := (case when coalesce(placement, false) then 56 else 34 end)::float8
         * (array[1.10, 0.85, 0.70, 0.60]::float8[])[tier + 1];
    d := k * (s - e);
    if place = 2 and my_ms is not null then
        lo := least(slow_ms, fast_ms); hi := greatest(slow_ms, fast_ms);
        pos := case when hi > lo then greatest(0, least(1, (my_ms - lo)::float8 / (hi - lo))) else 0.5 end;
        d := d + 5 * (1 - 2 * pos);
    end if;
    if my_ms is null or coalesce(leave, false) then
        t := -30;
    else
        band := 0.20 + 0.25 * (1 - least(1, greatest(0, mm) / 2000));
        wc := wc_ms / 1000.0;
        dev := (my_ms / 1000.0 - wc) / wc;
        t := 16 * greatest(-1, least(1, (band - dev) / band));
        if t < 0 then
            share := case place when 1 then 0.15 when 2 then 0.25 else 1.0 end;
            t := t * share;
        end if;
    end if;
    d := d + t;
    -- 13.13: a win over a bot well below you is worth little (you were expected to win)
    if d > 0 and place = 1 and fast_elo < mm + 150 then d := d * 0.5; end if;
    if d < 0 and coalesce(streak, 0) >= 2 then d := d - least(8, 2 + streak); end if;
    if d < 0 and coalesce(streak, 0) < 0 then d := d * (1 + least(0.20::float8, 0.04 * -streak)); end if;
    if coalesce(leave, false) and d < 0 then d := d * 1.25; end if;
    d := greatest(-70, least(60, d));
    return round(d::numeric, 4);
end $f$;

-- 3) opponents: the strong bot is now 250 above you (one level up the new ladder), the weak one 100 below
create or replace function public.rb_kart_pick_bots(m numeric)
returns integer[] language plpgsql immutable set search_path to '' as $f$
declare slow integer; fast integer;
begin
    if m is null or m < 150 then return array[100, 300]; end if;
    if m >= 2250 then return array[2750, 3000]; end if;
    select max(l.v) into slow from (select unnest(array[100, 300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750]) as v) l
     where l.v <= least(m - 100, 2750);
    select min(l.v) into fast from (select unnest(array[300, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750, 3000]) as v) l
     where l.v >= m + 250;
    return array[coalesce(slow, 100), coalesce(fast, 3000)];
end $f$;
