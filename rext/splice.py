import subprocess
p='/home/claude/rubenium/Rubenium.py'
s=subprocess.run(["git","-C","/home/claude/rubenium","show","9d6a264:Rubenium.py"],check=True,capture_output=True,text=True).stdout
def rep(a,b):
    global s
    assert a in s, a[:60]
    s=s.replace(a,b,1)
rep('''    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(S(132))
        self.setCursor(Qt.CursorShape.ForbiddenCursor)
        self.setToolTip(tr("Coming this week"))
        self._hover = False''','''    def __init__(self, ctx=None) -> None:
        super().__init__()
        self.ctx = ctx                                  # 11.13: open; click to play
        self.setFixedHeight(S(132))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hover = False''')
rep('''    def mousePressEvent(self, e) -> None:
        e.accept()                                        # not open yet
''','''    def mousePressEvent(self, e) -> None:
        e.accept()
        if self.ctx is not None and e.button() == Qt.MouseButton.LeftButton:
            RxLink.open(self.ctx)                        # 11.13: R-Extraction is open
''')
rep('VERSION_NAME = "11.12.1"', 'VERSION_NAME = "11.13"')
rep('BUILD = "2026.11.30.7"', 'BUILD = "2026.11.30.8"')
rep('''        chip = tr("NEW GAME") if not self._hover else tr("COMING THIS WEEK")''','''        chip = tr("NEW GAME") if not self._hover else tr("PLAY NOW")''')
rep('''        lay.addWidget(ExtractionTeaser())                             # 11.12: the next game, coming this week''','''        lay.addWidget(ExtractionTeaser(self.ctx))                     # 11.13: R-Extraction, click to play''')
rep('''        kl = getattr(ctx, "kart_link", None)
        return kl is not None and kl.alive()''','''        rl = getattr(ctx, "rx_link", None)
        if rl is not None and rl.alive():
            return True
        kl = getattr(ctx, "kart_link", None)
        return kl is not None and kl.alive()''')
rep('''                "gifts": ("Gifts", "Sending items to friends")}''', '''                "gifts": ("Gifts", "Sending items to friends"),
                "extraction": ("R-Extraction", "Raids, shop, Merchant and bank (raids already running can still finish)")}''')
rep('BUILD = "2026.11.30.8"', 'BUILD = "2026.11.30.9"') if False else None
rep('''            log.info("SELFTEST %s (%d problems)", "OK" if not errors else "FAILED", len(errors))
            self.shutdown()''', '''            try:                                    # 11.13: R-Extraction's world, ground painter and 3D sound
                rxw = RxWorld(12345)
                rxc = RxChunks(rxw)
                rxc.paint_now(2, 30, 20.0)
                rxc.close()
                rxa = RxAudio()
                rxa.th.join(20)
                rxa.listener(0, 0)
                rxa.play("shot_ranger", 5, 0)
                rxa.play("far_boom", 300, 0)
                for _ in range(10):
                    rxa.pump()
                log.info("SELFTEST R-Extraction: %d sounds, wave out %s, mixer %s", len(rxa.snd),
                         "open" if rxa.out is not None else "none", "audioop" if _rxa is not None else "python")
                rxa.close()
                if len(rxa.snd) < 40:
                    errors.append(RuntimeError("R-Extraction sounds missing"))
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
                log.exception("SELFTEST R-Extraction failed")
            log.info("SELFTEST %s (%d problems)", "OK" if not errors else "FAILED", len(errors))
            self.shutdown()''')
rep("""NEWS = [        # every version, newest first: (version, [lines]). 10.0: rewritten in plain words, nothing about
    # features that are gone or hidden, and 9.6 to 9.9 between 9.5 and 10.0
""", """NEWS = [        # every version, newest first: (version, [lines]). 10.0: rewritten in plain words, nothing about
    # features that are gone or hidden, and 9.6 to 9.9 between 9.5 and 10.0
""" + '    (\'11.13\', [\n        \'R-Extraction is open (in the casino): climb one long mountain in 5 biomes, loot, and get out before the storm. Extract and you keep everything, die and you lose it all\',\n        \'A whole new look: grass, mud, crops, snow and ice that blend into each other, new trees, rocks, roofs and people, and a closer camera\',\n        \'Nights are really dark: carry a torch or fit a weapon light (F). Bots see your beam, and you see theirs\',\n        \'Weapon attachments: weapon light, laser sight (it reaches your crosshair and cuts recoil), extended mag and suppressor. 2 on main guns, 1 on the pistol and the SMG\',\n        \'Frag grenades. Bots throw them too, fight each other, and leave picked-clean bodies behind. You hear fights far away\',\n        "3D sound: gunshots, grenades and footsteps come from where they happen, far ones muffled and late. Your steps are quiet, everyone else\'s depend on the ground",\n        \'No free map any more: buy a Trail Map for the map and the minimap. The map is detailed, with a grid, a legend and a scale\',\n        \'The Merchant: sell him your loot and haggle, his prices change every day. Shop purchases have an 8% tax\',\n        \'The storm forms on the peak at 6:00 and rolls down, the pads are at the bottom. Boots for mud, snow and ice, a golden safe pocket you lock in, and a minimum loadout for the high biomes\',\n    ]),\n')
import os
extra = open('/home/claude/rubenium/rext/g_extra.py').read() if os.path.exists('/home/claude/rubenium/rext/g_extra.py') else ""
code = "".join(open(f"/home/claude/rubenium/rext/{f}").read() for f in ["a_data.py","b_world.py","c_game.py","d_draw.py","h_audio.py","e_view.py","f_hub.py"]) + extra
marker = '\nif __name__ == "__main__":'
i = s.rindex(marker)
s = s[:i] + "\n" + code + "\n" + s[i:]
open(p,'w').write(s)
print("spliced")
