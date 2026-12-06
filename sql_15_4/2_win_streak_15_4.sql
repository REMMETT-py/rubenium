-- 15.4.1: win-streak bonus trophies in Ruben Royale ranked/pvp: +1 per win in a row (after the first), capped at +10.
begin;
alter table public.rb_rr_player add column if not exists streak integer not null default 0;

create or replace function public.rb_rr_close(mid uuid, who integer, w numeric, c_me integer, c_op integer, log text, hash bigint, why text)
returns jsonb language plpgsql security definer set search_path to '' as $function$
declare g public.rb_rr_match%rowtype; me uuid; r public.rb_rr_player%rowtype; d integer := 0; opp integer; chest jsonb; arena integer;
        bonus integer := 0; ns integer := 0; newt integer; cr integer := coalesce(c_me, 0); ss text := to_char(now() at time zone 'Europe/Paris', 'YYYY-MM');
begin
    select * into g from public.rb_rr_match where id = mid for update;
    if not found or g.state not in ('open', 'live') then return null; end if;
    me := case when who = 1 then g.p1 else g.p2 end;
    opp := case when who = 1 then g.t2 else g.t1 end;
    select * into r from public.rb_rr_player where owner = me for update;
    if g.kind = 'placement' then
        update public.rb_rr_player set placed = placed + 1, place_w = place_w + case when w >= 1 then 1 else 0 end where owner = me
            returning * into r;
        if r.placed >= 3 then
            newt := (array[300, 650, 1000, 1400])[1 + least(3, r.place_w)];
            d := newt - r.trophies;
        end if;
    elsif g.kind in ('ranked', 'pvp') then
        d := public.rb_rr_delta(r.trophies, opp, w, cr);
        if g.kind = 'pvp' and (select count(*) from public.rb_rr_match m2 where m2.kind = 'pvp' and m2.started_at > now() - interval '1 hour'
                                and ((m2.p1 = g.p1 and m2.p2 = g.p2) or (m2.p1 = g.p2 and m2.p2 = g.p1))) > 3 then
            d := d / 3;                                   -- the same two players again and again: much less
        end if;
        if w >= 1 and d > 0 then bonus := least(10, coalesce(r.streak, 0)); d := d + bonus; end if;      -- 15.4: win streak: +1 per win in a row, up to +10
    end if;
    ns := case when w >= 1 then coalesce(r.streak, 0) + 1 when w <= 0 then 0 else coalesce(r.streak, 0) end;
    newt := greatest(0, least(5000, r.trophies + d));
    arena := public.rb_rr_arena(newt);
    if g.kind in ('ranked', 'placement', 'pvp') then
        update public.rb_rr_player set trophies = newt, best = greatest(best, newt),
            wins = wins + case when w >= 1 then 1 else 0 end, losses = losses + case when w <= 0 then 1 else 0 end,
            draws = draws + case when w > 0 and w < 1 then 1 else 0 end, three = three + case when cr >= 3 and w >= 1 then 1 else 0 end,
            towers = towers + cr, crowns_n = least(10, crowns_n + cr),
            week_wins = week_wins + case when w >= 1 then 1 else 0 end,
            season_crowns = case when season = ss then season_crowns + cr else cr end, season = ss,
            streak = ns, updated = now()
         where owner = me;
        if w >= 1 then
            chest := public.rb_rr_win_chest(me, arena);
            perform public.rb_rr_quest_add(me, 'win', 1);
            if cr >= 3 then perform public.rb_rr_quest_add(me, 'three', 1); end if;
        end if;
        perform public.rb_rr_quest_add(me, 'towers', cr);
        perform public.rb_rr_quest_add(me, 'matches', 1);
    end if;
    if who = 1 then
        update public.rb_rr_match set c1 = c_me, c2 = coalesce(c_op, c2), d1 = d, winner = case when w >= 1 then 0 when w <= 0 then 1 else 2 end,
            log = coalesce(rb_rr_close.log, rb_rr_match.log), hash = coalesce(rb_rr_close.hash, rb_rr_match.hash),
            state = case when g.kind = 'pvp' then state else 'done' end, ended_at = now(),
            rep1 = jsonb_build_object('why', why)
         where id = mid;
    else
        update public.rb_rr_match set d2 = d, ended_at = now() where id = mid;
    end if;
    return jsonb_build_object('delta', d, 'trophies', newt, 'arena', arena, 'chest', chest, 'opp', opp, 'kind', g.kind,
                              'placed', r.placed, 'place_w', r.place_w, 'won', w >= 1, 'draw', w > 0 and w < 1, 'streak', ns, 'bonus', bonus);
end $function$;

commit;
