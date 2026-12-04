"""Calibration, second pass: the upper skill steps with more games, then the reference climbers on the real ladder."""
import sys, math, json
sys.path.insert(0, '.')
from multiprocessing import Pool
from tools.rr.calibrate import duel, ladder

if __name__ == '__main__':
    n_pairs = int(sys.argv[1]); n_games = int(sys.argv[2])
    out = {"steps": [], "ladder": []}
    with Pool(2) as pool:
        for lo, hi in ((0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.0)):
            res = pool.map(duel, [(31000 + int(hi * 100) * 1000 + i, hi, lo) for i in range(n_pairs)])
            wr = sum(res) / len(res)
            ci = 1.96 * math.sqrt(wr * (1 - wr) / len(res))
            out["steps"].append((lo, hi, round(wr, 3), round(ci, 3)))
            print('step', lo, '->', hi, round(wr, 3), '+/-', round(ci, 3), flush=True)
        refs = [("novice", 0.15), ("casual", 0.35), ("decent", 0.55), ("strong", 0.75), ("expert", 0.95)]
        lad = pool.map(ladder, [(nm, p, n_games, 177 + i) for i, (nm, p) in enumerate(refs)])
    for name, p, w, hist in lad:
        k = min(80, len(hist))
        plateau = sum(hist[-k:]) / k
        days = {}
        for a in range(2, 11):
            at = next((i for i, t in enumerate(hist) if t >= (a - 1) * 500), None)
            days[a] = None if at is None else round(at / 15.0, 1)
        out["ladder"].append({"who": name, "skill": p, "placement_wins": w, "plateau": round(plateau), "max": max(hist),
                              "days_to_arena": days})
        print(name, p, 'placement', w, 'plateau', round(plateau), 'max', max(hist), 'days', days, flush=True)
    json.dump(out, open('/tmp/rr_calib2.json', 'w'), indent=1)
