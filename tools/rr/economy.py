"""Economy pacing: a player who plays about 15 battles a day (half of them won), opens chests as they come
(one unlocking at a time, checked 4 times a day), takes the free chest 3 times a day, the crown chest daily, does
the quests and claims the road. Same numbers as the server's rb_rr_roll. How long until... ?"""
import sys, random, json
sys.path.insert(0, '.')
from rroyale.cards import CARDS, CARD_IDS, START_LEVEL
from rroyale import econ

def roll(st, kind, a, rng):
    n = econ.chest_cards(kind, a)
    g = round(econ.chest_gold(kind, a) * (0.85 + rng.random() * 0.3))
    nr = {"golden": 2, "magic": 4, "frost": 3, "royal": 3, "mythic": 3, "crown": 1}.get(kind, 0) + int(n * 0.16 * (0.7 + rng.random() * 0.6))
    ne = 1 if kind in ("magic", "frost", "royal", "mythic") else 0
    if rng.random() < n * 0.012: ne += 1
    nl = nm = 0
    p = st["pity"]
    if ne == 0 and a >= 4 and p["E"] + 1 >= 12: ne = 1
    if a >= 5 and (kind == "mythic" or p["L"] + 1 >= 90 or rng.random() < n * (0.0007 if kind == "frost" else 0.00035)): nl = 1
    if a >= 8 and (p["M"] + 1 >= 160 or rng.random() < n * (0.004 if kind == "mythic" else 0.0002)): nm = 1
    if a < 4: ne = 0
    nc = max(0, n - nr - ne * 2 - nl - nm)
    for rar, cnt, stacks in (("C", nc, 3 if nc > 30 else 2), ("R", nr, 2 if nr > 8 else 1), ("E", ne, 1), ("L", nl, 1), ("M", nm, 1)):
        left = cnt
        pool = [c for c in CARD_IDS if CARDS[c]["rar"] == rar and CARDS[c]["arena"] <= a]
        for k in range(1, stacks + 1):
            if left <= 0 or not pool: break
            c = rng.choice(pool)
            amt = left if k == stacks else max(1, round(left * (0.35 + rng.random() * 0.3)))
            left -= amt
            if c not in st["cards"]:
                st["cards"][c] = [START_LEVEL[rar], amt - 1]
                st["found"][c] = st["day"]
            else:
                st["cards"][c][1] += amt
    st["gold"] += g
    p["E"] = 0 if ne else p["E"] + 1; p["L"] = 0 if nl else p["L"] + 1; p["M"] = 0 if nm else p["M"] + 1

def upgrade_all(st):
    changed = True
    while changed:
        changed = False
        for c, (lv, cp) in sorted(st["cards"].items(), key=lambda q: q[1][0]):
            nx = econ.next_upgrade(c, lv)
            if nx and cp >= nx[0] and st["gold"] >= nx[1]:
                st["cards"][c] = [lv + 1, cp - nx[0]]
                st["gold"] -= nx[1]
                st["kxp"] += nx[2]
                changed = True

def sim(days, trophy_path, seed=1):
    rng = random.Random(seed)
    st = {"cards": {c: [START_LEVEL[CARDS[c]["rar"]], 0] for c in CARD_IDS if CARDS[c]["arena"] == 1}, "gold": 100, "kxp": 0,
          "pity": {"E": 0, "L": 0, "M": 0}, "found": {}, "day": 0, "seq": 0}
    slots, unlocking = [], None
    marks = {}
    for day in range(days):
        st["day"] = day
        t = trophy_path(day)
        a = min(10, t // 500 + 1)
        for check in range(4):                        # the day in 4 sittings: battles, then chests
            for _ in range(4):
                if rng.random() < 0.5 and len(slots) < 4:
                    ch = econ.CYCLE[st["seq"] % 20]
                    st["seq"] += 1
                    kind = {"G": "golden", "M": "magic", "F": "frost" if a >= 4 else "silver"}.get(ch, "silver")
                    slots.append([kind, a, None])
            hours = 6
            for s in slots:
                if s[2] is not None:
                    s[2] -= hours
            for s in list(slots):
                if s[2] is not None and s[2] <= 0:
                    roll(st, s[0], s[1], rng); slots.remove(s)
            if not any(s[2] is not None for s in slots) and slots:
                slots[0][2] = econ.CHESTS[slots[0][0]][2]
        for _ in range(3): roll(st, "free", a, rng)
        roll(st, "crown", a, rng)
        st["gold"] += 330 + 20 * a                     # quests and the daily shop gold
        upgrade_all(st)
        common_max = max((lv for c, (lv, cp) in st["cards"].items() if CARDS[c]["rar"] == "C"), default=1)
        for key, ok in (("a common at 8", common_max >= 8), ("a common at 12", common_max >= 12),
                        ("first Epic", any(CARDS[c]["rar"] == "E" for c in st["cards"])),
                        ("first Legendary", any(CARDS[c]["rar"] == "L" for c in st["cards"])),
                        ("first Mythic", any(CARDS[c]["rar"] == "M" for c in st["cards"])),
                        ("a Legendary at 12", any(CARDS[c]["rar"] == "L" and lv >= 12 for c, (lv, cp) in st["cards"].items())),
                        ("all 66 cards", len(st["cards"]) >= 66),
                        ("every card at 12", all(lv >= 12 for lv, cp in st["cards"].values()) and len(st["cards"]) >= 66)):
            if ok and key not in marks:
                marks[key] = day + 1
    return marks, len(st["cards"]), st

if __name__ == '__main__':
    # a decent player: placement to 1000, +about 50 trophies a day early, slower later, to about 3000
    decent = lambda d: min(3000, 1000 + int(70 * d ** 0.85))
    strong = lambda d: min(4800, 1400 + int(110 * d ** 0.85))
    out = {}
    for name, path in (("decent", decent), ("strong", strong)):
        for seed in (1, 2, 3):
            marks, n, st = sim(365, path, seed)
            out.setdefault(name, []).append(marks)
            print(name, seed, marks, "cards found after a year:", n)
    json.dump(out, open('/tmp/rr_econ.json', 'w'), indent=1)
