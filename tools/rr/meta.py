"""The meta check: strong bots play each other with every kind of deck from the whole card pool, real towers and
all. A card whose decks win far more (or less) than half the time is out of line. Also the archetypes."""
import sys, json, time, random
sys.path.insert(0, '.')
from multiprocessing import Pool
import tools.rr.harness as H
from rroyale.cards import CARDS

def one(seed):
    m, info, v = H.play(seed, 0.85, 0.85, 10)
    out = []
    for t in (0, 1):
        res = 1.0 if m.winner == t else (0.5 if m.winner == 2 else 0.0)
        used = sorted(set(c for _tk, c in m.teams[t].cards_played))
        out.append((info[t]['arch'], info[t]['deck'], used, res))
    return out

if __name__ == '__main__':
    n = int(sys.argv[1]); t0 = time.time()
    with Pool(2) as p:
        res = p.map(one, range(50000, 50000 + n), chunksize=4)
    card, arch = {}, {}
    for game in res:
        for a, deck, used, r in game:
            arch.setdefault(a, []).append(r)
            for c in deck:
                card.setdefault(c, []).append(r)
    rows = sorted(((sum(v) / len(v), len(v), c) for c, v in card.items()))
    json.dump({'card': {c: [sum(v) / len(v), len(v)] for c, v in card.items()}, 'arch': {a: [sum(v) / len(v), len(v)] for a, v in arch.items()}},
              open('/tmp/rr_meta.json', 'w'))
    print('games', n, 'time', round(time.time() - t0))
    for a, v in sorted(arch.items(), key=lambda q: -sum(q[1]) / len(q[1])): print('arch', a, round(sum(v) / len(v), 3), len(v))
    print('LOW'); [print('  ', round(w, 3), k, c, CARDS[c]['cost']) for w, k, c in rows[:12]]
    print('HIGH'); [print('  ', round(w, 3), k, c, CARDS[c]['cost']) for w, k, c in rows[-12:]]
