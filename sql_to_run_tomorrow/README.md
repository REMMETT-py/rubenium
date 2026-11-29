# Ranked karting (11.10): the SQL, in run order

Run these five files **in order** in the Supabase SQL editor (project `nrdcdjeahvvtkswkvacz`), one at a time:

1. `01_karting_bots.sql`: the new bot levels, the World Champion at 3000 (old 5000 rooms move to 3000), the reference race times.
2. `02_karting_ranked_tables.sql`: the ranked tables (`rb_kart_rank`, `rb_kart_ranked`, `rb_kart_bot_ref`).
3. `03_karting_ranked_functions.sql`: the ranked race functions and the rating rules (start, finish, leave, info, top, history).
4. `04_admin_karting.sql`: the Dev tab keys for karting (rating, placements, wins, losses), including the decimal rating.
5. `05_profile_badge.sql`: the one badge a profile shows (XP level, karting rank or Hoops rank).

Every file is safe to run again. If one stops with an error, send the error text back and do not run the next file.

## Before you run them

- Nothing in this folder has been run on the live database. Claude tested it on a local PostgreSQL copy with stub functions.
- `05_profile_badge.sql` changes `rb_profile`. It first checks that the live function is the 11.9 version. If it is not, it stops with the message "rb_profile is not the 11.9 version" and changes nothing.
- The `tests/` folder is for the local copy only. Do not run it on the live database.

## Undo

`rollback/undo_karting_ranked.sql` puts the 11.9 versions back and removes the new tables and functions. It does not restore 5000-rated rooms, which are already 3000. Close open karting rooms and ranked games before you run it.
