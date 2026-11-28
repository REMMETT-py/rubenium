-- Undo 103_v1003_maze_easy.sql: the 10.0 Mazelock bot (Easy wanders).
CREATE OR REPLACE FUNCTION public.mz_bot(b jsonb, s integer, level text)
 RETURNS integer
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
declare h text := b ->> 'h'; v text := b ->> 'v'; p1 integer := (b -> 'p' ->> 0)::int; p2 integer := (b -> 'p' ->> 1)::int;
        w1 integer := (b -> 'w' ->> 0)::int; w2 integer := (b -> 'w' ->> 1)::int;
        me integer := case when s = 1 then p1 else p2 end; op integer := case when s = 1 then p2 else p1 end;
        goal integer := case when s = 1 then 0 else 8 end; depth integer; slip numeric; deadline timestamptz;
        m integer; sc integer; nh text; nv text; n1 integer; n2 integer; nw1 integer; nw2 integer; a integer;
        scored integer[] := '{}'; moves integer[] := '{}'; best integer; i integer; k integer; path integer[];
        cands integer[]; d integer; alpha integer; best_m integer; pick integer;
begin
    path := public.mz_path(h, v, me, goal);
    if level = 'easy' then                                         -- wanders: mostly along its path, walls at random
        if (case when s = 1 then w1 else w2 end) > 0 and public.rb_rand() < 0.3 then
            for i in 1..12 loop
                m := case when public.rb_rand() < 0.5 then 100 else 200 end + floor(public.rb_rand() * 64)::int;
                if public.mz_play(b, s, m) is not null then return m; end if;
            end loop;
        end if;
        cands := public.mz_steps(h, v, me, op);
        if public.rb_rand() < 0.45 or cardinality(path) = 0 then
            return cands[1 + floor(public.rb_rand() * cardinality(cands))::int];
        end if;
        if path[1] = any(cands) then return path[1]; end if;
        return cands[1 + floor(public.rb_rand() * cardinality(cands))::int];
    end if;
    depth := case level when 'medium' then 1 when 'hard' then 1 else 4 end;          -- 9.4: Hard looks one move ahead
    slip := case level when 'medium' then 0.3 when 'hard' then 0.12 else 0 end;      -- 9.4: more slips
    deadline := clock_timestamp() + make_interval(secs => case level when 'insane' then 2.6 else 1.5 end);
    -- 9.4: Medium sometimes just walks its path without thinking
    if level = 'medium' and cardinality(path) > 0 and public.rb_rand() < 0.25 and path[1] = any(public.mz_steps(h, v, me, op)) then
        return path[1];
    end if;
    -- a sure race: just run
    if (case when s = 1 then w2 else w1 end) = 0 and cardinality(path) > 0
       and public.mz_dist(h, v, me, goal) <= public.mz_dist(h, v, op, 8 - goal) then
        if path[1] = any(public.mz_steps(h, v, me, op)) then return path[1]; end if;
    end if;
    cands := public.mz_candidates(h, v, p1, p2, w1, w2, s, case level when 'medium' then 3 when 'hard' then 5 else 7 end);
    -- Professional deepens until its time is up and keeps the last search it finished; the others look depth ahead
    for d in (case when level = 'insane' then 1 else depth end)..depth loop
        scored := '{}'; moves := '{}'; alpha := -100000;
        foreach m in array cands loop
            nh := h; nv := v; n1 := p1; n2 := p2; nw1 := w1; nw2 := w2;
            if m < 100 then
                if s = 1 then n1 := m; else n2 := m; end if;
            else
                a := m % 100;
                if m < 200 then nh := overlay(h placing s::text from a + 1 for 1); else nv := overlay(v placing s::text from a + 1 for 1); end if;
                if public.mz_dist(nh, nv, p1, 0) >= 999 or public.mz_dist(nh, nv, p2, 8) >= 999 then continue; end if;
                if s = 1 then nw1 := w1 - 1; else nw2 := w2 - 1; end if;
            end if;
            if (s = 1 and n1 / 9 = 0) or (s = 2 and n2 / 9 = 8) then return m; end if;       -- home: win now
            sc := -public.mz_search(nh, nv, n1, n2, nw1, nw2, 3 - s, d - 1, -100000,
                                    case when slip > 0 then 100000 else -alpha + 1 end, deadline);
            if sc > alpha then alpha := sc; end if;
            scored := scored || sc; moves := moves || m;
        end loop;
        exit when cardinality(moves) = 0;
        exit when d > 1 and clock_timestamp() > deadline;          -- cut short: keep the last full search
        best := -100001; best_m := null;
        for i in 1..cardinality(moves) loop                         -- ties: a step beats a wall, so it never stalls
            if scored[i] > best or (scored[i] = best and moves[i] < 100 and coalesce(best_m, 999) >= 100) then
                best := scored[i]; best_m := moves[i];
            end if;
        end loop;
        pick := best_m;
        k := array_position(cands, best_m);                         -- the next depth looks at the best move first
        if k is not null and k > 1 then cands := best_m || (cands[1:k - 1] || cands[k + 1:]); end if;
        exit when clock_timestamp() > deadline or abs(best) >= 5000;
    end loop;
    m := coalesce(pick, path[1]);
    -- Medium and Hard slip now and then: the second best move (never one that loses on the spot)
    if slip > 0 and public.rb_rand() < slip and cardinality(moves) > 1 then
        k := null; sc := -100001;
        for i in 1..cardinality(moves) loop
            if moves[i] <> m and scored[i] > sc and scored[i] > -5000 then sc := scored[i]; k := moves[i]; end if;
        end loop;
        if k is not null then m := k; end if;
    end if;
    return m;
end $function$

;
