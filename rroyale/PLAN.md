# Ruben Royale — how it is built (14.0)

A real-time card battler inside Rubenium: 66 original cards, 10 arenas (one every 500 trophies, 5 000 at the top),
ranked play against people or skill-matched bots, chests, card levels, quests, the Trophy Road, a monthly season,
replays, live spectating, deck sharing, a tutorial and a training camp.

## Modules (`rroyale/`)

| Module | What it does | Qt? |
|---|---|---|
| `cards.py` | The 66 cards, tokens, towers, the 10 arenas, rarities and colours, level maths, deck checks | no |
| `sim.py` | The deterministic match: 20 ticks a second, seeded random, inputs by tick, `state_hash()`, `fork()` | no |
| `bots.py` | Bot players: archetypes, deck building by skill, levels by skill, perception, lookahead | no |
| `econ.py` | Copies, gold, King XP, chests, pity, trophies (same numbers as the server) | no |
| `matrix_data.py` | The duel matrix (who beats whom) used by bots and card pages | no |
| `art.py` | Every unit, building, tower, card face and arena floor; sprite cache; ambient effects | yes |
| `view.py` | The battle screen: fixed-step loop, HUD, side panels, input, result | yes |
| `preview.py` | The looping mini-battle on every card page | yes |
| `hub.py` / `screens.py` | The menus: Battle, Cards, Decks, Arenas, Social, Shop, Help, the battle window | yes |
| `net.py` | Matchmaking queue, lockstep netcode, spectating | yes |
| `tutorial.py` | The 9-step tutorial and the 4 drills | yes |
| `book.py` / `book_pages.py` | The Strategy Book (the Book tab): a page per arena, EN/FR, diagrams, live previews | yes / no |
| `fr.py` | French for everything | no |

## The match

- Board 18 × 32 tiles, river rows 15–17, bridges at x 3.5 and 14.5. Princess Towers and a King Tower each side.
- 3 minutes; double Rubium in the last minute; 2 minutes of sudden-death overtime with triple Rubium.
- Rubium (0–10) refills by itself. **Rubium Surge**: once per match, after destroying 14 Rubium of enemy units,
  your next card costs 2 less.
- Only floats and `sqrt` in the simulation, every random draw from the match's own seed, inputs of the same tick
  sorted the same way on every machine → both players compute the same match bit for bit.

## Online

**Player-vs-player is built but switched off in 14.0** (`PVP_ON = False` in screens.py) until it has been tested between
two real PCs. Ranked battles show a queue screen (longer the higher your trophies), a VS screen, then a battle against
a bot of your level (named plainly, "Bot 1234"). Watching battles live and replays work.

- **Lockstep**: inputs are sent with a 5-tick delay over a Supabase Realtime channel, confirmed, re-sent for 3 s,
  and both sides compare a state hash every 2 seconds. A desync or a disconnect is settled by the server.
- **Spectating** runs 20 seconds behind from the live log, so nobody can be helped.
- **Server authority**: progression lives in Supabase (`rb_rr_*` functions, SECURITY DEFINER, RLS on with no
  policies, only the client-facing functions granted to `authenticated`). Bot battles are checked for plausibility
  (length, crowns, cards played, wall-clock time).

## Rules that keep it fair

- The level cap per arena (Arena 1: 3 … Arena 10: 12) applies to both sides, so trophies show skill.
- Trophies: Elo-style, K = 60, scale 600, asymmetric (beating someone far below gives almost nothing). No resets.
- Placement: 3 battles at level 9 against calibrated bots → 300, 650, 1 000 or 1 400 trophies.
- The tutorial must be finished once before any battle (server-checked); afterwards it lives in
  Settings > General > Replay a tutorial, like Hoops and Karting. It opens with a labelled tour of the battle screen,
  which any battle can show again with H or the ? button.
- Ranked bots mirror the player's card levels, so only better play climbs.
- Leaving a ranked battle says how many trophies it costs before you confirm.

## Tests (`tools/rr/`)

`quick.py`, `soak.py` (thousands of matches, invariants every 5 ticks, replays re-run and compared),
`lockstep_test.py` (lossy links), `balance.py` (duel matrix), `meta.py` (card and archetype win rates),
`calibrate.py` (bot skill ladder and reference climbers), `economy.py` (pacing), `shot.py` (screenshots).
See BALANCE_REPORT.md, BOT_REPORT.md and ECONOMY.md for the numbers.
