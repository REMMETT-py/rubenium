-- 13.5: security. Logged-out visitors (the "anon" role) could call 28 game functions directly through the API:
-- karting and hoops rooms, ranked, the garage, live spectating, badges and three admin lists. Each one still checked
-- the account inside, but there is no reason to let a logged-out visitor reach them at all. Only the functions
-- that are needed before you log in (create an account, log in, reset a password) stay open.
do $$
declare f record;
begin
    for f in
        select p.oid::regprocedure as sig
          from pg_proc p join pg_namespace n on n.oid = p.pronamespace
         where n.nspname = 'public' and p.prosecdef
           and p.proname in ('rb_admin_balance', 'rb_admin_kart_mmr', 'rb_admin_rank_list', 'rb_admin_set_rank',
                             'rb_garage_get', 'rb_garage_set', 'rb_hoops_room_invite', 'rb_hoops_room_lock',
                             'rb_kart_invite', 'rb_kart_kick', 'rb_kart_lock', 'rb_kart_ranked_finish',
                             'rb_kart_ranked_history', 'rb_kart_ranked_info', 'rb_kart_ranked_leave', 'rb_kart_ranked_start',
                             'rb_kart_ranked_top', 'rb_kart_ref_ms', 'rb_live_end', 'rb_live_get', 'rb_live_list',
                             'rb_live_push', 'rb_ranked_quest_claim', 'rb_ranked_quests', 'rb_show_badge_get',
                             'rb_show_badge_set', 'rb_show_of', 'rb_swaps_list')
    loop
        execute format('revoke execute on function %s from public, anon', f.sig);
        execute format('grant execute on function %s to authenticated', f.sig);
    end loop;
end $$;

-- Also: turn on leaked-password protection in the Supabase dashboard (Authentication > Policies / Passwords).
