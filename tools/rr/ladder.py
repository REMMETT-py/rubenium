"""Reference players of fixed skill climb the real ladder (placement, trophy-matched bots, the real trophy formula):
where each one settles, against where its skill says it should (where the bots are as strong as it is)."""
import sys, json
sys.path.insert(0, '.')
from multiprocessing import Pool
from tools.rr.calibrate import ladder
from rroyale.bots import skill_of

def expected(p):
    lo, hi = 0, 5000
    for _ in range(30):
        mid = (lo + hi) / 2
        if skill_of(mid) < p:
            lo = mid
        else:
            hi = mid
    return round(lo)

if __name__ == '__main__':
    n_games = int(sys.argv[1]); reps = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    refs = [("novice", 0.15), ("casual", 0.35), ("decent", 0.55), ("strong", 0.75), ("expert", 0.95)]
    jobs = [(nm, p, n_games, 500 + 17 * k + i) for k in range(reps) for i, (nm, p) in enumerate(refs)]
    with Pool(2) as pool:
        lad = pool.map(ladder, jobs)
    out = {}
    for name, p, w, hist in lad:
        k = min(100, len(hist))
        out.setdefault(name, {"skill": p, "expected": expected(p), "plateaus": [], "days_to_arena": []})
        out[name]["plateaus"].append(round(sum(hist[-k:]) / k))
        days = {}
        for a in range(2, 11):
            at = next((i for i, t in enumerate(hist) if t >= (a - 1) * 500), None)
            days[a] = None if at is None else round(at / 15.0, 1)
        out[name]["days_to_arena"].append(days)
    for name, d in out.items():
        print(name, d["skill"], 'expected', d["expected"], 'plateaus', d["plateaus"], 'days', d["days_to_arena"][0], flush=True)
    json.dump(out, open('/tmp/rr_ladder.json', 'w'), indent=1)
