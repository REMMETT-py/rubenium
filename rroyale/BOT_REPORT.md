# Ruben Royale — bots (14.0)

## How a bot plays

Bots use the same rules as people: the same cards, the same Rubium, the same levels (capped by the arena), and
no look at your hand or your next cards. What they know, they get the way a person would: they see a troop
`react` ticks after it lands, track your cycle from what you played (with mistakes when weaker), and guess your Rubium.

Each decision: defend the biggest threat first (counter scores from the duel matrix, placement that pulls the attacker
between both towers), use spells only for value (a group, a finisher, freeze/stun with own troops nearby), attack
when ahead in Rubium or behind a defence (counter-push), keep a reserve for the next threat, pump or spawn when calm.
Better bots often imagine the fight a few seconds ahead with a private copy of the board (`fork()`) and pick the
answer that ends best.

| Knob (skill s, 0..1) | Weakest (0) | Strongest (1) |
|---|---|---|
| Reaction | 1.2 s | 0.3 s |
| Thinks every | 0.45 s | 0.15 s |
| Placement error | 2.0 tiles | 0.1 tile |
| Choice randomness (temperature) | 1.65 | 0.05 |
| Wrong lane | 12 % | 0 % |
| Plain mistakes | 6 % | 0.2 % (never zero) |
| Beginner impulse instead of a plan | 90 % | 0 % |
| Imagines the fight before answering | never (below 0.2) | always, 6 answers, 7.5 s ahead |

## Decks and levels of their own

- 8 archetypes (beatdown, cycle, control, siege, bait, air, split, spell). A bot builds its deck from the cards
  unlocked at its arena around a win condition; weaker bots build looser decks (worse cost curve, fewer answers),
  stronger ones score candidate decks against the duel matrix. Air decks carry up to 3 flyers.
- Levels: in ranked battles the bot **mirrors your levels** (the same total of levels as your deck, spread over its
  cards, its King at your King's level), so card levels never decide a ranked battle against a bot and grinding
  without getting better does not climb. Practice bots keep levels from their rank (near the arena cap).
- Variety: each player's last 10 bots are remembered (server-side); the next one avoids the last archetype and any
  archetype met twice in the last 6, and has a different name.

## Skill against trophies

Measured strength per skill step (neighbouring skills head to head, alternating sides; 120 games per step for 0–0.6,
300 games for 0.6–1.0):

| Step | 0→.1 | .1→.2 | .2→.3 | .3→.4 | .4→.5 | .5→.6 | .6→.7 | .7→.8 | .8→.9 | .9→1 |
|---|---|---|---|---|---|---|---|---|---|---|
| Stronger wins | 58 % | 55 % | 53 % | 53 % | 56 % | 56 % | 60 % | 60 % | 50 % | 59 % |

Fitted rating curve: rating(s) ≈ 115 s² + 299 s. 14.0 spreads bots along it (`skill_of`), so every 500 trophies
the bots get the same amount stronger: 0.02 at 0 trophies, 0.25 at 1 000, 0.47 at 2 000, 0.66 at 3 000,
0.84 at 4 000, 1.0 at 5 000 (before: a straight line, which made 1 000–2 000 too soft and 4 000+ too flat).

## The real ladder (tools/rr/ladder.py)

Reference players of fixed skill play placement, then 400 trophy-matched bot battles with the real trophy formula,
twice each with different seeds. "Expected" is where the bots are as strong as the player.

| Player | Skill | Expected | Settled (2 runs) | Arena 10 reached |
|---|---|---|---|---|
| Novice | 0.15 | 573 | 474, 423 | never |
| Casual | 0.35 | 1 434 | 1 358, 1 331 | never |
| Decent | 0.55 | 2 406 | 2 117, 2 443 | never |
| Strong | 0.75 | 3 490 | 3 089, 3 316 | never |
| Expert | 0.95 | 4 684 | 4 493, 4 604 | after about 20 days |

Every player settles a little under the line (no easy climbing), the five are cleanly ordered, and nobody drifts
far above their level.

## Climbing takes getting better, not playing more

Each battle is about +30 / -30 against a bot at your own trophies (±60). Bots get a little stronger with every
trophy and match your card levels, so a player who plays all day without improving stays where they are (the
reference players above flatten out after their first days). Only better decisions move the line.

## Honest limits

- Bot battles are checked by the server for plausibility (length, crowns, cards played, time), not replayed.
- The numbers come from bots playing bots; real people will spread differently. The calibration tools are in
  `tools/rr/` to re-run after a change.
