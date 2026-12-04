-- 14.0.3: the higher you are, the more each battle weighs, and losses more than wins.
-- About +25/-25 at 0, +29/-35 at 2 500, +33/-45 at 5 000 for an even battle. Still no loss under 100 trophies.
create or replace function public.rb_rr_delta(me integer, opp integer, res numeric, crowns integer) returns integer
language plpgsql immutable set search_path to '' as $f$
declare e numeric := 1.0 / (1.0 + power(10.0, (opp - me) / 600.0)); d integer;
        x numeric := greatest(0.0, least(1.0, me / 5000.0)); kw numeric := 50 + 16 * x; kl numeric := 50 + 40 * x;
begin
    if res >= 1 then
        d := greatest(1, least(120, round(kw * (1 - e))::integer));
        if crowns >= 3 then d := round(d * 1.1)::integer; end if;
        return d;
    elsif res <= 0 then
        if me < 100 then return 0; end if;
        d := greatest(1, least(120, round(kl * e)::integer));
        return -least(d, me);
    end if;
    return round(60 * (0.5 - e) * 0.5)::integer;
end $f$;
revoke all on function public.rb_rr_delta(integer, integer, numeric, integer) from public, anon, authenticated;
