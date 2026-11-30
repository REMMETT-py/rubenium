-- 11.15.2: the Admin > Ranks tab (edit any player's or bot's rating, wins, losses, placements, shield). Safe to run again.
alter table public.rb_hoops_rank add column if not exists shield integer not null default 0;
alter table public.rb_kart_rank add column if not exists shield integer not null default 0;

create or replace function public.rb_admin_rank_list(game text, search text default '')
returns jsonb language plpgsql stable security definer set search_path to ''
as $$
begin
    perform public.rb_need_admin();
    if game = 'kart' then
        return coalesce((select jsonb_agg(x order by x.mmr desc) from (
            select p.username as name, coalesce(p.bot, false) as bot, coalesce(r.mmr, 0) as mmr, coalesce(r.wins, 0) as wins,
                   coalesce(r.losses, 0) as losses, coalesce(r.placements, 0) as placements, coalesce(r.shield, 0) as shield
              from public.profiles p left join public.rb_kart_rank r on r.player = p.id
             where (coalesce(search, '') = '' and r.player is not null)
                or (coalesce(search, '') <> '' and p.username ilike '%' || search || '%')
             order by coalesce(r.mmr, 0) desc limit 100) x), '[]'::jsonb);
    end if;
    return coalesce((select jsonb_agg(x order by x.mmr desc) from (
        select p.username as name, coalesce(p.bot, false) as bot, coalesce(r.mmr, 0) as mmr, coalesce(r.wins, 0) as wins,
               coalesce(r.losses, 0) as losses, coalesce(r.placements, 0) as placements, coalesce(r.shield, 0) as shield
          from public.profiles p left join public.rb_hoops_rank r on r.player = p.id
         where (coalesce(search, '') = '' and r.player is not null)
            or (coalesce(search, '') <> '' and p.username ilike '%' || search || '%')
         order by coalesce(r.mmr, 0) desc limit 100) x), '[]'::jsonb);
end $$;

create or replace function public.rb_admin_set_rank(name text, game text, mmr numeric, wins integer, losses integer,
                                                    placements integer, shield integer)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare who uuid; m numeric := greatest(0, least(coalesce(mmr, 0), 10000));
begin
    perform public.rb_need_admin();
    select id into who from public.profiles where lower(username) = lower(name);
    if who is null then raise exception 'rb_no_user'; end if;
    if game = 'kart' then
        insert into public.rb_kart_rank (player) values (who) on conflict do nothing;
        update public.rb_kart_rank set mmr = round(m, 4), best = greatest(best, round(m, 4)),
               wins = greatest(0, coalesce(rb_admin_set_rank.wins, 0)), losses = greatest(0, coalesce(rb_admin_set_rank.losses, 0)),
               placements = greatest(0, least(3, coalesce(rb_admin_set_rank.placements, 3))),
               shield = greatest(0, least(2, coalesce(rb_admin_set_rank.shield, 0))),
               checkpoint = case when m >= 1150 then 1150 when m >= 500 then 500 else 0 end, updated_at = now()
         where player = who;
    elsif game = 'hoops' then
        insert into public.rb_hoops_rank (player) values (who) on conflict do nothing;
        update public.rb_hoops_rank set mmr = round(m)::int, best = greatest(best, round(m)::int),
               wins = greatest(0, coalesce(rb_admin_set_rank.wins, 0)), losses = greatest(0, coalesce(rb_admin_set_rank.losses, 0)),
               placements = greatest(0, least(3, coalesce(rb_admin_set_rank.placements, 3))),
               shield = greatest(0, least(2, coalesce(rb_admin_set_rank.shield, 0))),
               checkpoint = case when m >= 1150 then 1150 else 0 end, updated_at = now()
         where player = who;
    else
        raise exception 'rb_bad_choice';
    end if;
    return jsonb_build_object('ok', true);
end $$;

grant execute on function public.rb_admin_rank_list(text, text) to authenticated;
grant execute on function public.rb_admin_set_rank(text, text, numeric, integer, integer, integer, integer) to authenticated;
