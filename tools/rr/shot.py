"""Render the battle screen offscreen at a few moments of a bot match (for checking how it looks)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, '.')
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)
import Rubenium as R
from rroyale import view, bots as B
from rroyale.cards import cards_unlocked, ARENAS
import tools.rr.fast  # noqa
from rroyale import screens; screens.bind(R)

def run(arena, out, seed=3, me=0, w=1280, h=800, at=(600, 1500, 2600)):
    pool = cards_unlocked(arena)
    i0 = B.pick_bot(0, pool, seed=seed, skill=0.8); i1 = B.pick_bot(0, pool, seed=seed + 1, skill=0.8)
    b0 = B.Bot(0, 0.8, i0['deck'], 1, i0['arch']); b1 = B.Bot(1, 0.8, i1['deck'], 2, i1['arch'])
    cap = ARENAS[arena - 1]['cap']
    v = view.RoyaleView(dict(mode='bot', seed=seed, decks=[i0['deck'], i1['deck']], me=me, arena=arena, names=('Ruben', i1['name']),
                             trophies=(arena * 500 - 250, arena * 500 - 200), cap=cap, levels=None, king_lvls=(cap, cap), bot=b1))
    v.resize(w, h); v.show(); v.countdown = 0
    v.timer.stop()
    shots = []
    for tk in range(max(at) + 1):
        b0.update(v.m)
        v._step()
        v.T += 0.05; v.amb.step(0.05)
        if tk in at:
            if v.m.teams[0].hand: v.sel = 0; v.mouse = view.QPointF(*v.to_screen(9.5, 23.5)); v._ghost()
            img = v.grab(); fn = f"{out}_{tk}.png"; img.save(fn); shots.append(fn)
            v.sel = -1; v.ghost = None
        if v.m.over: break
    return shots

if __name__ == '__main__':
    arena = int(sys.argv[1]); out = sys.argv[2]
    print(run(arena, out, me=int(sys.argv[3]) if len(sys.argv) > 3 else 0))
