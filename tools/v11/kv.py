import load, sys, time
m=load.load()
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPixmap
app=QApplication.instance() or QApplication(sys.argv)
seats=[{"seat":0,"slot":0,"name":"me"},{"seat":1,"slot":1,"name":"friend"},{"seat":3,"slot":2,"bot":True,"seed":4}]
v=m.KartView(0,3,seats,0,bot_seat=3,bot_elo=5000,bot_here=True,go_at=time.monotonic()+0.5)
v.resize(1280,720); v.show(); pm=QPixmap(1280,720)
while not v.tiles.prepare(0.05): pass
t0=time.monotonic(); n=0
while time.monotonic()-t0<6:
    # fake remote friend kart messages at irregular intervals
    if n%9==0:
        k=v.race.karts[1]
        v.net_feed(1, [k.x+5, k.y, k.h, 300.0, 0.0, 0.0, 100, 0, 0, 1.0, 100, 0, 0.0, 0.0], v.race.t-0.1)
    v._tick(); n+=1
    if n%5==0: v.render(pm)
    time.sleep(0.008)
pm.save("/tmp/rt/kart.png")
print("ok race t", round(v.race.t,2), "bot speed", round(v.race.karts[3].speed,1), "delay", round(v.net_delay,3))
