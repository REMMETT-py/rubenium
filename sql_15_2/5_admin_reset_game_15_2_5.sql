-- 15.2.5  Admin: several kinds of reset for one player in one game, each separately. Admin only, logged.
--   hoops / kart : history (match list + graph), stats (wins, losses, streak), rank (rating, best, placements: places again), full
--   royale       : history, stats, trophies (trophies, best, road, season), chests, cards (back to the starter cards, 100 gold),
--                  tutorial (plays the tutorial again), full (a brand-new account)
create or replace function public.rb_admin_reset_game(name text, game text, what text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare pid uuid; n integer := 0; starters jsonb; c record;
begin
    perform public.rb_need_admin();
    select id into pid from public.profiles where lower(username) = lower(name);
    if pid is null then raise exception 'rb_no_such_user'; end if;
    if game = 'hoops' then
        if what in ('history', 'full') then delete from public.rb_hoops_games where owner = pid and ranked; get diagnostics n = row_count; end if;
        if what = 'stats' then update public.rb_hoops_rank set wins = 0, losses = 0, streak = 0, updated_at = now() where player = pid;
        elsif what = 'rank' then update public.rb_hoops_rank set mmr = 0, best = 0, placements = 0, checkpoint = 0, shield = 0, streak = 0, updated_at = now() where player = pid;
        elsif what = 'full' then delete from public.rb_hoops_rank where player = pid;
        elsif what <> 'history' then raise exception 'rb_bad_choice'; end if;
    elsif game = 'kart' then
        if what in ('history', 'full') then delete from public.rb_kart_ranked where owner = pid; get diagnostics n = row_count; end if;
        if what = 'stats' then update public.rb_kart_rank set wins = 0, losses = 0, streak = 0, games = 0, updated_at = now() where player = pid;
        elsif what = 'rank' then update public.rb_kart_rank set mmr = 0, best = 0, placements = 0, checkpoint = 0, shield = 0, streak = 0, updated_at = now() where player = pid;
        elsif what = 'full' then delete from public.rb_kart_rank where player = pid;
        elsif what <> 'history' then raise exception 'rb_bad_choice'; end if;
    elsif game = 'royale' then
        if what = 'history' then
            delete from public.rb_rr_match where p1 = pid and p2 is null and kind in ('ranked', 'placement'); get diagnostics n = row_count;
            update public.rb_rr_match set kind = 'friendly', d1 = null where p1 = pid and p2 is not null and kind = 'pvp';
            update public.rb_rr_match set kind = 'friendly', d2 = null where p2 = pid and kind = 'pvp';
        elsif what = 'stats' then
            update public.rb_rr_player set wins = 0, losses = 0, draws = 0, three = 0, towers = 0, crowns_n = 0, week_wins = 0, updated = now() where owner = pid;
        elsif what = 'trophies' then
            update public.rb_rr_player set trophies = 0, best = 0, placed = 0, place_w = 0, road = '{}', season_crowns = 0, season_claimed = '{}', updated = now() where owner = pid;
        elsif what = 'chests' then
            delete from public.rb_rr_chest where owner = pid; get diagnostics n = row_count;
        elsif what = 'tutorial' then
            update public.rb_rr_player set tut = false, updated = now() where owner = pid;
        elsif what in ('cards', 'full') then
            delete from public.rb_rr_card where owner = pid; get diagnostics n = row_count;
            if what = 'full' then
                delete from public.rb_rr_chest where owner = pid;
                delete from public.rb_rr_match where p1 = pid and p2 is null;
                delete from public.rb_rr_player where owner = pid;       -- rb_rr_row builds a new one on the next visit
            else
                select jsonb_agg(cid order by cost, cid) into starters from public.rb_rr_catalog where arena = 1;
                for c in select cid, rar from public.rb_rr_catalog where arena = 1 loop
                    insert into public.rb_rr_card (owner, cid, lvl, copies, fresh) values (pid, c.cid, public.rb_rr_start_lvl(c.rar), 0, false) on conflict do nothing;
                end loop;
                update public.rb_rr_player set decks = jsonb_build_array(starters, starters, starters, starters, starters), deck_sel = 0,
                       gold = 100, wild = '{"C":0,"R":0,"E":0,"L":0}'::jsonb, king_xp = 0, updated = now() where owner = pid;
            end if;
        else raise exception 'rb_bad_choice'; end if;
    else
        raise exception 'rb_bad_choice';
    end if;
    perform public.rb_log('reset_game', pid::text, jsonb_build_object('game', game, 'what', what, 'rows', n));
    return jsonb_build_object('ok', true, 'game', game, 'what', what, 'rows', n);
end $$;
revoke all on function public.rb_admin_reset_game(text, text, text) from public, anon;
grant execute on function public.rb_admin_reset_game(text, text, text) to authenticated;
