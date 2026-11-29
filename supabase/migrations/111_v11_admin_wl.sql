-- 11.7: the admin can set his own ranked wins and losses. Undo: 111_down.sql (puts rb_admin_dev back from 106).
create or replace function public.rb_admin_dev(what text, val bigint)
 returns jsonb language plpgsql security definer set search_path to ''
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
        update public.rb_hoops_rank set mmr = val, best = greatest(best, val), updated_at = now() where player = me;
        if not found then
            insert into public.rb_hoops_rank (player, mmr, best, updated_at) values (me, val, val, now());
        end if;
    elsif what in ('wins', 'losses') then
        if val < 0 or val > 1000000 then raise exception 'rb_bad_choice'; end if;
        insert into public.rb_hoops_rank (player) values (me) on conflict do nothing;
        if what = 'wins' then update public.rb_hoops_rank set wins = val, updated_at = now() where player = me;
        else update public.rb_hoops_rank set losses = val, updated_at = now() where player = me; end if;
    elsif what = 'streak' then
        if val < 0 or val > 3650 then raise exception 'rb_bad_choice'; end if;
        update public.profiles set streak = val, streak_day = current_date where id = me;
    else raise exception 'rb_bad_choice'; end if;
    perform public.rb_log('dev_' || what, nm, jsonb_build_object('value', val));
    return jsonb_build_object('ok', true, 'what', what, 'value', val);
end $function$;
