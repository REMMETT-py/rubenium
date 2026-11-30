-- 11.11 (2 of 8): Hoops ranked gets a checkpoint at Master 1 (1150 MMR): once you reach it, a loss never takes you
-- below it. Players who already reached Master 1 (their best rating) keep it from now on.
-- Safe to run twice.

alter table public.rb_hoops_rank add column if not exists checkpoint integer not null default 0;
update public.rb_hoops_rank set checkpoint = 1150 where best >= 1150 and placements >= 3 and checkpoint < 1150;

-- The normal ranked result: +25 for a win, -13 to -30 for a loss, never below the checkpoint.
create or replace function public.rb_hoops_rank_apply(who uuid, won boolean, margin integer default 99)
returns integer language plpgsql security definer set search_path to ''
as $$
declare r public.rb_hoops_rank%rowtype; d integer; floor_ integer;
begin
    insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
    select * into r from public.rb_hoops_rank where player = who for update;
    d := case when won then 25 else -(12 + least(18, round(greatest(1, coalesce(margin, 99)) * 0.9)::int)) end;
    floor_ := least(r.checkpoint, r.mmr);                 -- an admin may have set the rating under it
    d := greatest(d, floor_ - r.mmr);
    update public.rb_hoops_rank set mmr = r.mmr + d, wins = wins + case when won then 1 else 0 end,
           losses = losses + case when won then 0 else 1 end,
           streak = case when won then greatest(streak, 0) + 1 else least(streak, 0) - 1 end,
           best = greatest(best, r.mmr + d),
           checkpoint = case when r.mmr + d >= 1150 then 1150 when r.mmr < r.checkpoint then 0 else r.checkpoint end,
           updated_at = now() where player = who;
    return d;
end $$;

-- The placement games: the same, with their own (bigger) changes.
create or replace function public.rb_hoops_place_apply(who uuid, d integer, won boolean)
returns integer language plpgsql security definer set search_path to ''
as $$
declare r public.rb_hoops_rank%rowtype;
begin
    insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
    select * into r from public.rb_hoops_rank where player = who for update;
    d := greatest(d, least(r.checkpoint, r.mmr) - r.mmr);
    update public.rb_hoops_rank set mmr = r.mmr + d, placements = least(3, placements + 1),
           wins = wins + case when won then 1 else 0 end, losses = losses + case when won then 0 else 1 end,
           streak = case when won then greatest(streak, 0) + 1 else least(streak, 0) - 1 end,
           best = greatest(best, r.mmr + d),
           checkpoint = case when r.mmr + d >= 1150 then 1150 when r.mmr < r.checkpoint then 0 else r.checkpoint end,
           updated_at = now() where player = who;
    return d;
end $$;

-- The ranked page: the checkpoint too.
create or replace function public.rb_hoops_ranked_info()
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_hoops_rank%rowtype; g record; d integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    for g in select id from public.rb_hoops_games
              where owner = me and state = 'open' and ranked
                and started_at + make_interval(mins => mins + 3) < now() for update loop
        d := public.rb_hoops_rank_loss(me);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
    end loop;
    select * into r from public.rb_hoops_rank where player = me;
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; r.placements := 0; r.checkpoint := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best, 'ban_left', 0,
                              'placements', r.placements, 'checkpoint', r.checkpoint);
end $$;

-- Admin (Dev tab): setting the Hoops rating sets the checkpoint that rating implies.
do $$
declare src text; fixed text;
begin
    select pg_get_functiondef('public.rb_admin_dev(text, bigint)'::regprocedure) into src;
    if position('checkpoint = case when val >= 1150 then 1150 else 0 end' in src) > 0 then
        return;                                            -- already done
    end if;
    fixed := replace(src,
        'update public.rb_hoops_rank set mmr = val, best = greatest(best, val), placements = 3, updated_at = now() where player = me;',
        'update public.rb_hoops_rank set mmr = val, best = greatest(best, val), placements = 3, updated_at = now(), checkpoint = case when val >= 1150 then 1150 else 0 end where player = me;');
    if fixed = src then
        raise exception 'rb_admin_dev is not the 11.10 version: nothing was changed, send this error to Claude';
    end if;
    execute fixed;
end $$;
