-- 10.0.3 (103): Mazelock's Easy bot no longer loses to a player who just walks straight to the end every time.
begin;
do $$
declare b jsonb; nb jsonb; m integer; t integer; g integer; s integer; runner integer := 0; bot integer := 0;
begin
    for g in 1 .. 24 loop
        b := public.mz_new(); s := 1;
        for t in 1 .. 200 loop
            if s = 1 then                                   -- the farmer: always one step closer, never a wall
                select c into m from unnest(public.mz_steps(b ->> 'h', b ->> 'v', (b -> 'p' ->> 0)::int, (b -> 'p' ->> 1)::int)) c
                 order by public.mz_dist(b ->> 'h', b ->> 'v', c, 0), random() limit 1;
            else
                m := public.mz_bot(b, 2, 'easy');
            end if;
            nb := public.mz_play(b, s, m);
            assert nb is not null, 'a legal move: ' || m || ' by ' || s;
            b := nb;
            if (b -> 'p' ->> 0)::int / 9 = 0 then runner := runner + 1; exit; end if;
            if (b -> 'p' ->> 1)::int / 9 = 8 then bot := bot + 1; exit; end if;
            s := 3 - s;
        end loop;
    end loop;
    assert bot >= 4, 'Easy beats a straight runner now and then (it never did): ' || bot || ' of 24';
    assert runner >= 4, 'and is still beatable: ' || runner || ' of 24';
end $$;
rollback;
