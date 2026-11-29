# Rubenium 11.0: handoff (Opus part done, the rest for the next session)

Work branch: `v11` (NOT merged into `main`; nothing released yet). Release only when everything below is done
and tested: then bump `BUILD` / `VERSION_NAME = "11.0"`, add `NEWS`, `release_notes.txt`, `release_history.json`,
merge to `main` and push (see README "Publishing an update").

Owner's decisions (asked 29/11/2026):
- One release at the end, named **11.0**.
- Minigame coin cap: **per day**, 5 000 at the lowest casino rank, rising with the casino rank.
- Casino levels: hold timer **grows with level** (about 2 h at the low levels up to 24 h at the top), levels are
  **kept once earned** (never lost when the wallet drops).
- Sandbox: **remove it completely** (it causes the flashing on the main menu). English only, no French.
- Hoops ranked: **you + a bot team-mate vs 2 bots**, against bot teams only (never against players).
- Hoops rank ladder: **Rookie 1-3 → Challenger 1-3 → Master 1-3 → Rubenite** (the old Rubenium League ladder and
  emblems: reuse `AERIAL_FAMILIES` / `aerial_draw_emblem` before deleting the League). Rubenite at 2500 MMR,
  MMR can keep going above it (no extra ranks).
- **No ranked for Karting** (owner changed their mind). Just make the leaderboards and best times all work.

## Done in this session (all on `v11`)

Online / performance
- Karting online: **the real "friend stuck at the start, nobody sees anybody move" bug**: since 9.5 `KartView` had a
  list called `feed` (the points at the top) that hid the method `feed()`, so every remote kart message raised and
  was swallowed. Method renamed `net_feed()`.
- Karting online: remote karts drawn from a buffer between two real positions (Hermite), adaptive delay; two pings
  in flight (~15/s); Rubenium forced to the front with the keyboard when a race starts (`win.force_front`), a
  "Click here to drive" banner when it isn't; `GamePerf.enter(long=True)` during matches (1 ms timers, above-normal
  priority, no EcoQoS throttling, rare GC).
- Hoops online: guest draws the host's states from a buffer (no more choppy jumps), two sends in flight with a
  sequence number `q`, the guest's own player predicted locally (instant response), **no pause online** (Esc's
  "Leave?" took the focus, paused the host and froze both players for good), replays run on match time (the guest's
  replay no longer races at 10x then freezes). Cancelling "Leave?" gives the focus back.
- Hoops drawing: the floor + light pools baked once per size and sheared per frame (about 45 % less time per frame),
  vignette and sky cached, reflections dropped automatically on slow PCs.
- Hoops sound: the background crowd hiss (static) and the noise "roar"/"ooh" bursts are gone; the audio mixer costs
  nothing when silent. The "Engines/Moteurs" slider is gone from the Hoops bar.
- Wave Rush: a hitch is no longer played all at once (max 3 steps caught up), so lag spikes don't kill you; timer a
  hair faster than the screen. (Still TODO: see below.)

Hoops rules
- Walking with the ball without dribbling: the zone used to re-centre on rounding error at its edge (you could walk
  anywhere). Fixed; pushes from bodies move the zone with you.
- Stepping out of bounds with the ball (sidelines, behind the hoops) is a turnover.
- The 14 s shot clock is enforced (it only counted down before).
- A stripped player can't pick the ball straight back up (0.85 s).
- Passes: players' passes are chest passes (auto lob over a defender in the lane); the movement keys no longer
  curve them off the court; an uncaught pass drops near its target instead of flying away.
- Dunk: always **E, E, E** with a ring closing on each, a little more time (beats 0.48 / 0.86 / 1.24 s, window
  0.15 s). Text "Press E as each ring closes".
- New levels: **Street** (easier than Club) and **NBA** (above Professional: speed 1.2, wider hidden shot window,
  dunks from 3.3 m). Simulated: NBA beat Professional 8/8 by 6-20 pts. Professional unchanged.
- Three courts (look only): `HOOPS_COURTS` = Rubenium Arena, Neon Night, Ruby Palace. `HoopsView.court_i` picks
  one. Nothing sets it yet (menu / ranked map wheel TODO).

Karting
- **World Champion** bot, 5000: grip/engine beyond Professional (`WC_*` constants), drifts every planned corner
  with handbrake for long mini turbos, stronger perfect launch, +0.03 %/s hidden growth (max 3 %), rainbow glow.
  From the back of the grid it beats Professional by 8-10 s on all 3 circuits, zero wall hits.
- Every race is **3 laps** (selector removed; the Pro's "0:55" was a 2 lap race compared with 3 lap times).
- Bot level slider: only Rookie 100, Amateur 500, Racer 1000, Expert 1500, Elite 2000, Professional 2500,
  World Champion 5000 (`KART_ELOS`).
- `KART_BOT_TIMES` re-measured, World Champion added. Ghost "Race" buttons removed from the time board (the
  `race()` helper inside `_kart_times_panel` is now unused: delete it).

Server
- `supabase/migrations/101_v11_net_kart.sql` (+ `101_down.sql`) is written but **NOT applied**: applying it to
  the live project was blocked by the permission system and needs the owner's OK. It must be applied **before
  11.0 ships** (without it the World Champion race is refused: bot level 5000 and its time). It is safe for 10.0
  apps. Applies: newest-only upserts for kart/hoops pings, laps forced to 3, bot level 5000, bot floor 70 %,
  5 000 coins + 100 XP for beating the World Champion.

## Still to do (in priority order)

1. **Hoops server for Street/NBA**: `rb_hoops_start` / `rb_hoops_finish` / room functions must accept "Street"
   and "NBA" and pay them (`HOOPS_PAY`: Street 60/15, NBA 5000/150 for 3 min). New migration 102 (+ down).
2. **Hoops ranked** (bots only): separate "Ranked" area (not under Mini games) holding Hoops ranked. You + bot
   team-mate vs 2 bots. Ladder Rookie 1-3, Challenger 1-3, Master 1-3, Rubenite (2500). Opponent team by rank:
   Rookie = Street/Club, Challenger = Regional/National, Master 1-3 = mix of Professional and NBA (NBA chance
   grows: e.g. Master 1 25 %, Master 2 50 %, Master 3 75 %), Rubenite = NBA always. 4 min fixed, map picked by a
   wheel spin (3 courts). MMR server-side (new table + functions, never trust the app's result alone: reuse
   `rb_hoops_start`'s match id). Make climbing hard: smaller gains, bigger losses higher up, series to promote.
   Unranked: any team, any length. Freeplay: you + bot team-mate, no opponents; **Tab** sends the team-mate
   walking off the court (can't switch to him), Tab again brings him back (currently Tab = scoreboard: move the
   scoreboard to another key or hold-only).
3. **Hoops multiplayer** modes: only 1 v 1 with no bots, or 2 players vs 2 bots (drop "1 v 1 each with a bot").
4. **Remove Rubenium League** everywhere (the "SECTION: aerial" blocks, `build_aerial`, admin hide/ranked
   switches, NEWS lines, FR strings, `overhaul/aerial`, server tables can stay). Keep the emblem drawing for Hoops.
5. **Remove the sandbox** (`SANDBOX`, `sandbox_*`, `DevSandbox`, admin row).
6. **Minigolf**: no bots and no difficulty; solo or up to 4 friends.
7. **Menus**: remaster Karting and Hoops pages (clean sections, nothing crammed), separate Ranked area.
8. **Economy (server)**: daily minigame coin cap by casino rank (5 000 at the lowest); Mazelock easy bot farm
   (going straight forward pays too much); casino levels reset, based on wallet coins, harder, higher levels
   boosted, hold timer with a visible countdown, kept once earned.
9. Coinflip: lower the "bots can take up to 2 min to join" text (it overlaps), say "Bot is searching for items…",
   no countdown.
10. Stats panel overlap (owner's screenshot: "Jeux : manches gagnées…" bars drawn over the tiles in the profile).
11. Social: "view my profile as others see it", and cut the bloat stats.
12. Leaderboards: hours not showing correctly; add Karting/Hoops to titles and leaderboards.
13. Achievements/trophies balanced to difficulty.
14. Performance: freeze particles/animations in case item views (crown case first), Online open/close jitter, glow
    and sparkle-heavy areas; pause the main window's ambient animations while a match or Wave Rush runs.
15. Wave Rush: profile on Windows; the per-frame cost here is ~3.4 ms; remaining lag is likely other timers on the
    main thread during a run.
16. Achievements, FR translations for every new string, NEWS / Updates tab, release.

Test helpers: `tools/v11/` (load.py loads the app headless; sim.py, travel.py, duel.py, kv.py, wc.py, wcrace.py, nba.py).
