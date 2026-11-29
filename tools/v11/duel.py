import load, sys, time, random, json
m=load.load()
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPixmap
app=QApplication.instance() or QApplication(sys.argv)
for mode in ("vs","coop"):
    h=m.HoopsView("National",1.0,77,"",1); h.set_online("host",mode,"G")
    gst=m.HoopsView("National",1.0,77,"",1); gst.set_online("guest",mode,"H")
    for v in (h,gst): v.resize(1280,720); v.show()
    pm=QPixmap(1280,720)
    q=[]  # (deliver_at, target, payload)
    t_end=time.monotonic()+25; last=0; n=0; seq=[0,0]
    while time.monotonic()<t_end:
        now=time.monotonic()
        h._tick(); gst._tick()
        if now-last>0.05:
            last=now
            for src,dst,i in ((h,gst,0),(gst,h,1)):
                d=src.net_payload(); seq[i]+=1; d["q"]=seq[i]
                q.append((now+random.uniform(0.08,0.25), dst, json.loads(json.dumps(d))))
        for item in [x for x in q if x[0]<=now]:
            q.remove(item); item[1].net_in(item[2])
        n+=1
        if n%10==0: gst.render(pm); h.render(pm)
        time.sleep(0.004)
    print(mode, "host", h.g.phase, h.g.score, "guest", gst.g.phase, gst.g.score, "buf", len(gst.nbuf), "delay", round(gst.net_delay,3), "pred", gst.pred)
    gst.render(pm); pm.save(f"/tmp/rt/guest_{mode}.png")
