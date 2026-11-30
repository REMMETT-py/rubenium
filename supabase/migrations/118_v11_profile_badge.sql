-- 118 · Reward Badges: the one badge a player shows on their profile (run 5th, after 116). Safe to re-run.
-- 'xp' is the XP level badge (the old level_badge choice), 'karting' the karting rank, 'hoops' the Hoops rank.
-- A rank can only be shown once it is placed (3 placement games played).

alter table public.profiles add column if not exists show_badge text not null default 'xp';
alter table public.profiles drop constraint if exists profiles_show_badge_check;
alter table public.profiles add constraint profiles_show_badge_check check (show_badge in ('xp', 'karting', 'hoops'));

create or replace function public.rb_show_badge_set(which text)
returns json
language plpgsql
security definer
set search_path to ''
as $$
declare p public.profiles%rowtype; placed boolean := false;
begin
    p := public.rb_lock_me();
    if which is null or which not in ('xp', 'karting', 'hoops') then raise exception 'rb_bad_choice'; end if;
    if which = 'karting' then
        select coalesce((select k.placements >= 3 from public.rb_kart_rank k where k.player = p.id), false) into placed;
    elsif which = 'hoops' then
        select coalesce((select h.placements >= 3 from public.rb_hoops_rank h where h.player = p.id), false) into placed;
    else
        placed := true;
    end if;
    if not placed then raise exception 'rb_unranked'; end if;
    update public.profiles set show_badge = which where id = p.id returning * into p;
    return (public.rb_xp_json(p)::jsonb || jsonb_build_object('show', p.show_badge))::json;
end $$;

-- What a profile shows: {"kind": "xp"} or {"kind": "karting" | "hoops", "mmr": ...} (a rank only once it is placed).
create or replace function public.rb_show_of(p public.profiles)
returns jsonb language sql stable security definer set search_path to ''
as $$
  select case
           when p.show_badge = 'karting' and coalesce(k.placements, 0) >= 3 then jsonb_build_object('kind', 'karting', 'mmr', k.mmr)
           when p.show_badge = 'hoops' and coalesce(h.placements, 0) >= 3 then jsonb_build_object('kind', 'hoops', 'mmr', h.mmr)
           else jsonb_build_object('kind', 'xp')
         end
    from (select 1) one
    left join public.rb_kart_rank k on k.player = p.id
    left join public.rb_hoops_rank h on h.player = p.id
$$;

-- Your own choice, for the Reward Badges tab.
create or replace function public.rb_show_badge_get()
returns jsonb language sql stable security definer set search_path to ''
as $$ select public.rb_show_of(p) || jsonb_build_object('choice', p.show_badge) from public.profiles p where p.id = auth.uid() $$;

-- rb_profile also returns 'show' (the same function, one key added after 'level'). Safe to re-run.
do $$
declare src text;
begin
    select pg_get_functiondef('public.rb_profile(text)'::regprocedure) into src;
    if position('''show'', public.rb_show_of(p)' in src) > 0 then
        return;
    end if;
    if position('''level'', public.rb_xp_json(p),' in src) = 0 then
        raise exception 'rb_profile is not the 11.9 version: nothing was changed, send this error to Claude';
    end if;
    execute replace(src, '''level'', public.rb_xp_json(p),', '''level'', public.rb_xp_json(p), ''show'', public.rb_show_of(p),');
end $$;
