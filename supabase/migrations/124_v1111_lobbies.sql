-- 11.11 (5 of 8): online rooms (Karting and Hoops). The host can close a room with the padlock: it disappears from
-- Open rooms and only the friends the host invites can join. In a Karting room the host can also kick a player
-- before the race starts (they cannot come back into that room). Safe to run twice.

alter table public.rb_kart_rooms add column if not exists locked boolean not null default false;
alter table public.rb_kart_rooms add column if not exists invited uuid[] not null default '{}';
alter table public.rb_kart_rooms add column if not exists kicked uuid[] not null default '{}';
alter table public.rb_hoops_rooms add column if not exists locked boolean not null default false;
alter table public.rb_hoops_rooms add column if not exists invited uuid[] not null default '{}';

-- --------------------------------------------------------------------------------------------- Karting
create or replace function public.rb_kart_lock(rid uuid, lock boolean)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'duel', 30);
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found or r.state <> 'open' then raise exception 'rb_duel_gone'; end if;
    if r.host <> me then raise exception 'rb_not_host'; end if;
    update public.rb_kart_rooms set locked = coalesce(lock, false) where id = rid;
    return public.rb_kart_json(rid, me);
end $$;

create or replace function public.rb_kart_invite(rid uuid, name text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype; them uuid; nm text;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'duel', 30);
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found or r.state <> 'open' then raise exception 'rb_duel_gone'; end if;
    if r.host <> me then raise exception 'rb_not_host'; end if;
    select id into them from public.profiles where lower(username) = lower(name) and not banned;
    if them is null then raise exception 'rb_no_user'; end if;
    if not public.rb_is_friend(me, them) then raise exception 'rb_not_friend'; end if;
    update public.rb_kart_rooms set invited = array_append(array_remove(invited, them), them),
                                    kicked = array_remove(kicked, them) where id = rid;
    select username into nm from public.profiles where id = me;
    perform public.rb_notice(them, 'kart_invite', jsonb_build_object('from', nm, 'id', rid));
    return public.rb_kart_json(rid, me);
end $$;

create or replace function public.rb_kart_kick(rid uuid, name text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_kart_rooms%rowtype; them uuid; nm text;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'duel', 30);
    select * into r from public.rb_kart_rooms where id = rid for update;
    if not found or r.state <> 'open' then raise exception 'rb_duel_gone'; end if;
    if r.host <> me then raise exception 'rb_not_host'; end if;
    select id into them from public.profiles where lower(username) = lower(name);
    if them is null or them = me then raise exception 'rb_bad_choice'; end if;
    delete from public.rb_kart_seats where room = rid and owner = them;
    if not found then raise exception 'rb_bad_choice'; end if;
    update public.rb_kart_rooms set kicked = array_append(array_remove(kicked, them), them),
                                    invited = array_remove(invited, them) where id = rid;
    select username into nm from public.profiles where id = me;
    perform public.rb_notice(them, 'kart_kicked', jsonb_build_object('from', nm, 'id', rid));
    return public.rb_kart_json(rid, me);
end $$;

grant execute on function public.rb_kart_lock(uuid, boolean) to authenticated;
grant execute on function public.rb_kart_invite(uuid, text) to authenticated;
grant execute on function public.rb_kart_kick(uuid, text) to authenticated;

-- join: a closed room only takes invited friends, a kicked player never comes back; the room shows its padlock and
-- who is invited; Open rooms leaves out the closed ones (unless you are invited)
do $$
declare src text; fixed text;
begin
    -- rb_kart_join
    select pg_get_functiondef('public.rb_kart_join(uuid)'::regprocedure) into src;
    if position('rb_room_locked' in src) = 0 then
        fixed := replace(src, 'if not found or r.state <> ''open'' then raise exception ''rb_duel_gone''; end if;',
            'if not found or r.state <> ''open'' then raise exception ''rb_duel_gone''; end if;' || chr(10) ||
            '    if p.id = any(r.kicked) then raise exception ''rb_kicked''; end if;' || chr(10) ||
            '    if r.locked and not p.id = any(r.invited) then raise exception ''rb_room_locked''; end if;');
        if fixed = src then raise exception 'rb_kart_join is not the 11.10 version: nothing was changed, send this error to Claude'; end if;
        execute fixed;
    end if;
    -- rb_kart_json
    select pg_get_functiondef('public.rb_kart_json(uuid, uuid)'::regprocedure) into src;
    if position('''locked''' in src) = 0 then
        fixed := replace(src, '''why'', r.why,',
            '''why'', r.why, ''locked'', r.locked, ''invited'', coalesce((select jsonb_agg(u.username) from public.profiles u where u.id = any(r.invited)), ''[]''::jsonb),');
        if fixed = src then raise exception 'rb_kart_json is not the 11.10 version: nothing was changed, send this error to Claude'; end if;
        execute fixed;
    end if;
    -- rb_kart_lobbies
    select pg_get_functiondef('public.rb_kart_lobbies()'::regprocedure) into src;
    if position('r.invited' in src) = 0 then
        fixed := replace(src, 'where r.state = ''open'' and r.size > 1 and not u.banned)',
                              'where r.state = ''open'' and r.size > 1 and not u.banned and (not r.locked or me = any(r.invited)) and not me = any(r.kicked))');
        fixed := replace(fixed, '''friend'', public.rb_is_friend(me, r.host)) order by r.at)',
                                '''friend'', public.rb_is_friend(me, r.host), ''locked'', r.locked, ''invited'', me = any(r.invited)) order by r.at)');
        if position('r.invited' in fixed) = 0 or position('''locked'', r.locked' in fixed) = 0 then
            raise exception 'rb_kart_lobbies is not the 11.10 version: nothing was changed, send this error to Claude';
        end if;
        execute fixed;
    end if;
end $$;

-- --------------------------------------------------------------------------------------------- Hoops
create or replace function public.rb_hoops_room_lock(rid uuid, lock boolean)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_hoops_rooms%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'duel', 30);
    select * into r from public.rb_hoops_rooms where id = rid for update;
    if not found or r.state <> 'open' then raise exception 'rb_duel_gone'; end if;
    if r.host <> me then raise exception 'rb_not_host'; end if;
    update public.rb_hoops_rooms set locked = coalesce(lock, false) where id = rid;
    return public.rb_hoops_room_json(rid, me);
end $$;

create or replace function public.rb_hoops_room_invite(rid uuid, name text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_hoops_rooms%rowtype; them uuid; nm text;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'duel', 30);
    select * into r from public.rb_hoops_rooms where id = rid for update;
    if not found or r.state <> 'open' then raise exception 'rb_duel_gone'; end if;
    if r.host <> me then raise exception 'rb_not_host'; end if;
    select id into them from public.profiles where lower(username) = lower(name) and not banned;
    if them is null then raise exception 'rb_no_user'; end if;
    if not public.rb_is_friend(me, them) then raise exception 'rb_not_friend'; end if;
    update public.rb_hoops_rooms set invited = array_append(array_remove(invited, them), them) where id = rid;
    select username into nm from public.profiles where id = me;
    perform public.rb_notice(them, 'hoops_invite', jsonb_build_object('from', nm, 'id', rid));
    return public.rb_hoops_room_json(rid, me);
end $$;

grant execute on function public.rb_hoops_room_lock(uuid, boolean) to authenticated;
grant execute on function public.rb_hoops_room_invite(uuid, text) to authenticated;

do $$
declare src text; fixed text;
begin
    select pg_get_functiondef('public.rb_hoops_room_join(uuid)'::regprocedure) into src;
    if position('rb_room_locked' in src) = 0 then
        fixed := replace(src, 'if r.host = p.id then raise exception ''rb_thats_you''; end if;',
            'if r.host = p.id then raise exception ''rb_thats_you''; end if;' || chr(10) ||
            '    if r.locked and not p.id = any(r.invited) then raise exception ''rb_room_locked''; end if;');
        if fixed = src then raise exception 'rb_hoops_room_join is not the 11.10 version: nothing was changed, send this error to Claude'; end if;
        execute fixed;
    end if;
    select pg_get_functiondef('public.rb_hoops_room_json(uuid, uuid)'::regprocedure) into src;
    if position('''locked''' in src) = 0 then
        fixed := replace(src, '''why'', r.why,', '''why'', r.why, ''locked'', r.locked,');
        if fixed = src then raise exception 'rb_hoops_room_json is not the 11.10 version: nothing was changed, send this error to Claude'; end if;
        execute fixed;
    end if;
    select pg_get_functiondef('public.rb_hoops_rooms()'::regprocedure) into src;
    if position('r.invited' in src) = 0 then
        fixed := replace(src, 'where r.state = ''open'' and r.host <> me and not u.banned)',
                              'where r.state = ''open'' and r.host <> me and not u.banned and (not r.locked or me = any(r.invited)))');
        fixed := replace(fixed, '''friend'', public.rb_is_friend(me, r.host)) order by r.at)',
                                '''friend'', public.rb_is_friend(me, r.host), ''invited'', me = any(r.invited)) order by r.at)');
        if position('r.invited' in fixed) = 0 then
            raise exception 'rb_hoops_rooms is not the 11.10 version: nothing was changed, send this error to Claude';
        end if;
        execute fixed;
    end if;
end $$;
