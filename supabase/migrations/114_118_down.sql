-- UNDO for files 01 to 05 (only if a release must go back to 11.9). Run it in the SQL editor as one script.
-- Close open karting rooms and ranked games first (the old room check does not allow the new levels).

-- 05: the profile badge choice
do $$
declare src text;
begin
    select pg_get_functiondef('public.rb_profile(text)'::regprocedure) into src;
    execute replace(src, ' ''show'', public.rb_show_of(p),', '');
end $$;
drop function if exists public.rb_show_badge_get();
drop function if exists public.rb_show_of(public.profiles);
drop function if exists public.rb_show_badge_set(text);
drop function if exists public.rb_admin_kart_mmr(numeric);
alter table public.profiles drop constraint if exists profiles_show_badge_check;
alter table public.profiles drop column if exists show_badge;

-- 04: the old admin function (11.9)
create or replace function public.rb_admin_dev(what text, val bigint)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $function$
declare me uuid := auth.uid(); lo bigint := 0; hi bigint := 2000000000; mid bigint; nm text;
begin
    perform public.rb_need_admin();
    select username into nm from public.profiles where id = me;
    if what = 'level' then
        if val < 1 or val > 1000 then raise exception 'rb_bad_choice'; end if;
        while lo < hi loop
            mid := (lo + hi) / 2;
            if public.rb_level_of(mid) >= val then hi := mid; else lo := mid + 1; end if;
        end loop;
        update public.profiles set xp = lo, level = public.rb_level_of(lo) where id = me;
    elsif what = 'tier' then
        if val < 0 or val > 4 then raise exception 'rb_bad_choice'; end if;
        update public.profiles set tier_floor = val, hold_tier = null, hold_since = null where id = me;
    elsif what = 'mmr' then
        if val < 0 or val > 5000 then raise exception 'rb_bad_choice'; end if;
        update public.rb_hoops_rank set mmr = val, best = greatest(best, val), placements = 3, updated_at = now() where player = me;
        if not found then
            insert into public.rb_hoops_rank (player, mmr, best, updated_at, placements) values (me, val, val, now(), 3);
        end if;
    elsif what = 'placements' then
        if val < 0 or val > 3 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
        update public.rb_hoops_rank set placements = val, updated_at = now() where player = me;
    elsif what in ('wins', 'losses') then
        if val < 0 or val > 1000000 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
        if what = 'wins' then update public.rb_hoops_rank set wins = val, updated_at = now() where player = me;
        else update public.rb_hoops_rank set losses = val, updated_at = now() where player = me; end if;
    elsif what = 'streak' then
        if val < 0 or val > 3650 then raise exception 'rb_bad_choice'; end if;
        update public.profiles set streak = val, streak_day = current_date where id = me;
    else raise exception 'rb_bad_choice'; end if;
    perform public.rb_log('dev_' || what, nm, jsonb_build_object('value', val));
    return jsonb_build_object('ok', true, 'what', what, 'value', val);
end
$function$;

-- 03: the ranked functions
drop function if exists public.rb_kart_ranked_history();
drop function if exists public.rb_kart_ranked_top();
drop function if exists public.rb_kart_ranked_info();
drop function if exists public.rb_kart_ranked_leave(uuid, text);
drop function if exists public.rb_kart_ranked_finish(uuid, integer, integer[], integer[], text);
drop function if exists public.rb_kart_ranked_start();
drop function if exists public.rb_kart_ranked_apply(public.rb_kart_ranked, integer, integer, integer, integer, boolean, text);
drop function if exists public.rb_kart_ranked_json(public.rb_kart_ranked);
drop function if exists public.rb_kart_ranked_delta(numeric, integer, integer, integer, integer, integer, integer, integer, boolean, integer, boolean);
drop function if exists public.rb_kart_pick_bots(numeric);
drop function if exists public.rb_kart_ref_ms(integer, integer);

-- 02: the ranked tables (their data goes with them: keep a copy first if you need it)
drop table if exists public.rb_kart_ranked;
drop table if exists public.rb_kart_rank;

-- 01: the 11.9 bot rules
do $$
declare src text;
begin
    select pg_get_functiondef('public.rb_kart_settle(uuid)'::regprocedure) into src;
    execute replace(src, 'elo >= 3000', 'elo >= 5000');
    select pg_get_functiondef('public.rb_kart_create(integer, integer, integer, integer, boolean, boolean, boolean, boolean, integer[])'::regprocedure) into src;
    src := replace(src, 'not public.rb_kart_level_ok(bot_elo)', 'not (bot_elo between 100 and 2500 or bot_elo = 5000)');
    src := replace(src, 'not public.rb_kart_level_ok(e)', 'not (e between 100 and 2500 or e = 5000)');
    execute src;
end $$;
update public.rb_kart_rooms set bot_elo = 5000 where bot_elo = 3000;
update public.rb_kart_rooms set bot_elos = array_replace(bot_elos, 3000, 5000) where bot_elos is not null and 3000 = any (bot_elos);
alter table public.rb_kart_rooms drop constraint if exists rb_kart_rooms_bot_elo_check;
alter table public.rb_kart_rooms add constraint rb_kart_rooms_bot_elo_check check ((bot_elo >= 100 and bot_elo <= 2500) or bot_elo = 5000);
drop table if exists public.rb_kart_bot_ref;
drop function if exists public.rb_kart_level_ok(integer);
