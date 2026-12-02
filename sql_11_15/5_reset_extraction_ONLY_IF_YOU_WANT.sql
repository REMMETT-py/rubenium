-- R-Extraction reset: every player back to zero (stash emptied, R-Dollars, raids and extractions to 0).
-- This cannot be undone. Run it only if you want the fresh start.
-- New players start with 500 R$ like before (the wallet default), so set that here too.
delete from public.rb_ext_stash;
update public.rb_ext_runs set state = 'dead', ended = now(), result = jsonb_build_object('why', 'reset') where state = 'live';
update public.rb_ext_wallet set dollars = 500, raids = 0, extracts = 0;
