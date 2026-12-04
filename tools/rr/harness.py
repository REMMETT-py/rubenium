"""Headless bot-vs-bot matches for the soak test and the calibration."""
import sys, random
sys.path.insert(0, '.')
from rroyale.sim import Match, TROOP, RIVER_TOP, RIVER_BOT, BRIDGES, BRIDGE_HALF, W, H, RUB_MAX
from rroyale.cards import cards_unlocked, ARENAS
from rroyale import bots as B
import tools.rr.fast  # noqa: F401


def make_bot(team, skill, arena, seed, memory=()):
    pool = cards_unlocked(arena)
    info = B.pick_bot(0, pool, memory, seed=seed, skill=skill)
    return info, B.Bot(team, skill, info['deck'], info['seed'], info['arch'], name=info['name'])


def play(seed, s0, s1, arena=10, check=False, lv=None, decks=None, archs=None):
    rng = random.Random(seed)
    cap = ARENAS[arena - 1]['cap']
    i0, b0 = make_bot(0, s0, arena, rng.randrange(1 << 30))
    i1, b1 = make_bot(1, s1, arena, rng.randrange(1 << 30))
    if decks:
        b0.deck, b1.deck = decks
    m = Match(rng.randrange(1 << 30), [b0.deck, b1.deck], cap=cap, levels=[{c: cap for c in b0.deck}, {c: cap for c in b1.deck}],
              king_lvls=(cap, cap), events=False, record=True)
    viol = []
    while not m.over:
        b0.update(m)
        b1.update(m)
        m.step()
        if check and m.tick % 5 == 0:
            invariants(m, viol)
            if len(viol) > 20: break
    return m, (i0, i1), viol


def invariants(m, viol):
    for e in m.ents:
        if not e.alive:
            continue
        if e.x != e.x or e.y != e.y or e.hp != e.hp:
            viol.append(('nan', e.uid, m.tick))
        if not (0 <= e.x <= W and 0 <= e.y <= H):
            viol.append(('out', e.uid, round(e.x, 2), round(e.y, 2), m.tick))
        if e.kind == TROOP and not e.fly and not e.spec.get('jump_river') and e.burrow <= 0 and e.air_t <= 0:
            if RIVER_TOP + 0.01 < e.y < RIVER_BOT - 0.01 and not any(abs(e.x - b) <= BRIDGE_HALF + 0.01 for b in BRIDGES):
                viol.append(('river', e.uid, round(e.x, 2), round(e.y, 2), m.tick))
        if e.kind == TROOP and e.idle > 80:
            viol.append(('stuck', e.uid, e.team, round(e.x, 2), round(e.y, 2), m.tick))
    for t in m.teams:
        if not (0 <= t.rub <= RUB_MAX):
            viol.append(('rub', t.rub, m.tick))
    if m.tick > 6000:
        viol.append(('long', m.tick))
