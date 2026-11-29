-- Rubenium 11.0: Mini Golf has no bots any more. A room starts with the players who are in it (2 to 4); the empty
-- seats go away instead of being filled with bots. One player alone is not a match: the room keeps waiting (the
-- app's "Play alone" is the solo mode). Seats are renumbered 0..n-1 so turns keep working. Safe to run twice.
create or replace function public.rb_party_start(pid uuid) returns void
 language plpgsql security definer set search_path to ''
as $function$
declare g public.rb_golf_parties%rowtype; humans integer;
begin
    select * into g from public.rb_golf_parties where id = pid for update;
    if not found or g.state <> 'open' then return; end if;
    select count(*) into humans from public.rb_golf_party_seats where party = g.id and owner is not null;
    if humans < 2 then return; end if;
    delete from public.rb_golf_party_seats where party = g.id and owner is null;
    -- renumber the human seats 0..n-1 (two steps: the primary key is (party, seat))
    update public.rb_golf_party_seats set seat = seat + 100 where party = g.id;
    update public.rb_golf_party_seats s set seat = r.n - 1
      from (select owner, row_number() over (order by seat) as n from public.rb_golf_party_seats where party = g.id) r
     where s.party = g.id and s.owner = r.owner;
    update public.rb_golf_parties set size = humans where id = g.id;
    update public.rb_golf_parties set state = 'live', hole = 1, hole_at = now(), turn = 0, turn_at = now() + interval '2 seconds'
     where id = g.id;
end $function$;
