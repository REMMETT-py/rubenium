# Ranked Karting: the spec (11.10, not released before Monday 2026-11-30 night)

This is the working prompt for the ranked karting mode. Everything here is what the code and the SQL must do.
Where the code and this file disagree, this file is the plan and the code gets fixed.

## Ground rules

- Nothing is released or pushed to `main` until the owner says so (a push to `main` starts the Release build).
- No migration is applied to the live database by Claude. The SQL goes in `sql_to_run_tomorrow/`, numbered in run order.
- Work lives on the local branch `karting-ranked`. Nothing is pushed.
- Nothing that already works may break: Hoops ranked, normal karting rooms, the economy, the old bot levels.

## 1. Bots

- Levels (13): 100 Rookie, 300 Novice, 500 Amateur, 750 Club Racer, 1000 Racer, 1250 Veteran, 1500 Expert,
  1750 Ace, 2000 Elite, 2250 Virtuoso, 2500 Professional, 2750 Grand Prix, 3000 World Champion.
- The World Champion moved from 5000 to 3000. Its skill is unchanged (same `_BOT_TABLE` row values, same `WC_*` constants).
- Bot skill between levels is interpolated from `_BOT_TABLE` (the 300, 750, 1250, 1750, 2250 and 2750 levels need no new rows).
- Reference race times (3 laps, alone on the circuit, measured with `/tmp/kmeasure.py`, stored in `KART_BOT_TIMES`
  and in `rb_kart_bot_ref`). World Champion: track 0 72.54 s, track 1 72.52 s, track 2 89.87 s.
- Anything keyed on "World Champion" is now `>= 3000`: the rainbow car, the slider glow, the settle bonus.
- Old rooms that stored 5000 are converted to 3000 by migration 114.

## 2. Ranks and checkpoints

- Ranks use the same ladder as Hoops (`RANK_FLOORS`): Rookie 1-3 (0 to 499), Challenger 1-3 (500 to 1149),
  Master 1-3 (1150 to 1999), Rubenite (2000 and above, no cap).
- Checkpoints: Challenger 1 (500) and Master 1 (1150). Once you reach a checkpoint you cannot fall below it.
- There is no checkpoint between Master 3 and Rubenite, so a Rubenite can fall back to 1150 (Master 1).
- MMR is a decimal `numeric(12,4)`. The client shows one decimal.
- MMR never goes below 0.

## 3. Matchmaking (1v1v1)

- Each ranked race is you against two bots: a slow one and a fast one.
- Track is random (0, 1 or 2). Laps are always 3. There are no restarts and no second chances.
- Bots are picked from the levels above, from your MMR:
  - slow = the highest level at or below `min(MMR - 150, 2750)`, minimum 100;
  - fast = the lowest level at or above `MMR + 150`, or 3000 if there is none.
  - Below 150 MMR (placements and new players): slow 100, fast 300.
- Expected score uses both bots: `E = (expected(MMR, slow) + expected(MMR, fast)) / 2`, with `expected(r, o) = 1 / (1 + 10^((o - r) / 400))`.

## 4. The race score

Result: 1st (ahead of both bots), 2nd (between them), 3rd (behind both). Placement is computed on the server from the times.

```
S      = (3 - place) / 2                       1st 1.0, 2nd 0.5, 3rd 0.0
K      = 48 (placement games 72) * tier_k      tier_k: Rookie 1.15, Challenger 1.00, Master 0.92, Rubenite 0.85
delta  = K * (S - E)
tilt   = 2nd only: +6 when you are at the faster bot's time, -6 at the slower one's (linear between)
time   = 30 * clamp((band - dev) / band, -1, 1)
         dev  = (your time - WC time on this track) / WC time
         band = 0.20 + 0.25 * (1 - min(1, MMR / 2000))     (wide for low ranks, 20 % at Rubenite 2000)
         if time < 0: time *= share, share = 0.15 (1st), 0.25 (2nd), 1.0 (3rd)
DNF    = no finish or you left: time = -30
streak = if delta > 0 and streak before > 0: delta *= 1 + min(0.20, 0.04 * streak)
         if delta < 0 and streak before < 0: delta *= 1 + min(0.20, 0.04 * -streak)
leave  = if delta < 0 and you left: delta *= 1.25
cap    = the race delta is clamped to +-90
```

Then: `new MMR = max(0, MMR + delta, checkpoint floor)`. The checkpoint is the highest of 500 and 1150 you have reached.

What it does (equal ratings, 1000 MMR):
- Win at World Champion pace: about +54. Win at the 1000 bot's pace: about +22 (the default win is about +24).
- 2nd: about +1 when you are near the faster bot, about -8 when you are near the slower one.
- 3rd at World Champion pace: about +6, so a close time still gains on a loss.
- 3rd at the 1000 bot's pace: about -40. Far off the World Champion: a big loss.
- Left the race: about -67.
- Rubenite (2000): the band is 20 %, so the time matters more, and beating harder bots is worth less because E is higher.

Reference numbers: `/tmp/kelo/kelo.py` (run it to see the table). The SQL function `rb_kart_ranked_delta` must return the same
numbers for the same inputs (checked in the SQL test file, `sql_to_run_tomorrow/tests/`).

## 5. Placement games

- Three placement games, like Hoops. Shown as "Placement games n/3" and "UNRANKED" until done.
- A placement game uses K = 72 and starts from MMR 0 against the Rookie and Novice bots.
- After the third game the player is placed; the rank shown is the MMR they reached.

## 6. Leaving and validation

- Leaving a ranked race is an instant loss with the DNF time factor and the 1.25 leave multiplier. The race never restarts.
- A ranked game is one at a time per player. An open game that is older than 12 minutes counts as a loss (expired).
- The finish call is idempotent (`req` key through `rb_done` and `rb_remember`).
- The server checks:
  - the game is open and belongs to the caller;
  - the player's lap times add up to the race time (within 2 ms), there are exactly 3 laps, and each lap is 10 s to 120 s;
  - the race time is at least 85 % of the World Champion time on that track, and the player could not have finished before
    the game started (elapsed time since the start call, minus 1 s, must cover the race time);
  - each bot time is between 85 % and 140 % of its reference time (a glitch or edited bot time is rejected);
  - rate limit on start and finish.
- Honest limit: the client still runs the race, so the server can check that times are plausible, not that the race
  was really driven. A full server-side race is future work.

## 7. Data model (new tables and functions)

Tables (migration 115):
- `rb_kart_rank(player, mmr numeric(12,4), best, checkpoint, wins, losses, streak, placements 0..3, games, updated_at)`.
- `rb_kart_ranked(id, owner, track, laps, slow_elo, fast_elo, placement, wc_ms, state open/done/left/expired,
  my_ms, slow_ms, fast_ms, place, mmr_before, delta, mmr_after, started_at, done_at, req)`.
- `rb_kart_bot_ref(elo, track, secs)`, the reference times (migration 114).

Functions (migration 116):
- `rb_kart_level_ok(e)`, the bot levels allowed.
- `rb_kart_ref_secs(track, elo)`.
- `rb_kart_pick_bots(mmr)` returns the slow and fast levels.
- `rb_kart_ranked_delta(mmr, place, my_ms, slow_ms, fast_ms, slow_elo, fast_elo, wc_secs, placement, streak, leave)` (pure).
- `rb_kart_ranked_start()`, `rb_kart_ranked_finish(gid, my_ms, my_laps, bot_ms, req)`, `rb_kart_ranked_leave(gid, req)`.
- `rb_kart_ranked_info()`, `rb_kart_ranked_top()`, `rb_kart_ranked_history()`.

Changed functions (migration 114 and 117):
- `rb_kart_create` accepts the new levels (checked against `rb_kart_level_ok`).
- `rb_kart_settle` uses 3000 for the World Champion bonus.
- `rb_admin_dev` gets karting keys (below). The karting rating is set by `rb_admin_kart_mmr(numeric)` instead, because
  `rb_admin_dev` takes whole numbers and the rating has decimals (same admin check, same log line).

## 8. Admin (Dev tab)

- Karting MMR (exact, decimal), karting wins, karting losses, karting placements (0 to 3).
- Hoops MMR, wins, losses, placements stay as they are.
- Setting MMR recomputes the checkpoint from the new value.

## 9. Podium (karting and Hoops)

- After a karting race: a podium with bronze, silver and gold stalls. The player's stall is by finish place. Under it: the MMR gain or loss.
- After a Hoops ranked game: the top 3 by match points get the stalls. The player's MMR change is shown under their stall,
  or on one line if they are not in the top 3.
- Ranked races show the MMR change; casual races show nothing new.
- Nothing about the existing results screen may break.

## 10. Reward Badges and the one profile badge

- The Inventory "Levels" tab is renamed "Reward Badges".
- Each player shows exactly ONE badge on their profile: the XP level badge, the karting rank badge, or the Hoops rank badge.
- Stored as `profiles.show_badge` (`xp`, `karting`, `hoops`; default `xp`). Set with `rb_show_badge_set(which)`.
- A rank badge can only be chosen once that rank is placed (3 placement games done).
- Karting rank badges must look clearly different from Hoops rank badges (other shape, other palette, a kart motif).

## 11. Acceptance checks before release

- `python3 Rubenium.py --selftest` prints `SELFTEST OK (0 problems)`.
- `python3 -m pyflakes Rubenium.py | grep -i undefined` prints nothing.
- The SQL test file (`sql_to_run_tomorrow/tests/`) passes on a clean database built from the migrations in order.
- Hoops ranked unchanged (its own tests still pass).
- A normal karting room with a World Champion (3000) bot still starts and settles.
- Owner runs the SQL in order, then tests one placement game and one leave on the release build.
