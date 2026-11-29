-- thresholds and rating rules only; the reset of the ratings is not undone
create or replace function public.rb_hoops_rank_index(m integer) returns integer
language sql immutable set search_path to '' as $$
    select case when m >= 2500 then 9 when m >= 2250 then 8 when m >= 2000 then 7 when m >= 1700 then 6
                when m >= 1400 then 5 when m >= 1100 then 4 when m >= 800 then 3 when m >= 500 then 2
                when m >= 250 then 1 else 0 end $$;
