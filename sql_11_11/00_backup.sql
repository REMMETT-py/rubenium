-- 11.11 (run first): keeps a copy of everything the 11.11 files change, so rollback/undo_11_11.sql can put it back
-- exactly as it was. Run it once, before 01. Running it again does nothing (the first copy is kept).

create table if not exists public.rb_backup_1111 (
    what text primary key,
    body text not null,
    at timestamptz not null default now()
);
alter table public.rb_backup_1111 enable row level security;

insert into public.rb_backup_1111 (what, body)
select 'fn:' || p.oid::regprocedure::text, pg_get_functiondef(p.oid)
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public'
   and p.proname in ('rb_hoops_rank_apply', 'rb_hoops_place_apply', 'rb_hoops_ranked_info', 'rb_admin_dev',
                     'rb_quest_rows', 'rb_kart_join', 'rb_kart_json', 'rb_kart_lobbies', 'rb_hoops_room_join',
                     'rb_hoops_room_json', 'rb_hoops_rooms', 'rb_ach_stats', 'rb_kart_ranked_top', 'rb_hoops_ranked_top')
on conflict (what) do nothing;

insert into public.rb_backup_1111 (what, body)
select 'kart_bot_ref', coalesce(jsonb_agg(jsonb_build_object('elo', elo, 'track', track, 'secs', secs))::text, '[]')
  from public.rb_kart_bot_ref
on conflict (what) do nothing;

insert into public.rb_backup_1111 (what, body)
select 'ach_ids', coalesce(jsonb_agg(id)::text, '[]') from public.rb_ach_defs
on conflict (what) do nothing;
