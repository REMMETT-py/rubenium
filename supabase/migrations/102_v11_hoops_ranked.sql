-- Rubenium 11.0: Hoops gets two new bot teams (Street, NBA) and a ranked ladder (bot teams only, never players).
-- Safe to run twice. Undo: 102_down.sql.
--
-- Ranked: Rookie 1-3, Challenger 1-3, Master 1-3, Rubenite (2 500 rating; the rating keeps going above it, there is no
-- rank after Rubenite). The SERVER picks the opponents from your rating, so the app can't ask for an easy team:
--   Rookie 1 Street · Rookie 2 Street or Club (50/50) · Rookie 3 Club
--   Challenger 1 Regional · Challenger 2 Regional or National (50/50) · Challenger 3 National
--   Master 1 / 2 / 3 Professional or NBA (NBA 25 % / 50 % / 75 %) · Rubenite NBA, always
-- Every match is 4 minutes and the server picks the court (the wheel in the app only shows it). The climb is hard: the
-- higher you are, the less a win gives and the more a loss takes. A match left open (app closed, Esc > Leave) is a loss.
begin;

alter table public.rb_hoops_games drop constraint if exists rb_hoops_games_level_check;
alter table public.rb_hoops_games add constraint rb_hoops_games_level_check
    check (level in ('Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'));
alter table public.rb_hoops_rooms drop constraint if exists rb_hoops_rooms_level_check;
alter table public.rb_hoops_rooms add constraint rb_hoops_rooms_level_check
    check (level in ('Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'));

alter table public.rb_hoops_games add column if not exists ranked boolean not null default false;
alter table public.rb_hoops_games add column if not exists court smallint not null default 0;
alter table public.rb_hoops_games add column if not exists mmr_before integer;
alter table public.rb_hoops_games add column if not exists mmr_delta integer;

create table if not exists public.rb_hoops_rank (
    player uuid primary key references public.profiles (id) on delete cascade,
    mmr integer not null default 0 check (mmr >= 0),
    wins integer not null default 0,
    losses integer not null default 0,
    streak integer not null default 0,            -- + wins in a row, - losses in a row
    best integer not null default 0,              -- the highest rating reached
    updated_at timestamptz not null default now()
);
alter table public.rb_hoops_rank enable row level security;
revoke all on table public.rb_hoops_rank from anon, authenticated;

-- rank index 0..9 from a rating (the floors are the same ones the app draws)
create or replace function public.rb_hoops_rank_index(m integer) returns integer
language sql immutable set search_path to '' as $$
    select case when m >= 2500 then 9 when m >= 2250 then 8 when m >= 2000 then 7 when m >= 1700 then 6
                when m >= 1400 then 5 when m >= 1100 then 4 when m >= 800 then 3 when m >= 500 then 2
                when m >= 250 then 1 else 0 end $$;

-- the opponent team for a rating (random where a rank mixes two teams)
create or replace function public.rb_hoops_rank_opponent(m integer) returns text
language sql volatile set search_path to '' as $$
    select case public.rb_hoops_rank_index(m)
        when 0 then 'Street'
        when 1 then case when random() < 0.5 then 'Street' else 'Club' end
        when 2 then 'Club'
        when 3 then 'Regional'
        when 4 then case when random() < 0.5 then 'Regional' else 'National' end
        when 5 then 'National'
        when 6 then case when random() < 0.25 then 'NBA' else 'Professional' end
        when 7 then case when random() < 0.50 then 'NBA' else 'Professional' end
        when 8 then case when random() < 0.75 then 'NBA' else 'Professional' end
        else 'NBA' end $$;

-- a ranked result: win +32 at 0 down to +8 at 2 400 and above; loss -18 at 0 up to -43 at 2 500
create or replace function public.rb_hoops_rank_apply(who uuid, won boolean) returns integer
language plpgsql security definer set search_path to '' as $$
declare r public.rb_hoops_rank%rowtype; d integer;
begin
    insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
    select * into r from public.rb_hoops_rank where player = who for update;
    d := case when won then greatest(8, 32 - r.mmr / 100) else -(18 + least(r.mmr, 2500) / 100) end;
    d := greatest(d, -r.mmr);
    update public.rb_hoops_rank set mmr = r.mmr + d, wins = wins + case when won then 1 else 0 end,
           losses = losses + case when won then 0 else 1 end,
           streak = case when won then greatest(streak, 0) + 1 else least(streak, 0) - 1 end,
           best = greatest(best, r.mmr + d), updated_at = now() where player = who;
    return d;
end $$;

-- a ranked match left open counts as a loss
create or replace function public.rb_hoops_forfeit(who uuid) returns void
language plpgsql security definer set search_path to '' as $$
declare g record; d integer;
begin
    for g in select id from public.rb_hoops_games where owner = who and state = 'open' and ranked for update loop
        d := public.rb_hoops_rank_apply(who, false);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
    end loop;
    update public.rb_hoops_games set state = 'left', done_at = now() where owner = who and state = 'open';
end $$;

create or replace function public.rb_hoops_start(level text, mins integer) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    if level not in ('Street', 'Club', 'Regional', 'National', 'Professional', 'NBA') or mins not between 2 and 5 then
        raise exception 'rb_bad_request';
    end if;
    perform public.rb_hoops_forfeit(me);
    insert into public.rb_hoops_games (owner, level, mins) values (me, level, mins) returning id into gid;
    return jsonb_build_object('id', gid);
end $$;

-- ranked: 4 minutes, the opponents and the court chosen here
create or replace function public.rb_hoops_ranked_start() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid; m integer; lv text; ct integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    perform public.rb_rate(me, 'duel', 10);
    perform public.rb_hoops_forfeit(me);
    insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
    select mmr into m from public.rb_hoops_rank where player = me;
    lv := public.rb_hoops_rank_opponent(m);
    ct := floor(random() * 3)::int;
    insert into public.rb_hoops_games (owner, level, mins, ranked, court, mmr_before)
        values (me, lv, 4, true, ct, m) returning id into gid;
    return jsonb_build_object('id', gid, 'level', lv, 'mins', 4, 'court', ct, 'mmr', m,
                              'rank', public.rb_hoops_rank_index(m));
end $$;

-- leaving a ranked match (Esc > Leave): a loss, at once
create or replace function public.rb_hoops_ranked_leave(gid uuid) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; d integer; m integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me and state = 'open' and ranked for update;
    if not found then return jsonb_build_object('ok', false); end if;
    d := public.rb_hoops_rank_apply(me, false);
    update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = gid;
    select mmr into m from public.rb_hoops_rank where player = me;
    return jsonb_build_object('ok', true, 'delta', d, 'mmr', m, 'rank', public.rb_hoops_rank_index(m));
end $$;

create or replace function public.rb_hoops_ranked_info() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); r public.rb_hoops_rank%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_hoops_rank where player = me;
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best);
end $$;

-- the ladder: the best 50 by rating
create or replace function public.rb_hoops_ranked_top() returns jsonb
language sql stable security definer set search_path to '' as $$
    select coalesce(jsonb_agg(jsonb_build_object('name', p.username, 'mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr),
                                                 'wins', r.wins, 'losses', r.losses) order by r.mmr desc), '[]'::jsonb)
      from (select * from public.rb_hoops_rank where wins + losses > 0 order by mmr desc limit 50) r
      join public.profiles p on p.id = r.player $$;

create or replace function public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
 returns jsonb
 language plpgsql security definer set search_path to ''
as $function$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; won_ boolean; base integer; pr integer; cap integer;
        today integer; xp_ integer; capped boolean := false; maxp integer; fg integer; fga integer; th integer; tha integer;
        pts integer; d integer; m2 integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_request'; end if;
    if g.state <> 'open' then raise exception 'rb_already_done'; end if;
    -- the match can't be over before its clock ran out, and must be sent within 2 hours
    if now() < g.started_at + make_interval(secs => g.mins * 60) or now() > g.started_at + interval '2 hours' then
        if g.ranked then d := public.rb_hoops_rank_apply(me, false); end if;
        update public.rb_hoops_games set state = 'left', done_at = now(), won = case when g.ranked then false end,
               mmr_delta = d where id = gid;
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
    base := case g.level when 'Street' then case when won_ then 60 else 15 end
                         when 'Club' then case when won_ then 150 else 30 end
                         when 'Regional' then case when won_ then 350 else 50 end
                         when 'National' then case when won_ then 900 else 80 end
                         when 'Professional' then case when won_ then 2500 else 120 end
                         else case when won_ then 5000 else 150 end end;
    base := round(base * (0.55 + 0.15 * g.mins))::int;                    -- 2 min 85%, 3 min 100%, 4 min 115%, 5 min 130%
    pr := public.rb_scaled(base, public.rb_tier_mult(me));
    cap := public.rb_hoops_cap(me);
    if cap is not null then
        today := public.rb_hoops_paid_today(me);
        if pr > cap - today then
            capped := true;
            pr := greatest(0, cap - today);
        end if;
    end if;
    xp_ := 15 + case when won_ then 15 else 0 end
           + 5 * (array_position(array['Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'], g.level) - 1);
    if pr > 0 then perform public.rb_pay(me, pr, 0, 'hoops', gid::text); end if;
    perform public.rb_xp_add(me, xp_, 'hoops', gid::text);
    if g.ranked then d := public.rb_hoops_rank_apply(me, won_); end if;
    update public.rb_hoops_games set state = 'done', done_at = now(), score_me = me_pts, score_opp = opp_pts, ot = rb_hoops_finish.ot,
           won = won_, paid = pr, xp = xp_, stats = rb_hoops_finish.stats, mmr_delta = d where id = gid;
    select mmr into m2 from public.rb_hoops_rank where player = me;
    return jsonb_build_object('paid', pr, 'xp', xp_, 'won', won_, 'capped', capped, 'today', public.rb_hoops_paid_today(me),
                              'cap', cap, 'ranked', g.ranked, 'delta', d, 'mmr', m2,
                              'rank', case when g.ranked then public.rb_hoops_rank_index(m2) end);
end $function$;

-- rooms (online matches) may use the new teams too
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
    if mode not in ('vs', 'coop') or level not in ('Street', 'Club', 'Regional', 'National', 'Professional', 'NBA')
       or mins is null or mins not between 2 and 5 then raise exception 'rb_bad_choice'; end if;
    insert into public.rb_hoops_rooms (host, mode, level, mins) values (p.id, mode, level, mins) returning id into rid;
    return public.rb_hoops_room_json(rid, p.id);
end $$;

revoke all on function public.rb_hoops_rank_index(integer), public.rb_hoops_rank_opponent(integer),
    public.rb_hoops_rank_apply(uuid, boolean), public.rb_hoops_forfeit(uuid) from public, anon, authenticated;
revoke all on function public.rb_hoops_ranked_start(), public.rb_hoops_ranked_info(), public.rb_hoops_ranked_top(),
    public.rb_hoops_ranked_leave(uuid) from public, anon;
grant execute on function public.rb_hoops_ranked_start(), public.rb_hoops_ranked_info(), public.rb_hoops_ranked_top(),
    public.rb_hoops_ranked_leave(uuid) to authenticated;
revoke all on function public.rb_hoops_start(text, integer), public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb),
    public.rb_hoops_room_create(text, text, integer) from public, anon;
grant execute on function public.rb_hoops_start(text, integer), public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb),
    public.rb_hoops_room_create(text, text, integer) to authenticated;

commit;
