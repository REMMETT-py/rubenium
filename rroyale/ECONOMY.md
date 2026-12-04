# Ruben Royale — economy and pacing (14.0)

The server (`sql_rr/`) is the authority; `rroyale/econ.py` holds the same numbers for the screens and the tests.

## Currencies

- **Gold** (Ruben Royale's own money): chests, quests, the Trophy Road, the season, the daily shop. Levels cards up.
- **Wild Cards** (by rarity): one copy of any card you own of that rarity.
- **Rubenium keys**: open a chest at once (1 key per 2 hours left) or buy the daily Royal Chest (5 keys).
- **Rubenium coins**: only the once-a-day gold pack (25 000 coins → 1 000 gold). Coins can no longer be moved
  between players anywhere in Rubenium (14.0: trades swap items and keys only).

## Card levels

Start level by rarity: Common 1, Rare 3, Epic 6, Legendary 9, Mythic 11. Max 12. Each level +8 % health and damage.
Copies to reach a level (Common): 2, 4, 10, 20, 50, 100, 200, 400, 800, 1 000, 1 500. Gold: 5 → 35 000 per level.
In battle, everything is capped at the arena's level (arena + 2) for both sides.

## Chests

| Chest | Unlock | Cards | Guaranteed |
|---|---|---|---|
| Silver | 3 h | 6 + 4 × arena | — |
| Golden | 8 h | 18 + 10 × arena | 2 Rares |
| Magic | 12 h | 40 + 15 × arena | 4 Rares, 1 Epic |
| Frost (Arena 4+) | 12 h | 30 + 12 × arena | 3 Rares, 1 Epic |
| Mythic | 24 h | 20 + 8 × arena | 3 Rares, 1 Epic, 1 Legendary |
| Free (every 4 h) / Crown (10 crowns) | 0 | small | — |

Win chests follow a fixed 20-step cycle (mostly Silver, some Golden, one Magic, one Frost). 4 slots, one unlocking
at a time. Pity: an Epic within 12 chests (Arena 4+), a Legendary within 90 (Arena 5+), a Mythic within 160 (Arena 8+).

## Pacing (tools/rr/economy.py, simulated players, 3 seeds each)

| Player | First Epic | First Legendary | First Mythic | A Common at level 8 | All 66 cards |
|---|---|---|---|---|---|
| Decent (about 15 battles a day, ~50 % wins) | day 12 | day 24 | — (stays below Arena 8 in a year) | day 34–35 | 45 found after a year |
| Strong | day 2 | day 13 | day 34 | day 37–39 | day 219–251 |

Nothing meaningful can be completed in a day; the collection takes most of a year even for strong players.
