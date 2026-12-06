-- 15.2.8: friendly battle invites. Who is waiting for me right now (their queue row points at me), and saying no.
create or replace function public.rb_rr_invites() returns jsonb
language plpgsql security definer set search_path = '' as $function$
declare me uuid := auth.uid();
begin
    if me is null then return '[]'::jsonb; end if;
    return coalesce((select jsonb_agg(jsonb_build_object('name', p.username, 'trophies', q.trophies,
                                                        'age', extract(epoch from (now() - q.since))::int) order by q.since)
                       from public.rb_rr_queue q join public.profiles p on p.id = q.owner
                      where q.friendly = me and q.match is null and q.seen_at > now() - interval '6 seconds'), '[]'::jsonb);
end $function$;

create or replace function public.rb_rr_invite_decline(name text) returns jsonb
language plpgsql security definer set search_path = '' as $function$
declare me uuid := auth.uid(); fid uuid;
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    select id into fid from public.profiles where lower(username) = lower(name);
    delete from public.rb_rr_queue where owner = fid and friendly = me and match is null;
    return jsonb_build_object('ok', true);
end $function$;

revoke all on function public.rb_rr_invites() from public, anon;
revoke all on function public.rb_rr_invite_decline(text) from public, anon;
grant execute on function public.rb_rr_invites() to authenticated;
grant execute on function public.rb_rr_invite_decline(text) to authenticated;
