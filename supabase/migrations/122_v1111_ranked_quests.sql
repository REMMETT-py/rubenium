-- 11.11 (3 of 8): ranked quests. The Quests tab no longer has Karting or Hoops quests: each ranked page (Hoops and
-- Karting) has its own Quests button with 1 hourly, 2 daily and 3 weekly quests, picked at random for each player
-- from a pool (a different mix every hour, day and week), with goals and prizes set by their length.
-- Only ranked games count. Safe to run twice.

-- 1. The Quests tab: the bot challenges are only the Arena's now (one each hour, day and week).
do $$
declare src text; fixed text;
begin
    select pg_get_functiondef('public.rb_quest_rows(uuid)'::regprocedure) into src;
    if position('''hb_kart''' in src) = 0 then
        return;                                            -- already done
    end if;
    fixed := regexp_replace(src,
        E'\\(''hb_kart'',[^\\n]*\\n', '', 'g');
    fixed := regexp_replace(fixed, E'[ \\t]*\\(''hb_hoops'',[^\\n]*\\n', '', 'g');
    fixed := regexp_replace(fixed, E'[ \\t]*\\(''db_kart'',[^\\n]*\\n', '', 'g');
    fixed := regexp_replace(fixed, E'[ \\t]*\\(''db_hoops'',[^\\n]*\\n', '', 'g');
    fixed := regexp_replace(fixed, E'[ \\t]*\\(''wb_kart'',[^\\n]*\\n', '', 'g');
    fixed := regexp_replace(fixed, E'[ \\t]*\\(''wb_hoops'',[^\\n]*\\n', '', 'g');
    -- the Arena rows were turn 2 of 3: now every turn
    fixed := replace(fixed, ' where b.turn = (case b.kind', ' where 0 * (case b.kind');
    fixed := replace(fixed, 'end) % 3', 'end) = 0');
    if position('hb_kart' in fixed) > 0 or position('wb_hoops' in fixed) > 0 or position('hb_arena' in fixed) = 0 then
        raise exception 'rb_quest_rows is not the 11.10 version: nothing was changed, send this error to Claude';
    end if;
    execute fixed;
end $$;

-- 2. The pool of ranked quests. kind: hour, day or week. A goal and a prize for each length.
create table if not exists public.rb_rq_pool (
    game text not null check (game in ('kart', 'hoops')),
    quest text not null,
    metric text not null,
    goal_h integer not null, goal_d integer not null, goal_w integer not null,
    primary key (game, quest)
);
alter table public.rb_rq_pool enable row level security;
insert into public.rb_rq_pool (game, quest, metric, goal_h, goal_d, goal_w) values
    ('kart',  'play',    'play',     2,  6,  25),     -- finish ranked races
    ('kart',  'win',     'win',      1,  3,  12),     -- beat both bots
    ('kart',  'podium',  'top2',     1,  4,  15),     -- beat at least the slower bot
    ('kart',  'gain',    'gain',    15, 60, 250),     -- rating gained (the sum of the races you gained in)
    ('kart',  'close',   'close',    1,  3,  10),     -- within 15 % of the World Champion's time
    ('kart',  'streak',  'streak',   2,  3,   5),     -- wins in a row (the best run in the period)
    ('hoops', 'play',    'play',     2,  5,  20),     -- finish ranked matches
    ('hoops', 'win',     'win',      1,  3,  12),
    ('hoops', 'points',  'pts',     15, 50, 200),     -- your own points
    ('hoops', 'threes',  'three',    2,  6,  25),
    ('hoops', 'assists', 'ast',      2,  6,  25),
    ('hoops', 'big_win', 'big',      1,  2,   6)      -- win by 10 or more
on conflict (game, quest) do update set metric = excluded.metric, goal_h = excluded.goal_h,
    goal_d = excluded.goal_d, goal_w = excluded.goal_w;

-- The prizes: coins (times your level, like every free reward), keys, and a case for the weekly ones.
create or replace function public.rb_rq_prize(kind text)
returns jsonb language sql immutable set search_path to ''
as $$ select case kind when 'hour' then jsonb_build_object('coins', 400, 'keys', 0)
                       when 'day' then jsonb_build_object('coins', 1500, 'keys', 1)
                       else jsonb_build_object('coins', 6000, 'keys', 2, 'case', 'premium') end $$;

-- One metric for one player since a time.
create or replace function public.rb_rq_metric(who uuid, game text, metric text, since timestamptz)
returns integer language plpgsql stable security definer set search_path to ''
as $$
declare v integer := 0; run integer := 0; best integer := 0; w record;
begin
    if game = 'kart' then
        if metric = 'play' then
            select count(*) into v from public.rb_kart_ranked where owner = who and state = 'done' and done_at >= since;
        elsif metric = 'win' then
            select count(*) into v from public.rb_kart_ranked where owner = who and state = 'done' and place = 1 and done_at >= since;
        elsif metric = 'top2' then
            select count(*) into v from public.rb_kart_ranked where owner = who and state = 'done' and place <= 2 and done_at >= since;
        elsif metric = 'gain' then
            select coalesce(floor(sum(delta)), 0) into v from public.rb_kart_ranked
             where owner = who and state = 'done' and delta > 0 and done_at >= since;
        elsif metric = 'close' then
            select count(*) into v from public.rb_kart_ranked
             where owner = who and state = 'done' and my_ms is not null and my_ms <= wc_ms * 1.15 and done_at >= since;
        elsif metric = 'streak' then
            for w in select place from public.rb_kart_ranked where owner = who and state in ('done', 'left')
                       and done_at >= since order by done_at loop
                run := case when w.place = 1 then run + 1 else 0 end;
                best := greatest(best, run);
            end loop;
            v := best;
        end if;
    else
        if metric = 'play' then
            select count(*) into v from public.rb_hoops_games where owner = who and ranked and state = 'done' and done_at >= since;
        elsif metric = 'win' then
            select count(*) into v from public.rb_hoops_games where owner = who and ranked and state = 'done' and won and done_at >= since;
        elsif metric = 'big' then
            select count(*) into v from public.rb_hoops_games
             where owner = who and ranked and state = 'done' and won and score_me - score_opp >= 10 and done_at >= since;
        elsif metric in ('pts', 'three', 'ast') then
            select coalesce(sum(least(60, greatest(0, coalesce((coalesce(stats -> 'mine', stats) ->> metric)::int, 0)))), 0) into v
              from public.rb_hoops_games where owner = who and ranked and state = 'done' and done_at >= since;
        end if;
    end if;
    return coalesce(v, 0);
end $$;

-- This period's quests for a player: 1 for the hour, 2 for the day, 3 for the week, picked by a hash of the player,
-- the game and the period (the same all period long, a new mix the next one).
create or replace function public.rb_rq_rows(who uuid, game_ text)
returns table(quest text, kind text, metric text, goal integer, progress integer, period timestamptz, left_s integer)
language sql stable security definer set search_path to ''
as $$
    with k (kind, n) as (values ('hour', 1), ('day', 2), ('week', 3)),
    pick as (
        select q.quest, k.kind, q.metric,
               case k.kind when 'hour' then q.goal_h when 'day' then q.goal_d else q.goal_w end goal,
               date_trunc(k.kind, now()) period,
               row_number() over (partition by k.kind order by md5(who::text || game_ || k.kind ||
                                  date_trunc(k.kind, now())::text || q.quest)) rn, k.n
          from public.rb_rq_pool q cross join k where q.game = game_)
    select p.quest, p.kind, p.metric, p.goal,
           least(p.goal, public.rb_rq_metric(who, game_, p.metric, p.period)),
           p.period, ceil(extract(epoch from (p.period + ('1 ' || p.kind)::interval - now())))::int
      from pick p where p.rn <= p.n
     order by case p.kind when 'hour' then 0 when 'day' then 1 else 2 end, p.quest
$$;

create or replace function public.rb_ranked_quests(game text)
returns jsonb language plpgsql stable security definer set search_path to ''
as $$
declare me uuid := auth.uid();
begin
    if me is null then raise exception 'rb_not_logged_in'; end if;
    if game not in ('kart', 'hoops') then raise exception 'rb_bad_choice'; end if;
    return coalesce((select jsonb_agg(jsonb_build_object('quest', q.quest, 'kind', q.kind, 'metric', q.metric, 'goal', q.goal,
                'progress', q.progress, 'left', q.left_s, 'prize', public.rb_rq_prize(q.kind),
                'claimed', exists (select 1 from public.rb_quest_claims c where c.owner = me
                                     and c.quest = 'rq:' || game || ':' || q.kind || ':' || q.quest and c.period = q.period)))
                     from public.rb_rq_rows(me, game) q), '[]'::jsonb);
end $$;

create or replace function public.rb_ranked_quest_claim(game text, kind text, quest text)
returns jsonb language plpgsql security definer set search_path to ''
as $$
declare p public.profiles%rowtype; q record; prize jsonb; c integer; k integer;
begin
    p := public.rb_lock_me();
    perform public.rb_rate(p.id, 'quest', 30);
    select * into q from public.rb_rq_rows(p.id, game) x where x.quest = rb_ranked_quest_claim.quest and x.kind = rb_ranked_quest_claim.kind;
    if not found then raise exception 'rb_no_quest'; end if;
    if q.progress < q.goal then raise exception 'rb_not_done'; end if;
    begin
        insert into public.rb_quest_claims (owner, quest, period) values (p.id, 'rq:' || game || ':' || q.kind || ':' || q.quest, q.period);
    exception when unique_violation then
        raise exception 'rb_already_claimed';
    end;
    prize := public.rb_rq_prize(q.kind);
    c := public.rb_scaled((prize ->> 'coins')::int, public.rb_tier_mult(p.id));
    k := coalesce((prize ->> 'keys')::int, 0);
    perform public.rb_pay(p.id, c, k, 'quest', 'rq:' || game || ':' || q.kind || ':' || q.quest);
    if prize ->> 'case' is not null then
        perform public.rb_stock_add(p.id, prize ->> 'case', 1);
    end if;
    return jsonb_build_object('paid', c, 'coins', p.coins + c, 'won_keys', k, 'keys', p.keys + k, 'case', prize ->> 'case');
end $$;

revoke all on function public.rb_rq_metric(uuid, text, text, timestamptz) from public, anon, authenticated;
revoke all on function public.rb_rq_rows(uuid, text) from public, anon, authenticated;
grant execute on function public.rb_ranked_quests(text) to authenticated;
grant execute on function public.rb_ranked_quest_claim(text, text, text) to authenticated;
