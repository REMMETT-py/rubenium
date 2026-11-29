-- Rubenium 11.4: Block Blast always deals pieces that fit somewhere on the board (a round whose seed has bit 31 set
-- deals this way; the app only plays it that way when the server gives such a seed). Safe to run again.
begin;

-- Karting: the World Champion bot (5000) was refused by the table's old 100..2500 check
do $$ declare c record; begin
    for c in select conname from pg_constraint where conrelid = 'public.rb_kart_rooms'::regclass and contype = 'c' and pg_get_constraintdef(oid) ilike '%bot_elo%' loop
        execute format('alter table public.rb_kart_rooms drop constraint %I', c.conname);
    end loop;
    alter table public.rb_kart_rooms add constraint rb_kart_rooms_bot_elo_check check (bot_elo between 100 and 2500 or bot_elo = 5000);
end $$;
create or replace function public.rb_blocks_replay(n integer, seed bigint, moves text,
                                                   out score integer, out lines integer, out placed integer)
language plpgsql immutable set search_path = '' as $$
declare pieces text[] := array['0', '0,1', '0,5', '0,1,2', '0,5,10', '0,1,5', '0,1,6', '0,5,6', '1,5,6', '0,1,2,3', '0,5,10,15', '0,1,5,6', '0,5,10,11', '0,1,2,5', '0,1,6,11', '2,5,6,7', '1,6,11,10', '0,5,6,7', '0,1,5,10', '0,1,2,7', '0,1,2,6', '1,5,6,7', '0,5,10,6', '1,6,11,5', '1,2,5,6', '0,1,6,7', '0,5,6,11', '1,6,5,10', '0,1,2,3,4', '0,5,10,15,20', '0,5,10,11,12', '0,1,2,5,10', '0,1,2,7,12', '2,7,12,11,10', '0,1,2,5,6,7', '0,1,5,6,10,11', '0,1,2,5,6,7,10,11,12'];
        bag integer[] := '{0,0,1,1,1,2,2,2,3,3,3,4,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36}';
        s bigint := seed; b boolean[]; tray integer[]; i integer; k integer; x integer; y integer; pc integer[];
        c integer; cx integer; cy integer; ok boolean; whole boolean; rows integer[]; cols integer[]; r integer; q integer;
        streak integer := 0; got integer; cnt integer;
        smart boolean := seed >= 2147483648; tries integer; good boolean; pk integer; px integer; py integer; found boolean; pcc integer[];
begin
    if n not between 5 and 16 then raise exception 'rb_bad_choice'; end if;
    b := array_fill(false, array[n * n]); score := 0; lines := 0; placed := 0;
    tray := '{}';
    for i in 1..3 loop s := public.rb_lcg(s); tray := tray || bag[(s % array_length(bag, 1)) + 1]; end loop;
    i := 1;
    while i + 2 <= least(length(coalesce(moves, '')), 6000) loop
        k := position(substr(moves, i, 1) in '012') - 1;
        x := position(lower(substr(moves, i + 1, 1)) in '0123456789abcdef') - 1;
        y := position(lower(substr(moves, i + 2, 1)) in '0123456789abcdef') - 1;
        i := i + 3;
        if k < 0 or x < 0 or y < 0 or tray[k + 1] < 0 then continue; end if;
        pc := string_to_array(pieces[tray[k + 1] + 1], ',')::integer[];
        ok := true;
        foreach c in array pc loop
            cx := x + c % 5; cy := y + c / 5;
            if cx >= n or cy >= n or b[cy * n + cx + 1] then ok := false; exit; end if;
        end loop;
        if not ok then continue; end if;                                     -- a move that does not fit is skipped
        foreach c in array pc loop b[(y + c / 5) * n + x + c % 5 + 1] := true; end loop;
        rows := '{}'; cols := '{}';
        for r in 0..n - 1 loop
            whole := true;
            for q in 0..n - 1 loop if not b[r * n + q + 1] then whole := false; exit; end if; end loop;
            if whole then rows := rows || r; end if;
            whole := true;
            for q in 0..n - 1 loop if not b[q * n + r + 1] then whole := false; exit; end if; end loop;
            if whole then cols := cols || r; end if;
        end loop;
        foreach r in array rows loop for q in 0..n - 1 loop b[r * n + q + 1] := false; end loop; end loop;
        foreach r in array cols loop for q in 0..n - 1 loop b[q * n + r + 1] := false; end loop; end loop;
        cnt := coalesce(array_length(rows, 1), 0) + coalesce(array_length(cols, 1), 0);
        got := array_length(pc, 1);
        if cnt > 0 then
            streak := streak + 1;
            got := got + 10 * cnt * cnt + case when streak > 1 then 20 * (streak - 1) else 0 end;
        else
            streak := 0;
        end if;
        score := score + got; lines := lines + cnt; placed := placed + 1;
        tray[k + 1] := -1;
        if tray[1] < 0 and tray[2] < 0 and tray[3] < 0 then
            tries := 0;
            loop
                tray := '{}';
                for q in 1..3 loop s := public.rb_lcg(s); tray := tray || bag[(s % array_length(bag, 1)) + 1]; end loop;
                tries := tries + 1;
                exit when not smart or tries >= 12;
                good := true;                                         -- 11.4: every piece of the new tray must fit somewhere
                foreach pk in array tray loop
                    pcc := string_to_array(pieces[pk + 1], ',')::integer[];
                    found := false;
                    for py in 0..n - 1 loop
                        for px in 0..n - 1 loop
                            ok := true;
                            foreach c in array pcc loop
                                cx := px + c % 5; cy := py + c / 5;
                                if cx >= n or cy >= n or b[cy * n + cx + 1] then ok := false; exit; end if;
                            end loop;
                            if ok then found := true; exit; end if;
                        end loop;
                        exit when found;
                    end loop;
                    if not found then good := false; exit; end if;
                end loop;
                exit when good;
            end loop;
        end if;
    end loop;
end $$;
revoke all on function public.rb_blocks_replay(integer, bigint, text) from public, anon, authenticated;

create or replace function public.rb_mg_start(game text, mode integer) returns json
language plpgsql security definer set search_path = '' as $$
declare p public.profiles%rowtype; r public.rb_mg%rowtype; sd bigint;
begin
    p := public.rb_lock_me();
    perform public.rb_need_feature('minigames');
    if game not in ('blocks', 'sweeper') or mode not between 0 and 2 then raise exception 'rb_bad_choice'; end if;
    update public.rb_mg set open = false, void = true where owner = p.id and open;      -- one game at a time
    sd := floor(public.rb_rand() * 2147483647)::bigint;
    insert into public.rb_mg (owner, game, mode, seed, state) values (p.id, game, mode,
        case when game = 'blocks' then sd + 2147483648 else 0 end,
        case when game = 'sweeper' then jsonb_build_object('w', (array[9, 12, 16])[mode + 1], 'h', (array[9, 12, 14])[mode + 1],
                                                           'm', (array[10, 24, 40])[mode + 1], 'seed', sd) else '{}'::jsonb end)
        returning * into r;
    return json_build_object('id', r.id, 'game', game, 'mode', mode, 'seed', r.seed,
        'w', r.state -> 'w', 'h', r.state -> 'h', 'm', r.state -> 'm',
        'size', case when game = 'blocks' then (array[8, 10, 7])[mode + 1] end);
end $$;


-- ================================================================ 11.4: forgotten password, the player picks the new one
-- The admin only confirms it is them ("approved"); the player then types the new password on their own PC.
alter table public.rb_resets drop constraint if exists rb_resets_state_check;
alter table public.rb_resets add constraint rb_resets_state_check check (state in ('open', 'approved', 'done', 'refused'));

create or replace function public.rb_admin_reset_ok(rid uuid) returns boolean
language plpgsql security definer set search_path = '' as $$
declare r public.rb_resets%rowtype;
begin
    perform public.rb_need_admin();
    select * into r from public.rb_resets where id = rid for update;
    if not found or r.state <> 'open' then raise exception 'rb_bad_choice'; end if;
    if r.uid is null then raise exception 'rb_no_such_user'; end if;
    update public.rb_resets set state = 'approved', done_at = now(), temp = null where id = r.id;
    update public.rb_resets set state = 'refused', done_at = now() where uid = r.uid and state = 'open' and id <> r.id;
    perform public.rb_log('reset_ok', r.name, null);
    return true;
end $$;
revoke all on function public.rb_admin_reset_ok(uuid) from public, anon;
grant execute on function public.rb_admin_reset_ok(uuid) to authenticated;

create or replace function public.rb_reset_set(rid uuid, pc text, new_password text) returns boolean
language plpgsql security definer set search_path = '' as $$
declare r public.rb_resets%rowtype;
begin
    select * into r from public.rb_resets where id = rid and device = pc and state = 'approved' for update;
    if not found or r.done_at < now() - interval '2 hours' then raise exception 'rb_bad_choice'; end if;
    if new_password is null or length(new_password) < 8 or length(new_password) > 72 then raise exception 'rb_weak_password'; end if;
    update auth.users set encrypted_password = extensions.crypt(new_password, extensions.gen_salt('bf')) where id = r.uid;
    if to_regclass('auth.refresh_tokens') is not null then
        execute 'delete from auth.refresh_tokens where user_id = $1::text' using r.uid;
    end if;
    if to_regclass('auth.sessions') is not null then
        execute 'delete from auth.sessions where user_id = $1' using r.uid;
    end if;
    update public.rb_resets set state = 'done', temp = null, done_at = now() where id = r.id;
    return true;
end $$;
revoke all on function public.rb_reset_set(uuid, text, text) from public;
grant execute on function public.rb_reset_set(uuid, text, text) to anon, authenticated;

-- ================================================================ 11.4: the Hours boards count the original hours (the ones the profile shows)
do $$
declare f text; d text;
begin
    foreach f in array array['public.rb_leaders(text, boolean)', 'public.rb_title_values(text)'] loop
        d := pg_get_functiondef(f::regprocedure);
        if position('w.board_min0' in d) > 0 then
            d := regexp_replace(d, 'greatest\(0,\s*w\.minutes\s*-\s*w\.board_min0\)', 'w.minutes', 'g');
            d := regexp_replace(d, 'w\.minutes\s*-\s*w\.board_min0', 'w.minutes', 'g');
            execute d;
        end if;
    end loop;
end $$;

-- ================================================================ 11.4: the Professional bots no longer always move first
-- Connect 4: Professional starts half the time (Hard still starts). Trifade: the Professional bot starts half the time (Mazelock keeps it).
do $$
declare d text; o text;
begin
    d := pg_get_functiondef('public.rb_c4_start(text, integer, text)'::regprocedure); o := d;
    d := replace(d, 'first_ := level in (''hard'', ''pro'') or (level = ''medium'' and public.rb_rand() < 0.5);',
                    'first_ := level = ''hard'' or (level in (''medium'', ''pro'') and public.rb_rand() < 0.5);');
    if d = o then raise notice 'rb_c4_start: already changed or different'; else execute d; end if;
    d := pg_get_functiondef('public.rb_bg_bot(text, text)'::regprocedure); o := d;
    d := regexp_replace(d, 'elsif kind in \(''maze'', ''tri''\) and level = ''insane'' then\s*first_ := 2;',
                           E'elsif kind = ''maze'' and level = ''insane'' then\n        first_ := 2;\n    elsif kind = ''tri'' and level = ''insane'' then\n        first_ := case when public.rb_rand() < 0.5 then 1 else 2 end;');
    if d = o then raise notice 'rb_bg_bot: already changed or different'; else execute d; end if;
end $$;

commit;
