import load, sys
m=load.load()
pairs=[("NBA","Professional"),("Professional","NBA")]
for a,b in pairs:
    w=0; sc=[]
    for seed in range(1,5):
        g=m.hoops_simulate(a,b,mins=3.0,seed=seed)
        sc.append(tuple(g.score)); w+= g.score[0]>g.score[1]
    print(f"blue {a} vs red {b}: blue wins {w}/4", sc)
