import load, sys, itertools, json
m=load.load()
def run(tr, elo, laps=3, seed=5, row=None, consts=None):
    if row: m._BOT_TABLE[-1]=row
    if consts:
        for k,v in consts.items(): setattr(m,k,v)
    r=m.KartRace(tr,laps)
    k=r.add_bot(0,0,elo,seed=seed)
    n=0
    while not k.done and n<120*300:
        r.step({}); n+=1
    return round(k.finish_t,2), k.wall_hits, k.blowups, k.drift_turbos
base=list(m._BOT_TABLE[-1])
cfgs=json.loads(sys.argv[1])
for c in cfgs:
    row=list(base); row[6]=c.get("drift",1.0); row[10]=c["corner"]; row[15]=c["pw"]; row[16]=c["gp"]
    consts={k:v for k,v in c.items() if k.startswith("WC_")}
    res=[run(t,5000,row=tuple(row),consts=consts) for t in range(3)]
    print(c, res)
