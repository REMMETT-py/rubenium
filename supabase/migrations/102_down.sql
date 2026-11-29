-- Undo 102_v11_hoops_ranked.sql: back to the four teams, no ranked. Games and rooms that used Street or NBA are removed
-- first (the old constraint could not hold them). The rating table is dropped.
begin;
drop function if exists public.rb_hoops_ranked_leave(uuid), public.rb_hoops_ranked_start(), public.rb_hoops_ranked_info(), public.rb_hoops_ranked_top();
delete from public.rb_hoops_games where level in ('Street', 'NBA');
delete from public.rb_hoops_rooms where level in ('Street', 'NBA');

create or replace function public.rb_hoops_start(level text, mins integer) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    if level not in ('Club', 'Regional', 'National', 'Professional') or mins not between 2 and 5 then
        raise exception 'rb_bad_request';
    end if;
    update public.rb_hoops_games set state = 'left', done_at = now() where owner = me and state = 'open';
    insert into public.rb_hoops_games (owner, level, mins) values (me, level, mins) returning id into gid;
    return jsonb_build_object('id', gid);
end $$;

create or replace function public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
 returns jsonb language plpgsql security definer set search_path to ''
as $function$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; won_ boolean; base integer; pr integer; cap integer;
        today integer; xp_ integer; capped boolean := false; maxp integer; fg integer; fga integer; th integer; tha integer;
        pts integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_request'; end if;
    if g.state <> 'open' then raise exception 'rb_already_done'; end if;
    if now() < g.started_at + make_interval(secs => g.mins * 60) or now() > g.started_at + interval '2 hours' then
        update public.rb_hoops_games set state = 'left', done_at = now() where id = gid;
        return jsonb_build_object('paid', 0, 'xp', 0, 'why', 'time');
    end if;
    maxp := g.mins * 15 + 3;
    if me_pts not between 0 and maxp or opp_pts not between 0 and maxp or me_pts = opp_pts then
        raise exception 'rb_bad_request';
    end if;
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
    base := round(base * (0.55 + 0.15 * g.mins))::int;
    pr := public.rb_scaled(base, public.rb_tier_mult(me));
    cap := public.rb_hoops_cap(me);
    if cap is not null then
        today := public.rb_hoops_paid_today(me);
        if pr > cap - today then capped := true; pr := greatest(0, cap - today); end if;
    end if;
    xp_ := 15 + case when won_ then 15 else 0 end + 5 * (array_position(array['Club', 'Regional', 'National', 'Professional'], g.level) - 1);
    if pr > 0 then perform public.rb_pay(me, pr, 0, 'hoops', gid::text); end if;
    perform public.rb_xp_add(me, xp_, 'hoops', gid::text);
    update public.rb_hoops_games set state = 'done', done_at = now(), score_me = me_pts, score_opp = opp_pts, ot = rb_hoops_finish.ot,
           won = won_, paid = pr, xp = xp_, stats = rb_hoops_finish.stats where id = gid;
    return jsonb_build_object('paid', pr, 'xp', xp_, 'won', won_, 'capped', capped, 'today', public.rb_hoops_paid_today(me), 'cap', cap);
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

drop function if exists public.rb_hoops_forfeit(uuid), public.rb_hoops_rank_apply(uuid, boolean),
    public.rb_hoops_rank_opponent(integer), public.rb_hoops_rank_index(integer);
drop table if exists public.rb_hoops_rank;
alter table public.rb_hoops_games drop constraint if exists rb_hoops_games_level_check;
alter table public.rb_hoops_games add constraint rb_hoops_games_level_check check (level in ('Club', 'Regional', 'National', 'Professional'));
alter table public.rb_hoops_rooms drop constraint if exists rb_hoops_rooms_level_check;
alter table public.rb_hoops_rooms add constraint rb_hoops_rooms_level_check check (level in ('Club', 'Regional', 'National', 'Professional'));
alter table public.rb_hoops_games drop column if exists ranked, drop column if exists court, drop column if exists mmr_before, drop column if exists mmr_delta;
commit;
