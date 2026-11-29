import load
m=load.load()
for tr in range(3):
  for seed in (1,2,3):
    r=m.KartRace(tr,3)
    a=r.add_bot(0,3,5000,seed=seed)   # WC from the back
    b=r.add_bot(1,0,2500,seed=seed)   # Pro on pole
    c=r.add_bot(2,1,2000,seed=seed)
    r.t=-0.01; n=0
    while not (a.done and b.done and c.done) and n<120*300:
        r.step({}); n+=1
    print(tr, seed, "WC", round(a.finish_t,2), a.wall_hits, a.blowups, "| Pro", round(b.finish_t,2), b.blowups, "| Elite", round(c.finish_t,2), "gap", round(b.finish_t-a.finish_t,2))
