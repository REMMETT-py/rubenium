import sys, time, random
sys.path.insert(0, '.')
from rroyale.sim import Match, TPS, RUB, W, H, RIVER_TOP, RIVER_BOT, BRIDGES, BRIDGE_HALF, TOWER, TROOP
from rroyale.cards import CARDS, CARD_IDS

def rand_deck(r):
    while True:
        d = r.sample(CARD_IDS, 8)
        if sum(1 for c in d if CARDS[c]['rar'] == 'M') <= 1: return d

def check(m, viol):
    for e in m.ents:
        if not e.alive: continue
        if e.x != e.x or e.y != e.y: viol.append(('nan', e.uid))
        if not (0 <= e.x <= W and 0 <= e.y <= H): viol.append(('out', e.uid, e.x, e.y))
        if e.kind == TROOP and not e.fly and not e.spec.get('jump_river') and e.burrow <= 0 and not (e.air_t > 0):
            if RIVER_TOP + 0.01 < e.y < RIVER_BOT - 0.01 and not any(abs(e.x - b) <= BRIDGE_HALF + 0.01 for b in BRIDGES):
                viol.append(('river', e.uid, round(e.x,2), round(e.y,2)))
        if e.kind == TROOP and e.idle > 80 and e.dep <= 0:
            viol.append(('stuck', e.uid, round(e.x,2), round(e.y,2), m.tick))
    for t in m.teams:
        if not (0 <= t.rub <= 560): viol.append(('rub', t.rub))

def run(seed, verbose=False):
    r = random.Random(seed)
    m = Match(seed, [rand_deck(r), rand_deck(r)])
    viol = []
    nxt = [r.randint(20, 80), r.randint(20, 80)]
    while not m.over:
        for t in (0, 1):
            if m.tick >= nxt[t]:
                nxt[t] = m.tick + r.randint(10, 60)
                tm = m.teams[t]
                slot = r.randrange(4); cid = tm.hand[slot]
                if CARDS[cid]['cost'] * RUB > tm.rub: continue
                for _ in range(20):
                    x = r.uniform(0.5, 17.5); y = r.uniform(17.5, 31.5) if t == 0 else r.uniform(0.5, 14.5)
                    if CARDS[cid]['kind'] == 'spell': y = r.uniform(2, 30)
                    if not m.can_play(t, slot, cid, x, y):
                        m.push_input((m.tick, t, 'p', slot, cid, int(x*4), int(y*4))); break
            if m.ability_ready(t) is not None and r.random() < 0.02:
                m.push_input((m.tick, t, 'a', 0, '', 0, 0))
        m.step()
        if m.tick % 10 == 0: check(m, viol)
    return m, viol

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    t0 = time.time(); tot = 0; allv = {}
    for s in range(n):
        m, v = run(s)
        tot += m.tick
        for x in v: allv.setdefault(x[0], []).append(x)
        print(s, m.winner, m.end_reason, m.tick, m.teams[0].crowns, m.teams[1].crowns, len(v))
    dt = time.time() - t0
    print('ticks', tot, 'ms/tick', round(dt*1000/tot, 3), 's/match', round(dt/n, 2))
    for k, v in allv.items(): print(k, len(v), v[:5])
