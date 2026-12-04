"""Bot calibration: (1) neighbouring skill steps play each other: the better one must win clearly and steadily;
(2) reference players of fixed skill climb the real ladder (placement, then trophy-matched bots, the real trophy
formula, about 15 battles a day): where they settle, and how many days to each arena."""
import sys, time, json, random, math
sys.path.insert(0, '.')
from multiprocessing import Pool
import tools.rr.harness as H
from rroyale import bots as B
from rroyale.econ import trophy_change, PLACE_START

def duel(args):
    seed, a, b = args
    if seed % 2 == 0:
        m, _, _ = H.play(seed, a, b, 10)
        return 1.0 if m.winner == 0 else (0.5 if m.winner == 2 else 0.0)
    m, _, _ = H.play(seed, b, a, 10)
    return 1.0 if m.winner == 1 else (0.5 if m.winner == 2 else 0.0)

def ladder(args):
    name, p, games, seed = args
    r = random.Random(seed)
    t, w = 0, 0
    for g in range(3):                       # placement against the anchors
        bt = 700 if g == 0 else ((1100 if w >= 1 else 400) if g == 1 else (300, 750, 1300)[min(2, w)])
        m, _, _ = H.play(r.randrange(1 << 30), p, B.skill_of(bt), max(2, bt // 500 + 1))
        w += 1 if m.winner == 0 else 0
    t = PLACE_START[w]
    hist = [t]
    for g in range(games):
        bt = max(0, min(5000, t + r.randint(-60, 60)))
        arena = min(10, t // 500 + 1)
        m, _, _ = H.play(r.randrange(1 << 30), p, B.skill_of(bt), arena)
        res = 1.0 if m.winner == 0 else (0.5 if m.winner == 2 else 0.0)
        t = max(0, min(5000, t + trophy_change(t, bt, res, m.teams[0].crowns)))
        hist.append(t)
    return name, p, w, hist

if __name__ == '__main__':
    n_pairs = int(sys.argv[1]); n_games = int(sys.argv[2])
    t0 = time.time()
    out = {"steps": [], "ladder": []}
    steps = [round(i / 10, 1) for i in range(11)]
    with Pool(2) as pool:
        for lo, hi in zip(steps, steps[1:]):
            res = pool.map(duel, [(9000 + int(hi * 100) * 1000 + i, hi, lo) for i in range(n_pairs)])
            wr = sum(res) / len(res)
            ci = 1.96 * math.sqrt(wr * (1 - wr) / len(res))
            out["steps"].append((lo, hi, round(wr, 3), round(ci, 3)))
            print('step', lo, '->', hi, round(wr, 3), '+/-', round(ci, 3), flush=True)
        refs = [("novice", 0.15), ("casual", 0.35), ("decent", 0.55), ("strong", 0.75), ("expert", 0.95)]
        lad = pool.map(ladder, [(nm, p, n_games, 77 + i) for i, (nm, p) in enumerate(refs)])
    for name, p, w, hist in lad:
        plateau = sum(hist[-min(60, len(hist)):]) / min(60, len(hist))
        days = {}
        for a in range(2, 11):
            at = next((i for i, t in enumerate(hist) if t >= (a - 1) * 500), None)
            days[a] = None if at is None else round(at / 15.0, 1)
        out["ladder"].append({"who": name, "skill": p, "placement_wins": w, "plateau": round(plateau), "max": max(hist),
                              "days_to_arena": days})
        print(name, p, 'placement', w, 'plateau', round(plateau), 'max', max(hist), 'days', days, flush=True)
    out["seconds"] = round(time.time() - t0)
    json.dump(out, open('/tmp/rr_calib.json', 'w'), indent=1)
