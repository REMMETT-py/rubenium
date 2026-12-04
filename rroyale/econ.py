"""Ruben Royale progression: card levels, chests, quests, the Trophy Road, the shop, the season, trophies.

The server (sql_rr/*.sql) is the authority: these tables are the same numbers, used by the screens to explain
things and by tools/rr/economy.py to check the pacing. Keep both in step.
"""
from __future__ import annotations

from .cards import ARENAS, CARDS, MAX_TROPHIES

# copies needed to reach a level, by rarity
COPIES = {                                  # 14.0.4: every rarity from level 1; the rarer, the fewer copies a level
    "C": {2: 2, 3: 4, 4: 10, 5: 20, 6: 50, 7: 100, 8: 200, 9: 400, 10: 800, 11: 1000, 12: 1500},
    "R": {2: 1, 3: 2, 4: 4, 5: 6, 6: 10, 7: 20, 8: 50, 9: 100, 10: 200, 11: 400, 12: 500},
    "E": {2: 1, 3: 1, 4: 2, 5: 2, 6: 4, 7: 6, 8: 10, 9: 20, 10: 30, 11: 40, 12: 50},
    "L": {2: 1, 3: 1, 4: 1, 5: 2, 6: 2, 7: 2, 8: 3, 9: 4, 10: 6, 11: 8, 12: 10},
    "M": {2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 2, 8: 2, 9: 2, 10: 3, 11: 3, 12: 3},
}
GOLD = {2: 5, 3: 20, 4: 50, 5: 150, 6: 400, 7: 1000, 8: 2000, 9: 4000, 10: 8000, 11: 15000, 12: 35000}
KING_XP_GAIN = {2: 4, 3: 5, 4: 6, 5: 10, 6: 25, 7: 50, 8: 100, 9: 200, 10: 400, 11: 600, 12: 800}
KING_XP = [0, 0, 20, 70, 150, 300, 600, 1200, 2200, 3800, 6000, 9000, 13000, 18000]   # total xp for king level i
KING_MAX = 13


def king_level(xp: int) -> int:
    lv = 1
    for i in range(2, KING_MAX + 1):
        if xp >= KING_XP[i]:
            lv = i
    return lv


def next_upgrade(cid: str, lvl: int):
    """(copies, gold, king xp) to go from lvl to lvl+1, or None at the top."""
    r = CARDS[cid]["rar"]
    nxt = lvl + 1
    if nxt not in COPIES[r]:
        return None
    return COPIES[r][nxt], GOLD[nxt], KING_XP_GAIN[nxt]


# ---------------------------------------------------------------- chests
CHESTS = {
    #           EN            FR                   hours  cards(a)          gold(a)              rares epics leg
    "silver": ("Silver Chest", "Coffre d'argent", 3, (6, 4), (20, 15), 0, 0, 0),
    "golden": ("Golden Chest", "Coffre d'or", 8, (18, 10), (60, 40), 2, 0, 0),
    "magic": ("Magic Chest", "Coffre magique", 12, (40, 15), (120, 80), 4, 1, 0),
    "frost": ("Frost Chest", "Coffre de givre", 12, (30, 12), (100, 60), 3, 1, 0),
    "royal": ("Royal Chest", "Coffre royal", 0, (30, 12), (150, 60), 3, 1, 0),
    "mythic": ("Mythic Chest", "Coffre mythique", 24, (20, 8), (200, 80), 3, 1, 1),
    "free": ("Free Chest", "Coffre gratuit", 0, (4, 2), (10, 10), 0, 0, 0),
    "crown": ("Crown Chest", "Coffre des couronnes", 0, (15, 6), (80, 40), 1, 0, 0),
}
CHEST_COL = {"silver": "#C9D3DE", "golden": "#FFD34D", "magic": "#B65CFF", "frost": "#7FD4FF", "royal": "#FF4FD8",
             "mythic": "#FF4FA3", "free": "#9BE36A", "crown": "#FFB84A"}
CYCLE = "SSGSSSMSGSSSFSSGSSSS"             # the order of chests won (Frost only from Arena 4)
ROYAL_KEYS = 5                             # a Royal Chest in the shop costs 5 Rubenium keys
FREE_EVERY_H = 4
CROWNS_FOR_CHEST = 10
PITY = {"E": 12, "L": 90, "M": 160}        # chests without one before it is guaranteed
SLOTS = 4


def chest_cards(kind: str, arena: int) -> int:
    a, b = CHESTS[kind][3]
    return a + b * max(1, arena)


def chest_gold(kind: str, arena: int) -> int:
    a, b = CHESTS[kind][4]
    return a + b * max(1, arena)


def keys_to_open(seconds_left: int) -> int:
    """Rubenium keys to open a chest now: one per 2 hours left, at least one."""
    return max(1, (int(seconds_left) + 7199) // 7200)


# ---------------------------------------------------------------- trophies
K = 60
SCALE = 600.0
PLACE_START = [300, 650, 1000, 1400]       # after the 3 placement games, by wins


def expected(me: float, opp: float) -> float:
    return 1.0 / (1.0 + 10 ** ((opp - me) / SCALE))


def stakes(me: int):
    """14.0.2: (win K, loss K): the higher you are, the more every battle weighs, and losses more than wins.
    About +25/-25 at 0, +29/-35 at 2 500, +33/-45 at 5 000 for an even battle."""
    x = max(0.0, min(1.0, me / 5000.0))
    return 50.0 + 16.0 * x, 50.0 + 40.0 * x


def trophy_change(me: int, opp: int, result: float, crowns: int = 1) -> int:
    """result 1 win, 0 loss, 0.5 draw."""
    e = expected(me, opp)
    kw, kl = stakes(me)
    if result >= 1:
        d = max(1, min(2 * K, round(kw * (1 - e))))
        if crowns >= 3:
            d = round(d * 1.1)
        return d
    if result <= 0:
        d = max(1, min(2 * K, round(kl * e)))
        if me < 100:
            return 0
        return -min(d, me)
    return round(K * (0.5 - e) * 0.5)


def table() -> list:
    """The worked examples shown in Help (and in ECONOMY.md)."""
    out = []
    for diff in (0, 200, 500, 1000, 2000, 4000):
        hi, lo = 3000 + diff // 2, 3000 - diff // 2
        out.append((diff, trophy_change(hi, lo, 1), trophy_change(hi, lo, 0), trophy_change(lo, hi, 1), trophy_change(lo, hi, 0)))
    return out


# ---------------------------------------------------------------- the Trophy Road
def road() -> list:
    """(trophies, reward) for every milestone: gold every 100, a Golden Chest every 250, a Magic Chest every
    500, and a Mythic Chest at 5000."""
    out = []
    for t in sorted(set(list(range(100, MAX_TROPHIES + 1, 100)) + list(range(250, MAX_TROPHIES + 1, 250)))):
        a = min(10, t // 500 + 1)
        if t == MAX_TROPHIES:
            out.append((t, {"chest": "mythic"}))
        elif t % 500 == 0:
            out.append((t, {"chest": "magic", "emote": t // 500}))
        elif t % 250 == 0:
            out.append((t, {"chest": "golden"}))
        else:
            out.append((t, {"gold": 40 + 20 * a}))
    return out


# ---------------------------------------------------------------- daily quests
QUESTS = {
    "win": ("Win {n} ranked battles", "Gagne {n} combats classés", 3, {"gold": 150}),
    "play": ("Play {n} cards", "Joue {n} cartes", 40, {"gold": 100}),
    "towers": ("Destroy {n} towers", "Détruis {n} tours", 4, {"gold": 120}),
    "three": ("Win with three crowns", "Gagne avec trois couronnes", 1, {"gold": 200, "wild": "R"}),
    "spells": ("Cast {n} spells", "Lance {n} sorts", 8, {"gold": 100}),
    "surge": ("Use your Rubium Surge {n} times", "Utilise ta Surcharge de Rubium {n} fois", 3, {"gold": 120}),
    "matches": ("Finish {n} battles", "Termine {n} combats", 4, {"gold": 80, "wild": "C"}),
    "trade": ("Win a battle with a Rubium trade of +10 or better", "Gagne un combat avec un échange de Rubium de +10 ou mieux", 1, {"gold": 180}),
}
WEEKLY = ("Win {n} ranked battles this week", "Gagne {n} combats classés cette semaine", 20, {"chest": "magic"})

# ---------------------------------------------------------------- the shop
PRICE = {"C": 10, "R": 100, "E": 1000, "L": 40000, "M": 60000}      # gold a copy
COPIES_OFFER = {"C": 10, "R": 3, "E": 1, "L": 1, "M": 1}

# ---------------------------------------------------------------- the season (monthly, no trophy reset)
SEASON_TIERS = 30
CROWNS_PER_TIER = 10


def season_reward(tier: int) -> dict:
    if tier == SEASON_TIERS:
        return {"chest": "mythic"}
    if tier % 5 == 0:
        return {"chest": "golden"}
    return {"gold": 100 + 20 * tier}


def emotes_unlocked(best: int) -> int:
    """8 to start, one more for each 1 000 best trophies (up to 12)."""
    return 8 + min(4, best // 1000)


def arena_name(n: int, fr: bool = False) -> str:
    return ARENAS[max(1, min(10, n)) - 1]["fr" if fr else "en"]
