-- Ruben Royale (14.0): every server function. The client never writes progression itself: it asks these.
-- Safe to run again (create or replace).

-- ------------------------------------------------------------------ small helpers
create or replace function public.rb_rr_arena(t integer) returns integer language sql immutable set search_path to '' as $f$
    select least(10, greatest(1, coalesce(t, 0) / 500 + 1)) $f$;

create or replace function public.rb_rr_cap(t integer) returns integer language sql immutable set search_path to '' as $f$
    select public.rb_rr_arena(t) + 2 $f$;

create or replace function public.rb_rr_king(xp integer) returns integer language sql immutable set search_path to '' as $f$
    select coalesce(max(i), 1)::integer from unnest(array[0,20,70,150,300,600,1200,2200,3800,6000,9000,13000,18000])
        with ordinality as u(v, i) where xp >= v $f$;

create or replace function public.rb_rr_start_lvl(rar text) returns integer language sql immutable set search_path to '' as $f$
    select case rar when 'C' then 1 when 'R' then 3 when 'E' then 6 when 'L' then 9 else 11 end $f$;

create or replace function public.rb_rr_copies(rar text, to_lvl integer) returns integer language sql immutable set search_path to '' as $f$
    select case rar
        when 'C' then (array[0,2,4,10,20,50,100,200,400,800,1000,1500])[to_lvl]
        when 'R' then (array[0,0,0,2,4,10,20,50,100,200,400,500])[to_lvl]
        when 'E' then (array[0,0,0,0,0,0,2,4,10,20,40,50])[to_lvl]
        when 'L' then (array[0,0,0,0,0,0,0,0,0,2,4,10])[to_lvl]
        else (array[0,0,0,0,0,0,0,0,0,0,0,3])[to_lvl] end $f$;

create or replace function public.rb_rr_gold(to_lvl integer) returns integer language sql immutable set search_path to '' as $f$
    select (array[0,5,20,50,150,400,1000,2000,4000,8000,15000,35000])[to_lvl] $f$;

create or replace function public.rb_rr_kxp(to_lvl integer) returns integer language sql immutable set search_path to '' as $f$
    select (array[0,4,5,6,10,25,50,100,200,400,600,800])[to_lvl] $f$;

-- trophies: Elo with a 600 scale and K = 60 (an even match is +/-30). Beating someone far below you gives almost
-- nothing and losing to them costs a lot; the other way round for the lower player.
create or replace function public.rb_rr_delta(me integer, opp integer, res numeric, crowns integer) returns integer
language plpgsql immutable set search_path to '' as $f$
declare e numeric := 1.0 / (1.0 + power(10.0, (opp - me) / 600.0)); d integer;
begin
    if res >= 1 then
        d := greatest(1, least(120, round(60 * (1 - e))::integer));
        if crowns >= 3 then d := round(d * 1.1)::integer; end if;
        return d;
    elsif res <= 0 then
        if me < 100 then return 0; end if;
        d := greatest(1, least(120, round(60 * e)::integer));
        return -least(d, me);
    end if;
    return round(60 * (0.5 - e) * 0.5)::integer;
end $f$;

-- ------------------------------------------------------------------ the player's row (made on first visit)
create or replace function public.rb_rr_row(me uuid) returns public.rb_rr_player language plpgsql security definer set search_path to '' as $f$
declare r public.rb_rr_player%rowtype; c record; starters jsonb;
begin
    select * into r from public.rb_rr_player where owner = me for update;
    if found then return r; end if;
    select jsonb_agg(cid order by cost, cid) into starters from public.rb_rr_catalog where arena = 1;
    insert into public.rb_rr_player (owner, decks, season)
        values (me, jsonb_build_array(starters, starters, starters, starters, starters), to_char(now() at time zone 'Europe/Paris', 'YYYY-MM'))
        on conflict (owner) do nothing;
    for c in select cid, rar from public.rb_rr_catalog where arena = 1 loop
        insert into public.rb_rr_card (owner, cid, lvl, copies, fresh) values (me, c.cid, public.rb_rr_start_lvl(c.rar), 0, false)
            on conflict do nothing;
    end loop;
    select * into r from public.rb_rr_player where owner = me for update;
    return r;
end $f$;

create or replace function public.rb_rr_levels(me uuid, deck jsonb) returns jsonb language sql stable security definer set search_path to '' as $f$
    select coalesce(jsonb_object_agg(c.cid, c.lvl), '{}'::jsonb) from public.rb_rr_card c
     where c.owner = me and c.cid in (select jsonb_array_elements_text(deck)) $f$;

create or replace function public.rb_rr_deck_ok(me uuid, deck jsonb) returns boolean language plpgsql stable security definer set search_path to '' as $f$
declare n integer; owned integer; myth integer;
begin
    if deck is null or jsonb_typeof(deck) <> 'array' or jsonb_array_length(deck) <> 8 then return false; end if;
    select count(distinct x), count(c.cid), count(*) filter (where k.rar = 'M') into n, owned, myth
      from jsonb_array_elements_text(deck) x
      left join public.rb_rr_card c on c.owner = me and c.cid = x
      left join public.rb_rr_catalog k on k.cid = x;
    return n = 8 and owned = 8 and myth <= 1;
end $f$;

-- ------------------------------------------------------------------ daily quests, the week, the season
create or replace function public.rb_rr_daily(me uuid) returns void language plpgsql security definer set search_path to '' as $f$
declare r public.rb_rr_player%rowtype; d date := (now() at time zone 'Europe/Paris')::date; pool text[] := array['win','play','towers','three','spells','surge','matches','trade'];
        pick text[] := '{}'; k text; i integer := 0; h integer; q jsonb := '[]'::jsonb; wk date := date_trunc('week', d)::date;
        ss text := to_char(now() at time zone 'Europe/Paris', 'YYYY-MM');
begin
    select * into r from public.rb_rr_player where owner = me for update;
    if r.quest_day is distinct from d then
        h := abs(hashtext(me::text || d::text));
        while cardinality(pick) < 3 and i < 20 loop
            k := pool[1 + (h + i * 7) % cardinality(pool)];
            if not k = any(pick) then pick := pick || k; end if;
            i := i + 1;
        end loop;
        foreach k in array pick loop
            q := q || jsonb_build_object('k', k, 'n', case k when 'win' then 3 when 'play' then 40 when 'towers' then 4
                    when 'three' then 1 when 'spells' then 8 when 'surge' then 3 when 'matches' then 4 else 1 end,
                    'got', 0, 'claimed', false);
        end loop;
        update public.rb_rr_player set quest_day = d, quests = q where owner = me;
    end if;
    if r.week is distinct from wk then
        update public.rb_rr_player set week = wk, week_wins = 0, week_claimed = false where owner = me;
    end if;
    if r.season is distinct from ss then
        update public.rb_rr_player set season = ss, season_crowns = 0, season_claimed = '{}' where owner = me;
    end if;
end $f$;

create or replace function public.rb_rr_quest_add(me uuid, k text, n integer) returns void language plpgsql security definer set search_path to '' as $f$
begin
    if n <= 0 then return; end if;
    update public.rb_rr_player set quests = (
        select coalesce(jsonb_agg(case when q->>'k' = k then jsonb_set(q, '{got}', to_jsonb(least((q->>'n')::int, (q->>'got')::int + n))) else q end), '[]'::jsonb)
          from jsonb_array_elements(quests) q) where owner = me;
end $f$;

-- ------------------------------------------------------------------ chests
create or replace function public.rb_rr_chest_hours(kind text) returns integer language sql immutable set search_path to '' as $f$
    select case kind when 'silver' then 3 when 'golden' then 8 when 'magic' then 12 when 'frost' then 12 when 'mythic' then 24 else 0 end $f$;

-- roll a chest's cards (with pity) and add them to the collection; returns what came out
create or replace function public.rb_rr_roll(me uuid, kind text, arena integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare r public.rb_rr_player%rowtype; n integer; g integer; nr integer; ne integer; nl integer := 0; nm integer := 0; nc integer;
        out jsonb := '[]'::jsonb; c text; k integer; stacks integer; amt integer; left_ integer; pe integer; pl integer; pm integer;
        a integer := greatest(1, least(10, arena)); want text; cnt integer; got_new boolean;
begin
    select * into r from public.rb_rr_player where owner = me for update;
    n := case kind when 'silver' then 6 + 4 * a when 'golden' then 18 + 10 * a when 'magic' then 40 + 15 * a
                   when 'frost' then 30 + 12 * a when 'royal' then 30 + 12 * a when 'mythic' then 20 + 8 * a
                   when 'free' then 4 + 2 * a when 'crown' then 15 + 6 * a else 6 + 4 * a end;
    g := case kind when 'silver' then 20 + 15 * a when 'golden' then 60 + 40 * a when 'magic' then 120 + 80 * a
                   when 'frost' then 100 + 60 * a when 'royal' then 150 + 60 * a when 'mythic' then 200 + 80 * a
                   when 'free' then 10 + 10 * a when 'crown' then 80 + 40 * a else 20 end;
    g := round(g * (0.85 + random() * 0.3))::integer;
    nr := (case kind when 'golden' then 2 when 'magic' then 4 when 'frost' then 3 when 'royal' then 3 when 'mythic' then 3 when 'crown' then 1 else 0 end)
          + floor(n * 0.16 * (0.7 + random() * 0.6))::integer;
    ne := case kind when 'magic' then 1 when 'frost' then 1 when 'royal' then 1 when 'mythic' then 1 else 0 end;
    if random() < n * 0.012 then ne := ne + 1; end if;
    pe := coalesce((r.pity->>'E')::int, 0); pl := coalesce((r.pity->>'L')::int, 0); pm := coalesce((r.pity->>'M')::int, 0);
    if ne = 0 and a >= 4 and pe + 1 >= 12 then ne := 1; end if;
    if a >= 5 then
        if kind = 'mythic' or pl + 1 >= 90 or random() < n * (case kind when 'frost' then 0.0007 else 0.00035 end) then nl := 1; end if;
    end if;
    if a >= 8 then
        if pm + 1 >= 160 or random() < n * (case kind when 'mythic' then 0.004 else 0.0002 end) then nm := 1; end if;
    end if;
    if a < 4 then ne := 0; end if;              -- the first Epics come with Arena 4
    nc := greatest(0, n - nr - ne * 2 - nl - nm);
    for want, cnt, stacks in select * from (values ('C', nc, case when nc > 30 then 3 else 2 end), ('R', nr, case when nr > 8 then 2 else 1 end),
                                                ('E', ne, 1), ('L', nl, 1), ('M', nm, 1)) v(rar, cnt, stacks) loop
        if cnt <= 0 then continue; end if;
        left_ := cnt;
        for k in 1..stacks loop
            exit when left_ <= 0;
            c := null;
            select k2.cid into c from public.rb_rr_catalog k2 where k2.rar = want and k2.arena <= a order by random() limit 1;
            if c is null then exit; end if;
            amt := case when k = stacks then left_ else greatest(1, round(left_ * (0.35 + random() * 0.3))::integer) end;
            left_ := left_ - amt;
            select not exists (select 1 from public.rb_rr_card o where o.owner = me and o.cid = c) into got_new;
            if got_new then
                insert into public.rb_rr_card (owner, cid, lvl, copies, fresh) values (me, c, public.rb_rr_start_lvl(want), amt - 1, true);
            else
                update public.rb_rr_card o set copies = o.copies + amt, fresh = true where o.owner = me and o.cid = c;
            end if;
            out := out || jsonb_build_object('cid', c, 'n', amt, 'rar', want, 'new', got_new);
        end loop;
    end loop;
    update public.rb_rr_player set gold = gold + g,
        pity = jsonb_build_object('E', case when ne > 0 then 0 else pe + 1 end, 'L', case when nl > 0 then 0 else pl + 1 end,
                                  'M', case when nm > 0 then 0 else pm + 1 end)
     where owner = me;
    return jsonb_build_object('kind', kind, 'gold', g, 'cards', out);
end $f$;

-- put a won chest in a free slot (nothing if the 4 slots are full)
create or replace function public.rb_rr_win_chest(me uuid, arena integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare r public.rb_rr_player%rowtype; used integer[]; s integer; k text; ch char;
begin
    select * into r from public.rb_rr_player where owner = me for update;
    select coalesce(array_agg(x.slot), '{}') into used from public.rb_rr_chest x where x.owner = me;
    s := null;
    for i in 0..3 loop
        if not i = any(used) then s := i; exit; end if;
    end loop;
    if s is null then return null; end if;
    ch := substr('SSGSSSMSGSSSFSSGSSSS', 1 + r.chest_seq % 20, 1);
    k := case ch when 'G' then 'golden' when 'M' then 'magic' when 'F' then case when arena >= 4 then 'frost' else 'silver' end else 'silver' end;
    if r.chest_seq % 50 = 49 and arena >= 5 then k := 'mythic'; end if;
    update public.rb_rr_player set chest_seq = chest_seq + 1 where owner = me;
    insert into public.rb_rr_chest (owner, kind, arena, slot) values (me, k, arena, s);
    return jsonb_build_object('kind', k, 'slot', s);
end $f$;

-- ------------------------------------------------------------------ everything the screens need
create or replace function public.rb_rr_state(me uuid) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare r public.rb_rr_player%rowtype; d date := (now() at time zone 'Europe/Paris')::date;
begin
    perform public.rb_rr_row(me);
    perform public.rb_rr_daily(me);
    select * into r from public.rb_rr_player where owner = me;
    return jsonb_build_object(
        'trophies', r.trophies, 'best', r.best, 'arena', public.rb_rr_arena(r.trophies), 'placed', r.placed, 'place_w', r.place_w,
        'king_xp', r.king_xp, 'king', public.rb_rr_king(r.king_xp), 'gold', r.gold, 'decks', r.decks, 'deck_sel', r.deck_sel,
        'wins', r.wins, 'losses', r.losses, 'draws', r.draws, 'three', r.three, 'towers', r.towers,
        'pity', r.pity, 'free_in', greatest(0, extract(epoch from (r.free_at - now()))::int),
        'crowns_n', r.crowns_n, 'crown_in', greatest(0, extract(epoch from (r.crown_at - now()))::int),
        'road', to_jsonb(r.road), 'quests', r.quests, 'week_wins', r.week_wins, 'week_claimed', r.week_claimed,
        'shop_day', d, 'shop_seed', abs(hashtext(me::text || d::text)), 'shop_bought', to_jsonb(case when r.shop_day = d then r.shop_bought else '{}'::integer[] end),
        'wild', r.wild, 'season', r.season, 'season_crowns', r.season_crowns, 'season_claimed', to_jsonb(r.season_claimed),
        'bot_mem', r.bot_mem, 'played', r.played, 'tut', r.tut, 'skin', r.skin, 'chest_seq', r.chest_seq,
        'keys', (select keys from public.profiles where id = me), 'coins', (select coins from public.profiles where id = me),
        'name', (select username from public.profiles where id = me),
        'cards', (select coalesce(jsonb_object_agg(cid, jsonb_build_object('l', lvl, 'c', copies, 'new', fresh)), '{}'::jsonb)
                    from public.rb_rr_card where owner = me),
        'chests', (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'kind', kind, 'arena', arena, 'slot', slot,
                        'left', case when unlock_at is null then null else greatest(0, extract(epoch from (unlock_at - now()))::int) end)
                        order by slot), '[]'::jsonb) from public.rb_rr_chest where owner = me),
        'open', (select jsonb_build_object('id', id, 'kind', kind) from public.rb_rr_match
                  where p1 = me and state = 'open' and kind in ('ranked', 'placement') order by started_at desc limit 1),
        'queue', (select jsonb_build_object('since', extract(epoch from (now() - since))::int, 'match', match) from public.rb_rr_queue where owner = me));
end $f$;

create or replace function public.rb_rr_me() returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_me', 40);
    return public.rb_rr_state(me);
end $f$;

create or replace function public.rb_rr_seen(cids text[]) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    update public.rb_rr_card set fresh = false where owner = me and cid = any(cids);
    return jsonb_build_object('ok', true);
end $f$;

-- ------------------------------------------------------------------ decks
create or replace function public.rb_rr_deck_save(slot integer, cards text[], sel boolean) returns jsonb
language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; d jsonb := to_jsonb(cards);
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_deck', 30);
    r := public.rb_rr_row(me);
    if slot < 0 or slot > 4 then raise exception 'rb_bad_choice'; end if;
    if not public.rb_rr_deck_ok(me, d) then raise exception 'rb_rr_bad_deck'; end if;
    update public.rb_rr_player set decks = jsonb_set(decks, array[slot::text], d),
        deck_sel = case when sel then slot else deck_sel end, updated = now() where owner = me;
    return public.rb_rr_state(me);
end $f$;

-- ------------------------------------------------------------------ battles against bots (ranked, placement, practice)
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

-- close a battle: trophies, chest, quests, history. side 1 = p1 sees the result w (1 win, 0 loss, 0.5 draw)
create or replace function public.rb_rr_close(mid uuid, who integer, w numeric, c_me integer, c_op integer, log text, hash bigint, why text)
returns jsonb language plpgsql security definer set search_path to '' as $f$
declare g public.rb_rr_match%rowtype; me uuid; r public.rb_rr_player%rowtype; d integer := 0; opp integer; chest jsonb; arena integer;
        newt integer; cr integer := coalesce(c_me, 0); ss text := to_char(now() at time zone 'Europe/Paris', 'YYYY-MM');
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
    end if;
    newt := greatest(0, least(5000, r.trophies + d));
    arena := public.rb_rr_arena(newt);
    if g.kind in ('ranked', 'placement', 'pvp') then
        update public.rb_rr_player set trophies = newt, best = greatest(best, newt),
            wins = wins + case when w >= 1 then 1 else 0 end, losses = losses + case when w <= 0 then 1 else 0 end,
            draws = draws + case when w > 0 and w < 1 then 1 else 0 end, three = three + case when cr >= 3 and w >= 1 then 1 else 0 end,
            towers = towers + cr, crowns_n = least(10, crowns_n + cr),
            week_wins = week_wins + case when w >= 1 then 1 else 0 end,
            season_crowns = case when season = ss then season_crowns + cr else cr end, season = ss,
            updated = now()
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
                              'placed', r.placed, 'place_w', r.place_w, 'won', w >= 1, 'draw', w > 0 and w < 1);
end $f$;

create or replace function public.rb_rr_finish(mid uuid, res jsonb, req text) returns jsonb
language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); prev jsonb; g public.rb_rr_match%rowtype; ticks integer; w integer; cm integer; co integer;
        out jsonb; secs numeric; n_played integer; mem jsonb; pl jsonb; trade numeric;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    prev := public.rb_done(me, req);
    if prev is not null then return prev; end if;
    perform public.rb_rate(me, 'rr_finish', 10);
    select * into g from public.rb_rr_match where id = mid and p1 = me and p2 is null for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if g.state <> 'open' then raise exception 'rb_ranked_closed'; end if;
    ticks := coalesce((res->>'ticks')::int, 0);
    w := coalesce((res->>'winner')::int, -1);
    cm := coalesce((res->>'c_me')::int, 0);
    co := coalesce((res->>'c_op')::int, 0);
    n_played := coalesce((res->>'played')::int, 0);
    secs := extract(epoch from (now() - g.started_at));
    -- what can't be true
    if ticks < 100 or ticks > 6001 or cm not between 0 and 3 or co not between 0 and 3 or w not in (0, 1, 2) then raise exception 'rb_glitch'; end if;
    if secs < ticks * 0.05 * 0.85 - 5 then raise exception 'rb_glitch'; end if;
    if (w = 0 and cm <= co and ticks < 6000) or (w = 1 and co <= cm and ticks < 6000) then raise exception 'rb_glitch'; end if;
    if n_played > ticks / 8 + 4 then raise exception 'rb_glitch'; end if;
    if g.kind = 'practice' then
        update public.rb_rr_match set state = 'done', ended_at = now(), c1 = cm, c2 = co, winner = w,
            log = left(res->>'log', 60000), hash = (res->>'hash')::bigint where id = mid;
        return public.rb_remember(me, req, jsonb_build_object('delta', 0, 'kind', 'practice'));
    end if;
    if jsonb_typeof(res->'botinfo') = 'object' then
        update public.rb_rr_match set bot = coalesce(bot, '{}'::jsonb) || (res->'botinfo') where id = mid;
    end if;
    out := public.rb_rr_close(mid, 1, case w when 0 then 1 when 1 then 0 else 0.5 end, cm, co, left(res->>'log', 60000),
                              (res->>'hash')::bigint, coalesce(res->>'reason', 'done'));
    -- quests from what happened in the battle
    perform public.rb_rr_quest_add(me, 'play', n_played);
    perform public.rb_rr_quest_add(me, 'spells', coalesce((res->>'spells')::int, 0));
    perform public.rb_rr_quest_add(me, 'surge', case when (res->>'surge')::boolean then 1 else 0 end);
    trade := coalesce((res->>'kills')::numeric, 0) - coalesce((res->>'lost')::numeric, 0);
    if w = 0 and trade >= 10 then perform public.rb_rr_quest_add(me, 'trade', 1); end if;
    -- the bots this player met lately (so the next ones differ) and the cards they play most
    mem := coalesce(res->'bot', 'null'::jsonb);
    pl := coalesce(res->'cards', '[]'::jsonb);
    update public.rb_rr_player set
        bot_mem = case when mem = 'null'::jsonb then bot_mem
                       else (select coalesce(jsonb_agg(x order by i), '[]'::jsonb) from (select x, i from jsonb_array_elements(bot_mem || jsonb_build_array(mem)) with ordinality t(x, i)
                              order by i desc limit 10) q) end,
        played = (select coalesce(jsonb_object_agg(k2, v2), '{}'::jsonb) from (
                    select k2, sum(v2)::int v2 from (
                        select key k2, value::int v2 from jsonb_each_text(rb_rr_player.played)
                        union all select x, 1 from jsonb_array_elements_text(pl) x) u group by k2) z)
     where owner = me;
    return public.rb_remember(me, req, out);
end $f$;

create or replace function public.rb_rr_leave(mid uuid) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); g public.rb_rr_match%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into g from public.rb_rr_match where id = mid and (p1 = me or p2 = me) for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if g.state not in ('open', 'live') then return jsonb_build_object('ok', true); end if;
    if g.kind = 'practice' or g.kind = 'friendly' then
        update public.rb_rr_match set state = 'done', ended_at = now() where id = mid;
        return jsonb_build_object('ok', true);
    end if;
    if extract(epoch from (now() - g.started_at)) < 10 and g.kind <> 'pvp' then      -- left at once, nothing happened
        update public.rb_rr_match set state = 'void', ended_at = now() where id = mid;
        return jsonb_build_object('ok', true, 'void', true);
    end if;
    if g.kind = 'pvp' then
        return public.rb_rr_pvp_settle(mid, case when g.p1 = me then 1 else 0 end, 'left');
    end if;
    return public.rb_rr_close(mid, 1, 0, 0, 3, null, null, 'left');
end $f$;

-- ------------------------------------------------------------------ chests: unlock, open, free and crown chests
create or replace function public.rb_rr_chest_unlock(cid_ uuid) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); c public.rb_rr_chest%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select * into c from public.rb_rr_chest where id = cid_ and owner = me for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    if c.unlock_at is not null then return public.rb_rr_state(me); end if;
    if exists (select 1 from public.rb_rr_chest where owner = me and unlock_at is not null and unlock_at > now()) then
        raise exception 'rb_rr_one_at_a_time';
    end if;
    update public.rb_rr_chest set unlock_at = now() + make_interval(hours => public.rb_rr_chest_hours(c.kind)) where id = cid_;
    return public.rb_rr_state(me);
end $f$;

create or replace function public.rb_rr_chest_open(cid_ uuid, keys_ok boolean) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); c public.rb_rr_chest%rowtype; left_ integer; k integer := 0; got jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_chest', 20);
    perform public.rb_lock_me();
    select * into c from public.rb_rr_chest where id = cid_ and owner = me for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    left_ := case when c.unlock_at is null then public.rb_rr_chest_hours(c.kind) * 3600
                  else greatest(0, extract(epoch from (c.unlock_at - now()))::int) end;
    if left_ > 0 then
        if not keys_ok then raise exception 'rb_too_soon'; end if;
        k := greatest(1, (left_ + 7199) / 7200);
        perform public.rb_pay(me, 0, -k, 'rr_chest', c.kind);
    end if;
    delete from public.rb_rr_chest where id = cid_;
    got := public.rb_rr_roll(me, c.kind, c.arena);
    return jsonb_build_object('got', got, 'keys', k, 'state', public.rb_rr_state(me));
end $f$;

create or replace function public.rb_rr_bonus(which text) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; got jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_chest', 20);
    r := public.rb_rr_row(me);
    if which = 'free' then
        if r.free_at > now() then raise exception 'rb_too_soon'; end if;
        update public.rb_rr_player set free_at = now() + interval '4 hours' where owner = me;
        got := public.rb_rr_roll(me, 'free', public.rb_rr_arena(r.trophies));
    elsif which = 'crown' then
        if r.crowns_n < 10 or r.crown_at > now() then raise exception 'rb_too_soon'; end if;
        update public.rb_rr_player set crowns_n = 0, crown_at = now() + interval '24 hours' where owner = me;
        got := public.rb_rr_roll(me, 'crown', public.rb_rr_arena(r.trophies));
    elsif which = 'tutorial' then
        if r.tut then raise exception 'rb_already_claimed'; end if;
        update public.rb_rr_player set tut = true, gold = gold + 200 where owner = me;
        got := public.rb_rr_roll(me, 'silver', 1);
        got := jsonb_set(got, '{gold}', to_jsonb((got->>'gold')::int + 200));
    else
        raise exception 'rb_bad_choice';
    end if;
    return jsonb_build_object('got', got, 'state', public.rb_rr_state(me));
end $f$;

-- ------------------------------------------------------------------ levelling a card up
create or replace function public.rb_rr_upgrade(card text) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; c public.rb_rr_card%rowtype; rar text; need integer; g integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_up', 60);
    r := public.rb_rr_row(me);
    select * into c from public.rb_rr_card where owner = me and cid = card for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    select k.rar into rar from public.rb_rr_catalog k where k.cid = card;
    if c.lvl >= 12 then raise exception 'rb_rr_max'; end if;
    need := public.rb_rr_copies(rar, c.lvl + 1);
    g := public.rb_rr_gold(c.lvl + 1);
    if c.copies < need then raise exception 'rb_rr_copies'; end if;
    if r.gold < g then raise exception 'rb_rr_gold'; end if;
    update public.rb_rr_card set lvl = lvl + 1, copies = copies - need where owner = me and cid = card;
    update public.rb_rr_player set gold = gold - g, king_xp = king_xp + public.rb_rr_kxp(c.lvl + 1) where owner = me;
    return jsonb_build_object('lvl', c.lvl + 1, 'xp', public.rb_rr_kxp(c.lvl + 1), 'state', public.rb_rr_state(me));
end $f$;

create or replace function public.rb_rr_wild(card text, n integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; rar text; have integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    r := public.rb_rr_row(me);
    select k.rar into rar from public.rb_rr_catalog k where k.cid = card;
    if rar is null or n <= 0 or not exists (select 1 from public.rb_rr_card where owner = me and cid = card) then raise exception 'rb_bad_choice'; end if;
    have := coalesce((r.wild->>rar)::int, 0);
    if have < n then raise exception 'rb_not_enough'; end if;
    update public.rb_rr_player set wild = jsonb_set(wild, array[rar], to_jsonb(have - n)) where owner = me;
    update public.rb_rr_card set copies = copies + n where owner = me and cid = card;
    return public.rb_rr_state(me);
end $f$;

-- ------------------------------------------------------------------ quests, the road, the season, the shop
create or replace function public.rb_rr_reward(me uuid, rw jsonb, arena integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare got jsonb := '{}'::jsonb;
begin
    if rw ? 'gold' then
        update public.rb_rr_player set gold = gold + (rw->>'gold')::int where owner = me;
        got := got || jsonb_build_object('gold', (rw->>'gold')::int);
    end if;
    if rw ? 'wild' then
        update public.rb_rr_player set wild = jsonb_set(wild, array[rw->>'wild'], to_jsonb(coalesce((wild->>(rw->>'wild'))::int, 0) + 1)) where owner = me;
        got := got || jsonb_build_object('wild', rw->>'wild');
    end if;
    if rw ? 'chest' then
        got := got || jsonb_build_object('chest', public.rb_rr_roll(me, rw->>'chest', arena));
    end if;
    return got;
end $f$;

create or replace function public.rb_rr_quest_claim(i integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; q jsonb; rw jsonb; got jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rr_row(me);
    perform public.rb_rr_daily(me);
    select * into r from public.rb_rr_player where owner = me for update;
    if i = -1 then
        if r.week_claimed or r.week_wins < 20 then raise exception 'rb_too_soon'; end if;
        update public.rb_rr_player set week_claimed = true where owner = me;
        got := public.rb_rr_reward(me, '{"chest":"magic"}'::jsonb, public.rb_rr_arena(r.trophies));
        return jsonb_build_object('got', got, 'state', public.rb_rr_state(me));
    end if;
    q := r.quests -> i;
    if q is null or (q->>'claimed')::boolean or (q->>'got')::int < (q->>'n')::int then raise exception 'rb_too_soon'; end if;
    rw := case q->>'k' when 'win' then '{"gold":150}' when 'play' then '{"gold":100}' when 'towers' then '{"gold":120}'
                       when 'three' then '{"gold":200,"wild":"R"}' when 'spells' then '{"gold":100}' when 'surge' then '{"gold":120}'
                       when 'matches' then '{"gold":80,"wild":"C"}' else '{"gold":180}' end;
    update public.rb_rr_player set quests = jsonb_set(quests, array[i::text, 'claimed'], 'true'::jsonb) where owner = me;
    got := public.rb_rr_reward(me, rw, public.rb_rr_arena(r.trophies));
    return jsonb_build_object('got', got, 'state', public.rb_rr_state(me));
end $f$;

create or replace function public.rb_rr_road_claim(t integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; rw jsonb; got jsonb; a integer := least(10, t / 500 + 1);
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    r := public.rb_rr_row(me);
    if t <= 0 or t > 5000 or (t % 100 <> 0 and t % 250 <> 0) or r.best < t or t = any(r.road) then raise exception 'rb_bad_choice'; end if;
    rw := case when t = 5000 then '{"chest":"mythic"}'::jsonb when t % 500 = 0 then '{"chest":"magic"}'::jsonb
               when t % 250 = 0 then '{"chest":"golden"}'::jsonb else jsonb_build_object('gold', 40 + 20 * a) end;
    update public.rb_rr_player set road = road || t where owner = me;
    got := public.rb_rr_reward(me, rw, a);
    return jsonb_build_object('got', got, 'state', public.rb_rr_state(me));
end $f$;

create or replace function public.rb_rr_season_claim(tier integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; rw jsonb; got jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rr_row(me);
    perform public.rb_rr_daily(me);
    select * into r from public.rb_rr_player where owner = me for update;
    if tier < 1 or tier > 30 or r.season_crowns < tier * 10 or tier = any(r.season_claimed) then raise exception 'rb_bad_choice'; end if;
    rw := case when tier = 30 then '{"chest":"mythic"}'::jsonb when tier % 5 = 0 then '{"chest":"golden"}'::jsonb
               else jsonb_build_object('gold', 100 + 20 * tier) end;
    update public.rb_rr_player set season_claimed = season_claimed || tier where owner = me;
    got := public.rb_rr_reward(me, rw, public.rb_rr_arena(r.trophies));
    return jsonb_build_object('got', got, 'state', public.rb_rr_state(me));
end $f$;

-- the daily shop: slot 0 free gold, 1-4 cards for gold, 5 a Royal Chest for 5 keys, 6 1 000 gold for 25 000 coins
create or replace function public.rb_rr_shop_offer(me uuid, slot integer) returns jsonb language plpgsql stable security definer set search_path to '' as $f$
declare r public.rb_rr_player%rowtype; d date := (now() at time zone 'Europe/Paris')::date; h integer; c record; a integer;
begin
    select * into r from public.rb_rr_player where owner = me;
    a := public.rb_rr_arena(r.trophies);
    if slot = 0 then return jsonb_build_object('gold', 20 * a, 'price', 0, 'cur', 'free'); end if;
    if slot = 5 then return jsonb_build_object('chest', 'royal', 'price', 5, 'cur', 'keys'); end if;
    if slot = 6 then return jsonb_build_object('gold', 1000, 'price', 25000, 'cur', 'coins'); end if;
    h := abs(hashtext(me::text || d::text || slot::text));
    select k.cid, k.rar into c from public.rb_rr_catalog k
      join public.rb_rr_card o on o.owner = me and o.cid = k.cid
     where k.rar in (case when slot = 4 and a >= 4 then 'E' when slot = 3 then 'R' else 'C' end)
     order by md5(k.cid || h::text) limit 1;
    if c.cid is null then
        select k.cid, k.rar into c from public.rb_rr_catalog k join public.rb_rr_card o on o.owner = me and o.cid = k.cid
         order by md5(k.cid || h::text) limit 1;
    end if;
    return jsonb_build_object('cid', c.cid, 'n', case c.rar when 'C' then 10 when 'R' then 3 else 1 end,
                              'price', case c.rar when 'C' then 100 when 'R' then 300 when 'E' then 1000 when 'L' then 40000 else 60000 end,
                              'cur', 'gold');
end $f$;

create or replace function public.rb_rr_shop() returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); out jsonb := '[]'::jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rr_row(me);
    for i in 0..6 loop out := out || jsonb_build_array(public.rb_rr_shop_offer(me, i)); end loop;
    return out;
end $f$;

create or replace function public.rb_rr_shop_buy(slot integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype; o jsonb; d date := (now() at time zone 'Europe/Paris')::date; got jsonb := '{}'::jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_shop', 20);
    perform public.rb_lock_me();
    r := public.rb_rr_row(me);
    if slot < 0 or slot > 6 then raise exception 'rb_bad_choice'; end if;
    if r.shop_day is distinct from d then update public.rb_rr_player set shop_day = d, shop_bought = '{}' where owner = me; r.shop_bought := '{}'; end if;
    if slot = any(r.shop_bought) then raise exception 'rb_already_claimed'; end if;
    o := public.rb_rr_shop_offer(me, slot);
    if o->>'cur' = 'gold' then
        if r.gold < (o->>'price')::int then raise exception 'rb_rr_gold'; end if;
        update public.rb_rr_player set gold = gold - (o->>'price')::int where owner = me;
    elsif o->>'cur' = 'keys' then
        perform public.rb_pay(me, 0, -(o->>'price')::int, 'rr_shop', 'royal');
    elsif o->>'cur' = 'coins' then
        perform public.rb_pay(me, -(o->>'price')::int, 0, 'rr_shop', 'gold');
    end if;
    update public.rb_rr_player set shop_bought = shop_bought || slot where owner = me;
    if o ? 'cid' then
        update public.rb_rr_card set copies = copies + (o->>'n')::int, fresh = true where owner = me and cid = o->>'cid';
        got := jsonb_build_object('cards', jsonb_build_array(jsonb_build_object('cid', o->>'cid', 'n', (o->>'n')::int)));
    elsif o ? 'chest' then
        got := jsonb_build_object('chest', public.rb_rr_roll(me, o->>'chest', public.rb_rr_arena(r.trophies)));
    else
        update public.rb_rr_player set gold = gold + (o->>'gold')::int where owner = me;
        got := jsonb_build_object('gold', (o->>'gold')::int);
    end if;
    return jsonb_build_object('got', got, 'state', public.rb_rr_state(me));
end $f$;

create or replace function public.rb_rr_set(what text, val integer) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); r public.rb_rr_player%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    r := public.rb_rr_row(me);
    if what = 'skin' then
        if val < 0 or val > public.rb_rr_arena(r.best) then raise exception 'rb_bad_choice'; end if;
        update public.rb_rr_player set skin = val where owner = me;
    else
        raise exception 'rb_bad_choice';
    end if;
    return public.rb_rr_state(me);
end $f$;

-- ------------------------------------------------------------------ people: profiles, history, replays, the top, live
create or replace function public.rb_rr_profile(name text) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); who uuid; r public.rb_rr_player%rowtype; d jsonb; fav text;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select id into who from public.profiles where lower(username) = lower(name);
    if who is null then raise exception 'rb_no_user'; end if;
    select * into r from public.rb_rr_player where owner = who;
    if not found then return jsonb_build_object('name', name, 'none', true); end if;
    d := r.decks -> r.deck_sel;
    select key into fav from jsonb_each_text(r.played) order by value::int desc limit 1;
    return jsonb_build_object('name', (select username from public.profiles where id = who), 'trophies', r.trophies, 'best', r.best,
        'arena', public.rb_rr_arena(r.trophies), 'wins', r.wins, 'losses', r.losses, 'draws', r.draws, 'three', r.three,
        'towers', r.towers, 'king', public.rb_rr_king(r.king_xp), 'placed', r.placed, 'deck', d, 'levels', public.rb_rr_levels(who, d),
        'fav', fav, 'top', (select coalesce(jsonb_agg(k), '[]'::jsonb) from (select key k from jsonb_each_text(r.played)
                                order by value::int desc limit 5) z),
        'cards', (select count(*) from public.rb_rr_card where owner = who),
        'live', (select id from public.rb_rr_match where (p1 = who or p2 = who) and state in ('open', 'live')
                   and live_at > now() - interval '30 seconds' order by started_at desc limit 1),
        'friend', public.rb_is_friend(me, who), 'me', who = me);
end $f$;

create or replace function public.rb_rr_history(name text) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); who uuid;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    if name is null or name = '' then who := me; else select id into who from public.profiles where lower(username) = lower(name); end if;
    if who is null then raise exception 'rb_no_user'; end if;
    return (select coalesce(jsonb_agg(x order by (x->>'at') desc), '[]'::jsonb) from (
        select jsonb_build_object('id', m.id, 'kind', m.kind, 'at', m.started_at,
            'me', case when m.p1 = who then 1 else 2 end,
            'opp', case when m.p2 is null then coalesce(m.bot->>'name', 'Bot') else
                        (select username from public.profiles where id = case when m.p1 = who then m.p2 else m.p1 end) end,
            'bot', m.p2 is null,
            'won', case when m.winner = 2 then null when (m.winner = 0) = (m.p1 = who) then true else false end,
            'c_me', case when m.p1 = who then m.c1 else m.c2 end, 'c_op', case when m.p1 = who then m.c2 else m.c1 end,
            'delta', case when m.p1 = who then m.d1 else m.d2 end,
            't_me', case when m.p1 = who then m.t1 else m.t2 end, 't_op', case when m.p1 = who then m.t2 else m.t1 end,
            'deck_me', case when m.p1 = who then m.deck1 else m.deck2 end,
            'deck_op', case when m.p1 = who then coalesce(m.deck2, m.bot->'deck') else m.deck1 end,
            'replay', m.log is not null) x
          from public.rb_rr_match m where (m.p1 = who or m.p2 = who) and m.state = 'done'
         order by m.started_at desc limit 30) q);
end $f$;

create or replace function public.rb_rr_replay(mid uuid) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); g public.rb_rr_match%rowtype;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_replay', 30);
    select * into g from public.rb_rr_match where id = mid;
    if not found then raise exception 'rb_bad_choice'; end if;
    return jsonb_build_object('id', g.id, 'kind', g.kind, 'seed', g.seed, 'cap', g.cap, 'deck1', g.deck1,
        'deck2', coalesce(g.deck2, g.bot->'deck'), 'lv1', g.lv1, 'lv2', case when g.p2 is null then coalesce(g.bot->'lv', '{}'::jsonb) else g.lv2 end,
        'king1', g.king1, 'king2', g.king2, 'arena', g.arena, 'state', g.state,
        'log', coalesce(g.log, g.live_log), 'tick', g.live_tick, 't1', g.t1, 't2', g.t2,
        'n1', (select username from public.profiles where id = g.p1),
        'n2', case when g.p2 is null then coalesce(g.bot->>'name', 'Bot') else (select username from public.profiles where id = g.p2) end,
        'live', g.state in ('open', 'live') and g.live_at > now() - interval '30 seconds', 'watchers', g.watchers,
        'started', extract(epoch from (now() - g.started_at))::int);
end $f$;

create or replace function public.rb_rr_live_push(mid uuid, lg text, tk integer, bt jsonb) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_live', 30);
    update public.rb_rr_match set live_log = left(lg, 60000), live_tick = tk, live_at = now(),
        bot = case when bt is not null and p2 is null then coalesce(rb_rr_match.bot, '{}'::jsonb) || bt else rb_rr_match.bot end
     where id = mid and (p1 = me or p2 = me) and state in ('open', 'live');
    return jsonb_build_object('watchers', (select watchers from public.rb_rr_match where id = mid));
end $f$;

create or replace function public.rb_rr_watch(mid uuid) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_watch', 60);
    update public.rb_rr_match set watchers = watchers + 1 where id = mid and state in ('open', 'live');
    return public.rb_rr_replay(mid);
end $f$;

create or replace function public.rb_rr_live_list() returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    return (select coalesce(jsonb_agg(x), '[]'::jsonb) from (
        select jsonb_build_object('id', m.id, 'kind', m.kind, 'n1', (select username from public.profiles where id = m.p1),
            'n2', case when m.p2 is null then coalesce(m.bot->>'name', 'Bot') else (select username from public.profiles where id = m.p2) end,
            't1', m.t1, 't2', m.t2, 'arena', m.arena, 'tick', m.live_tick, 'watchers', m.watchers,
            'friend', public.rb_is_friend(me, m.p1) or (m.p2 is not null and public.rb_is_friend(me, m.p2))) x
          from public.rb_rr_match m
         where m.state in ('open', 'live') and m.live_at > now() - interval '30 seconds' and m.kind in ('ranked', 'pvp', 'placement', 'friendly')
         order by greatest(m.t1, m.t2) desc limit 20) q);
end $f$;

create or replace function public.rb_rr_top(scope text) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); a integer;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    a := case when scope ~ '^[0-9]+$' then scope::int else null end;
    return jsonb_build_object('rows', (select coalesce(jsonb_agg(x), '[]'::jsonb) from (
            select jsonb_build_object('name', p.username, 'trophies', r.trophies, 'best', r.best, 'arena', public.rb_rr_arena(r.trophies),
                   'wins', r.wins, 'deck', r.decks -> r.deck_sel, 'me', r.owner = me) x
              from public.rb_rr_player r join public.profiles p on p.id = r.owner
             where r.placed >= 3 and coalesce(p.banned, false) = false
               and (scope <> 'friends' or r.owner = me or public.rb_is_friend(me, r.owner))
               and (a is null or public.rb_rr_arena(r.trophies) = a)
             order by r.trophies desc, r.best desc limit 100) q),
        'my_rank', (select 1 + count(*) from public.rb_rr_player o where o.placed >= 3 and o.trophies > (select trophies from public.rb_rr_player where owner = me)),
        'season', (select coalesce(jsonb_agg(x), '[]'::jsonb) from (
            select jsonb_build_object('name', p.username, 'crowns', r.season_crowns) x from public.rb_rr_player r join public.profiles p on p.id = r.owner
             where r.season = to_char(now() at time zone 'Europe/Paris', 'YYYY-MM') and r.season_crowns > 0
             order by r.season_crowns desc limit 10) q));
end $f$;

-- ------------------------------------------------------------------ playing people: the queue and the result
-- action: 'join' (deck, friendly name optional), 'poll', 'leave'. The search widens with time: +/-150 trophies at first,
-- about 100 more every 3 seconds; after 30 seconds anyone waiting can be matched (the trophy maths keeps it fair).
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

create or replace function public.rb_rr_pvp_info(g public.rb_rr_match, me uuid) returns jsonb language sql stable security definer set search_path to '' as $f$
    select jsonb_build_object('match', g.id, 'kind', g.kind, 'seed', g.seed, 'cap', g.cap, 'side', case when g.p1 = me then 0 else 1 end,
        'deck1', g.deck1, 'deck2', g.deck2, 'lv1', g.lv1, 'lv2', g.lv2, 'king1', g.king1, 'king2', g.king2, 'arena', g.arena,
        't1', g.t1, 't2', g.t2, 'n1', (select username from public.profiles where id = g.p1),
        'n2', (select username from public.profiles where id = g.p2),
        'start_in', greatest(0, 4 - extract(epoch from (now() - g.started_at)))::numeric) $f$;

-- both players report; the trophies move when the two reports agree (or when one side left / never reported)
create or replace function public.rb_rr_pvp_settle(mid uuid, winner_side integer, why text) returns jsonb
language plpgsql security definer set search_path to '' as $f$
declare g public.rb_rr_match%rowtype; a jsonb; b jsonb; x1 integer; x2 integer;
begin
    select * into g from public.rb_rr_match where id = mid for update;
    if not found or g.state not in ('live', 'open') then return jsonb_build_object('done', true); end if;
    x1 := coalesce((g.rep1->>'c1')::int, (g.rep2->>'c1')::int, case when winner_side = 0 then 3 else 0 end);
    x2 := coalesce((g.rep1->>'c2')::int, (g.rep2->>'c2')::int, case when winner_side = 1 then 3 else 0 end);
    if g.kind = 'friendly' then
        update public.rb_rr_match set state = 'done', ended_at = now(), winner = winner_side, c1 = x1, c2 = x2 where id = mid;
        return jsonb_build_object('done', true, 'friendly', true);
    end if;
    a := public.rb_rr_close(mid, 1, case winner_side when 0 then 1 when 1 then 0 else 0.5 end, x1, x2, g.log, g.hash, why);
    update public.rb_rr_match set state = 'live' where id = mid;              -- close() marks p1 only; now p2
    b := public.rb_rr_close(mid, 2, case winner_side when 1 then 1 when 0 then 0 else 0.5 end, x2, x1, null, null, why);
    update public.rb_rr_match set state = 'done', winner = winner_side, c1 = x1, c2 = x2 where id = mid;
    return jsonb_build_object('done', true, 'p1', a, 'p2', b);
end $f$;

create or replace function public.rb_rr_pvp_report(mid uuid, res jsonb) returns jsonb language plpgsql security definer set search_path to '' as $f$
declare me uuid := auth.uid(); g public.rb_rr_match%rowtype; side integer; mine jsonb; other jsonb; w integer; out jsonb;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    perform public.rb_rate(me, 'rr_report', 20);
    select * into g from public.rb_rr_match where id = mid and (p1 = me or p2 = me) for update;
    if not found then raise exception 'rb_bad_choice'; end if;
    side := case when g.p1 = me then 0 else 1 end;
    if g.state = 'done' then
        return jsonb_build_object('done', true, 'delta', case when side = 0 then g.d1 else g.d2 end,
                                  'trophies', (select trophies from public.rb_rr_player where owner = me), 'winner', g.winner);
    end if;
    mine := jsonb_build_object('w', (res->>'winner')::int, 'c1', (res->>'c1')::int, 'c2', (res->>'c2')::int,
                               'hash', res->>'hash', 'ticks', (res->>'ticks')::int);
    if side = 0 then
        update public.rb_rr_match set rep1 = mine, log = coalesce(left(res->>'log', 60000), log), hash = (res->>'hash')::bigint where id = mid;
        other := g.rep2;
    else
        update public.rb_rr_match set rep2 = mine where id = mid;
        other := g.rep1;
    end if;
    if other is not null and other ? 'w' then
        if (other->>'w')::int = (mine->>'w')::int and coalesce(other->>'hash', '') = coalesce(mine->>'hash', '') then
            out := public.rb_rr_pvp_settle(mid, (mine->>'w')::int, 'done');
        else
            update public.rb_rr_match set state = 'void', ended_at = now() where id = mid;      -- they disagree: nobody moves
            return jsonb_build_object('done', true, 'void', true);
        end if;
    elsif (res->>'why') = 'left' or extract(epoch from (now() - g.started_at)) > 420 then
        out := public.rb_rr_pvp_settle(mid, (mine->>'w')::int, coalesce(res->>'why', 'timeout'));
    else
        return jsonb_build_object('waiting', true);
    end if;
    select * into g from public.rb_rr_match where id = mid;
    return jsonb_build_object('done', true, 'delta', case when side = 0 then g.d1 else g.d2 end,
                              'trophies', (select trophies from public.rb_rr_player where owner = me), 'winner', g.winner,
                              'chest', case when side = 0 then out->'p1'->'chest' else out->'p2'->'chest' end);
end $f$;

-- ------------------------------------------------------------------ who may call what
do $$
declare f record;
begin
    for f in select p.oid::regprocedure as sig, p.proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace
              where n.nspname = 'public' and p.proname like 'rb\_rr\_%' loop
        execute format('revoke execute on function %s from public, anon, authenticated', f.sig);
        if f.proname in ('rb_rr_me', 'rb_rr_seen', 'rb_rr_deck_save', 'rb_rr_start', 'rb_rr_finish', 'rb_rr_leave', 'rb_rr_chest_unlock',
                         'rb_rr_chest_open', 'rb_rr_bonus', 'rb_rr_upgrade', 'rb_rr_wild', 'rb_rr_quest_claim', 'rb_rr_road_claim',
                         'rb_rr_season_claim', 'rb_rr_shop', 'rb_rr_shop_buy', 'rb_rr_set', 'rb_rr_profile', 'rb_rr_history',
                         'rb_rr_replay', 'rb_rr_live_push', 'rb_rr_watch', 'rb_rr_live_list', 'rb_rr_top', 'rb_rr_queue',
                         'rb_rr_pvp_report') then
            execute format('grant execute on function %s to authenticated', f.sig);
        end if;
    end loop;
end $$;
