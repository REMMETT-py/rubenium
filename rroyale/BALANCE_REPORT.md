# Ruben Royale — balance and safety nets (14.0)

## The meta check (tools/rr/meta.py)

Strong bots (skill 0.85) play each other with decks of every archetype from the whole card pool, real towers, 1 200
matches per round. A card or archetype far from 50 % is out of line.

| Round | Archetype range | Notes |
|---|---|---|
| meta3 | 43–59 % | before 14.0 polishing |
| meta4 | 45–56 % | Battering Key, Pickpocket high; Winter Case, Lightning Rod, Star Ballista low |
| meta5 | 44–55 % | after the first pass |
| meta6 | 46–56 % | after the second pass |
| meta7 (final) | **45–56 %** | every card played 100+ times sits between 42 % and 59 % |

Changes in 14.0 (all small): Battering Key 950/260 → 850/225 · Pickpocket 760/175 → 680/155 · Vault Phantom
1150/260 → 1000/230 · Crystal Lancer 1700/350 → 1600/330 · Crystal Sharpshooter damage 185 → 176 · Star Archer
Queen health 880 → 840 · Rune Roller health 1900 → 1820 · Moon Colossus health 3300 → 3150 · Resonance Hut spawns
every 15 s (was 14) · Forge Furnace every 7.6 s (was 7) · Gift Drop lands slower · Winter Case damage 180 → 230 ·
Lightning Rod 1000/190 → 1100/205 · Star Ballista 1100/26 → 1200/29 · Core Twins 1300/230 → 1380/245 · Lightning
Ledger 1050 → 1120 damage, stun 0.6 s · Burrow Banker 1100/165 → 1160/172 · Shard Storm 85 → 92 a second ·
Arc Wagon 1350/1100 → 1460/1180 · Starlight Medic health 880, heals 75.

Cards picked in few archetype decks (under 100 games) are still noisy; the tool is there to re-run.

## The physics soak (tools/rr/soak.py)

Thousands of bot matches over every arena's card pool and every skill, invariants every 5 ticks (no NaN, nobody
outside the board, nobody in the river off a bridge, nobody stuck 4 s, Rubium 0..10, no match too long), every 25th
match re-run from its log and compared.

| Run | Matches | Violations | Replays identical |
|---|---|---|---|
| before the fixes | 2 000 | 34 (stuck units) | 80 / 80 |
| after fix 1 | 2 000 | 1 | 80 / 80 |
| after fix 2 | 2 000 | 1 | 80 / 80 |
| **final** | **3 000** | **0** | **120 / 120** |

Fixes: troops are never walled in by their own buildings (a building next to a tower made pockets); a unit wedged
on one side goes round the other way; two tanks meeting head-on on a bridge step aside; troops queued behind a friend
slip round its side; big troops can always squeeze past each other on a bridge.

## Safety nets in the game

- The level cap per arena applies to both sides; deck checks (8 different cards you own, one Mythic at most) on
  the client and the server.
- A unit idle for 6 s is nudged towards its lane; a match can never run past regulation + overtime.
- A bot error or a bad frame can't stop a battle (caught, logged once, the battle goes on).
- Lockstep: hash check every 2 s, re-sends, timeouts; disagreeing reports move no trophies.
- The server checks every bot battle for plausibility and rate-limits every call; only the 26 client functions are
  callable, by logged-in players only.
