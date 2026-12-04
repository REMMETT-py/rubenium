-- 14.0: Ruben Royale can be paused from the admin menu (Features), like every other part of Rubenium.
insert into public.rb_features (name, parent, locked) values ('royale', 'online', false) on conflict (name) do nothing;

create or replace function public.rb_rr_start(kind text, deck integer, bt_want integer, req text) returns jsonb
language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; prev jsonb; d jsonb; lv jsonb; cap integer; bt integer; mid uuid;
        sd integer := floor(random() * 2000000000)::integer; king integer; res jsonb; old public.rb_rr_match%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    prev := public.rb_done(me, req);
    if prev is not null then return prev; end if;
    perform public.rb_rate(me, 'rr_start', 10);
    perform public.rb_need_feature('royale');                                       -- the admin switch
    r := public.rb_rr_row(me);
    if not r.tut then raise exception 'rb_rr_tutorial_first'; end if;                 -- the tutorial comes first, once
    if kind not in ('ranked', 'practice') then raise exception 'rb_bad_choice'; end if;
    -- an unfinished ranked battle counts as a loss before a new one starts
    for old in select * from public.rb_rr_match m0 where m0.p1 = me and m0.state = 'open' and m0.kind in ('ranked', 'placement') loop
        perform public.rb_rr_close(old.id, 1, 0, 0, 3, null, null, 'left');
    end loop;
    select * into r from public.rb_rr_player where owner = me for update;
    d := r.decks -> greatest(0, least(4, deck));
    if not public.rb_rr_deck_ok(me, d) then raise exception 'rb_rr_bad_deck'; end if;
    lv := public.rb_rr_levels(me, d);
    king := public.rb_rr_king(r.king_xp);
    if kind = 'ranked' and r.placed < 3 then
        kind := 'placement';
        cap := 9;
        bt := case r.placed when 0 then 700 when 1 then case when r.place_w >= 1 then 1100 else 400 end
                   else case r.place_w when 0 then 300 when 1 then 750 else 1300 end end;
        lv := (select jsonb_object_agg(x, 9) from jsonb_array_elements_text(d) x);
        king := 9;
    elsif kind = 'ranked' then
        cap := public.rb_rr_cap(r.trophies);
        bt := greatest(0, least(5000, r.trophies + round((random() - 0.5) * 120)::integer));
    else
        cap := public.rb_rr_cap(r.trophies);
        bt := greatest(0, least(5000, coalesce(bt_want, r.trophies)));
    end if;
    insert into public.rb_rr_match (kind, p1, seed, t1, t2, cap, deck1, lv1, king1, king2, arena, bot)
        values (kind, me, sd, r.trophies, bt, cap, d, lv, least(king, cap), least(king, cap), public.rb_rr_arena(r.trophies),
                jsonb_build_object('t', bt, 'mem', r.bot_mem))
        returning id into mid;
    res := jsonb_build_object('id', mid, 'kind', kind, 'seed', sd, 'cap', cap, 'deck', d, 'levels', lv, 'king', least(king, cap),
                              'bot_t', bt, 'bot_mem', r.bot_mem, 'arena', public.rb_rr_arena(case when kind = 'placement' then bt else r.trophies end),
                              'trophies', r.trophies, 'placed', r.placed);
    return public.rb_remember(me, req, res);
end $f$;


create or replace function public.rb_rr_queue(action text, deck integer, friend text) returns jsonb
language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; q public.rb_rr_queue%rowtype; o public.rb_rr_queue%rowtype;
        d jsonb; lv jsonb; win integer; mid uuid; cap integer; king integer; fid uuid; secs numeric; g public.rb_rr_match%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_queue', 90);
    r := public.rb_rr_row(me);
    if action = 'leave' then
        delete from public.rb_rr_queue where owner = me and match is null;
        return jsonb_build_object('left', true);
    end if;
    if action = 'join' then
        perform public.rb_need_feature('royale');
        if not r.tut then raise exception 'rb_rr_tutorial_first'; end if;
        if r.placed < 3 and (friend is null or friend = '') then raise exception 'rb_rr_place_first'; end if;
        d := r.decks -> greatest(0, least(4, deck));
        if not public.rb_rr_deck_ok(me, d) then raise exception 'rb_rr_bad_deck'; end if;
        lv := public.rb_rr_levels(me, d);
        if friend is not null and friend <> '' then
            select id into fid from public.profiles where lower(username) = lower(friend);
            if fid is null or not public.rb_is_friend(me, fid) then raise exception 'rb_not_friends'; end if;
        end if;
        delete from public.rb_rr_queue where owner = me;
        insert into public.rb_rr_queue (owner, trophies, deck, lv, king, friendly)
            values (me, r.trophies, d, lv, public.rb_rr_king(r.king_xp), fid);
    end if;
    update public.rb_rr_queue set seen_at = now() where owner = me returning * into q;
    if not found then return jsonb_build_object('none', true); end if;
    delete from public.rb_rr_queue where seen_at < now() - interval '12 seconds' and match is null;
    if q.match is not null then
        select * into g from public.rb_rr_match where id = q.match;
        delete from public.rb_rr_queue where owner = me;
        return public.rb_rr_pvp_info(g, me);
    end if;
    secs := extract(epoch from (now() - q.since));
    win := case when secs >= 30 then 100000 else 150 + floor(secs / 3) * 100 end;
    select * into o from public.rb_rr_queue x
     where x.owner <> me and x.match is null and x.seen_at > now() - interval '6 seconds'
       and ((q.friendly is null and x.friendly is null and abs(x.trophies - q.trophies) <= greatest(win,
              case when extract(epoch from (now() - x.since)) >= 30 then 100000 else 150 + floor(extract(epoch from (now() - x.since)) / 3) * 100 end))
            or (q.friendly is not null and x.owner = q.friendly and x.friendly = me))
     order by abs(x.trophies - q.trophies), x.since limit 1 for update skip locked;
    if not found then
        return jsonb_build_object('waiting', secs::int, 'window', least(win, 5000));
    end if;
    cap := least(public.rb_rr_cap(q.trophies), public.rb_rr_cap(o.trophies));
    insert into public.rb_rr_match (kind, p1, p2, seed, t1, t2, cap, deck1, deck2, lv1, lv2, king1, king2, arena, state, live_at)
        values (case when q.friendly is not null then 'friendly' else 'pvp' end, o.owner, me, floor(random() * 2000000000)::integer,
                o.trophies, q.trophies, cap, o.deck, q.deck, o.lv, q.lv, least(o.king, cap), least(q.king, cap),
                public.rb_rr_arena(greatest(o.trophies, q.trophies)), 'live', now())
        returning * into g;
    update public.rb_rr_queue set match = g.id where owner = o.owner;
    delete from public.rb_rr_queue where owner = me;
    return public.rb_rr_pvp_info(g, me);
end $f$;

