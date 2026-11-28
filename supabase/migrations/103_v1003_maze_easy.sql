-- 10.0.3 (103): Mazelock's Easy bot races and blocks instead of wandering. Walking straight to the end beat the old one
-- every time (200 of 200 in a simulation), which made it a coin farm; now a straight runner wins about half the time.
-- Medium, Hard and Professional are unchanged. Undo: 103_down.sql.

create or replace function public.mz_bot(b jsonb, s integer, level text) returns integer
    language plpgsql
    set search_path to ''
as $function$
declare h text := b ->> 'h'; v text := b ->> 'v'; p1 integer := (b -> 'p' ->> 0)::int; p2 integer := (b -> 'p' ->> 1)::int;
        w1 integer := (b -> 'w' ->> 0)::int; w2 integer := (b -> 'w' ->> 1)::int;
        me integer := case when s = 1 then p1 else p2 end; op integer := case when s = 1 then p2 else p1 end;
        goal integer := case when s = 1 then 0 else 8 end; depth integer; slip numeric; deadline timestamptz;
        m integer; sc integer; nh text; nv text; n1 integer; n2 integer; nw1 integer; nw2 integer; a integer;
        scored integer[] := '{}'; moves integer[] := '{}'; best integer; i integer; k integer; path integer[];
        cands integer[]; d integer; alpha integer; best_m integer; pick integer;
begin
    path := public.mz_path(h, v, me, goal);
    -- 10.0.3: Easy used to wander and drop walls anywhere, so walking straight to the end beat it every single time (a
    -- coin farm). Now it plays like a careless Medium: it races along its path and blocks a runner who is ahead, but
    -- often just walks without looking and slips more.
    depth := case level when 'easy' then 1 when 'medium' then 1 when 'hard' then 1 else 4 end;    -- 9.4: Hard looks one move ahead
    slip := case level when 'easy' then 0.45 when 'medium' then 0.3 when 'hard' then 0.12 else 0 end;
    deadline := clock_timestamp() + make_interval(secs => case level when 'insane' then 2.6 else 1.5 end);
    -- 9.4: Medium sometimes just walks its path without thinking (Easy more often)
    if level in ('easy', 'medium') and cardinality(path) > 0
       and public.rb_rand() < (case level when 'easy' then 0.3 else 0.25 end) and path[1] = any(public.mz_steps(h, v, me, op)) then
        return path[1];
    end if;
    -- a sure race: just run
    if (case when s = 1 then w2 else w1 end) = 0 and cardinality(path) > 0
       and public.mz_dist(h, v, me, goal) <= public.mz_dist(h, v, op, 8 - goal) then
        if path[1] = any(public.mz_steps(h, v, me, op)) then return path[1]; end if;
    end if;
    cands := public.mz_candidates(h, v, p1, p2, w1, w2, s, case level when 'easy' then 2 when 'medium' then 3 when 'hard' then 5 else 7 end);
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
    -- Easy, Medium and Hard slip now and then: the second best move (never one that loses on the spot)
    if slip > 0 and public.rb_rand() < slip and cardinality(moves) > 1 then
        k := null; sc := -100001;
        for i in 1..cardinality(moves) loop
            if moves[i] <> m and scored[i] > sc and scored[i] > -5000 then sc := scored[i]; k := moves[i]; end if;
        end loop;
        if k is not null then m := k; end if;
    end if;
    return m;
end $function$;
