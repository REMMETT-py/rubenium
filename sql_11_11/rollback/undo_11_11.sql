-- Undo 11.11 on the server (only if something goes badly wrong). Puts back every function exactly as 00_backup.sql
-- copied it, the old bot times, and removes what 11.11 added. Players keep their games, ratings and trophies already
-- claimed; the new trophies, quests, garage setups and live games stop.

do $$
declare b record; ok boolean;
begin
    select exists (select 1 from pg_tables where schemaname = 'public' and tablename = 'rb_backup_1111') into ok;
    if not ok then raise exception 'No backup found (00_backup.sql was not run): nothing was changed'; end if;
    for b in select * from public.rb_backup_1111 where what like 'fn:%' loop
        execute b.body;
    end loop;
    delete from public.rb_kart_bot_ref;
    insert into public.rb_kart_bot_ref (elo, track, secs)
    select (x ->> 'elo')::int, (x ->> 'track')::int, (x ->> 'secs')::numeric
      from jsonb_array_elements((select body::jsonb from public.rb_backup_1111 where what = 'kart_bot_ref')) x;
    delete from public.rb_ach_defs
     where not id in (select jsonb_array_elements_text((select body::jsonb from public.rb_backup_1111 where what = 'ach_ids')))
       and not exists (select 1 from public.rb_ach a where a.id = rb_ach_defs.id);
end $$;

drop function if exists public.rb_ranked_quests(text);
drop function if exists public.rb_ranked_quest_claim(text, text, text);
drop function if exists public.rb_rq_rows(uuid, text);
drop function if exists public.rb_rq_metric(uuid, text, text, timestamptz);
drop function if exists public.rb_rq_prize(text);
drop table if exists public.rb_rq_pool;
drop function if exists public.rb_garage_set(text, jsonb);
drop function if exists public.rb_garage_get();
drop function if exists public.rb_garage_ok(text, jsonb);
drop function if exists public.rb_kart_lock(uuid, boolean);
drop function if exists public.rb_kart_invite(uuid, text);
drop function if exists public.rb_kart_kick(uuid, text);
drop function if exists public.rb_hoops_room_lock(uuid, boolean);
drop function if exists public.rb_hoops_room_invite(uuid, text);
drop function if exists public.rb_live_push(text, uuid, integer, jsonb);
drop function if exists public.rb_live_end();
drop function if exists public.rb_live_get(text, integer);
drop function if exists public.rb_live_list(text);
drop function if exists public.rb_live_clean();
drop table if exists public.rb_live;
drop function if exists public.rb_admin_balance(integer);
-- the new columns are left in place (harmless, and they keep the data): garage, checkpoint, locked, invited, kicked
