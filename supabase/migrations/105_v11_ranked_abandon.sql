-- Rubenium 11.1: a ranked match that is abandoned (the app was closed, the PC switched off) is a loss as soon as the
-- player looks at their rank again, not only when they start the next match. Safe to run twice. Undo: 105_down.sql.
begin;

create or replace function public.rb_hoops_ranked_info() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); r public.rb_hoops_rank%rowtype; g record; d integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    -- matches that should long be over (their time plus 3 minutes) and were never finished: a loss
    for g in select id from public.rb_hoops_games
              where owner = me and state = 'open' and ranked
                and started_at + make_interval(mins => mins + 3) < now() for update loop
        d := public.rb_hoops_rank_apply(me, false);
        update public.rb_hoops_games set state = 'left', done_at = now(), won = false, mmr_delta = d where id = g.id;
    end loop;
    select * into r from public.rb_hoops_rank where player = me;
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best);
end $$;

revoke all on function public.rb_hoops_ranked_info() from public, anon;
grant execute on function public.rb_hoops_ranked_info() to authenticated;

commit;
