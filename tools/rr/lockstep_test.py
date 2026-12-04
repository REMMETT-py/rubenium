"""Two PCs, one match: each runs its own copy, only inputs travel, through a fake channel with lag, jitter and
lost messages. Both copies must end identical (same checksum every 2 s, same winner, same last tick)."""
import sys, random, types, time
sys.path.insert(0, '.')
from PyQt6.QtCore import QCoreApplication, QObject, pyqtSignal
app = QCoreApplication([])
from rroyale import net, bots as B
from rroyale.sim import Match
from rroyale.cards import cards_unlocked

class Wire:
    def __init__(self, rng, lag, jitter, loss):
        self.rng, self.lag, self.jitter, self.loss = rng, lag, jitter, loss
        self.q = []          # (deliver_at, to, event, payload)
        self.now = 0.0
        self.ends = {}

class FakeCh(QObject):
    got = pyqtSignal(str, object)
    def __init__(self, ctx, topic):
        super().__init__()
        self.joined = True
        self.wire = ctx.wire
        self.side = ctx.side
        self.wire.ends[self.side] = self
    def send(self, ev, pl):
        w = self.wire
        if w.rng.random() < w.loss:
            return
        import json
        w.q.append((w.now + w.lag + w.rng.random() * w.jitter, 1 - self.side, ev, json.loads(json.dumps(pl))))
    def close(self): pass

def run(seed, lag=0.06, jitter=0.08, loss=0.1):
    rng = random.Random(seed)
    fake = types.SimpleNamespace(RtChannel=FakeCh, tr=lambda s, **k: s, sfx=types.SimpleNamespace(play=lambda *a: None))
    net.bind(fake)
    wire = Wire(rng, lag, jitter, loss)
    pool = cards_unlocked(8)
    ia, ib = B.pick_bot(0, pool, seed=seed, skill=0.8), B.pick_bot(0, pool, seed=seed + 1, skill=0.8)
    links, ms, bots = [], [], []
    for side in (0, 1):
        ctx = types.SimpleNamespace(wire=wire, side=side)
        L = net.Lockstep(ctx, 'x', side)
        L._t.stop()
        links.append(L)
        ms.append(Match(seed, [ia['deck'], ib['deck']], events=False))
        bots.append(B.Bot(side, 0.8, (ia, ib)[side]['deck'], seed + side, (ia, ib)[side]['arch']))
    # each side's bot plays through the link, like a person would: inputs go out with the delay
    class Out:
        def __init__(self, m, L): self.m, self.L = m, L
        def push_input(self, inp):
            inp = (self.m.tick + self.L.delay,) + tuple(inp[1:])
            self.L.send(inp); self.m.push_input(inp)
        def __getattr__(self, k): return getattr(self.m, k)
    stalls = [0, 0]
    t = 0.0
    while not (ms[0].over and ms[1].over) and t < 600:
        t += 0.01
        wire.now = t
        for item in sorted([q for q in wire.q if q[0] <= t]):
            wire.q.remove(item)
            wire.ends[item[1]].got.emit(item[2], item[3])
        for side in (0, 1):
            L, m = links[side], ms[side]
            if int(t * 100) % 5 == side % 5:
                L._beat()
            # each PC tries to step at 20 Hz (a tick every 5 loop turns)
            if int(t * 100) % 5 == 0 and not m.over:
                if L.ready_to(m.tick):
                    bots[side].update(Out(m, L))
                    L.pull(m)
                    m.step()
                    L.after_step(m)
                else:
                    stalls[side] += 1
        if any(L.dead for L in links):
            return False, 'link died: desync' , ms[0].tick
    same = ms[0].state_hash() == ms[1].state_hash() and ms[0].winner == ms[1].winner and ms[0].tick == ms[1].tick
    return same, (ms[0].tick, ms[0].winner, stalls), ms[0].tick

if __name__ == '__main__':
    ok = 0
    for sd in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6):
        same, info, tk = run(sd, loss=0.1 if sd % 2 else 0.25)
        ok += same
        print(sd, 'identical' if same else 'DIFFERENT', info)
    print('ok', ok)
