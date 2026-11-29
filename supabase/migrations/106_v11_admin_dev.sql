-- 11.3: admin DEV setter (own account only) + Wave Rush trophy goals (platinum 1500 m)
create or replace function public.rb_admin_dev(what text, val bigint)
returns jsonb language plpgsql security definer set search_path = '' as $$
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
        update public.rb_hoops_rank set mmr = val, best = greatest(best, val), updated_at = now() where player = me;
        if not found then
            insert into public.rb_hoops_rank (player, mmr, best, updated_at) values (me, val, val, now());
        end if;
    elsif what = 'streak' then
        if val < 0 or val > 3650 then raise exception 'rb_bad_choice'; end if;
        update public.profiles set streak = val, streak_day = current_date where id = me;
    else raise exception 'rb_bad_choice'; end if;
    perform public.rb_log('dev_' || what, nm, jsonb_build_object('value', val));
    return jsonb_build_object('ok', true, 'what', what, 'value', val);
end $$;
revoke all on function public.rb_admin_dev(text, bigint) from public, anon;
grant execute on function public.rb_admin_dev(text, bigint) to authenticated;

update public.rb_ach_defs set goal = 1250 where id = 'wave:7';
update public.rb_ach_defs set goal = 1500 where id = 'wave:9';

-- no Mythic animations: the four top ones are Legendary now
update public.rb_catalog set rarity = 'epic' where kind = 'anim' and rarity = 'exotic';

-- casino levels: 50k / 250k / 1M / 5M, x1.5 / 2.5 / 3.5 / 5
update public.rb_config set value = case key
  when 'tier_at_1' then 50000 when 'tier_at_2' then 250000 when 'tier_at_3' then 1000000 when 'tier_at_4' then 5000000
  when 'tier_x_1' then 1.5 when 'tier_x_2' then 2.5 when 'tier_x_3' then 3.5 when 'tier_x_4' then 5 end
 where key in ('tier_at_1','tier_at_2','tier_at_3','tier_at_4','tier_x_1','tier_x_2','tier_x_3','tier_x_4');

-- ranked: leaving or abandoning a game = a loss and a 5 minute ban from ranked
alter table public.rb_hoops_rank add column if not exists ban_until timestamptz;

create or replace function public.rb_hoops_forfeit(who uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare g record; d integer;
begin
    for g in select id from public.rb_hoops_games where owner = who and state = 'open' and ranked for update loop
        d := public.rb_hoops_rank_apply(who, false);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
        update public.rb_hoops_rank set ban_until = now() + interval '5 minutes' where player = who;
    end loop;
    update public.rb_hoops_games set state = 'left', done_at = now() where owner = who and state = 'open';
end $$;

create or replace function public.rb_hoops_ranked_leave(gid uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); g public.rb_hoops_games%rowtype; d integer; m integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_hoops_games where id = gid and owner = me and state = 'open' and ranked for update;
    if not found then return jsonb_build_object('ok', false); end if;
    d := public.rb_hoops_rank_apply(me, false);
    update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = gid;
    update public.rb_hoops_rank set ban_until = now() + interval '5 minutes' where player = me;
    select mmr into m from public.rb_hoops_rank where player = me;
    return jsonb_build_object('ok', true, 'delta', d, 'mmr', m, 'rank', public.rb_hoops_rank_index(m), 'ban_left', 300);
end $$;

create or replace function public.rb_hoops_ranked_info() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); r public.rb_hoops_rank%rowtype; g record; d integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    for g in select id from public.rb_hoops_games
              where owner = me and state = 'open' and ranked
                and started_at + make_interval(mins => mins + 3) < now() for update loop
        d := public.rb_hoops_rank_apply(me, false);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
        update public.rb_hoops_rank set ban_until = now() + interval '5 minutes' where player = me;
    end loop;
    select * into r from public.rb_hoops_rank where player = me;
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best,
                              'ban_left', greatest(0, ceil(extract(epoch from (coalesce(r.ban_until, now()) - now()))))::int);
end $$;

create or replace function public.rb_hoops_ranked_start() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); gid uuid; m integer; lv text; ct integer; bu timestamptz;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_need_feature('hoops');
    perform public.rb_rate(me, 'duel', 10);
    perform public.rb_hoops_forfeit(me);
    insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
    select mmr, ban_until into m, bu from public.rb_hoops_rank where player = me;
    if bu is not null and bu > now() then raise exception 'rb_ranked_ban'; end if;
    lv := public.rb_hoops_rank_opponent(m);
    ct := floor(random() * 3)::int;
    insert into public.rb_hoops_games (owner, level, mins, ranked, court, mmr_before)
        values (me, lv, 4, true, ct, m) returning id into gid;
    return jsonb_build_object('id', gid, 'level', lv, 'mins', 4, 'court', ct, 'mmr', m,
                              'rank', public.rb_hoops_rank_index(m));
end $$;
