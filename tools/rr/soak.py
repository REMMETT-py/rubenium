"""The soak test: many headless bot-vs-bot matches, every skill, every arena's card pool, random decks, the
invariants checked every 5 ticks (no NaN, nobody outside the arena or in the river off a bridge, nobody stuck,
Rubium in 0..10, no match too long), and every 25th match replayed from its log to check it is identical."""
import sys, time, json, random
sys.path.insert(0, '.')
from multiprocessing import Pool
import tools.rr.harness as H
from rroyale.sim import Match

def one(seed):
    r = random.Random(seed)
    a, b = r.random(), r.random()
    arena = r.randint(1, 10)
    m, info, viol = H.play(seed, a, b, arena, check=True)
    rep = None
    if seed % 25 == 0:
        cap = m.cap
        m2 = Match(m.seed, [m.teams[0].deck, m.teams[1].deck], levels=[m.teams[0].levels, m.teams[1].levels],
                   king_lvls=(m.teams[0].king_lvl, m.teams[1].king_lvl), cap=cap, events=False)
        for i in m.log:
            m2.push_input(i)
        m2.run_to(10 ** 6)
        rep = (m2.winner == m.winner and m2.tick == m.tick and m2.state_hash() == m.state_hash())
    return seed, m.tick, m.winner, [list(map(str, v)) for v in viol[:3]], rep, m.rejected

if __name__ == '__main__':
    n = int(sys.argv[1]); start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    t0 = time.time()
    bad, reps, ticks, rej = [], [], 0, 0
    with Pool(2) as p:
        for seed, tk, w, viol, rep, rj in p.imap_unordered(one, range(start, start + n), chunksize=8):
            ticks += tk
            rej += rj
            if viol:
                bad.append((seed, viol))
            if rep is not None:
                reps.append(rep)
    out = {"matches": n, "seconds": round(time.time() - t0), "ticks": ticks, "violations": len(bad), "examples": bad[:20],
           "replays": len(reps), "replays_identical": sum(1 for x in reps if x), "rejected_inputs": rej}
    json.dump(out, open('/tmp/rr_soak_%d.json' % start, 'w'), indent=1)
    print(json.dumps(out, indent=1)[:3000])
