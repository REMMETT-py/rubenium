-- 11.11 (4 of 8): the garage. Your kart and Hoops player setups are kept on your account (so they follow you to
-- another PC). The server checks every setup: known parts only, steps of 5, 50 to 150, and the right total
-- (400 for a kart, 200 for a player). Safe to run twice.

alter table public.profiles add column if not exists garage jsonb not null default '{}'::jsonb;

create or replace function public.rb_garage_ok(game text, setup jsonb)
returns boolean language plpgsql immutable set search_path to ''
as $$
declare keys text[]; k text; v integer; tot integer := 0;
begin
    keys := case game when 'kart' then array['grip', 'top', 'accel', 'brake'] when 'hoops' then array['speed', 'aim'] end;
    if keys is null or setup is null or jsonb_typeof(setup) <> 'object' then return false; end if;
    if (select count(*) from jsonb_object_keys(setup)) <> cardinality(keys) then return false; end if;
    foreach k in array keys loop
        if jsonb_typeof(setup -> k) <> 'number' then return false; end if;
        v := (setup ->> k)::numeric;
        if (setup ->> k)::numeric <> v or v < 50 or v > 150 or v % 5 <> 0 then return false; end if;
        tot := tot + v;
    end loop;
    return tot = 100 * cardinality(keys);
end $$;

create or replace function public.rb_garage_set(game text, setup jsonb)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'garage', 30);
    if not public.rb_garage_ok(game, setup) then raise exception 'rb_bad_choice'; end if;
    update public.profiles set garage = coalesce(garage, '{}'::jsonb) || jsonb_build_object(game, setup) where id = me;
    return jsonb_build_object('ok', true, game, setup);
end $$;

create or replace function public.rb_garage_get()
returns jsonb language sql stable security definer set search_path to ''
as $$ select coalesce((select garage from public.profiles where id = auth.uid()), '{}'::jsonb) $$;

grant execute on function public.rb_garage_set(text, jsonb) to authenticated;
grant execute on function public.rb_garage_get() to authenticated;
