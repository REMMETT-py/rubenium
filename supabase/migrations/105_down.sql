-- Undo of 105_v1003_hoops.sql: Hoops as 090, 096 and 099 left it. Ranked Hoops (the MMR table and the ranked
-- matches) is removed; matches against Street or NBA bots are moved to Club and Professional so the old level lists fit.
-- (The League switches 105 deleted are not put back: the League is gone from the app.)
begin;
drop function if exists public.rb_hoops_ranked_start();
drop function if exists public.rb_hoops_forfeit(uuid);
drop function if exists public.rb_hoops_rank_top();
drop function if exists public.rb_hoops_rank_json(uuid);
drop function if exists public.rb_hoops_close_open(uuid, boolean);
drop function if exists public.rb_hoops_rank_apply(uuid, text, boolean);
drop function if exists public.rb_hoops_rank_row(uuid);
drop function if exists public.rb_hoops_mmr_delta(integer, text, boolean);
drop function if exists public.rb_hoops_ranked_level(integer);
drop function if exists public.rb_hoops_rank_name(integer);
drop function if exists public.rb_hoops_level_mmr(text);
drop table if exists public.rb_hoops_rank;
delete from public.rb_hoops_games where kind = 'ranked';
drop index if exists public.rb_hoops_games_ranked;
alter table public.rb_hoops_games drop constraint if exists rb_hoops_games_kind_check;
alter table public.rb_hoops_games drop column if exists kind;
alter table public.rb_hoops_games drop column if exists court;
alter table public.rb_hoops_games drop column if exists mmr_before;
alter table public.rb_hoops_games drop column if exists mmr_after;
update public.rb_hoops_games set level = 'Club' where level = 'Street';
update public.rb_hoops_games set level = 'Professional' where level = 'NBA';
update public.rb_hoops_rooms set level = 'Club' where level = 'Street';
update public.rb_hoops_rooms set level = 'Professional' where level = 'NBA';
alter table public.rb_hoops_games drop constraint if exists rb_hoops_games_level_check;
alter table public.rb_hoops_games add constraint rb_hoops_games_level_check
    check (level in ('Club', 'Regional', 'National', 'Professional'));
alter table public.rb_hoops_rooms drop constraint if exists rb_hoops_rooms_level_check;
alter table public.rb_hoops_rooms add constraint rb_hoops_rooms_level_check
    check (level in ('Club', 'Regional', 'National', 'Professional'));

drop function if exists public.rb_hoops_lobby();
create or replace function public.rb_hoops_lobby() returns jsonb
language plpgsql stable security definer set search_path to '' as $$
declare me uuid := auth.uid(); rec jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select coalesce(jsonb_object_agg(level, jsonb_build_object('w', w, 'l', l, 'best', best)), '{}') into rec
      from (select level, count(*) filter (where won) w, count(*) filter (where not won) l,
                   max(score_me - score_opp) best
              from public.rb_hoops_games where owner = me and state = 'done' group by level) z;
    return jsonb_build_object('rec', rec, 'today', public.rb_hoops_paid_today(me), 'cap', public.rb_hoops_cap(me),
                              'mult', public.rb_tier_mult(me), 'tier', public.rb_tier(me) ->> 'name');
end $$;

create or replace function public.rb_hoops_start(level text, mins integer) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    if level not in ('Club', 'Regional', 'National', 'Professional') or mins not between 2 and 5 then
        raise exception 'rb_bad_request';
    end if;
    -- a match left open (the app closed) counts as left
    update public.rb_hoops_games set state = 'left', done_at = now() where owner = me and state = 'open';
    insert into public.rb_hoops_games (owner, level, mins) values (me, level, mins) returning id into gid;
    return jsonb_build_object('id', gid);
end $$;

CREATE OR REPLACE FUNCTION public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; won_ boolean; base integer; pr integer; cap integer;
        today integer; xp_ integer; capped boolean := false; maxp integer; fg integer; fga integer; th integer; tha integer;
        pts integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_request'; end if;
    if g.state <> 'open' then raise exception 'rb_already_done'; end if;
    -- the match can't be over before its clock ran out, and must be sent within 2 hours
    if now() < g.started_at + make_interval(secs => g.mins * 60) or now() > g.started_at + interval '2 hours' then
        update public.rb_hoops_games set state = 'left', done_at = now() where id = gid;
        return jsonb_build_object('paid', 0, 'xp', 0, 'why', 'time');
    end if;
    -- a possible score: at most 15 points a minute for a team (+ overtime's one basket), never a tie
    maxp := g.mins * 15 + 3;
    if me_pts not between 0 and maxp or opp_pts not between 0 and maxp or me_pts = opp_pts then
        raise exception 'rb_bad_request';
    end if;
    -- your own points must add up: 2 a basket, 3 a three, and no more than your team scored
    fg := coalesce((stats ->> 'fg')::int, 0); fga := coalesce((stats ->> 'fga')::int, 0);
    th := coalesce((stats ->> 'three')::int, 0); tha := coalesce((stats ->> 'threea')::int, 0);
    pts := coalesce((stats ->> 'pts')::int, 0);
    if fg > fga or th > tha or th > fg or tha > fga or pts <> 2 * fg + th or pts > me_pts then
        raise exception 'rb_bad_request';
    end if;
    won_ := me_pts > opp_pts;
    base := case g.level when 'Club' then case when won_ then 150 else 30 end
                         when 'Regional' then case when won_ then 350 else 50 end
                         when 'National' then case when won_ then 900 else 80 end
                         else case when won_ then 2500 else 120 end end;
    base := round(base * (0.55 + 0.15 * g.mins))::int;                    -- 2 min 85%, 3 min 100%, 5 min 130%
    pr := public.rb_scaled(base, public.rb_tier_mult(me));
    cap := public.rb_hoops_cap(me);
    if cap is not null then
        today := public.rb_hoops_paid_today(me);
        if pr > cap - today then
            capped := true;
            pr := greatest(0, cap - today);
        end if;
    end if;
    xp_ := 15 + case when won_ then 15 else 0 end + 5 * (array_position(array['Club', 'Regional', 'National', 'Professional'], g.level) - 1);
    if pr > 0 then perform public.rb_pay(me, pr, 0, 'hoops', gid::text); end if;
    perform public.rb_xp_add(me, xp_, 'hoops', gid::text);
    update public.rb_hoops_games set state = 'done', done_at = now(), score_me = me_pts, score_opp = opp_pts, ot = rb_hoops_finish.ot,
           won = won_, paid = pr, xp = xp_, stats = rb_hoops_finish.stats where id = gid;
    return jsonb_build_object('paid', pr, 'xp', xp_, 'won', won_, 'capped', capped, 'today', public.rb_hoops_paid_today(me),
                              'cap', cap);
end $function$;

create or replace function public.rb_hoops_room_create(mode text, level text, mins integer) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare p public.profiles%rowtype; rid uuid; old uuid;
begin
    perform public.rb_rate(auth.uid(), 'duel', 10);
    perform public.rb_need_feature('hoops');
    p := public.rb_lock_me();
    old := public.rb_hoops_busy(p.id);
    if old is not null then perform public.rb_hoops_room_tick(old); end if;
    if public.rb_hoops_busy(p.id) is not null then raise exception 'rb_one_lobby'; end if;
    if mode not in ('vs', 'coop') or level not in ('Club', 'Regional', 'National', 'Professional')
       or mins is null or mins not between 2 and 5 then raise exception 'rb_bad_choice'; end if;
    insert into public.rb_hoops_rooms (host, mode, level, mins) values (p.id, mode, level, mins) returning id into rid;
    return public.rb_hoops_room_json(rid, p.id);
end $$;

revoke all on function public.rb_hoops_lobby(), public.rb_hoops_start(text, integer),
    public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb), public.rb_hoops_room_create(text, text, integer) from public, anon;
grant execute on function public.rb_hoops_lobby(), public.rb_hoops_start(text, integer),
    public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb), public.rb_hoops_room_create(text, text, integer) to authenticated;
commit;
