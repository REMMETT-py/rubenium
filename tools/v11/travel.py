import load, sys
path=sys.argv[1] if len(sys.argv)>1 else "/home/claude/rubenium/Rubenium.py"
m=load.load(path)
g=m.HoopsGame(level="Club", mins=2.0, seed=3, humans=(0,))
# skip to play and give ball to player 0
while g.phase!="play": 
    g.step({}); g.events.clear()
g._give(g.players[0]); g.phase="play"
p=g.players[0]; x0,z0=p.x,p.z
I=m.HoopsInput
viol=[]
for i in range(120*16):
    g.step({-1: I(1.0, 0.2, False, False, False, False, None, "", 0)})
    for k,d in g.events:
        if k=="violation": viol.append((round(g.t,1),d))
    g.events.clear()
    if g.phase!="play": break
print("moved", round(m.hyp(p.x-x0,p.z-z0),2), "owner", g.ball.owner, "phase", g.phase, viol[:3], "shotclock", round(g.shot_clock,1))
