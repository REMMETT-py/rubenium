-- 15.4.1: a clickable player list (no more typing names) and the bug report box.
begin;

create or replace function public.rb_player_list() returns jsonb
language plpgsql stable security definer set search_path to '' as $$
begin
    if auth.uid() is null then raise exception 'rb_not_logged_in'; end if;
    return coalesce((select jsonb_agg(jsonb_build_object('name', z.username, 'level', z.lv, 'bot', z.bot, 'online', z.on_now,
                                                         'friend', public.rb_is_friend(auth.uid(), z.id))
                                      order by z.on_now desc, z.xp desc, z.username)
                       from (select p.id, p.username, p.bot, p.xp, public.rb_level_of(p.xp) lv, public.rb_online(p) on_now
                               from public.profiles p where not p.banned and p.id <> auth.uid()
                              order by public.rb_online(p) desc, p.xp desc limit 80) z), '[]'::jsonb);
end $$;

create table if not exists public.bug_reports (
    id bigserial primary key,
    owner uuid not null,
    name text not null,
    body text not null,
    pinned boolean not null default false,
    created_at timestamptz not null default now()
);
alter table public.bug_reports enable row level security;

create or replace function public.rb_bug_report(msg text) returns jsonb
language plpgsql security definer set search_path to '' as $$
declare m text := btrim(left(coalesce(msg, ''), 500)); u text;
begin
    if auth.uid() is null then raise exception 'rb_not_logged_in'; end if;
    if length(m) < 5 then raise exception 'rb_too_short'; end if;
    if exists (select 1 from public.bug_reports where owner = auth.uid() and created_at > now() - interval '10 minutes') then
        raise exception 'rb_cooldown';
    end if;
    if (select count(*) from public.bug_reports where owner = auth.uid() and created_at > now() - interval '1 day') >= 6 then
        raise exception 'rb_cooldown';
    end if;
    select username into u from public.profiles where id = auth.uid();
    insert into public.bug_reports(owner, name, body) values (auth.uid(), coalesce(u, '?'), m);
    return jsonb_build_object('ok', true);
end $$;

create or replace function public.rb_bug_list() returns jsonb
language plpgsql stable security definer set search_path to '' as $$
begin
    perform public.rb_need_admin();
    return coalesce((select jsonb_agg(jsonb_build_object('id', id, 'name', name, 'body', body, 'pinned', pinned, 'at', created_at)
                                      order by pinned desc, created_at desc)
                       from (select * from public.bug_reports order by pinned desc, created_at desc limit 100) b), '[]'::jsonb);
end $$;

create or replace function public.rb_bug_set(bug_id bigint, act text) returns jsonb
language plpgsql security definer set search_path to '' as $$
begin
    perform public.rb_need_admin();
    if act = 'delete' then delete from public.bug_reports where id = bug_id;
    elsif act = 'pin' then update public.bug_reports set pinned = true where id = bug_id;
    elsif act = 'unpin' then update public.bug_reports set pinned = false where id = bug_id;
    else raise exception 'rb_bad_action'; end if;
    return jsonb_build_object('ok', true);
end $$;

revoke all on function public.rb_player_list(), public.rb_bug_report(text), public.rb_bug_list(), public.rb_bug_set(bigint, text) from public, anon;
grant execute on function public.rb_player_list(), public.rb_bug_report(text), public.rb_bug_list(), public.rb_bug_set(bigint, text) to authenticated;

commit;
