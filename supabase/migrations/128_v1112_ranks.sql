-- 11.12: the rank shield and the admin Ranks editor. Safe to run twice.
-- The shield: reaching a new rank (Hoops or karting) gives a shield of 2. A loss that would take you under that rank
-- uses one instead (the rating stops at the rank's floor). With no shield left, you drop as before.

alter table public.rb_hoops_rank add column if not exists shield integer not null default 0;
alter table public.rb_kart_rank add column if not exists shield integer not null default 0;

create or replace function public.rb_rank_floor(i integer)
returns integer language sql immutable set search_path to ''
as $$ select (array[0, 150, 300, 500, 700, 925, 1150, 1400, 1675, 2000])[greatest(0, least(9, i)) + 1] $$;

create or replace function public.rb_hoops_rank_apply(who uuid, won boolean, margin integer default 99)
returns integer language plpgsql security definer set search_path to ''
as $$
declare r public.rb_hoops_rank%rowtype; d integer; floor_ integer; oi integer; ni integer; sh integer;
begin
    insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
    select * into r from public.rb_hoops_rank where player = who for update;
    d := case when won then 25 else -(12 + least(18, round(greatest(1, coalesce(margin, 99)) * 0.9)::int)) end;
    floor_ := least(r.checkpoint, r.mmr);
    d := greatest(d, floor_ - r.mmr);
    oi := public.rb_hoops_rank_index(r.mmr);
    ni := public.rb_hoops_rank_index(r.mmr + d);
    sh := r.shield;
    if r.placements >= 3 and ni < oi and sh > 0 then
        d := greatest(d, public.rb_rank_floor(oi) - r.mmr);
        sh := sh - 1;
    elsif r.placements >= 3 and ni > oi then
        sh := 2;
    end if;
    update public.rb_hoops_rank set mmr = r.mmr + d, wins = wins + case when won then 1 else 0 end,
           losses = losses + case when won then 0 else 1 end,
           streak = case when won then greatest(streak, 0) + 1 else least(streak, 0) - 1 end,
           best = greatest(best, r.mmr + d), shield = sh,
           checkpoint = case when r.mmr + d >= 1150 then 1150 when r.mmr < r.checkpoint then 0 else r.checkpoint end,
           updated_at = now() where player = who;
    return d;
end $$;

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
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; r.placements := 0; r.checkpoint := 0; r.shield := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best, 'ban_left', 0,
                              'placements', r.placements, 'checkpoint', r.checkpoint, 'shield', r.shield);
end $$;

create or replace function public.rb_kart_ranked_apply(g public.rb_kart_ranked, p_my_ms integer, p_slow_ms integer, p_fast_ms integer,
                                                       p_place integer, p_leave boolean, p_state text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare r public.rb_kart_rank%rowtype; d numeric; newm numeric; floor_ numeric; cp integer; pl_count integer;
        oi integer; ni integer; sh integer;
begin
    insert into public.rb_kart_rank (player) values (g.owner) on conflict do nothing;
    select * into r from public.rb_kart_rank where player = g.owner for update;
    d := public.rb_kart_ranked_delta(r.mmr, p_place, p_my_ms, p_slow_ms, p_fast_ms, g.slow_elo, g.fast_elo,
                                     g.wc_ms, g.placement > 0, r.streak, p_leave);
    floor_ := case when r.checkpoint >= 1150 then 1150 when r.checkpoint >= 500 then 500 else 0 end;
    newm := greatest(r.mmr + d, floor_, 0);
    oi := public.rb_hoops_rank_index(floor(r.mmr)::int);
    ni := public.rb_hoops_rank_index(floor(newm)::int);
    sh := r.shield;
    if r.placements >= 3 and ni < oi and sh > 0 then
        newm := greatest(newm, public.rb_rank_floor(oi));
        sh := sh - 1;
    elsif r.placements >= 3 and ni > oi then
        sh := 2;
    end if;
    cp := greatest(r.checkpoint, case when newm >= 1150 then 1150 when newm >= 500 then 500 else 0 end);
    pl_count := least(3, r.placements + (case when g.placement > 0 then 1 else 0 end));
    update public.rb_kart_rank set
        mmr = newm, best = greatest(best, newm), checkpoint = cp, shield = sh,
        wins = wins + (case when p_place = 1 then 1 else 0 end),
        losses = losses + (case when p_place = 3 then 1 else 0 end),
        games = games + 1,
        placements = pl_count,
        streak = case when p_place = 1 then greatest(r.streak, 0) + 1
                      when p_place = 3 then least(r.streak, 0) - 1
                      else 0 end,
        updated_at = now()
     where player = g.owner;
    update public.rb_kart_ranked set
        state = p_state, my_ms = p_my_ms, slow_ms = p_slow_ms, fast_ms = p_fast_ms, place = p_place,
        mmr_before = r.mmr, delta = round(newm - r.mmr, 4), mmr_after = newm, done_at = now()
     where id = g.id;
    return jsonb_build_object('gid', g.id, 'state', p_state, 'place', p_place, 'track', g.track,
        'placement', g.placement, 'my_ms', p_my_ms, 'slow_ms', p_slow_ms, 'fast_ms', p_fast_ms,
        'mmr_before', r.mmr, 'delta', round(newm - r.mmr, 4), 'mmr', newm, 'checkpoint', cp,
        'placements', pl_count, 'shield', sh);
end $$;

create or replace function public.rb_kart_ranked_info()
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare me uuid := auth.uid(); r public.rb_kart_rank%rowtype; g public.rb_kart_ranked%rowtype; openj jsonb := null;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_kart_rank where player = me;
    if not found then
        r.mmr := 0; r.best := 0; r.checkpoint := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.placements := 0; r.games := 0; r.shield := 0;
    end if;
    select * into g from public.rb_kart_ranked where owner = me and state = 'open' order by started_at desc limit 1;
    if found then openj := public.rb_kart_ranked_json(g); end if;
    return jsonb_build_object(
        'mmr', r.mmr, 'best', r.best, 'checkpoint', r.checkpoint,
        'floor', case when r.checkpoint >= 1150 then 1150 when r.checkpoint >= 500 then 500 else 0 end,
        'tier', case when r.mmr < 500 then 0 when r.mmr < 1150 then 1 when r.mmr < 2000 then 2 else 3 end,
        'placements', r.placements, 'placed', r.placements >= 3, 'shield', r.shield,
        'wins', r.wins, 'losses', r.losses, 'games', r.games, 'streak', r.streak, 'open', openj);
end $$;

-- Admin > Ranks: everyone (players and bots) with a ranked record, or matching a search
create or replace function public.rb_admin_rank_list(game text, search text default '')
returns jsonb language plpgsql stable security definer set search_path to ''
as $$
begin
    perform public.rb_need_admin();
    if game = 'kart' then
        return coalesce((select jsonb_agg(x order by x.mmr desc) from (
            select p.username as name, coalesce(p.bot, false) as bot, coalesce(r.mmr, 0) as mmr, coalesce(r.wins, 0) as wins,
                   coalesce(r.losses, 0) as losses, coalesce(r.placements, 0) as placements, coalesce(r.shield, 0) as shield
              from public.profiles p left join public.rb_kart_rank r on r.player = p.id
             where (coalesce(search, '') = '' and r.player is not null)
                or (coalesce(search, '') <> '' and p.username ilike '%' || search || '%')
             order by coalesce(r.mmr, 0) desc limit 100) x), '[]'::jsonb);
    end if;
    return coalesce((select jsonb_agg(x order by x.mmr desc) from (
        select p.username as name, coalesce(p.bot, false) as bot, coalesce(r.mmr, 0) as mmr, coalesce(r.wins, 0) as wins,
               coalesce(r.losses, 0) as losses, coalesce(r.placements, 0) as placements, coalesce(r.shield, 0) as shield
          from public.profiles p left join public.rb_hoops_rank r on r.player = p.id
         where (coalesce(search, '') = '' and r.player is not null)
            or (coalesce(search, '') <> '' and p.username ilike '%' || search || '%')
         order by coalesce(r.mmr, 0) desc limit 100) x), '[]'::jsonb);
end $$;

create or replace function public.rb_admin_set_rank(name text, game text, mmr numeric, wins integer, losses integer,
                                                    placements integer, shield integer)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare who uuid; m numeric := greatest(0, least(coalesce(mmr, 0), 10000));
begin
    perform public.rb_need_admin();
    select id into who from public.profiles where lower(username) = lower(name);
    if who is null then raise exception 'rb_no_user'; end if;
    if game = 'kart' then
        insert into public.rb_kart_rank (player) values (who) on conflict do nothing;
        update public.rb_kart_rank set mmr = round(m, 4), best = greatest(best, round(m, 4)),
               wins = greatest(0, coalesce(rb_admin_set_rank.wins, 0)), losses = greatest(0, coalesce(rb_admin_set_rank.losses, 0)),
               placements = greatest(0, least(3, coalesce(rb_admin_set_rank.placements, 3))),
               shield = greatest(0, least(2, coalesce(rb_admin_set_rank.shield, 0))),
               checkpoint = case when m >= 1150 then 1150 when m >= 500 then 500 else 0 end, updated_at = now()
         where player = who;
    elsif game = 'hoops' then
        insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
        update public.rb_hoops_rank set mmr = round(m)::int, best = greatest(best, round(m)::int),
               wins = greatest(0, coalesce(rb_admin_set_rank.wins, 0)), losses = greatest(0, coalesce(rb_admin_set_rank.losses, 0)),
               placements = greatest(0, least(3, coalesce(rb_admin_set_rank.placements, 3))),
               shield = greatest(0, least(2, coalesce(rb_admin_set_rank.shield, 0))),
               checkpoint = case when m >= 1150 then 1150 else 0 end, updated_at = now()
         where player = who;
    else
        raise exception 'rb_bad_choice';
    end if;
    return jsonb_build_object('ok', true);
end $$;

grant execute on function public.rb_admin_rank_list(text, text) to authenticated;
grant execute on function public.rb_admin_set_rank(text, text, numeric, integer, integer, integer, integer) to authenticated;
revoke all on function public.rb_rank_floor(integer) from public, anon;
