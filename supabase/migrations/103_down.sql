-- Undo 103: the 10.0 rb_party_start (bots fill the free seats).
create or replace function public.rb_party_start(pid uuid) returns void
 language plpgsql security definer set search_path to ''
as $function$
declare g public.rb_golf_parties%rowtype; k integer; names text[]; humans integer;
begin
    select * into g from public.rb_golf_parties where id = pid for update;
    if not found or g.state <> 'open' then return; end if;
    select array_agg(b.name order by random()) into names from public.rb_flip_bots() b;
    for k in 0 .. g.size - 1 loop
        if not exists (select 1 from public.rb_golf_party_seats where party = g.id and seat = k) then
            insert into public.rb_golf_party_seats (party, seat, owner, bot_name, skill, strokes)
                values (g.id, k, null, names[k + 1], g.bot_level::float8, array_fill(0, array[array_length(g.holes, 1)]));
        end if;
    end loop;
    select count(*) into humans from public.rb_golf_party_seats where party = g.id and owner is not null;
    if humans < 2 and g.bet > 0 then
        perform public.rb_pay(s.owner, g.bet, 0, 'golf_refund', g.id::text)
           from public.rb_golf_party_seats s where s.party = g.id and s.owner is not null;
        update public.rb_golf_parties set bet = 0 where id = g.id;
    end if;
    update public.rb_golf_party_seats set plan = public.rb_party_bot_plan2(g.holes[1], skill) where party = g.id and owner is null;
    update public.rb_golf_parties set state = 'live', hole = 1, hole_at = now(), turn = 0, turn_at = now() + interval '2 seconds'
     where id = g.id;
end $function$;
