-- 15.2.2  Admin: wipe one player's graph and history in one ranked game (hoops, kart or royale), separately.
-- Rating, rank, wins and losses are NOT touched (no rank resets): only the match list and the curve drawn from it.
create or replace function public.rb_admin_reset_history(name text, game text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare pid uuid; n integer := 0;
begin
    perform public.rb_need_admin();
    select id into pid from public.profiles where lower(username) = lower(name);
    if pid is null then raise exception 'rb_no_such_user'; end if;
    if game = 'hoops' then
        delete from public.rb_hoops_games where owner = pid and ranked;
        get diagnostics n = row_count;
    elsif game = 'kart' then
        delete from public.rb_kart_ranked where owner = pid;
        get diagnostics n = row_count;
    elsif game = 'royale' then
        delete from public.rb_rr_match where p1 = pid and p2 is null and kind in ('ranked', 'placement');
        get diagnostics n = row_count;
        update public.rb_rr_match set kind = 'friendly', d1 = null where p1 = pid and p2 is not null and kind = 'pvp';
        update public.rb_rr_match set kind = 'friendly', d2 = null where p2 = pid and kind = 'pvp';
    else
        raise exception 'rb_bad_choice';
    end if;
    perform public.rb_log('reset_history', pid::text, jsonb_build_object('game', game, 'rows', n));
    return jsonb_build_object('ok', true, 'game', game, 'rows', n);
end $$;
revoke all on function public.rb_admin_reset_history(text, text) from public, anon;
grant execute on function public.rb_admin_reset_history(text, text) to authenticated;
