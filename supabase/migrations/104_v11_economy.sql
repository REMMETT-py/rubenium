-- Rubenium 11.1: the casino levels start again, count WALLET coins only (not items), are much harder to reach and hold
-- before they are given; a level you earned stays yours. Easy and Medium bots pay less when you farm them.
-- Undo: 104_down.sql (levels are not restored: they were reset).
begin;

alter table public.profiles add column if not exists hold_tier smallint;
alter table public.profiles add column if not exists hold_since timestamptz;

-- levels: wallet coins needed (much higher), a little more boost, hours to hold the coins before the level is given
insert into public.rb_config (key, value) values
    ('tier_at_1', 200000), ('tier_at_2', 1500000), ('tier_at_3', 10000000), ('tier_at_4', 60000000),
    ('tier_x_1', 1.4), ('tier_x_2', 2.0), ('tier_x_3', 3.0), ('tier_x_4', 4.5),
    ('hold_h_1', 2), ('hold_h_2', 6), ('hold_h_3', 12), ('hold_h_4', 24)
on conflict (key) do update set value = excluded.value;

-- everybody starts again
update public.profiles set tier_floor = 0, tier_up_on = null, tier_seen = 0, hold_tier = null, hold_since = null;

create or replace function public.rb_tier_hold_s(t integer) returns integer
language sql stable set search_path to '' as $$
    select (3600 * coalesce(public.rb_cfg('hold_h_' || greatest(1, least(4, t))), 2))::int $$;

create or replace function public.rb_tier(who uuid)
 returns jsonb
 language plpgsql
 stable security definer
 set search_path to ''
as $function$
declare c bigint := coalesce((select coins from public.profiles where id = who), 0);
        reach integer := 0; t integer; i integer; hs timestamptz; ht integer; left_s integer := null; tgt integer;
begin
    for i in 1 .. 4 loop
        if c >= coalesce(public.rb_cfg('tier_at_' || i), 1e18) then reach := i; end if;
    end loop;
    select least(4, greatest(0, coalesce(tier_floor, 0))), hold_since, hold_tier into t, hs, ht
      from public.profiles where id = who;
    t := coalesce(t, 0);
    tgt := t + 1;
    if reach >= tgt and tgt <= 4 then      -- the next level's coins are in the wallet: the hold clock
        left_s := case when ht = tgt and hs is not null
                       then greatest(0, ceil(extract(epoch from (hs + make_interval(secs => public.rb_tier_hold_s(tgt)) - now()))))::int
                       else public.rb_tier_hold_s(tgt) end;
    end if;
    return jsonb_build_object('tier', t, 'name', (array['Poor', 'Average', 'Investor', 'Businessman', 'Casino Legend'])[t + 1],
                              'mult', coalesce(public.rb_cfg('tier_x_' || t), 1), 'wealth', c, 'coins', c, 'items', 0,
                              'at', case when t > 0 then public.rb_cfg('tier_at_' || t) else 0 end,
                              'next', case when t < 4 then public.rb_cfg('tier_at_' || (t + 1)) end,
                              'next_name', case when t < 4 then (array['Poor', 'Average', 'Investor', 'Businessman',
                                                                      'Casino Legend'])[t + 2] end,
                              'top', 4, 'cap_x', coalesce(public.rb_cfg('cap_x_' || t), 1),
                              'reach', reach, 'wait', left_s is not null,
                              'hold_left', left_s, 'hold_total', case when t < 4 then public.rb_tier_hold_s(tgt) end);
end $function$;

-- the clock: started when the wallet reaches the next level, reset if the wallet drops under it, and the level is
-- given when the hold is over. Called whenever the app asks for its level.
create or replace function public.rb_tier_keep(who uuid)
 returns integer
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare c bigint; t integer; hs timestamptz; ht integer; tgt integer;
begin
    select coins, least(4, greatest(0, coalesce(tier_floor, 0))), hold_since, hold_tier into c, t, hs, ht
      from public.profiles where id = who for update;
    if not found then return 0; end if;
    tgt := t + 1;
    if tgt > 4 or c < coalesce(public.rb_cfg('tier_at_' || tgt), 1e18) then
        if hs is not null or ht is not null then
            update public.profiles set hold_tier = null, hold_since = null where id = who;
        end if;
        return t;
    end if;
    if ht is distinct from tgt or hs is null then
        update public.profiles set hold_tier = tgt, hold_since = now() where id = who;
    elsif now() >= hs + make_interval(secs => public.rb_tier_hold_s(tgt)) then
        update public.profiles set tier_floor = tgt, tier_up_on = public.rb_today(), hold_tier = null, hold_since = null
         where id = who;
        t := tgt;
    end if;
    return t;
end $function$;

-- bots: farming the same easy bot pays less and less within the hour (Hard and above always pay in full)
create or replace function public.rb_bg_end(gid uuid, win integer, why text)
 returns void
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare g public.rb_bg%rowtype; pay integer := 0; pot integer; loser uuid; w uuid; n integer; f numeric := 1; base integer;
begin
    select * into g from public.rb_bg where id = gid for update;
    if not found or g.state <> 'live' then return; end if;
    g.winner := win;
    if g.b is null then                                           -- against the bot
        base := public.rb_bg_base(g);
        if g.level in ('easy', 'medium') then
            select count(*) into n from public.rb_rounds r
             where r.owner = g.a and r.game = g.kind and not r.open and r.secret ->> 'level' = g.level
               and r.secret ->> 'outcome' = 'win' and r.at > now() - interval '1 hour';
            f := case g.level when 'easy' then greatest(0.1, 1 - 0.2 * n) else greatest(0.3, 1 - 0.1 * n) end;
            base := round(base * f)::int;
        end if;
        pay := public.rb_skill_pay(g.a, g.kind, base);
        insert into public.rb_rounds (owner, game, bet, secret, open, paid)
            values (g.a, g.kind, 0, jsonb_build_object('level', g.level, 'outcome', case win when 1 then 'win' when 0 then 'draw'
                                                        else 'loss' end, 'bg', g.id), false, pay);
        if win = 1 then perform public.rb_xp_add(g.a, case g.level when 'insane' then 60 when 'hard' then 35 else 15 end,
                                                 'arena', g.id::text); end if;
    else                                                          -- a duel
        w := case win when 1 then g.a when 2 then g.b end;
        if g.bet > 0 then
            if win = 0 then
                perform public.rb_pay(g.a, g.bet, 0, 'arena_back', g.id::text);
                perform public.rb_pay(g.b, g.bet, 0, 'arena_back', g.id::text);
            else
                pot := floor(g.bet * 2 * (1 - coalesce(public.rb_cfg('arena_fee'), 0.05)))::int;
                perform public.rb_pay(w, pot, 0, 'arena_win', g.id::text);
                pay := pot;
            end if;
        end if;
        if w is not null then perform public.rb_xp_add(w, 40, 'arena', g.id::text); end if;
        loser := case win when 1 then g.b when 2 then g.a end;
        perform public.rb_notice(x, 'arena_end', jsonb_build_object('id', g.id, 'kind', g.kind, 'won', x = w, 'draw', win = 0,
                                 'other', (select username from public.profiles where id = case when x = g.a then g.b else g.a end)))
           from unnest(array[g.a, g.b]) x;
    end if;
    update public.rb_bg set state = 'done', winner = win, why = rb_bg_end.why, paid = pay, done_at = now() where id = gid;
end $function$;

commit;
