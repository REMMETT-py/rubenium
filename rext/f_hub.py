

# ---------------------------------------------------------------------------------------------------- stash, shop, bank
def rx_advice(lo: dict, b: int):
    """How sensible this loadout is for that biome: (0 good, 1 risky, 2 bad, [reasons])."""
    keys = [lo.get(k) for k in ("body", "head", "cloak", "feet") if lo.get(k)]
    ins = sum(rx_item(k).get("ins", 0) for k in keys)
    prot = sum(rx_item(k).get("prot", 0) for k in keys if rx_item(k)["kind"] in ("body", "head"))
    stacks = [s for s in (lo.get("hot") or []) + (lo.get("inv") or []) if s]
    guns = [rx_item(s[0]) for s in stacks if rx_item(s[0])["kind"] == "gun"]
    heals = sum(s[1] for s in stacks if rx_item(s[0])["kind"] in ("heal", "shield"))
    warm = sum(s[1] for s in stacks if rx_item(s[0])["kind"] == "warm")
    ammo = sum(s[1] for s in stacks if s[0] == "ammo")
    out, lvl = [], 0
    cold = RX_BIOMES[b]["cold"]
    if cold > 0.1:
        drain = cold * 1.5 * max(0.12, 1.0 - ins / 110.0)
        secs = 100.0 / drain
        if secs < 150:
            lvl = 2
            out.append(tr("Too cold: at night you'd freeze in about {t}. Wear more insulation.").format(t=rx_fmt_time(secs)))
        elif secs < 330:
            lvl = max(lvl, 1)
            out.append(tr("Cold: at night you'd freeze in about {t}. Bring warmers or tea.").format(t=rx_fmt_time(secs)))
        else:
            out.append(tr("Warm enough: about {t} before freezing at night.").format(t=rx_fmt_time(secs)))
    if not guns:
        lvl = 2
        out.append(tr("No gun in your loadout."))
    else:
        best = max(RX_TIERS.index(g["tier"]) for g in guns)
        if best < b - 1:
            lvl = max(lvl, 1)
            out.append(tr("Your gun is weak for here: bots carry {t} guns or better.").format(t=rx_tier_name(RX_TIERS[min(4, b - 1)])))
        if ammo < 30:
            lvl = max(lvl, 1)
            out.append(tr("Little ammo ({n}).").format(n=ammo))
    if prot < [0, 0, 10, 14, 20][b]:
        lvl = max(lvl, 1)
        out.append(tr("Low protection ({p}%).").format(p=prot))
    if b >= 2 and heals == 0:
        lvl = max(lvl, 1)
        out.append(tr("No healing or shields."))
    if b >= 3 and warm == 0 and ins < 70:
        out.append(tr("Tip: hand warmers or tea help when a fire is far away."))
    feet = rx_item(lo["feet"]) if lo.get("feet") else {}
    need = {1: ("mud", tr("Mud everywhere: mud or rubber boots keep you fast.")),
            3: ("ice", tr("Ice: without crampons or good boots you slide.")),
            4: ("snow", tr("Deep snow: without snow boots you crawl."))}.get(b)
    if need and feet.get(need[0], 0) < 0.5:
        lvl = max(lvl, 1)
        out.append(need[1])
    kit = rx_kit_value(lo)
    if kit < RX_MIN_KIT[b]:
        lvl = 2
        out.insert(0, tr("Not allowed: your loadout must be worth {n} R$ to drop here (yours: {v} R$).").format(
            n=f"{RX_MIN_KIT[b]:,}", v=f"{kit:,}"))
    if not any(s[0] == "tmap" for s in stacks) and not (lo.get("pocket") and lo["pocket"][0] == "tmap"):
        out.append(tr("No map: no minimap and no map screen, just the compass. A Trail Map fixes that."))
    has_light = any(rx_item(s[0])["kind"] == "light" or "m_light" in rx_mods(s) for s in stacks)
    if not has_light:
        out.append(tr("No light: nights are pitch dark. Bring a torch or a weapon light."))
    if b >= 3:
        out.append(tr("The storm forms on the peak at 6:00 and rolls down: the pads are at the bottom."))
    if lvl == 0 and not out:
        out.append(tr("Good to go."))
    return lvl, out


def rx_practice_kit(b: int) -> dict:
    """Practice raids: a fair free kit for the chosen biome."""
    kits = [("vest_f", "beanie", "sneakers", "scout"), ("hunter", "beanie", "mudboots", "ranger"),
            ("alpine", "furhat", "hiking", "ranger"), ("expedition", "insul_helm", "crampons", "longbow"),
            ("arctic", "summit_hood", "expboots", "ranger")]
    body, head, feet, gun = kits[b]
    return {"body": body, "head": head, "cloak": None, "feet": feet,
            "hot": [[gun, 1], ["medkit", 3], ["tea", 2] if b >= 2 else ["bandage", 4]],
            "inv": [["ammo", 150], ["cell", 2], ["torch", 1]] + [None] * (RX_INV - 3), "tokens": []}


def rx_draw_merchant(p, r: QRectF, mood: int, t: float) -> None:
    """Old Ruben, the pawnbroker: a hooded trader under a lantern. His brows drop as his patience runs out."""
    p.save()
    p.setClipRect(r)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor("#2A2118"))
    g.setColorAt(1, QColor("#120E0A"))
    p.fillRect(r, g)
    W_, H_ = r.width(), r.height()
    x0, y0 = r.left(), r.top()
    # shelves with odds and ends
    p.setPen(Qt.PenStyle.NoPen)
    for k in range(3):
        y = y0 + H_ * (0.16 + k * 0.17)
        p.setBrush(QColor("#3A2C1E"))
        p.drawRect(QRectF(x0, y, W_, H_ * 0.025))
        rnd = _rxr.Random(k * 7 + 3)
        x = x0 + S(6)
        while x < x0 + W_ - S(12):
            w = rnd.uniform(S(8), S(20))
            h = rnd.uniform(S(10), S(26))
            p.setBrush(QColor(rnd.choice(["#5A4A38", "#4A5A60", "#6A5030", "#3E4A3A", "#7A6A50"])))
            p.drawRoundedRect(QRectF(x, y - h, w, h), S(2), S(2))
            x += w + rnd.uniform(S(3), S(9))
    # lantern light
    fl = 0.9 + 0.1 * _rxm.sin(t * 7) * _rxm.sin(t * 3.1)
    lx, ly = x0 + W_ * 0.82, y0 + H_ * 0.12
    rg = QRadialGradient(QPointF(lx, ly), W_ * 0.9)
    rg.setColorAt(0, QColor(255, 190, 110, int(120 * fl)))
    rg.setColorAt(0.5, QColor(255, 150, 70, int(40 * fl)))
    rg.setColorAt(1, QColor(255, 120, 40, 0))
    p.setBrush(rg)
    p.drawRect(r)
    p.setBrush(QColor("#2A2A2A"))
    p.drawRect(QRectF(lx - S(1), y0, S(2), ly - y0 - S(8)))
    p.setBrush(QColor(255, 214, 140, int(230 * fl)))
    p.drawRoundedRect(QRectF(lx - S(7), ly - S(9), S(14), S(18)), S(3), S(3))
    # the man: hood and shoulders
    cx = x0 + W_ * 0.46
    body = QPainterPath()
    body.moveTo(x0 - S(10), y0 + H_)
    body.cubicTo(x0 + W_ * 0.05, y0 + H_ * 0.66, cx - W_ * 0.25, y0 + H_ * 0.6, cx, y0 + H_ * 0.6)
    body.cubicTo(cx + W_ * 0.25, y0 + H_ * 0.6, x0 + W_ * 0.9, y0 + H_ * 0.66, x0 + W_ + S(10), y0 + H_)
    body.closeSubpath()
    bg = QLinearGradient(QPointF(x0, y0 + H_ * 0.6), QPointF(x0 + W_, y0 + H_))
    bg.setColorAt(0, QColor("#2F3A2A"))
    bg.setColorAt(1, QColor("#4A5638"))
    p.setBrush(bg)
    p.drawPath(body)
    hood = QPainterPath()
    hood.addEllipse(QPointF(cx, y0 + H_ * 0.43), W_ * 0.26, H_ * 0.25)
    hg = QRadialGradient(QPointF(cx + W_ * 0.1, y0 + H_ * 0.35), W_ * 0.36)
    hg.setColorAt(0, QColor("#55603F"))
    hg.setColorAt(1, QColor("#232A1C"))
    p.setBrush(hg)
    p.drawPath(hood)
    # face in the hood's shadow, lit from the lantern side
    fg = QRadialGradient(QPointF(cx + W_ * 0.06, y0 + H_ * 0.43), W_ * 0.2)
    fg.setColorAt(0, QColor("#B8876A"))
    fg.setColorAt(1, QColor("#5A3E30"))
    p.setBrush(fg)
    p.drawEllipse(QPointF(cx, y0 + H_ * 0.46), W_ * 0.15, H_ * 0.16)
    # beard
    beard = QPainterPath()
    beard.moveTo(cx - W_ * 0.15, y0 + H_ * 0.47)
    beard.cubicTo(cx - W_ * 0.14, y0 + H_ * 0.66, cx + W_ * 0.14, y0 + H_ * 0.66, cx + W_ * 0.15, y0 + H_ * 0.47)
    beard.cubicTo(cx + W_ * 0.08, y0 + H_ * 0.53, cx - W_ * 0.08, y0 + H_ * 0.53, cx - W_ * 0.15, y0 + H_ * 0.47)
    p.setBrush(QColor("#C9C4BA"))
    p.drawPath(beard)
    # eyes and brows: calm, wary, annoyed
    ey = y0 + H_ * 0.43
    for sx in (-1, 1):
        ex = cx + sx * W_ * 0.06
        p.setBrush(QColor("#1A1410"))
        p.drawEllipse(QPointF(ex, ey), W_ * 0.022, H_ * 0.014)
        p.setBrush(QColor(255, 230, 180, 220))
        p.drawEllipse(QPointF(ex + W_ * 0.008, ey - H_ * 0.004), W_ * 0.006, W_ * 0.006)
        tilt = {3: 0.0, 2: 0.012, 1: 0.026, 0: 0.034}.get(max(0, min(3, mood)), 0.0)
        p.setPen(QPen(QColor("#D8D2C6"), max(2.0, W_ * 0.018), cap=Qt.PenCapStyle.RoundCap))
        inner_l = H_ * tilt if sx < 0 else 0.0           # the inner end of each brow drops when he's annoyed
        inner_r = H_ * tilt if sx > 0 else 0.0
        p.drawLine(QPointF(ex - W_ * 0.035, ey - H_ * 0.035 + inner_r), QPointF(ex + W_ * 0.035, ey - H_ * 0.035 + inner_l))
        p.setPen(Qt.PenStyle.NoPen)
    # moustache
    p.setBrush(QColor("#B8B2A6"))
    p.drawEllipse(QPointF(cx - W_ * 0.04, y0 + H_ * 0.5), W_ * 0.05, H_ * 0.015)
    p.drawEllipse(QPointF(cx + W_ * 0.04, y0 + H_ * 0.5), W_ * 0.05, H_ * 0.015)
    # the counter and his scales
    p.setBrush(QColor("#3B2A1A"))
    p.drawRect(QRectF(x0, y0 + H_ * 0.84, W_, H_ * 0.16))
    p.setBrush(QColor("#5A4228"))
    p.drawRect(QRectF(x0, y0 + H_ * 0.84, W_, H_ * 0.025))
    sxs = x0 + W_ * 0.16
    p.setPen(QPen(QColor("#C9A64E"), S(2)))
    p.drawLine(QPointF(sxs, y0 + H_ * 0.84), QPointF(sxs, y0 + H_ * 0.72))
    p.drawLine(QPointF(sxs - S(16), y0 + H_ * 0.73), QPointF(sxs + S(16), y0 + H_ * 0.73))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#C9A64E"))
    for d in (-1, 1):
        p.drawChord(QRectF(sxs + d * S(16) - S(8), y0 + H_ * 0.73, S(16), S(10)), 180 * 16, 180 * 16)
    p.restore()
    p.setPen(QPen(QColor(255, 255, 255, 30), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(r)


class RxHub(QWidget):
    """Everything around a raid: your loadout and stash, the shop, the bank, then the drop-zone picker."""
    TABS = ["raid", "shop", "sell", "merchant", "bank"]

    def __init__(self, link) -> None:
        super().__init__()
        self.link = link
        self.ctx = link.ctx
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.data = None
        self.practice = False
        self.msg = ""
        self.tab = "raid"
        self.cat = "gun"
        self.lo = {"body": None, "head": None, "cloak": None, "feet": None, "pocket": None, "hot": [None] * RX_HOT, "inv": [None] * RX_INV, "tokens": []}
        self.view = None
        self.picking = False
        self.pick = 0
        self.preview = None
        self.busy = False
        self.mouse = QPointF()
        self.hits = []
        self.scroll = 0
        self.t = 0.0
        self.tm = QTimer(self)
        self.tm.setInterval(33)
        self.tm.timeout.connect(self._anim)
        self.tm.start()
        self.preview_imgs = {}
        self.deal = None                     # the Merchant's current deal (from the server)
        self.m_sel = None                    # the item you are trying to sell him
        self.m_n = 1
        self.m_ask = 0
        self.m_line = ""
        self.locked = False
        self._load()

    def _anim(self) -> None:
        self.t += 0.033
        if self.view is None and self.isVisible():
            self.update()

    # -- server
    def _load(self) -> None:
        self.msg = tr("Loading your stash…")

        def back(ok, data) -> None:
            if ok and isinstance(data, dict):
                self.data = data
                self.practice = False
                self.msg = ""
                if data.get("live"):
                    self.msg = tr("A raid of yours was left unfinished: it counts as lost when you deploy again.")
                self._fit_loadout()
            else:
                self.practice = True
                self.data = None
                txt = str(data)
                self.locked = "rb_feature_locked" in txt or "rb_lockdown" in txt
                self.msg = tr("R-Extraction is locked by the admins right now: practice raids only (free kit, no rewards).") \
                    if self.locked else tr("The server isn't ready for R-Extraction yet: practice raids only (free kit, no rewards).")
                self.lo = {"body": "hunter", "head": "beanie", "cloak": None, "feet": "hiking",
                           "hot": [["ranger", 1], ["medkit", 2], ["warmers", 2]], "inv": [["ammo", 120]] + [None] * 11,
                           "tokens": []}
            self.update()
        try:
            self.ctx.econ.call("rb_ext_state", {}, back)
        except Exception:  # noqa: BLE001
            back(False, "offline")

    def _call(self, fn, args, then=None) -> None:
        if self.busy:
            return
        self.busy = True

        def back(ok, data) -> None:
            self.busy = False
            if ok and isinstance(data, dict):
                self.data.update(data)
                self._fit_loadout()
                if then:
                    then(data)
            else:
                msg = str(data)
                if "rb_ext_cap" in msg:
                    msg = tr("Daily limit reached: you can take out more coins tomorrow.")
                elif "rb_ext_kit" in msg:
                    msg = tr("Your loadout is too light for this biome")
                elif "rb_not_enough" in msg:
                    msg = tr("Not enough")
                elif "rb_ext_cool" in msg:
                    msg = tr("The Merchant won't talk to you for a minute or two.")
                elif "rb_ext_merchant_cap" in msg:
                    msg = tr("The Merchant has paid you all he will today. Come back tomorrow.")
                elif "rb_ext_deal_gone" in msg:
                    msg = tr("That deal is off: ask him again.")
                    self.deal = None
                elif "rb_feature_locked" in msg or "rb_lockdown" in msg:
                    msg = tr("R-Extraction is locked by the admins right now.")
                self.ctx.toast(msg, "warn")
            self.update()
        self.ctx.econ.call(fn, args, back)

    def stash(self) -> dict:
        out = {}
        for k, n in (self.data or {}).get("stash", []):
            out[k] = out.get(k, 0) + int(n)
        return out

    def free(self) -> dict:
        """The stash minus what is already in the loadout."""
        s = self.stash()
        for k in ("body", "head", "cloak", "feet"):
            if self.lo[k]:
                s[self.lo[k]] = s.get(self.lo[k], 0) - 1
        for st in self.lo["hot"] + self.lo["inv"] + [self.lo.get("pocket")]:
            if st:
                s[st[0]] = s.get(st[0], 0) - st[1]
                for m in rx_mods(st):
                    s[m] = s.get(m, 0) - 1
        for t in self.lo["tokens"]:
            s[t] = s.get(t, 0) - 1
        return {k: v for k, v in s.items() if v > 0}

    def _fit_loadout(self) -> None:
        """After the stash changed: drop from the loadout whatever is no longer there."""
        if self.practice:
            return
        s = self.stash()
        for k in ("body", "head", "cloak", "feet"):
            if self.lo[k]:
                if s.get(self.lo[k], 0) > 0:
                    s[self.lo[k]] -= 1
                else:
                    self.lo[k] = None
        for bag in (self.lo["hot"], self.lo["inv"]):
            for i, st in enumerate(bag):
                if st:
                    have = s.get(st[0], 0)
                    if have <= 0:
                        bag[i] = None
                    else:
                        st[1] = min(st[1], have)
                        s[st[0]] = have - st[1]
                        mods = rx_mods(st)
                        for m in list(mods):
                            if s.get(m, 0) > 0:
                                s[m] -= 1
                            else:
                                mods.remove(m)
        pk = self.lo.get("pocket")
        if pk:
            if s.get(pk[0], 0) <= 0:
                self.lo["pocket"] = None
            else:
                pk[1] = min(pk[1], s[pk[0]])
        self.lo["tokens"] = [t for t in self.lo["tokens"] if s.get(t, 0) > 0]

    def add_to_loadout(self, key: str, pocket: bool = False) -> None:
        if self.practice:
            return
        free = self.free()
        n = free.get(key, 0)
        if n <= 0:
            return
        it = rx_item(key)
        k = it["kind"]
        if pocket and k != "token":
            self.lo["pocket"] = [key, min(n, it["stack"])]
        elif k == "token":
            if len(self.lo["tokens"]) >= RX_MAX_TOKENS:
                self.ctx.toast(tr("At most {n} tokens per raid").format(n=RX_MAX_TOKENS), "warn")
                return
            if key in self.lo["tokens"]:
                self.ctx.toast(tr("Only one of each token per raid"), "warn")
                return
            self.lo["tokens"].append(key)
        elif k in ("body", "head", "cloak", "feet"):
            self.lo[k] = key
        elif k == "mod":
            guns = [st for st in self.lo["hot"] + self.lo["inv"] if st and rx_item(st[0])["kind"] == "gun"]
            target = next((st for st in guns if rx_can_mod(st, key)), None)
            if target is None:
                self.ctx.toast(tr("No gun in your loadout has a free slot for that (main guns take 2, pistol and SMG 1)")
                               if guns else tr("Put a gun in your loadout first, then click an attachment to fit it"), "warn")
                return
            rx_attach(target, key)
            self.ctx.toast(tr("{m} fitted to the {g}").format(m=tr(it["name"]), g=tr(rx_item(target[0])["name"])), "ok")
        else:
            take = min(n, it["stack"])
            for bag in ((self.lo["hot"], self.lo["inv"]) if k in ("gun", "heal", "shield", "warm", "rod") else
                        (self.lo["inv"], self.lo["hot"])):
                for st in bag:
                    if st and st[0] == key and st[1] < it["stack"]:
                        add = min(take, it["stack"] - st[1])
                        st[1] += add
                        take -= add
                for i in range(len(bag)):
                    if take > 0 and bag[i] is None:
                        bag[i] = [key, take]
                        take = 0
                if take <= 0:
                    break
            if take > 0:
                self.ctx.toast(tr("Your bag is full"), "warn")
        self.update()

    def loadout_json(self) -> dict:
        def one(s):
            if not s:
                return None
            out = [s[0], int(s[1])]
            if rx_item(s[0])["kind"] == "gun":
                out += [rx_mag(s), list(rx_mods(s))]
            return out
        return {"body": self.lo["body"], "head": self.lo["head"], "cloak": self.lo["cloak"], "feet": self.lo["feet"],
                "hot": [one(s) for s in self.lo["hot"]],
                "inv": [one(s) for s in self.lo["inv"]],
                "pocket": list(self.lo["pocket"]) if self.lo.get("pocket") else None}

    def loadout_value(self) -> int:
        v = 0
        for k in ("body", "head", "cloak", "feet"):
            if self.lo[k]:
                v += rx_item(self.lo[k])["price"]
        for st in self.lo["hot"] + self.lo["inv"]:
            if st:
                v += rx_item(st[0])["price"] * st[1] + sum(rx_item(m)["price"] for m in rx_mods(st))
        return v

    # -- deploy
    def deploy(self) -> None:
        b = self.pick
        if not self.practice and rx_kit_value(self.loadout_json()) < RX_MIN_KIT[b]:
            self.ctx.toast(tr("Your loadout is too light for this biome"), "warn")
            return
        if self.practice:
            run = {"seed": _rxr.randint(1, 2 ** 31 - 1), "biome": b, "loadout": self.loadout_json(), "tokens": [],
                   "practice": True}
            return self._start(run)
        if self.busy:
            return
        lo = self.loadout_json()
        toks = list(self.lo["tokens"])

        def go(d) -> None:
            run = {"seed": int(d.get("seed") or 1), "biome": b, "loadout": lo, "tokens": toks, "run": d.get("run")}
            self.lo = {"body": None, "head": None, "cloak": None, "feet": None, "pocket": None, "hot": [None] * RX_HOT, "inv": [None] * RX_INV,
                       "tokens": []}
            self._start(run)
        self._call("rb_ext_deploy", {"biome": b, "loadout": lo, "tokens": toks}, go)

    def _start(self, run) -> None:
        self.picking = False
        self.preview = None
        self.view = RxView(self, run)
        self.view.setGeometry(self.rect())
        self.view.show()
        self.view.setFocus()
        self.link.in_raid = True

    def resizeEvent(self, _e) -> None:
        if self.view is not None:
            self.view.setGeometry(self.rect())

    def raid_over(self, view, game) -> None:
        run = view.run
        ok = game.done == "extract"
        if run.get("practice"):
            view.result = [(tr("Practice raid: nothing is kept"), "#FFC94A")] if ok else \
                [(tr("Practice raid: nothing was lost"), "#8B95A8")]
            if not ok and game.kept_on_death():
                view.result.append((tr("(In a real raid your safe pocket would keep: {i})").format(
                    i=tr(rx_item(game.kept_on_death()[0][0])["name"])), "#FFC94A"))
            return
        haul = game.haul() if ok else game.kept_on_death()
        tries = [0]

        def back(ok_, data) -> None:
            if ok_ and isinstance(data, dict):
                if self.data is not None:
                    self.data.update(data)
                if data.get("rejected"):
                    view.result = [(tr("The server couldn't accept this haul."), "#FF5A5F")]
                elif ok:
                    gained = int(data.get("gained") or 0)
                    paid = int(data.get("paid") or 0)
                    view.result = [(tr("+{p} R-Dollars in cash").format(p=f"{paid:,}"), "#7CE08A"),
                                   (tr("Everything else went to your stash (gained {g} R$ of loot)").format(g=f"{gained:,}"),
                                    "#C9D1DE")]
                    if data.get("bonus"):
                        view.result.append((tr("Fortune's Favour: +{b} R$").format(b=data["bonus"]), "#FFC94A"))
                else:
                    view.result = []
                    kept = game.kept_on_death()
                    if kept:
                        view.result = [(tr("Your safe pocket kept: {i}").format(i=tr(rx_item(kept[0][0])["name"])), "#FFC94A")]
            else:
                tries[0] += 1
                if tries[0] < 8:
                    QTimer.singleShot(4000, send)
                else:
                    view.result = [(tr("Couldn't reach the server. Your raid will be checked next time."), "#FFA726")]
            view.update()

        def send() -> None:
            self.ctx.econ.call("rb_ext_finish", {"run": run.get("run"), "outcome": "extract" if ok else (game.done or "dead"),
                                                 "haul": haul, "deepest": int(game.deepest), "kills": int(game.kills)}, back)
        send()

    def close_raid(self) -> None:
        if self.view is not None:
            self.view.shutdown()
            self.view.hide()
            self.view.deleteLater()
            self.view = None
        self.link.in_raid = False
        self.tab = "raid"
        if not self.practice:
            self._load()
        self.setFocus()
        self.update()

    def ask_abandon(self) -> None:
        view = self.view
        if view is None:
            return

        def go() -> None:
            if view.game.done is None:
                view.game.done = "dead"
                view.game.me.killer = tr("leaving")
        try:
            self.ctx.window.confirm(tr("Leave the raid? Everything you carry is lost."), go, yes=tr("Leave"),
                                    on_no=lambda: view.setFocus())
        except Exception:  # noqa: BLE001
            go()

    # -- clicks
    def mouseMoveEvent(self, e) -> None:
        self.mouse = e.position()
        self.update()

    def wheelEvent(self, e) -> None:
        self.scroll = max(0, self.scroll + (S(60) if e.angleDelta().y() < 0 else -S(60)))
        self.update()

    def mousePressEvent(self, e) -> None:
        pos = e.position()
        right = e.button() == Qt.MouseButton.RightButton
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        for r, act in reversed(self.hits):
            if r.contains(pos):
                act(right, shift)
                self.update()
                return
        if self.preview is not None:
            self.preview = None
            self.update()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape:
            if self.preview is not None:
                self.preview = None
            elif self.picking:
                self.picking = False
            self.update()
            return
        super().keyPressEvent(e)

    def _hit(self, r: QRectF, act) -> None:
        self.hits.append((r, act))

    def _btn(self, p, r: QRectF, text: str, kind="ghost", enabled=True, act=None, px=12) -> None:
        hov = r.contains(self.mouse) and enabled
        if kind == "gold":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#E8B04A") if enabled else QColor(232, 176, 74, 70))
            if hov:
                p.setBrush(QColor("#F2C46A"))
            p.drawRoundedRect(r, S(4), S(4))
            rx_text(p, text, r.center().x(), r.top(), px, "#0B0E14", True, "c", int(r.width()), int(r.height()))
        else:
            p.setPen(QPen(QColor(255, 255, 255, 60 if not hov else 140), S(1.2)))
            p.setBrush(QColor(255, 255, 255, 16 if not hov else 30))
            p.drawRoundedRect(r, S(4), S(4))
            rx_text(p, text, r.center().x(), r.top(), px, "#E9EDF4" if enabled else "#6B7385", True, "c", int(r.width()),
                    int(r.height()))
        if enabled and act is not None:
            self._hit(r, lambda _r, _s: act())

    # ------------------------------------------------------------------------------------------------ painting
    def paintEvent(self, _e) -> None:
        if self.view is not None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        g = QLinearGradient(0, 0, 0, H)
        g.setColorAt(0, QColor("#121722"))
        g.setColorAt(1, QColor("#0A0D13"))
        p.fillRect(self.rect(), g)
        self.hits = []
        if self.picking:
            self._paint_pick(p, W, H)
            p.end()
            return
        # header
        p.fillRect(QRectF(0, 0, W, S(58)), QColor(8, 10, 14, 200))
        p.fillRect(QRectF(0, S(58), W, 1), QColor(255, 255, 255, 18))
        rx_label(p, "R-Extraction", S(22), S(16), RX_ACC, 14, "l", S(240))
        x = S(230)
        for t, nm in (("raid", tr("Loadout")), ("shop", tr("Shop")), ("sell", tr("Sell")), ("merchant", tr("Merchant")),
                      ("bank", tr("Bank"))):
            w = max(S(86), QFontMetrics(font(11, QFont.Weight.Bold)).horizontalAdvance(nm) + S(30))
            r = QRectF(x, S(12), w, S(40))
            sel = self.tab == t
            hov = r.contains(self.mouse)
            if sel or hov:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 14 if sel else 8))
                p.drawRect(r)
            if sel:
                p.fillRect(QRectF(r.left() + S(8), r.bottom() - S(3), r.width() - S(16), S(3)), QColor(RX_ACC))
            rx_text(p, nm, r.center().x(), r.top(), 11, RX_ACC if sel else "#C9D1DE", True, "c", w, S(38))
            self._hit(r, lambda _r, _s, t=t: self._set_tab(t))
            x += w + S(4)
        d = self.data or {}
        rx_text(p, f"{int(d.get('coins') or 0):,}  " + tr("coins"), W - S(22), S(8), 11, "#E8B04A", True, "r", S(220))
        rx_text(p, f"{int(d.get('dollars') or 0):,}  R$", W - S(22), S(26), 15, "#7CE08A", True, "r", S(220))
        if self.msg:
            rx_text(p, self.msg, S(22), S(62), 10.5, "#FFA726", True, "l", W - S(44))
        top = S(84)
        if self.tab == "raid":
            self._paint_raid(p, W, H, top)
        elif self.tab in ("shop", "sell"):
            self._paint_shop(p, W, H, top)
        elif self.tab == "merchant":
            self._paint_merchant(p, W, H, top)
        else:
            self._paint_bank(p, W, H, top)
        p.end()

    def _set_tab(self, t) -> None:
        self.tab = t
        self.scroll = 0

    def _paint_raid(self, p, W, H, top) -> None:
        sz, gap = S(64), S(8)
        x0 = S(22)
        rx_text(p, tr("YOUR RAID LOADOUT"), x0, top, 11, "#8B95A8", True)
        rx_text(p, tr("Click a stash item to bring it, Shift+click for the safe pocket; click it here to put it back."), x0, top + S(18), 10.5,
                "#6B7385", False, "l", S(560))

        y = top + S(52)
        for k, (nm, lab) in enumerate((("body", tr("Body")), ("head", tr("Head")), ("cloak", tr("Cloak")), ("feet", tr("Feet")))):
            r = QRectF(x0 + k * (sz + gap), y, sz, sz)
            st = [self.lo[nm], 1] if self.lo[nm] else None
            rx_slot(p, r, st, r.contains(self.mouse), lab)
            if st and not self.practice:
                self._hit(r, lambda _r, _s, nm=nm: self._unequip(nm))
        y2 = y + sz + S(30)
        rx_text(p, tr("HOTBAR"), x0, y2 - S(18), 9.5, "#8B95A8", True)
        for i in range(RX_HOT):
            r = QRectF(x0 + i * (sz + gap), y2, sz, sz)
            rx_slot(p, r, self.lo["hot"][i], r.contains(self.mouse), str(i + 1))
            if self.lo["hot"][i] and not self.practice:
                self._hit(r, lambda right, _s, i=i: self._remove("hot", i, right))
        y3 = y2 + sz + S(30)
        rx_text(p, tr("BAG  (4 rows of 3)"), x0, y3 - S(18), 9.5, "#8B95A8", True)
        for i in range(RX_INV):
            r = QRectF(x0 + (i % 3) * (sz + gap), y3 + (i // 3) * (sz + gap), sz, sz)
            rx_slot(p, r, self.lo["inv"][i], r.contains(self.mouse))
            if self.lo["inv"][i] and not self.practice:
                self._hit(r, lambda right, _s, i=i: self._remove("inv", i, right))
        # the safe pocket
        xp = x0 + 3 * (sz + gap) + S(6)
        pr = QRectF(xp, y2, sz, sz)
        rx_pocket_slot(p, pr, self.lo.get("pocket"), False, pr.contains(self.mouse))
        rx_text(p, tr("SAFE POCKET"), xp, y2 - S(18), 9.5, "#FFC94A", True)
        if self.lo.get("pocket") and not self.practice:
            self._hit(pr, lambda _r, _s: self.lo.__setitem__("pocket", None))
        tr_ = QRectF(x0 + 3 * (sz + gap) + S(6), y2 + sz + S(12), S(300), S(82))
        rx_panel(p, tr_, 0.6, S(10), "#6B5A2A")
        p.setFont(font(10))
        p.setPen(QColor("#E0C888"))
        p.drawText(tr_.adjusted(S(12), S(10), -S(12), -S(8)), int(Qt.TextFlag.TextWordWrap),
                   tr("Shift+click a stash item to put it in the golden safe pocket. In the raid, open your backpack and lock it in: "
                      "once locked you keep it even if you die, but it can't be moved, used or swapped."))
        ar = QRectF(tr_.left(), tr_.bottom() + S(10), tr_.width(), S(64))
        rx_panel(p, ar, 0.5)
        p.setFont(font(10))
        p.setPen(QColor("#AEB6C4"))
        p.drawText(ar.adjusted(S(12), S(8), -S(12), -S(6)), int(Qt.TextFlag.TextWordWrap),
                   tr("Attachments: click one in the stash to fit it to a gun in your loadout. Right click the gun to take them "
                      "off. Main guns take 2, the pistol and the SMG 1."))
        # tokens
        xt = x0 + 4 * (sz + gap) + S(24)
        rx_text(p, tr("TOKENS (max 2, used up)"), xt, y - S(18), 9.5, "#8B95A8", True)
        for i in range(RX_MAX_TOKENS):
            r = QRectF(xt, y + i * (sz + gap), sz, sz)
            tk = self.lo["tokens"][i] if i < len(self.lo["tokens"]) else None
            rx_slot(p, r, [tk, 1] if tk else None, r.contains(self.mouse))
            if tk:
                it = rx_item(tk)
                rx_text(p, tr(it["name"]), r.right() + S(8), r.top() + S(8), 10.5, rx_tier_col(it["tier"]).name(), True,
                        "l", S(170))
                rx_text(p, tr(it["desc"]), r.right() + S(8), r.top() + S(28), 9.5, "#C9D1DE", False, "l", S(170))
                self._hit(r, lambda _r, _s, i=i: self._untoken(i))
        # summary + go
        yb = y3 + 4 * (sz + gap) + S(6)
        lo = self.loadout_json()
        ins = sum(rx_item(k).get("ins", 0) for k in (lo["body"], lo["head"], lo["cloak"], lo["feet"]) if k)
        prot = sum(rx_item(k).get("prot", 0) for k in (lo["body"], lo["head"]) if k)
        rx_text(p, tr("Protection {p}%  ·  Insulation {i}  ·  Worth {v} R$").format(p=prot, i=ins, v=f"{self.loadout_value():,}"),
                x0, yb, 11, "#C9D1DE", True, "l", S(460))
        rx_text(p, tr("Die and you lose all of it. Extract and you keep everything you carry."), x0, yb + S(20), 10,
                "#FFA726", False, "l", S(460))
        self._btn(p, QRectF(x0, yb + S(46), S(300), S(46)), tr("CHOOSE DROP ZONE") if not self.practice else
                  tr("PRACTICE: CHOOSE DROP ZONE"), "gold", True, self._open_pick, 14)
        # stash on the right
        sx = S(600)
        if W - sx < S(300):
            return
        rx_text(p, tr("STASH") + ("" if self.practice else f"  ·  {len(self.stash())} / {int((self.data or {}).get('slots') or 80)}"),
                sx, top, 11, "#8B95A8", True)
        free = self.free()
        keys = sorted(free, key=lambda k: (["gun", "body", "head", "feet", "cloak", "heal", "shield", "warm", "ammo", "rod", "token",
                                             "wood", "cash", "valuable", "fish"].index(rx_item(k)["kind"])
                                            if rx_item(k)["kind"] in ("gun", "body", "head", "feet", "cloak", "heal", "shield", "warm",
                                                                      "ammo", "rod", "token", "wood", "cash", "valuable", "fish") else 99,
                                            -RX_TIERS.index(rx_item(k)["tier"])))
        cols = max(1, int((W - sx - S(22)) // (sz + gap)))
        p.save()
        area = QRectF(sx, top + S(24), W - sx - S(16), H - top - S(40))
        p.setClipRect(area)
        maxs = max(0, (len(keys) // cols + 1) * (sz + gap) - int(area.height()))
        self.scroll = min(self.scroll, maxs)
        hover_st = None
        for i, k in enumerate(keys):
            r = QRectF(sx + (i % cols) * (sz + gap), area.top() + (i // cols) * (sz + gap) - self.scroll, sz, sz)
            if r.bottom() < area.top() or r.top() > area.bottom():
                continue
            st = [k, free[k]]
            hov = r.contains(self.mouse) and area.contains(self.mouse)
            rx_slot(p, r, st, hov)
            if hov:
                hover_st = st
            if area.contains(r.center()):
                self._hit(r, lambda _r, sh, k=k: self.add_to_loadout(k, pocket=sh))
        p.restore()
        if not keys:
            rx_text(p, tr("Your stash is empty: buy gear in the Shop."), sx, top + S(40), 12, "#8B95A8", False, "l", S(400))
        if hover_st is not None:
            self._tip(p, hover_st)

    def _tip(self, p, st) -> None:
        it = rx_item(st[0])
        lines = []
        k = it["kind"]
        if k == "gun":
            lines.append(tr("{d} dmg · {r} rpm · range {g} m · mag {m}").format(d=it["dmg"] * it["pellets"], r=it["rpm"],
                                                                                g=it["range"], m=it["mag"]))
        elif k in ("body", "head"):
            lines.append(tr("Protection {p}% · insulation {i}").format(p=it.get("prot", 0), i=it.get("ins", 0)))
            if it.get("spd", 1.0) < 1.0:
                lines.append(tr("Speed ×{s}").format(s=it["spd"]))
        elif k == "cloak":
            lines.append(tr("Hides you {h}% better on matching ground").format(h=int(it["hide"] * 100)))
        elif k == "feet":
            lines += rx_boot_lines(it)
        elif k == "token":
            lines.append(tr(it["desc"]))
        elif k in ("heal", "shield", "warm"):
            lines.append(tr("+{a} · {u} s to use").format(a=it["amount"], u=it["use"]))
        elif it.get("use_desc"):
            lines.append(tr(it["use_desc"]))
        if k == "gun" and len(st) > 0:
            lines.append(tr("Attachment slots: {n}").format(n=rx_mod_slots(st[0])))
        if it["price"]:
            lines.append(tr("Shop price {v} R$").format(v=f"{it['price']:,}"))
        if it["sell"]:
            lines.append(tr("Sells for {v} R$ each").format(v=it["sell"]))
        w, h = S(260), S(32) + S(18) * len(lines)
        x = min(self.width() - w - S(10), self.mouse.x() + S(16))
        y = min(self.height() - h - S(10), self.mouse.y() + S(16))
        rx_panel(p, QRectF(x, y, w, h), 0.97, S(10), rx_tier_col(it["tier"]).name())
        rx_text(p, tr(it["name"]) + "  ·  " + rx_tier_name(it["tier"]), x + S(12), y + S(6), 11.5,
                rx_tier_col(it["tier"]).name(), True, "l", w)
        for i, ln in enumerate(lines):
            rx_text(p, ln, x + S(12), y + S(28) + i * S(18), 10, "#C9D1DE", False, "l", w - S(20))

    def _unequip(self, nm) -> None:
        self.lo[nm] = None

    def _remove(self, bag, i, right=False) -> None:
        st = self.lo[bag][i]
        if right and st and rx_mods(st):
            st[3] = []                                  # right click a gun: its attachments go back to the stash
            return
        self.lo[bag][i] = None

    def _untoken(self, i) -> None:
        if i < len(self.lo["tokens"]):
            self.lo["tokens"].pop(i)

    def _open_pick(self) -> None:
        self.picking = True
        self.preview = None

    SHOP_CATS = [("gun", "Weapons"), ("mod", "Attachments"), ("body", "Armour"), ("head", "Headgear"), ("feet", "Boots"),
                 ("cloak", "Cloaks"), ("heal", "Health & shields"), ("warm", "Warmth"), ("rod", "Tools & ammo"),
                 ("token", "Tokens")]

    def taxed(self, price: int) -> int:
        tax = float((self.data or {}).get("tax") or 0)
        return int(_rxm.ceil(price * (1 + tax) - 1e-9))

    def _paint_shop(self, p, W, H, top) -> None:
        sell = self.tab == "sell"
        if self.practice:
            rx_text(p, tr("The shop opens once the server update is in."), S(22), top + S(10), 13, "#8B95A8", True, "l", W)
            return
        x = S(22)
        if not sell:
            for key, nm in self.SHOP_CATS:
                w = QFontMetrics(font(11, QFont.Weight.Bold)).horizontalAdvance(tr(nm)) + S(26)
                r = QRectF(x, top, w, S(28))
                on = self.cat == key
                p.setPen(QPen(QColor("#FFC94A") if on else QColor(255, 255, 255, 40), S(1.2)))
                p.setBrush(QColor(255, 201, 74, 36) if on else QColor(255, 255, 255, 8))
                p.drawRoundedRect(r, S(14), S(14))
                rx_text(p, tr(nm), r.center().x(), r.top(), 11, "#FFC94A" if on else "#C9D1DE", True, "c", w, S(28))
                self._hit(r, lambda _r, _s, key=key: self._set_cat(key))
                x += w + S(6)
            cats = {"heal": ("heal", "shield"), "rod": ("rod", "ammo", "tool", "light", "throw")}.get(self.cat, (self.cat,))
            items = [it for it in RX_ITEMS.values() if it["kind"] in cats and it["price"] > 0]
            items.sort(key=lambda it: (RX_TIERS.index(it["tier"]), it["price"]))
            tax = float((self.data or {}).get("tax") or 0)
            note = (tr("Click to buy one · Shift+click to buy five") if self.cat != "token" else
                    tr("Tokens: one raid each, at most 2 per raid. Treat yourself now and then.")) + \
                ("   ·   " + tr("Prices include the {t}% shop tax").format(t=int(round(tax * 100))) if tax else "")
        else:
            free = self.stash()
            items = [rx_item(k) for k in free if rx_item(k)["sell"] > 0 and rx_item(k)["kind"] != "token"]
            items.sort(key=lambda it: -it["sell"] * free.get(it["key"], 0))
            note = tr("Click to sell one · Shift+click to sell them all")
        rx_text(p, note, S(22), top + S(34), 10.5, "#8B95A8", False, "l", W)
        cw, ch, gap = S(214), S(104), S(10)
        cols = max(1, int((W - S(44) + gap) // (cw + gap)))
        area = QRectF(S(22), top + S(58), W - S(38), H - top - S(70))
        p.save()
        p.setClipRect(area)
        maxs = max(0, ((len(items) + cols - 1) // cols) * (ch + gap) - int(area.height()))
        self.scroll = min(self.scroll, maxs)
        dollars = int((self.data or {}).get("dollars") or 0)
        have = self.stash()
        for i, it in enumerate(items):
            r = QRectF(area.left() + (i % cols) * (cw + gap), area.top() + (i // cols) * (ch + gap) - self.scroll, cw, ch)
            if r.bottom() < area.top() or r.top() > area.bottom():
                continue
            col = rx_tier_col(it["tier"])
            hov = r.contains(self.mouse)
            p.setPen(QPen(alpha(col, 0.9 if hov else 0.45), S(1.4)))
            p.setBrush(QColor(22, 27, 36, 240))
            p.drawRoundedRect(r, S(10), S(10))
            rx_item_icon(p, it["key"], QRectF(r.left() + S(8), r.top() + S(10), S(52), S(46)))
            rx_text(p, tr(it["name"]), r.left() + S(66), r.top() + S(8), 11.5, "#FFFFFF", True, "l", int(cw - S(72)))
            rx_text(p, rx_tier_name(it["tier"]), r.left() + S(66), r.top() + S(28), 9.5, col.name(), True, "l", S(120))
            k = it["kind"]
            if k == "gun":
                info = tr("{d} dmg · {r} rpm · {g} m").format(d=it["dmg"] * it["pellets"], r=it["rpm"], g=it["range"])
            elif k in ("body", "head"):
                info = tr("Prot {p}% · Ins {i}").format(p=it.get("prot", 0), i=it.get("ins", 0)) + \
                    (f" · ×{it['spd']}" if it.get("spd", 1.0) < 1.0 else "")
            elif k == "token":
                info = tr(it["desc"])
            elif k == "cloak":
                info = tr("Hide {h}% on its ground").format(h=int(it["hide"] * 100))
            elif k == "feet":
                info = " · ".join(rx_boot_lines(it)[:2])
            elif k in ("heal", "shield", "warm"):
                info = tr("+{a} in {u} s").format(a=it["amount"], u=it["use"])
            elif it.get("use_desc"):
                info = tr(it["use_desc"])
            elif k == "throw":
                info = tr("{d} damage · {r} m blast").format(d=it["dmg"], r=it["radius"])
            else:
                info = ""
            rx_text(p, info, r.left() + S(10), r.top() + S(58), 9.5, "#C9D1DE", False, "l", int(cw - S(20)))
            if sell:
                n = have.get(it["key"], 0)
                rx_text(p, tr("×{n} in stash").format(n=n), r.left() + S(10), r.bottom() - S(26), 10, "#8B95A8", True, "l", S(120))
                rx_text(p, f"+{it['sell']:,} R$", r.right() - S(10), r.bottom() - S(26), 12, "#7CE08A", True, "r", S(120))
                self._hit(r, lambda _r, s, it=it, n=n: self._call("rb_ext_sell", {"item": it["key"], "n": n if s else 1}))
            else:
                pt = self.taxed(it["price"])
                ok = dollars >= pt
                rx_text(p, f"{pt:,} R$", r.right() - S(10), r.bottom() - S(30), 12, "#7CE08A" if ok else "#FF7A6A",
                        True, "r", S(120))
                if pt != it["price"]:
                    rx_text(p, tr("incl. tax"), r.right() - S(10), r.bottom() - S(15), 8, "#6B7385", False, "r", S(80))
                if have.get(it["key"]):
                    rx_text(p, tr("own {n}").format(n=have[it["key"]]), r.left() + S(10), r.bottom() - S(26), 10, "#8B95A8",
                            True, "l", S(100))
                self._hit(r, lambda _r, s, it=it: self._call("rb_ext_buy", {"item": it["key"], "n": 5 if s else 1}))
        p.restore()
        if not items:
            rx_text(p, tr("Nothing to sell yet."), area.left(), area.top() + S(10), 12, "#8B95A8", False, "l", S(300))

    def _set_cat(self, key) -> None:
        self.cat = key
        self.scroll = 0

    def _paint_bank(self, p, W, H, top) -> None:
        if self.practice:
            rx_text(p, tr("The bank opens once the server update is in."), S(22), top + S(10), 13, "#8B95A8", True, "l", W)
            return
        d = self.data or {}
        rin = float(d.get("in_rate") or 1.0)
        rout = float(d.get("out_rate") or 1.25)
        fee = float(d.get("out_fee") or 0.04)
        cap = int(d.get("out_cap") or 0)
        used = int(d.get("out_used") or 0)
        cw = min(S(420), (W - S(66)) / 2)
        for side in (0, 1):
            r = QRectF(S(22) + side * (cw + S(22)), top, cw, S(300))
            rx_panel(p, r, 0.9, S(14))
            if side == 0:
                rx_text(p, tr("COINS → R-DOLLARS"), r.left() + S(18), r.top() + S(14), 13, "#FFC94A", True)
                rx_text(p, tr("1 coin = {r} R$ · no fee").format(r=f"{rin:g}"), r.left() + S(18), r.top() + S(40), 11, "#C9D1DE")
                amounts = [100, 500, 1000, 5000]
                for i, a in enumerate(amounts):
                    b = QRectF(r.left() + S(18), r.top() + S(80) + i * S(48), r.width() - S(36), S(40))
                    ok = int(d.get("coins") or 0) >= a
                    self._btn(p, b, tr("Pay {c} coins  →  get {d} R$").format(c=f"{a:,}", d=f"{int(a * rin):,}"), "ghost", ok,
                              (lambda a=a: self._bank("in", a)), 11.5)
            else:
                rx_text(p, tr("R-DOLLARS → COINS"), r.left() + S(18), r.top() + S(14), 13, "#7CE08A", True)
                rx_text(p, tr("{r} R$ = 1 coin · {f}% fee").format(r=f"{rout:g}", f=int(fee * 100)), r.left() + S(18),
                        r.top() + S(40), 11, "#C9D1DE")
                amounts = [500, 1000, 2500, 5000]
                for i, a in enumerate(amounts):
                    c = int(a / rout)
                    c -= int(_rxm.ceil(c * fee))
                    b = QRectF(r.left() + S(18), r.top() + S(80) + i * S(48), r.width() - S(36), S(40))
                    ok = int(d.get("dollars") or 0) >= a and c <= cap - used
                    self._btn(p, b, tr("Pay {d} R$  →  get {c} coins").format(d=f"{a:,}", c=f"{c:,}"), "ghost", ok,
                              (lambda a=a: self._bank("out", a)), 11.5)
        y = top + S(320)
        rx_text(p, tr("Coins taken out today: {u} / {c}").format(u=f"{used:,}", c=f"{cap:,}"), S(22), y, 12, "#FFC94A", True,
                "l", W)
        rx_bar(p, QRectF(S(22), y + S(24), min(W - S(44), S(600)), S(10)), used / max(1, cap), "#FFA726")
        rx_text(p, tr("Going in is free, coming out costs a fee and has a daily limit, so R-Extraction can never print coins."),
                S(22), y + S(44), 10.5, "#8B95A8", False, "l", W - S(44))

    def _bank(self, d, a) -> None:
        self._call("rb_ext_bank", {"dir": d, "amount": a})

    # -- the Merchant: a pawnbroker. He pays by today's demand, and you can haggle.
    M_LINES = {
        "open": "Hm. Let me see… I can do {o} R$ for that.",
        "counter": "You drive a hard bargain. {o} R$, and that's generous.",
        "insult": "Ha! For that? Don't insult me. {o} R$, last chance to be sensible.",
        "fine": "Fine, fine. {p} R$ it is. Pleasure doing business.",
        "deal": "Done. {p} R$. Come back when you find more.",
        "walk": "Enough. I'm not buying from you right now. Try me again later.",
        "bye": "Suit yourself. You know where I am.",
        "idle": "Bring me what you found up there. Prices change every day.",
    }

    def _m_start(self, key, n) -> None:
        self.m_sel = key
        self.m_n = n

        def got(d) -> None:
            self.deal = d.get("deal")
            if self.deal:
                self.m_ask = int(self.deal["offer"] * 1.15)
                self.m_line = tr(self.M_LINES["open"]).format(o=f"{self.deal['offer']:,}")
        self._call("rb_ext_haggle", {"item": key, "n": n, "ask": None}, got)

    def _m_send(self, ask) -> None:
        d0 = self.deal
        if not d0:
            return

        def got(d) -> None:
            dl = d.get("deal") or {}
            line = dl.get("line", "idle")
            self.m_line = tr(self.M_LINES.get(line, self.M_LINES["idle"])).format(o=f"{dl.get('offer', 0):,}",
                                                                                  p=f"{dl.get('paid', 0):,}")
            if dl.get("done"):
                self.deal = None
                if dl.get("paid"):
                    try:
                        sfx.play("coin")
                    except Exception:  # noqa: BLE001
                        pass
            else:
                self.deal = dl
                self.m_ask = max(self.m_ask, int(dl["offer"]) + 1)
        self._call("rb_ext_haggle", {"item": d0["item"], "n": d0["n"], "ask": ask}, got)

    def _m_nudge(self, f) -> None:
        if self.deal:
            self.m_ask = max(int(self.deal["offer"]), int(round(self.m_ask * f)))

    def _paint_merchant(self, p, W, H, top) -> None:
        if self.practice:
            rx_text(p, tr("The Merchant opens once the server update is in."), S(22), top + S(10), 13, "#8B95A8", True, "l", W)
            return
        d = self.data or {}
        dem = d.get("demand") or {}
        have = self.stash()
        free = self.free()
        items = [rx_item(k) for k in have if rx_item(k)["sell"] > 0 and rx_item(k)["kind"] != "token" and free.get(k, 0) > 0]
        items.sort(key=lambda it: -it["sell"] * float(dem.get(it["key"], 1.0)) * free.get(it["key"], 0))
        # left: what you can sell him
        lw = min(S(560), W * 0.48)
        rx_label(p, tr("your stash · demand today"), S(22), top, RX_DIM, 8.5, "l", S(400))
        rx_text(p, tr("Click an item to ask his price. Shift+click: the whole stack."), S(22), top + S(16), 10, "#6B7385", False,
                "l", int(lw))
        cw, ch, gap = S(132), S(84), S(8)
        cols = max(1, int((lw + gap) // (cw + gap)))
        area = QRectF(S(22), top + S(40), lw, H - top - S(56))
        p.save()
        p.setClipRect(area)
        maxs = max(0, ((len(items) + cols - 1) // cols) * (ch + gap) - int(area.height()))
        self.scroll = min(self.scroll, maxs)
        for i, it in enumerate(items):
            r = QRectF(area.left() + (i % cols) * (cw + gap), area.top() + (i // cols) * (ch + gap) - self.scroll, cw, ch)
            if r.bottom() < area.top() or r.top() > area.bottom():
                continue
            k = it["key"]
            f = float(dem.get(k, 1.0))
            sel = self.m_sel == k
            p.setPen(QPen(QColor(RX_ACC) if sel else QColor(255, 255, 255, 28 if not r.contains(self.mouse) else 70), S(1.3)))
            p.setBrush(QColor(18, 22, 29, 240))
            p.drawRoundedRect(r, S(4), S(4))
            rx_item_icon(p, k, QRectF(r.left() + S(6), r.top() + S(8), S(40), S(36)))
            rx_text(p, tr(it["name"]), r.left() + S(50), r.top() + S(6), 9.5, "#FFFFFF", True, "l", int(cw - S(54)))
            rx_text(p, "×{n}".format(n=free[k]), r.left() + S(50), r.top() + S(24), 9, "#8B95A8", True, "l", S(60))
            up = f >= 1.0
            col = "#4ADE80" if f >= 1.15 else "#C9D1DE" if f >= 0.98 else "#FF7A6A"
            rx_text(p, ("▲ " if up else "▼ ") + f"×{f:.2f}", r.left() + S(8), r.bottom() - S(24), 9.5, col, True, "l", S(70))
            rx_text(p, f"~{max(1, round(it['sell'] * f)):,}", r.right() - S(8), r.bottom() - S(24), 10, "#7CE08A", True, "r", S(70))
            self._hit(r, lambda _r, sh, k=k: self._m_start(k, free.get(k, 1) if sh else 1))
        p.restore()
        if not items:
            rx_text(p, tr("Nothing to sell yet: bring loot back from a raid."), area.left(), area.top() + S(10), 11, "#8B95A8",
                    False, "l", int(lw))
        # right: the Merchant himself
        rx_ = S(22) + lw + S(24)
        rw = W - rx_ - S(22)
        if rw < S(300):
            return
        r = QRectF(rx_, top, rw, H - top - S(16))
        rx_panel(p, r, 0.9)
        port = QRectF(r.left() + S(16), r.top() + S(16), S(190), S(230))
        mood = int(self.deal["mood"]) if self.deal else 3
        rx_draw_merchant(p, port, mood, self.t)
        tx = port.right() + S(18)
        tw = r.right() - tx - S(16)
        rx_label(p, tr("old ruben · pawnbroker"), tx, port.top(), RX_ACC, 9, "l", int(tw))
        # his line, in a speech box
        line = self.m_line or tr(self.M_LINES["idle"])
        bub = QRectF(tx, port.top() + S(26), tw, S(86))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawRoundedRect(bub, S(4), S(4))
        p.setFont(font(11.5))
        p.setPen(QColor("#E9EDF4"))
        p.drawText(bub.adjusted(S(12), S(8), -S(12), -S(8)), int(Qt.TextFlag.TextWordWrap), "“" + line + "”")
        y = bub.bottom() + S(14)
        rx_label(p, tr("patience"), tx, y, RX_DIM, 8)
        for i in range(3):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#E8B04A") if i < mood else QColor(255, 255, 255, 30))
            p.drawRect(QRectF(tx + S(80) + i * S(22), y + S(4), S(18), S(8)))
        y += S(30)
        used, cap = int(d.get("m_used") or 0), int(d.get("m_cap") or 0)
        rx_text(p, tr("He has paid you {u} of {c} R$ today").format(u=f"{used:,}", c=f"{cap:,}"), tx, y, 9.5, "#8B95A8", False,
                "l", int(tw))
        # the deal
        y = port.bottom() + S(22)
        x0 = r.left() + S(16)
        if self.deal:
            it = rx_item(self.deal["item"])
            rx_label(p, tr("the deal"), x0, y, RX_DIM, 8.5)
            rx_slot(p, QRectF(x0, y + S(22), S(56), S(56)), [it["key"], int(self.deal["n"])])
            rx_text(p, tr(it["name"]) + f"  ×{self.deal['n']}", x0 + S(68), y + S(22), 12, "#FFFFFF", True, "l", S(300))
            rx_text(p, tr("The shop would pay {v} R$").format(v=f"{it['sell'] * int(self.deal['n']):,}"), x0 + S(68), y + S(44),
                    9.5, "#8B95A8", False, "l", S(300))
            y += S(92)
            rx_text(p, tr("HE OFFERS"), x0, y, 9, RX_DIM, True)
            rx_text(p, f"{int(self.deal['offer']):,} R$", x0, y + S(14), 22, "#7CE08A", True, "l", S(200), S(36))
            rx_text(p, tr("YOU ASK"), x0 + S(220), y, 9, RX_DIM, True)
            rx_text(p, f"{int(self.m_ask):,} R$", x0 + S(220), y + S(14), 22, RX_ACC, True, "l", S(200), S(36))
            y += S(58)
            bx = x0
            for lab, f in (("−10%", 0.9), ("−5%", 0.95), ("+5%", 1.05), ("+10%", 1.1)):
                self._btn(p, QRectF(bx, y, S(62), S(32)), lab, "ghost", True, (lambda f=f: self._m_nudge(f)), 10.5)
                bx += S(68)
            y += S(44)
            self._btn(p, QRectF(x0, y, S(170), S(42)), tr("Counter at {a}").format(a=f"{int(self.m_ask):,}"), "ghost", not self.busy,
                      lambda: self._m_send(int(self.m_ask)), 11)
            self._btn(p, QRectF(x0 + S(180), y, S(170), S(42)), tr("Take {o} R$").format(o=f"{int(self.deal['offer']):,}"), "gold",
                      not self.busy, lambda: self._m_send(0), 11)
            self._btn(p, QRectF(x0 + S(360), y, S(110), S(42)), tr("Walk away"), "ghost", not self.busy, lambda: self._m_send(-1), 11)
            y += S(54)
            rx_text(p, tr("Push past what he'll pay and he loses patience. Lose it all and he won't deal for a while."), x0, y, 9.5,
                    "#6B7385", False, "l", int(r.width() - S(32)))
        else:
            rx_text(p, tr("Pick something on the left. He pays more for what is in demand today (▲), less for what isn't (▼)."),
                    x0, y, 10.5, "#8B95A8", False, "l", int(r.width() - S(32)))
            rx_text(p, tr("The shop's Sell tab pays a fixed price at once; the Merchant can pay more, if you haggle well."), x0,
                    y + S(22), 10.5, "#8B95A8", False, "l", int(r.width() - S(32)))

    # the drop-zone picker
    def _paint_pick(self, p, W, H) -> None:
        rx_text(p, tr("CHOOSE WHERE TO DROP"), S(22), S(12), 18, "#FFC94A", True, "l", S(500))
        rx_text(p, tr("The plane flies up the mountain. Higher = colder, deadlier, richer."), S(22), S(40), 11, "#8B95A8",
                False, "l", S(600))
        self._btn(p, QRectF(W - S(130), S(14), S(110), S(32)), tr("Back"), "ghost", True, lambda: setattr(self, "picking", False))
        # the whole map (a sample: each raid's map is new) and the mountain: five bands, plains at the bottom
        if not hasattr(self, "_sample"):
            self._sample = RxWorld(424242)
            self._sample_img = rx_overview(self._sample)
        sh = H - S(100)
        sw = sh * RX_W / RX_H
        sr = QRectF(S(22), S(76), sw, sh)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(sr, self._sample_img)
        for b in range(RX_NB):
            yb = sr.top() + rx_biome_top(b) / RX_H * sh
            self._hit(QRectF(sr.left(), yb, sw, RX_BH / RX_H * sh), lambda _r, _s, b=b: self._choose(b))
            if b == self.pick:
                p.setPen(QPen(QColor("#FFC94A"), S(2)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(QRectF(sr.left(), yb, sw, RX_BH / RX_H * sh))
        rx_text(p, tr("Map"), sr.center().x(), sr.bottom() + S(4), 9.5, "#8B95A8", True, "c", S(80))
        mx0, my0 = sr.right() + S(22), S(76)
        mh = H - my0 - S(24)
        mw = min(S(520), W * 0.5)
        bh = mh / RX_NB
        for b in range(RX_NB):
            i = RX_NB - 1 - b
            yt = my0 + i * bh
            f0 = 0.22 + 0.78 * (i / RX_NB)
            f1 = 0.22 + 0.78 * ((i + 1) / RX_NB)
            cx = mx0 + mw / 2
            poly = QPolygonF([QPointF(cx - mw * f0 / 2, yt), QPointF(cx + mw * f0 / 2, yt),
                              QPointF(cx + mw * f1 / 2, yt + bh), QPointF(cx - mw * f1 / 2, yt + bh)])
            bm = RX_BIOMES[b]
            sel = self.pick == b
            hov = poly.containsPoint(self.mouse, Qt.FillRule.OddEvenFill)
            p.setPen(QPen(QColor("#FFC94A") if sel else QColor(0, 0, 0, 120), S(3) if sel else S(1)))
            tex = rx_texture([RXM_PLAINS, RXM_FARM, RXM_FOREST, RXM_SNOW, RXM_DEEP][b])
            br = QBrush(tex)
            tf = QTransform()
            tf.scale(0.45, 0.45)
            br.setTransform(tf)
            p.setBrush(br)
            p.drawPolygon(poly)
            g = QLinearGradient(0, yt, 0, yt + bh)
            g.setColorAt(0, QColor(255, 255, 255, 30 if hov else 0))
            g.setColorAt(1, QColor(0, 0, 0, 110))
            p.setPen(QPen(QColor(RX_ACC) if sel else QColor(0, 0, 0, 150), S(2.5) if sel else S(1)))
            p.setBrush(g)
            p.drawPolygon(poly)
            if b == 4:
                p.setPen(Qt.PenStyle.NoPen)
                rnd = _rxr.Random(b * 13)
                for _ in range(14):
                    fx = rnd.uniform(-0.4, 0.4) * mw * (f0 + f1) / 2
                    fy = yt + rnd.uniform(0.1, 0.9) * bh
                    p.setBrush(QColor(255, 255, 255, 170))
                    p.drawEllipse(QPointF(cx + fx + (self.t * 40 % 30), fy), S(1.6), S(1.6))
            label_x = cx - S(150)
            rx_text(p, tr(bm["name"]).upper(), cx + S(1), yt + bh / 2 - S(21), 13, "#000000", True, "c", S(300))
            rx_text(p, tr(bm["name"]).upper(), cx, yt + bh / 2 - S(22), 13, "#FFFFFF", True, "c", S(300))
            # danger: five pips
            for d in range(5):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#FF4A4A") if d < bm["danger"] else QColor(0, 0, 0, 70))
                p.drawEllipse(QPointF(cx - S(28) + d * S(14), yt + bh / 2 + S(10)), S(4.5), S(4.5))
            # the golden ?
            q = QRectF(cx + S(80), yt + bh / 2 - S(12), S(24), S(24))
            p.setPen(QPen(QColor("#0B0E14"), S(1.5)))
            p.setBrush(QColor("#FFC94A") if not q.contains(self.mouse) else QColor("#FFE08A"))
            p.drawEllipse(q)
            rx_text(p, "?", q.center().x(), q.top(), 13, "#0B0E14", True, "c", S(24), S(24))
            self._hit(QRectF(mx0, yt, mw, bh), lambda _r, _s, b=b: self._choose(b))
            self._hit(q, lambda _r, _s, b=b: self._show_preview(b))
            _ = label_x
        # right side: the choice and the advice
        rx_ = mx0 + mw + S(30)
        rw = W - rx_ - S(22)
        if rw < S(260):
            return
        bm = RX_BIOMES[self.pick]
        r = QRectF(rx_, S(76), rw, H - S(100))
        rx_panel(p, r, 0.9, S(16))
        rx_text(p, tr(bm["name"]).upper(), r.left() + S(20), r.top() + S(16), 18, bm["col"], True, "l", int(rw))
        rx_text(p, tr("Danger {d} / 5").format(d=bm["danger"]), r.right() - S(20), r.top() + S(20), 12, "#FF7A6A", True, "r", S(140))
        rx_text(p, tr(bm["about"]), r.left() + S(20), r.top() + S(50), 11, "#C9D1DE", False, "l", int(rw - S(40)))
        if self.practice:
            self.lo = rx_practice_kit(self.pick)
        lvl, lines = rx_advice(self.loadout_json(), self.pick)
        verdict = [(tr("GOOD IDEA"), "#4ADE80"), (tr("RISKY"), "#FFA726"), (tr("BAD IDEA"), "#FF5A5F")][lvl]
        y = r.top() + S(84)
        rx_text(p, tr("WITH YOUR LOADOUT"), r.left() + S(20), y, 10, "#8B95A8", True)
        rx_text(p, verdict[0], r.left() + S(20), y + S(18), 20, verdict[1], True, "l", S(300))
        y += S(56)
        for ln in lines:
            p.setFont(font(11))
            fm = QFontMetrics(font(11))
            rect = fm.boundingRect(QRect(0, 0, int(rw - S(56)), 400), int(Qt.TextFlag.TextWordWrap), ln)
            p.setPen(QColor("#E9EDF4"))
            p.setBrush(QColor(verdict[1]))
            p.drawEllipse(QPointF(r.left() + S(26), y + S(9)), S(3), S(3))
            p.setPen(QColor("#E9EDF4"))
            p.drawText(QRectF(r.left() + S(38), y, rw - S(56), rect.height() + S(4)), int(Qt.TextFlag.TextWordWrap), ln)
            y += rect.height() + S(8)
        y += S(6)
        rx_text(p, tr("Cold {c} · loot ×{l} · {n} bots").format(c=["none", "low", "medium", "high", "extreme"][self.pick],
                                                              l=bm["loot"], n=bm["bots"]), r.left() + S(20), y, 10.5,
                "#8B95A8", False, "l", int(rw))
        allowed = self.practice or rx_kit_value(self.loadout_json()) >= RX_MIN_KIT[self.pick]
        label = tr("DEPLOY TO {b}").format(b=tr(bm["name"]).upper()) if not self.busy else tr("Deploying…")
        if not allowed:
            label = tr("NEEDS A {n} R$ LOADOUT").format(n=f"{RX_MIN_KIT[self.pick]:,}")
        self._btn(p, QRectF(r.left() + S(20), r.bottom() - S(66), rw - S(40), S(48)), label, "gold",
                  not self.busy and allowed, self.deploy, 14)
        if self.preview is not None:
            self._paint_preview(p, W, H, self.preview)

    def _choose(self, b) -> None:
        self.pick = b
        self.preview = None

    def _show_preview(self, b) -> None:
        self.pick = b
        self.preview = b
        if b not in self.preview_imgs:
            self.preview_imgs[b] = self._make_preview(b)

    def _make_preview(self, b):
        """A small sample of that biome (a random map of the same kind: every raid is a new one)."""
        if not hasattr(self, "_sample"):
            self._sample = RxWorld(424242)
            self._sample_img = rx_overview(self._sample)
        t0 = int(rx_biome_top(b) / RX_CELL)
        img = self._sample_img.copy(0, t0, RX_GW, int(RX_BH / RX_CELL))
        return QPixmap.fromImage(img)

    def _paint_preview(self, p, W, H, b) -> None:
        bm = RX_BIOMES[b]
        r = QRectF(W / 2 - S(330), H / 2 - S(220), S(660), S(440))
        p.fillRect(self.rect(), QColor(0, 0, 0, 140))
        rx_panel(p, r, 0.97, S(16), "#FFC94A")
        pm = self.preview_imgs.get(b)
        if pm is not None:
            pr = QRectF(r.left() + S(18), r.top() + S(18), S(200), S(400))
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(pr, pm, QRectF(pm.rect()))
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(pr)
        x = r.left() + S(240)
        rx_text(p, tr(bm["name"]).upper(), x, r.top() + S(18), 18, bm["col"], True, "l", S(380))
        rx_text(p, tr("Danger {d} / 5").format(d=bm["danger"]), x, r.top() + S(48), 12, "#FF7A6A", True)
        y = r.top() + S(82)
        rx_text(p, tr("DANGERS"), x, y, 10, "#8B95A8", True)
        y += S(22)
        for d in bm["dangers"]:
            rx_text(p, "•  " + tr(d), x, y, 11.5, "#E9EDF4", False, "l", S(390))
            y += S(24)
        y += S(10)
        rx_text(p, tr("WHAT YOU FIND"), x, y, 10, "#8B95A8", True)
        y += S(22)
        finds = [["Ammo, bandages, scrap", "Pistols and SMGs", "Cash"],
                 ["Watches, lenses", "Shotguns, rifles", "Crop costumes"],
                 ["Gold rings, survey maps", "Marksman rifles", "Parkas, trauma kits"],
                 ["Radar chips, frozen idols", "LMGs", "Expedition and Arctic suits"],
                 ["Rubenium Relics (rare)", "The best guns and suits", "Radar vaults"]][b]
        for f in finds:
            rx_text(p, "•  " + tr(f), x, y, 11.5, "#C9D1DE", False, "l", S(390))
            y += S(24)
        rx_text(p, tr("A sample: every raid's map is new."), x, r.bottom() - S(34), 10, "#8B95A8", False, "l", S(390))
        self._hit(r, lambda _r, _s: None)


class RxLink(QObject):
    """11.13: R-Extraction inside the Rubenium window (the same stage as Karting and Hoops)."""
    _cur = None

    @classmethod
    def open(cls, ctx) -> None:
        cur = cls._cur
        if cur is not None and cur.win is not None:
            try:
                cur.win.focus()
                return
            except RuntimeError:
                cls._cur = None
        if game_busy_say(ctx):
            return
        cls._cur = RxLink(ctx)

    def __init__(self, ctx) -> None:
        super().__init__()
        self.ctx = ctx
        ctx.rx_link = self
        self.in_raid = False
        self.closed = False
        self.win = RxStage(self)
        self.win.open()
        self.hub = RxHub(self)
        self.win.set_view(self.hub)
        self.win.title.set_text("R-Extraction")

    def alive(self) -> bool:
        return not self.closed

    def racing(self) -> bool:
        return self.in_raid and self.hub.view is not None and self.hub.view.game.done is None

    def leave(self) -> None:
        v = self.hub.view
        if v is not None and v.game.done is None:
            v.game.done = "dead"
            v.game.me.killer = tr("leaving")
            v._step(0.0)
        self.close()

    def close(self) -> None:
        if self.win is not None:
            self.win.close_stage()

    def window_closed(self, _w) -> None:
        v = getattr(self.hub, "view", None)
        if v is not None:
            try:
                v.shutdown()
            except Exception:  # noqa: BLE001
                pass
        self.closed = True
        self.win = None
        RxLink._cur = None
        if getattr(self.ctx, "rx_link", None) is self:
            self.ctx.rx_link = None


class RxStage(KartStage):
    ENGINES = False

    def ask_leave(self) -> None:
        if not self.link.racing():
            return self.link.close()
        try:
            self.host.confirm(tr("Leave the raid? Everything you carry is lost."), self.link.leave, yes=tr("Leave"),
                              on_no=self.focus)
            self.host.confirm_w.raise_()
        except Exception:  # noqa: BLE001
            self.link.leave()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape and self.link.in_raid:
            return
        super().keyPressEvent(e)
