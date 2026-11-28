-- Rubenium 10.0.3: Hoops. Safe to run twice. Undo: 105_down.sql.
--
-- Two new bot levels: Street (an easier team under Club) and NBA (the strongest, above Professional).
-- Ranked Hoops, against bots only: every player has an MMR (rb_hoops_rank). rb_hoops_ranked_start picks the opponents
-- from it (the server decides, the app can't choose) and one of the three courts, and the match is always 4 minutes.
-- The higher the MMR, the stronger the bots: Club and Regional at the bottom, National in Challenger, Professional
-- and NBA mixed through Master, and NBA every time from Rubenite (2 500 MMR). The MMR can go above 2 500.
-- The change after a match is an Elo step against the bots' level, so a win against stronger bots gives more and a
-- loss against weaker ones costs more; a ranked match left before the end counts as a loss.
-- Unranked is the same match against any level you pick, with no MMR. Both pay the usual Hoops prize for the level.
begin;

-- the new levels
alter table public.rb_hoops_games drop constraint if exists rb_hoops_games_level_check;
alter table public.rb_hoops_games add constraint rb_hoops_games_level_check
    check (level in ('Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'));
alter table public.rb_hoops_rooms drop constraint if exists rb_hoops_rooms_level_check;
alter table public.rb_hoops_rooms add constraint rb_hoops_rooms_level_check
    check (level in ('Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'));

-- ranked: which kind of match, the court, and the MMR before and after
alter table public.rb_hoops_games add column if not exists kind text not null default 'unranked';
alter table public.rb_hoops_games drop constraint if exists rb_hoops_games_kind_check;
alter table public.rb_hoops_games add constraint rb_hoops_games_kind_check check (kind in ('unranked', 'ranked'));
alter table public.rb_hoops_games add column if not exists court integer not null default 0;
alter table public.rb_hoops_games add column if not exists mmr_before integer;
alter table public.rb_hoops_games add column if not exists mmr_after integer;
create index if not exists rb_hoops_games_ranked on public.rb_hoops_games (owner, done_at) where kind = 'ranked';

create table if not exists public.rb_hoops_rank (
    owner uuid primary key references public.profiles (id) on delete cascade,
    mmr integer not null default 0 check (mmr >= 0),
    peak integer not null default 0,
    wins integer not null default 0,
    losses integer not null default 0,
    updated_at timestamptz not null default now());
create index if not exists rb_hoops_rank_mmr on public.rb_hoops_rank (mmr desc);
alter table public.rb_hoops_rank enable row level security;
revoke all on table public.rb_hoops_rank from anon, authenticated;

-- a level's strength on the MMR scale (what a win or a loss against it is worth)
create or replace function public.rb_hoops_level_mmr(level text) returns integer
language sql immutable set search_path to '' as $$
    select case level when 'Street' then 0 when 'Club' then 200 when 'Regional' then 600 when 'National' then 1100
                      when 'Professional' then 1800 else 2500 end $$;

-- the ranks: Rookie 1-3, Challenger 1-3, Master 1-3, Rubenite (from 2 500, no top)
create or replace function public.rb_hoops_rank_name(mmr integer) returns text
language sql immutable set search_path to '' as $$
    select case when mmr >= 2500 then 'Rubenite' when mmr >= 2300 then 'Master 3' when mmr >= 2050 then 'Master 2'
                when mmr >= 1800 then 'Master 1' when mmr >= 1500 then 'Challenger 3' when mmr >= 1200 then 'Challenger 2'
                when mmr >= 900 then 'Challenger 1' when mmr >= 600 then 'Rookie 3' when mmr >= 300 then 'Rookie 2'
                else 'Rookie 1' end $$;

-- the bots for this MMR: one level, or a mix of two (the stronger one more often higher up each rank family)
create or replace function public.rb_hoops_ranked_level(mmr integer) returns text
language sql volatile set search_path to '' as $$
    select case when mmr >= 2500 then 'NBA'
                when mmr >= 2300 then case when random() < 0.70 then 'NBA' else 'Professional' end
                when mmr >= 2050 then case when random() < 0.45 then 'NBA' else 'Professional' end
                when mmr >= 1800 then case when random() < 0.20 then 'NBA' else 'Professional' end
                when mmr >= 1500 then case when random() < 0.50 then 'Professional' else 'National' end
                when mmr >= 1200 then case when random() < 0.35 then 'Professional' else 'National' end
                when mmr >= 900 then 'National'
                when mmr >= 600 then case when random() < 0.50 then 'National' else 'Regional' end
                when mmr >= 300 then 'Regional'
                else case when random() < 0.50 then 'Regional' else 'Club' end end $$;

-- the MMR change for a result against this level
create or replace function public.rb_hoops_mmr_delta(mmr integer, level text, won boolean) returns integer
language sql immutable set search_path to '' as $$
    select case when won then greatest(6, round(50 * (1 - e))::int) else -greatest(6, round(50 * e)::int) end
      from (select 1.0 / (1 + power(10, (public.rb_hoops_level_mmr(level) - mmr) / 400.0)) e) z $$;

-- my row, made the first time
create or replace function public.rb_hoops_rank_row(who uuid) returns public.rb_hoops_rank
language plpgsql security definer set search_path to '' as $$
declare r public.rb_hoops_rank%rowtype;
begin
    insert into public.rb_hoops_rank (owner) values (who) on conflict (owner) do nothing;
    select * into r from public.rb_hoops_rank where owner = who for update;
    return r;
end $$;

-- a result counts: the MMR moves (never under 0), the peak follows; returns the change
create or replace function public.rb_hoops_rank_apply(who uuid, level text, won boolean) returns integer
language plpgsql security definer set search_path to '' as $$
declare r public.rb_hoops_rank%rowtype; d integer;
begin
    r := public.rb_hoops_rank_row(who);
    d := public.rb_hoops_mmr_delta(r.mmr, level, won);
    if r.mmr + d < 0 then d := -r.mmr; end if;
    update public.rb_hoops_rank set mmr = mmr + d, peak = greatest(peak, mmr + d), wins = wins + case when won then 1 else 0 end,
           losses = losses + case when won then 0 else 1 end, updated_at = now() where owner = who;
    return d;
end $$;

-- matches left open: closed as left. A ranked one counts as a loss. stale_only: only those that should be over by now
create or replace function public.rb_hoops_close_open(who uuid, stale_only boolean) returns void
language plpgsql security definer set search_path to '' as $$
declare g record; d integer; m integer;
begin
    for g in select * from public.rb_hoops_games where owner = who and state = 'open'
               and (not stale_only or started_at < now() - make_interval(secs => mins * 60 + 900)) for update loop
        if g.kind = 'ranked' then
            m := (public.rb_hoops_rank_row(who)).mmr;
            d := public.rb_hoops_rank_apply(who, g.level, false);
            update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_before = m, mmr_after = m + d
             where id = g.id;
        else
            update public.rb_hoops_games set state = 'left', done_at = now() where id = g.id;
        end if;
    end loop;
end $$;

create or replace function public.rb_hoops_rank_json(who uuid) returns jsonb
language sql stable security definer set search_path to '' as $$
    select jsonb_build_object('mmr', coalesce(r.mmr, 0), 'peak', coalesce(r.peak, 0), 'wins', coalesce(r.wins, 0),
                              'losses', coalesce(r.losses, 0), 'rank', public.rb_hoops_rank_name(coalesce(r.mmr, 0)),
                              'pos', case when r.owner is not null and r.wins + r.losses > 0 then
                                  (select count(*) + 1 from public.rb_hoops_rank o join public.profiles u on u.id = o.owner
                                    where o.mmr > r.mmr and not u.banned and o.wins + o.losses > 0) end,
                              'last', coalesce((select jsonb_agg(jsonb_build_object('level', g.level, 'won', g.won,
                                         'me', g.score_me, 'opp', g.score_opp, 'd', g.mmr_after - g.mmr_before,
                                         'left', g.state = 'left', 'at', extract(epoch from g.done_at)::bigint)
                                         order by g.done_at desc)
                                    from (select * from public.rb_hoops_games where owner = who and kind = 'ranked'
                                            and state in ('done', 'left') order by done_at desc limit 10) g), '[]'::jsonb))
      from (select who w) z left join public.rb_hoops_rank r on r.owner = z.w $$;

create or replace function public.rb_hoops_lobby() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); rec jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_hoops_close_open(me, true);
    select coalesce(jsonb_object_agg(level, jsonb_build_object('w', w, 'l', l, 'best', best)), '{}') into rec
      from (select level, count(*) filter (where won) w, count(*) filter (where not won) l,
                   max(score_me - score_opp) best
              from public.rb_hoops_games where owner = me and state = 'done' and kind = 'unranked' group by level) z;
    return jsonb_build_object('rec', rec, 'today', public.rb_hoops_paid_today(me), 'cap', public.rb_hoops_cap(me),
                              'mult', public.rb_tier_mult(me), 'tier', public.rb_tier(me) ->> 'name',
                              'ranked', public.rb_hoops_rank_json(me));
end $$;

-- the best ranked players (banned players left out)
create or replace function public.rb_hoops_rank_top() returns jsonb
language sql stable security definer set search_path to '' as $$
    select coalesce(jsonb_agg(jsonb_build_object('name', u.username, 'mmr', r.mmr, 'rank', public.rb_hoops_rank_name(r.mmr),
                                                 'wins', r.wins, 'losses', r.losses) order by r.mmr desc, r.updated_at), '[]'::jsonb)
      from (select * from public.rb_hoops_rank where wins + losses > 0 order by mmr desc, updated_at limit 25) r
      join public.profiles u on u.id = r.owner where not u.banned $$;

create or replace function public.rb_hoops_start(level text, mins integer) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    if level not in ('Street', 'Club', 'Regional', 'National', 'Professional', 'NBA') or mins not between 2 and 5 then
        raise exception 'rb_bad_request';
    end if;
    -- a match left open (the app closed) counts as left (a ranked one as a loss)
    perform public.rb_hoops_close_open(me, false);
    insert into public.rb_hoops_games (owner, level, mins) values (me, level, mins) returning id into gid;
    return jsonb_build_object('id', gid);
end $$;

-- ranked: the server picks the bots (from my MMR) and the court; always 4 minutes
create or replace function public.rb_hoops_ranked_start() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); gid uuid; r public.rb_hoops_rank%rowtype; lv text; court_ integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    perform public.rb_rate(me, 'hoops_ranked', 6);
    perform public.rb_hoops_close_open(me, false);
    r := public.rb_hoops_rank_row(me);
    lv := public.rb_hoops_ranked_level(r.mmr);
    court_ := floor(random() * 3)::int;
    insert into public.rb_hoops_games (owner, level, mins, kind, court, mmr_before)
         values (me, lv, 4, 'ranked', court_, r.mmr) returning id into gid;
    return jsonb_build_object('id', gid, 'level', lv, 'court', court_, 'mins', 4, 'mmr', r.mmr,
                              'rank', public.rb_hoops_rank_name(r.mmr),
                              'win', public.rb_hoops_mmr_delta(r.mmr, lv, true), 'loss', public.rb_hoops_mmr_delta(r.mmr, lv, false));
end $$;

-- leaving a match: a ranked one counts as a loss straight away
create or replace function public.rb_hoops_forfeit(gid uuid) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me and state = 'open' for update;
    if not found then return jsonb_build_object('ok', false); end if;
    perform public.rb_hoops_close_open(me, false);
    return jsonb_build_object('ok', true, 'ranked', public.rb_hoops_rank_json(me));
end $$;

create or replace function public.rb_hoops_finish(gid uuid, me_pts integer, opp_pts integer, ot boolean, stats jsonb)
returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; won_ boolean; base integer; pr integer; cap integer;
        today integer; xp_ integer; capped boolean := false; maxp integer; fg integer; fga integer; th integer; tha integer;
        pts integer; d integer; m integer; rk jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me for update;
    if not found then raise exception 'rb_bad_request'; end if;
    if g.state <> 'open' then raise exception 'rb_already_done'; end if;
    -- the match can't be over before its clock ran out, and must be sent within 2 hours
    if now() < g.started_at + make_interval(secs => g.mins * 60) or now() > g.started_at + interval '2 hours' then
        perform public.rb_hoops_close_open(me, false);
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
                         else case when won_ then 4000 else 150 end end;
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
    xp_ := 15 + case when won_ then 15 else 0 end
           + 5 * greatest(0, array_position(array['Street', 'Club', 'Regional', 'National', 'Professional', 'NBA'], g.level) - 2);
    if pr > 0 then perform public.rb_pay(me, pr, 0, 'hoops', gid::text); end if;
    perform public.rb_xp_add(me, xp_, 'hoops', gid::text);
    if g.kind = 'ranked' then
        m := (public.rb_hoops_rank_row(me)).mmr;
        d := public.rb_hoops_rank_apply(me, g.level, won_);
        rk := public.rb_hoops_rank_json(me) || jsonb_build_object('d', d, 'before', m,
                                                                  'rank_before', public.rb_hoops_rank_name(m));
    end if;
    update public.rb_hoops_games set state = 'done', done_at = now(), score_me = me_pts, score_opp = opp_pts, ot = rb_hoops_finish.ot,
           won = won_, paid = pr, xp = xp_, stats = rb_hoops_finish.stats,
           mmr_after = case when g.kind = 'ranked' then m + d end, mmr_before = case when g.kind = 'ranked' then m else mmr_before end
     where id = gid;
    return jsonb_build_object('paid', pr, 'xp', xp_, 'won', won_, 'capped', capped, 'today', public.rb_hoops_paid_today(me),
                              'cap', cap, 'ranked', rk);
end $$;

-- online rooms take the new levels too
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

revoke all on function public.rb_hoops_level_mmr(text), public.rb_hoops_rank_name(integer), public.rb_hoops_ranked_level(integer),
    public.rb_hoops_mmr_delta(integer, text, boolean), public.rb_hoops_rank_row(uuid), public.rb_hoops_rank_apply(uuid, text, boolean),
    public.rb_hoops_close_open(uuid, boolean), public.rb_hoops_rank_json(uuid) from public, anon, authenticated;
revoke all on function public.rb_hoops_lobby(), public.rb_hoops_rank_top(), public.rb_hoops_start(text, integer),
    public.rb_hoops_ranked_start(), public.rb_hoops_forfeit(uuid), public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb),
    public.rb_hoops_room_create(text, text, integer) from public, anon;
grant execute on function public.rb_hoops_lobby(), public.rb_hoops_rank_top(), public.rb_hoops_start(text, integer),
    public.rb_hoops_ranked_start(), public.rb_hoops_forfeit(uuid), public.rb_hoops_finish(uuid, integer, integer, boolean, jsonb),
    public.rb_hoops_room_create(text, text, integer) to authenticated;

-- Rubenium League is removed from the app: its two admin switches go too (they came from 096 and 098)
delete from public.rb_features where name in ('league', 'league_ranked');

commit;
