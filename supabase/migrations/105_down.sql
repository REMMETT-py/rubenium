-- Undo 105: ranked_info goes back to only reading the rating.
begin;
create or replace function public.rb_hoops_ranked_info() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare me uuid := auth.uid(); r public.rb_hoops_rank%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into r from public.rb_hoops_rank where player = me;
    if not found then r.mmr := 0; r.wins := 0; r.losses := 0; r.streak := 0; r.best := 0; end if;
    return jsonb_build_object('mmr', r.mmr, 'rank', public.rb_hoops_rank_index(r.mmr), 'wins', r.wins,
                              'losses', r.losses, 'streak', r.streak, 'best', r.best);
end $$;
commit;
