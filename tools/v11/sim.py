import load, collections
m=load.load()
evs=collections.Counter()
for lv in ("Club","Regional","National","Professional"):
    for seed in range(3):
        g=m.HoopsGame(level=lv, mins=2.0, seed=seed+1, humans=())
        n=0
        while g.phase!="over" and n<120*60*8:
            g.step({})
            for k,d in g.events:
                if k=="violation": evs[(lv,d.get("kind"))]+=1
                if k=="score": evs[(lv,"score")]+=1
            g.events.clear()
            if g.phase=="score" and g.phase_t>1.0: g.after_score()
            n+=1
        print(lv, seed, g.score, g.phase, round(n/120,1))
print(evs)
