#!/bin/sh
# LOCAL TEST ONLY: builds a throwaway database from the stubs and the 5 files, runs the tests, re-runs the files,
# then runs the undo script and the 5 files again. Needs a local PostgreSQL (PGHOST/PGPORT/PGUSER set).
set -e
D=$(cd "$(dirname "$0")/.." && pwd)
psql -q -d postgres -c "drop database if exists rbtest" -c "create database rbtest" >/dev/null 2>&1
run() { psql -q -v ON_ERROR_STOP=1 -d rbtest -f "$1" > /tmp/rb_run.log 2>&1 || { echo "FAIL $1"; grep -m5 "ERROR\|FAILED" /tmp/rb_run.log; exit 1; }; echo "ok   $(basename "$1")  ($(grep -c 'ok:' /tmp/rb_run.log) checks)"; }
run "$D/tests/00_stubs.sql"
for f in 01_karting_bots 02_karting_ranked_tables 03_karting_ranked_functions 04_admin_karting 05_profile_badge; do run "$D/$f.sql"; done
run "$D/tests/05_helpers.sql"
run "$D/tests/10_parity.sql"
run "$D/tests/20_flow.sql"
echo "-- run the 5 files again (safe to re-run)"
for f in 01_karting_bots 02_karting_ranked_tables 03_karting_ranked_functions 04_admin_karting 05_profile_badge; do run "$D/$f.sql"; done
echo "-- undo, then the 5 files once more"
psql -q -d rbtest -c "update public.rb_kart_rooms set bot_elo = 2500" >/dev/null
run "$D/rollback/undo_karting_ranked.sql"
for f in 01_karting_bots 02_karting_ranked_tables 03_karting_ranked_functions 04_admin_karting 05_profile_badge; do run "$D/$f.sql"; done
echo "ALL OK"
