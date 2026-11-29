-- 117 · admin (Dev tab): karting MMR, wins, losses and placements, next to the Hoops ones (run 4th). Safe to re-run.
-- The Hoops keys are unchanged: level, tier, mmr, placements, wins, losses, streak.
-- New keys: kmmr (karting MMR, exact), kplacements (0 to 3), kwins, klosses.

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
    elsif what = 'kmmr' then
        -- exact MMR; the checkpoint is the one that MMR implies (500 or 1150), and the placement games count as done
        if val < 0 or val > 100000 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_kart_rank (player) values (me) on conflict do nothing;
        update public.rb_kart_rank set
            mmr = val, best = greatest(best, val), placements = 3, updated_at = now(),
            checkpoint = case when val >= 1150 then 1150 when val >= 500 then 500 else 0 end
         where player = me;
    elsif what = 'kplacements' then
        if val < 0 or val > 3 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_kart_rank (player) values (me) on conflict do nothing;
        update public.rb_kart_rank set placements = val, updated_at = now() where player = me;
    elsif what in ('kwins', 'klosses') then
        if val < 0 or val > 1000000 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_kart_rank (player) values (me) on conflict do nothing;
        if what = 'kwins' then update public.rb_kart_rank set wins = val, updated_at = now() where player = me;
        else update public.rb_kart_rank set losses = val, updated_at = now() where player = me; end if;
    else
        raise exception 'rb_bad_choice';
    end if;
    perform public.rb_log('dev_' || what, nm, jsonb_build_object('value', val));
    return jsonb_build_object('ok', true, 'what', what, 'value', val);
end
$function$;

-- 11.10: the karting rating with decimals (the Dev tab's "Karting rating (MMR, exact)"). rb_admin_dev takes whole numbers,
-- so this is its own function with the same admin check and log line. Sets the rating to 4 places, the placement games
-- to done, and the checkpoint it implies. Safe to re-run.
create or replace function public.rb_admin_kart_mmr(val numeric)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $function$
declare me uuid := auth.uid(); nm text; v numeric(12,4);
begin
    perform public.rb_need_admin();
    if val is null or val < 0 or val > 100000 then raise exception 'rb_bad_choice'; end if;
    v := round(val, 4);
    select username into nm from public.profiles where id = me;
    insert into public.rb_kart_rank (player) values (me) on conflict do nothing;
    update public.rb_kart_rank set
        mmr = v, best = greatest(best, v), placements = 3, updated_at = now(),
        checkpoint = case when v >= 1150 then 1150 when v >= 500 then 500 else 0 end
     where player = me;
    perform public.rb_log('dev_kmmr', nm, jsonb_build_object('value', v));
    return jsonb_build_object('ok', true, 'what', 'kmmr', 'value', v);
end
$function$;
