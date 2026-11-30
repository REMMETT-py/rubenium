-- LOCAL TEST ONLY: a small stand-in for the live database (auth.uid, profiles, the rb_* helpers the new SQL calls).
-- Not for the owner's database.
create schema if not exists auth;
create or replace function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('test.uid', true), '')::uuid $$;
do $$ begin
    if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon nologin; end if;
    if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated nologin; end if;
end $$;

create table public.profiles (
    id uuid primary key, username text, banned boolean default false, admin boolean default false, build bigint default 0,
    level int default 0, xp bigint default 0, level_badge int default -1, streak int default 0, streak_day date,
    tier_floor int default 0, hold_tier smallint, hold_since timestamptz);
create table public.rb_requests (owner uuid not null, req text not null, result jsonb, at timestamptz default now(),
    primary key (owner, req));
create table public.rb_hoops_rank (player uuid primary key, mmr int not null default 0, best int not null default 0,
    wins int not null default 0, losses int not null default 0, streak int not null default 0,
    placements int not null default 0, updated_at timestamptz default now(), ban_until timestamptz);
create table public.rb_kart_rooms (id uuid primary key default gen_random_uuid(), host uuid, size int, track int,
    laps int, bot_elo int, bot boolean, collide boolean, boost boolean, damage boolean, bot_elos int[], extra jsonb,
    state text default 'open', why text, bot_ms int, bot_place int, bot_prog real, bot_laps int[], done_at timestamptz);
alter table public.rb_kart_rooms add constraint rb_kart_rooms_bot_elo_check
    check ((bot_elo >= 100 and bot_elo <= 2500) or bot_elo = 5000);
-- like the live database: old World Champion rooms at 5000 (file 01 must convert them before its new check)
insert into public.rb_kart_rooms (bot_elo, bot_elos, state) values (5000, null, 'done'), (2500, array[5000, 2500], 'done');

create or replace function public.rb_rate(who uuid, bucket text, per_min integer) returns void language plpgsql as $$ begin end $$;
create or replace function public.rb_need_feature(f text) returns void language plpgsql as $$ begin end $$;
create or replace function public.rb_log(action text, target text, detail jsonb) returns void language plpgsql as $$ begin end $$;
create or replace function public.rb_kart_busy(who uuid) returns boolean language sql stable as $$ select false $$;
create or replace function public.rb_level_of(x bigint) returns int language sql immutable as $$ select (x / 100)::int $$;
create or replace function public.rb_xp_json(p public.profiles) returns json language sql immutable
    as $$ select json_build_object('level', p.level, 'badge', p.level_badge) $$;
create or replace function public.rb_need_admin() returns uuid language plpgsql as $$
declare me uuid := auth.uid(); begin
    if not coalesce((select admin from public.profiles where id = me), false) then raise exception 'rb_not_admin'; end if;
    return me; end $$;
create or replace function public.rb_lock_me() returns public.profiles language plpgsql security definer set search_path to '' as $$
declare p public.profiles%rowtype; begin
    if auth.uid() is null then raise exception 'rb_not_logged_in'; end if;
    select * into p from public.profiles where id = auth.uid() for update;
    if not found then raise exception 'rb_no_profile'; end if;
    if p.banned then raise exception 'rb_banned'; end if;
    return p; end $$;
create or replace function public.rb_done(who uuid, r text) returns jsonb language sql security definer set search_path to ''
    as $function$ select result from public.rb_requests where owner = who and req = left(r, 64) $function$;
create or replace function public.rb_remember(who uuid, r text, res jsonb) returns jsonb language plpgsql security definer set search_path to ''
    as $function$ begin
    if r is not null and r <> '' then
        insert into public.rb_requests (owner, req, result) values (who, left(r, 64), res) on conflict do nothing;
    end if;
    return res; end $function$;

-- stand-ins that contain the 11.9 text the migration looks for (the real functions are longer)
create or replace function public.rb_kart_create(size integer, track integer, laps integer, bot_elo integer, bot boolean,
    collide boolean, boost boolean, damage boolean, bot_elos integer[] default null) returns jsonb language plpgsql security definer set search_path to ''
    as $function$ declare e integer; begin
    if bot_elo is null or not (bot_elo between 100 and 2500 or bot_elo = 5000) then raise exception 'rb_bad_choice'; end if;
    foreach e in array coalesce(bot_elos, '{}') loop
        if e is null or not (e between 100 and 2500 or e = 5000) then raise exception 'rb_bad_choice'; end if;
    end loop;
    return '{}'::jsonb; end $function$;
create or replace function public.rb_kart_settle(rid uuid) returns void language plpgsql security definer set search_path to ''
    as $function$ declare elo integer := 1; x integer; begin
    x := case when elo >= 5000 then 5000 else 1 end;
    x := case when elo >= 5000 then 100 else 10 end;
    end $function$;
create or replace function public.rb_profile(name text) returns json language plpgsql stable security definer set search_path to ''
    as $function$ declare p public.profiles%rowtype; begin
    select * into p from public.profiles where lower(username) = lower(name);
    if not found then raise exception 'rb_no_such_user'; end if;
    return json_build_object(
        'username', p.username, 'admin', p.admin, 'level', public.rb_xp_json(p),
        'me', p.id = auth.uid());
    end $function$;
