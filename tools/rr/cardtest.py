"""15.2: one card against the field. Strong bots; team 0's deck always holds the card, team 1's never does. Overrides
(JSON) change card or token numbers for the run only, to try a balance change before writing it:
    python3 tools/rr/cardtest.py gift_drop 300 '{"ribbon_imps.hp": 175}'
"""
import sys, json, random, time
sys.path.insert(0, '.')
from multiprocessing import Pool
import tools.rr.fast  # noqa: F401
from rroyale import cards as C, bots as B
from rroyale.sim import Match

OV = {}


def apply(ov):
    for k, v in ov.items():
        uid, field = k.split('.', 1)
        if field == 'cost':
            C.CARDS[uid]['cost'] = v
            continue
        spec = C.CARDS[uid]['spec'] if uid in C.CARDS else C.TOKENS[uid]
        spec[field] = tuple(v) if isinstance(v, list) else v


def init(ov):
    apply(ov)


def one(args):
    seed, card = args
    rng = random.Random(seed)
    pool = list(C.CARD_IDS)
    i0 = B.pick_bot(0, pool, seed=rng.randrange(1 << 30), skill=0.85)
    i1 = B.pick_bot(0, pool, seed=rng.randrange(1 << 30), skill=0.85)
    d0, d1 = list(i0['deck']), list(i1['deck'])
    if card not in d0:
        d0[rng.randrange(8)] = card
    while card in d1:
        alt = rng.choice([c for c in pool if c not in d1 and C.CARDS[c]['rar'] != 'M'])
        d1[d1.index(card)] = alt
    if sum(C.CARDS[c]['rar'] == 'M' for c in d0) > 1:
        return None
    side = rng.randrange(2)                    # the card plays from either side of the board
    decks = [d0, d1] if side == 0 else [d1, d0]
    archs = [i0['arch'], i1['arch']] if side == 0 else [i1['arch'], i0['arch']]
    b = [B.Bot(t, 0.85, decks[t], rng.randrange(1 << 30), archs[t]) for t in (0, 1)]
    cap = 10
    m = Match(rng.randrange(1 << 30), decks, cap=cap, levels=[{c: cap for c in decks[0]}, {c: cap for c in decks[1]}],
              king_lvls=(cap, cap), events=False, record=False)
    while not m.over:
        b[0].update(m)
        b[1].update(m)
        m.step()
    return 1.0 if m.winner == side else (0.5 if m.winner == 2 else 0.0)


if __name__ == '__main__':
    card, n = sys.argv[1], int(sys.argv[2])
    ov = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    t0 = time.time()
    with Pool(2, initializer=init, initargs=(ov,)) as p:
        res = [r for r in p.map(one, [(s, card) for s in range(70000, 70000 + n)], chunksize=4) if r is not None]
    w = sum(res) / max(1, len(res))
    se = (w * (1 - w) / max(1, len(res))) ** 0.5
    print('%s %s n=%d win=%.3f ±%.3f  %ds' % (card, json.dumps(ov), len(res), w, se, time.time() - t0))
