-- 14.0.2: no placement battles. Everyone starts at 0 trophies in Arena 1 and only meets opponents of their own arena.
-- Practice is only against arenas you have reached. Trophies of existing players are kept as they are.
alter table public.rb_rr_player alter column placed set default 3;
update public.rb_rr_player set placed = 3 where placed < 3;

create or replace function public.rb_rr_start(kind text, deck integer, bt_want integer, req text) returns jsonb
language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; prev jsonb; d jsonb; lv jsonb; cap integer; bt integer; mid uuid;
        sd integer := floor(random() * 2000000000)::integer; king integer; res jsonb; old public.rb_rr_match%rowtype;
        lo integer; hi integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    prev := public.rb_done(me, req);
    if prev is not null then return prev; end if;
    perform public.rb_rate(me, 'rr_start', 10);
    perform public.rb_need_feature('royale');
    r := public.rb_rr_row(me);
    if not r.tut then raise exception 'rb_rr_tutorial_first'; end if;
    if kind not in ('ranked', 'practice') then raise exception 'rb_bad_choice'; end if;
    for old in select * from public.rb_rr_match m0 where m0.p1 = me and m0.state = 'open' and m0.kind in ('ranked', 'placement') loop
        perform public.rb_rr_close(old.id, 1, 0, 0, 3, null, null, 'left');
    end loop;
    select * into r from public.rb_rr_player where owner = me for update;
    if r.placed < 3 then
        update public.rb_rr_player set placed = 3 where owner = me;
        r.placed := 3;
    end if;
    d := r.decks -> greatest(0, least(4, deck));
    if not public.rb_rr_deck_ok(me, d) then raise exception 'rb_rr_bad_deck'; end if;
    lv := public.rb_rr_levels(me, d);
    king := public.rb_rr_king(r.king_xp);
    cap := public.rb_rr_cap(r.trophies);
    lo := (public.rb_rr_arena(r.trophies) - 1) * 500;                                  -- your arena, and only your arena
    hi := case when public.rb_rr_arena(r.trophies) >= 10 then 5000 else lo + 499 end;
    if kind = 'ranked' then
        bt := greatest(lo, least(hi, r.trophies + round((random() - 0.5) * 120)::integer));
    else                                                                               -- practice: an arena you have reached
        bt := greatest(0, least(hi, coalesce(bt_want, r.trophies)));
    end if;
    insert into public.rb_rr_match (kind, p1, seed, t1, t2, cap, deck1, lv1, king1, king2, arena, bot)
        values (kind, me, sd, r.trophies, bt, cap, d, lv, least(king, cap), least(king, cap), public.rb_rr_arena(r.trophies),
                jsonb_build_object('t', bt, 'mem', r.bot_mem))
        returning id into mid;
    res := jsonb_build_object('id', mid, 'kind', kind, 'seed', sd, 'cap', cap, 'deck', d, 'levels', lv, 'king', least(king, cap),
                              'bot_t', bt, 'bot_mem', r.bot_mem, 'arena', public.rb_rr_arena(case when kind = 'practice' then bt else r.trophies end),
                              'trophies', r.trophies, 'placed', r.placed);
    return public.rb_remember(me, req, res);
end $f$;
revoke all on function public.rb_rr_start(text, integer, integer, text) from public, anon;
grant execute on function public.rb_rr_start(text, integer, integer, text) to authenticated;
