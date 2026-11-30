

# ---------------------------------------------------------------------------------------------------- people
class RxActor:
    R = 0.45

    def __init__(self, name: str, x: float, y: float, bot: bool) -> None:
        self.name, self.x, self.y, self.bot = name, x, y, bot
        self.vx = self.vy = 0.0
        self.face = -_rxm.pi / 2
        self.hp = 100.0
        self.shield = 0.0
        self.warm = 100.0
        self.warm_max = 100.0
        self.wet = 0.0
        self.stam = 100.0
        self.alive = True
        self.body = self.head = self.cloak = self.feet = None          # stacks [key, 1]
        self.storm_t = 0.0
        self.pocket = None                                  # the golden safe pocket: kept on death once locked
        self.pocket_locked = False
        self.hot = [None] * RX_HOT
        self.inv = [None] * RX_INV
        self.sel = 0
        self.cool = 0.0
        self.reload = 0.0
        self.bloom = 0.0
        self.using = None                                   # (slot ref, time left, total)
        self.crouch = False
        self.sprint = False
        self.moving = 0.0
        self.inside = None                                  # building index
        self.fx: dict = {}
        self.dropping = 0.0                                 # parachute time left
        self.hit_flash = 0.0
        self.last_hit_from = None
        self.killer = ""
        self.loud = 0.0
        # bots
        self.state = "roam"
        self.sus = 0.0
        self.alert_t = 0.0
        self.seen_t = 99.0
        self.lx = self.ly = 0.0                             # last known position of the target
        self.goal = None
        self.path_t = 0.0
        self.stuck_t = 0.0
        self.sx = self.sy = 0.0
        self.detour = 0.0
        self.detour_a = 0.0
        self.react = 0.0
        self.burst = 0
        self.burst_pause = 0.0
        self.skill = 0.0
        self.strafe = 1.0
        self.strafe_t = 0.0
        self.cont = None
        self.search_t = 0.0
        self.fade = 1.0
        self.biome = 0
        self.home_b = 0
        self.dead_t = 0.0
        self.extracted = False
        self.light_on = False                               # torch or weapon light (F)
        self.target = None                                  # who a bot is fighting (you or another bot)
        self.scan_t = 0.0
        self.step_d = 0.0
        self.nade_t = 0.0
        self.suppress = 0.0

    # gear
    def gun(self):
        st = self.hot[self.sel]
        return st if st is not None and rx_item(st[0])["kind"] == "gun" else None

    def prot(self) -> float:
        p = 0.0
        for g in (self.body, self.head):
            if g is not None:
                p += rx_item(g[0]).get("prot", 0)
        return min(0.7, p / 100.0)

    def ins(self) -> float:
        return sum(rx_item(g[0]).get("ins", 0) for g in (self.body, self.head, self.cloak, self.feet) if g is not None)

    def boot(self, field, default=0.0):
        return rx_item(self.feet[0]).get(field, default) if self.feet is not None else default

    def speed_mult(self) -> float:
        m = 1.0
        if self.body is not None:
            m *= rx_item(self.body[0]).get("spd", 1.0)
        g = self.gun()
        if g is not None:
            m *= rx_item(g[0]).get("spd", 1.0)
        return m * self.fx.get("speed", 1.0)

    def light(self):
        """(cone in degrees, reach in metres) of the light this actor holds, or None."""
        st = self.hot[self.sel]
        if st is None:
            return None
        it = rx_item(st[0])
        if it["kind"] == "light":
            return it["cone"], it["reach"]
        if it["kind"] == "gun" and "m_light" in rx_mods(st):
            m = rx_item("m_light")
            return m["cone"], m["reach"]
        return None

    def lit(self) -> bool:
        return self.light_on and self.alive and self.light() is not None

    def sight_bonus(self) -> float:
        return 1.0 + (rx_item(self.head[0]).get("sight", 0) / 100.0 if self.head is not None else 0.0)

    def count(self, key) -> int:
        return sum(s[1] for s in self.hot + self.inv if s is not None and s[0] == key)

    def take(self, key, n) -> int:
        """Remove up to n of an item from the bags; returns how many were taken."""
        got = 0
        for bag in (self.inv, self.hot):
            for i, s in enumerate(bag):
                if s is not None and s[0] == key and got < n:
                    k = min(n - got, s[1])
                    s[1] -= k
                    got += k
                    if s[1] <= 0:
                        bag[i] = None
        return got

    def stack_max(self, key) -> int:
        return max(1, int(rx_item(key)["stack"] * self.fx.get("stack", 1.0)))

    def give(self, st) -> list:
        """Put a stack in the bags (merge, then empty slots: guns and usables prefer the hotbar). Returns what is left."""
        key, n = st[0], st[1]
        mx = self.stack_max(key)
        for bag in (self.hot, self.inv):
            for s in bag:
                if s is not None and s[0] == key and s[1] < mx and n > 0:
                    k = min(n, mx - s[1])
                    s[1] += k
                    n -= k
        kind = rx_item(key)["kind"]
        order = (self.hot, self.inv) if kind in ("gun", "heal", "shield", "warm", "rod") else (self.inv, self.hot)
        for bag in order:
            for i in range(len(bag)):
                if n <= 0:
                    break
                if bag[i] is None:
                    k = min(n, mx)
                    bag[i] = [key, k] + ([rx_item(key).get("mag", 0)] if kind == "gun" else [])
                    if kind == "gun" and len(st) > 2:
                        bag[i][2] = st[2]
                    if kind == "gun" and len(st) > 3 and isinstance(st[3], list):
                        bag[i].append(list(st[3]))
                    n -= k
        if n > 0:
            return [key, n] + list(st[2:])
        return None

    def all_stacks(self) -> list:
        out = [s for s in self.hot + self.inv if s is not None]
        out += [g for g in (self.body, self.head, self.cloak, self.feet) if g is not None]
        if self.pocket is not None:
            out.append(self.pocket)
        return out


class RxShot:
    __slots__ = ("x0", "y0", "x1", "y1", "t", "bot")

    def __init__(self, x0, y0, x1, y1, bot) -> None:
        self.x0, self.y0, self.x1, self.y1, self.t, self.bot = x0, y0, x1, y1, 0.09, bot


BOT_NAMES = ["Vex", "Kova", "Bruno", "Mira", "Ash", "Tarek", "Ilse", "Juno", "Sven", "Dario", "Nika", "Oleg", "Pia",
             "Rook", "Sasha", "Teo", "Una", "Wren", "Yuri", "Zane", "Lio", "Fenn", "Greta", "Hugo", "Ines", "Kai",
             "Lena", "Mats", "Noor", "Otto", "Remy", "Saar", "Tove", "Vida", "Wim", "Xavi", "Yara",
             "Abel", "Bea", "Cato", "Dina", "Elio", "Frey", "Gus", "Hana", "Ivo", "Jory", "Kira", "Lars"]
BOT_GUNS = [["p9", "p9", "scout"], ["p9", "scout", "breacher"], ["scout", "breacher", "ranger"],
            ["ranger", "breacher", "longbow"], ["ranger", "longbow", "warden"]]
BOT_BODY = [["vest_f", "sweater", None], ["vest_f", "hunter", "fleece"], ["hunter", "fleece", "alpine", "parka"],
            ["parka", "alpine", "expedition", "arctic"], ["expedition", "arctic", "exo", "arctic"]]
BOT_FEET = [[None, "sneakers", "rubber"], ["rubber", "mudboots", "hiking"], ["hiking", "mudboots", "snowboots"],
            ["snowboots", "crampons", "expboots"], ["expboots", "snowboots", "treads", "expboots"]]
BOT_HEAD = [[None, "beanie"], ["beanie", "helmet"], ["furhat", "helmet", "beanie"], ["furhat", "insul_helm", "goggles"],
            ["summit_hood", "insul_helm", "goggles"]]


# ---------------------------------------------------------------------------------------------------- the raid
class RxGame:
    """The whole raid, without any drawing: the view feeds it input and paints what it holds."""
    ACTIVE = 115.0                    # bots further than this from you sleep (and are not drawn)

    def __init__(self, seed: int, biome: int, loadout: dict, tokens: list, practice: bool = False) -> None:
        self.seed = seed
        self.rnd = _rxr.Random(seed * 31 + 7)
        self.world = RxWorld(seed)
        self.biome0 = biome
        self.t = 0.0
        self.tod0 = self.rnd.uniform(0, RX_DAY + RX_NIGHT)
        self.practice = practice
        self.shots: list = []
        self.events: list = []        # (text, colour, time)
        self.sounds: list = []        # (x, y, radius, time): what bots can hear
        self.loot_bags: list = []
        self.deepest = biome
        self.done = None              # "extract", "dead", "storm"
        self.pad_hold = 0.0
        self.pad_on = None
        self.fire_fx = []
        self.fishing = None
        self.kills = 0
        self.opened = 0
        self.reveal = bytearray((RX_GW // 5 + 1) * (RX_GH // 5 + 1))
        fx = {}
        for tk in tokens:
            for k, v in rx_item(tk).get("fx", {}).items():
                fx[k] = fx.get(k, 1.0) * v if isinstance(v, float) else v
        self.tokens = list(tokens)
        me = self.me = RxActor(tr("You"), 0, 0, False)
        me.fx = fx
        me.warm_max = 100.0 + fx.get("warm_max", 0)
        me.warm = me.warm_max
        for k in ("body", "head", "cloak", "feet"):
            if loadout.get(k):
                setattr(me, k, [loadout[k], 1])
        for i, st in enumerate(loadout.get("hot", [])[:RX_HOT]):
            me.hot[i] = list(st) if st else None
        for i, st in enumerate(loadout.get("inv", [])[:RX_INV]):
            me.inv[i] = list(st) if st else None
        if loadout.get("pocket"):
            me.pocket = list(loadout["pocket"])
            if rx_item(me.pocket[0])["kind"] == "gun" and len(me.pocket) < 3:
                me.pocket.append(rx_item(me.pocket[0])["mag"])
        for s in me.hot + me.inv:
            if s is not None and rx_item(s[0])["kind"] == "gun":
                if len(s) < 3:
                    s.append(0)
                s[2] = rx_mag(s)                          # every gun starts the raid with a full magazine
        self.loadout_stacks = rx_flat(me.all_stacks())
        self.sfx: list = []           # (name, x, y, volume): sounds for the view to play (3D)
        self.nades: list = []
        self.booms: list = []         # explosions being drawn: [x, y, age]
        self.prints: list = []        # footprints in snow and mud: [x, y, angle, time, left]
        self.flashes: list = []       # muzzle flashes (they light up the night): [x, y, time]
        self.skirm = None             # a fight between two bots far away (you only hear it)
        self.skirm_t = self.rnd.uniform(40, 80)
        self.adren_used = False
        self.storm_hit = 0.0
        self.second_used = False
        self.bots: list = []
        self._make_bots()

    # -- setup
    def landing_spot(self, b: int):
        w = self.world
        pad = {"x": RX_W / 2, "y": RX_H}
        t0 = rx_biome_top(b)
        rnd = _rxr.Random(self.seed + 5)
        best = None
        for _ in range(300):
            x, y = rnd.uniform(25, RX_W - 25), t0 + rnd.uniform(40, RX_BH - 40)
            if w.g(x, y) in (T_WATER, T_CLIFF) or w.solid_at(x, y, 1.0) or w.building_at(x, y):
                continue
            # never land on top of a bot: at least 45 m from every bot of that biome
            if any((bt.x - x) ** 2 + (bt.y - y) ** 2 < 45 * 45 for bt in self.bots):
                continue
            d = _rxm.hypot(x - pad["x"], y - pad["y"])
            if d > 140 or best is None or d > best[2]:
                best = (x, y, d)
                if d > 140:
                    break
        if best is None:
            return RX_W / 2, rx_biome_top(b) + RX_BH / 2
        return best[0], best[1]

    def _make_bots(self) -> None:
        rnd = self.rnd
        names = list(BOT_NAMES)
        rnd.shuffle(names)
        k = 0
        for b in range(RX_NB):
            for _ in range(RX_BIOMES[b]["bots"]):
                t0 = rx_biome_top(b)
                for _try in range(40):
                    x, y = rnd.uniform(20, RX_W - 20), t0 + rnd.uniform(20, RX_BH - 20)
                    if self.world.g(x, y) not in (T_WATER, T_CLIFF) and not self.world.solid_at(x, y, 0.6):
                        break
                bt = RxActor(names[k % len(names)], x, y, True)
                k += 1
                bt.biome = bt.home_b = b
                bt.skill = 0.25 + 0.15 * b + rnd.uniform(-0.1, 0.1)
                g = rnd.choice(BOT_GUNS[b])
                bt.hot[0] = [g, 1, rx_item(g)["mag"], []]
                # attachments: more and better higher up (lights matter at night: you see them coming)
                for m, ch in (("m_light", 0.35 + 0.1 * b), ("m_laser", 0.08 * b), ("m_mag", 0.07 * b), ("m_supp", 0.05 * (b - 1))):
                    if rnd.random() < ch:
                        rx_attach(bt.hot[0], m)
                bt.hot[0][2] = rx_mag(bt.hot[0])
                bt.hot[1] = ["medkit" if b >= 2 else "bandage", rnd.randint(1, 2)]
                if b >= 3:
                    bt.hot[2] = ["tea", 1]
                elif b >= 1 and rnd.random() < 0.25 + 0.1 * b:
                    bt.hot[2] = ["frag", 1]
                if b >= 3 and rnd.random() < 0.35:
                    bt.inv[1] = ["frag", 1]
                bt.inv[0] = ["ammo", 90]
                body = rnd.choice(BOT_BODY[b])
                head = rnd.choice(BOT_HEAD[b])
                bt.body = [body, 1] if body else None
                bt.head = [head, 1] if head else None
                feet = rnd.choice(BOT_FEET[b])
                bt.feet = [feet, 1] if feet else None
                if b >= 3 and rnd.random() < 0.3:
                    bt.cloak = ["snow_cloak", 1]
                if b == 1 and rnd.random() < 0.3:
                    bt.cloak = ["crop_suit", 1]
                for st in rx_roll_loot(rnd, b, rnd.randint(0, 2)):
                    bt.give(st)
                bt.drop_at = rnd.uniform(0.0, 1.0)          # when it jumps (share of its biome's flight)
                bt.dropping = 0.0
                bt.state = "loot"
                self.bots.append(bt)

    def place_me(self, x, y) -> None:
        self.me.x, self.me.y = x, y
        self.me.dropping = 3.2
        self.me.biome = rx_biome_at(y)

    # -- clock, light, weather
    def tod(self) -> float:
        return (self.tod0 + self.t) % (RX_DAY + RX_NIGHT)

    def night(self) -> float:
        """0 = full day, 1 = full night (30 s of dusk and dawn)."""
        t = self.tod()
        if t < RX_DAY - 30:
            return max(0.0, 1.0 - t / 30.0) if t < 30 else 0.0
        if t < RX_DAY:
            return (t - (RX_DAY - 30)) / 30.0
        return 1.0 if t < RX_DAY + RX_NIGHT - 30 else (RX_DAY + RX_NIGHT - t) / 30.0

    def weather(self, b: int) -> float:
        """0 = clear, 1 = the worst the biome gets (rain, fog, snow, blizzard)."""
        t = self.t + self.seed % 97
        if b == 0:
            return max(0.0, _rxm.sin(t / 70.0)) * 0.5
        if b == 1:
            return max(0.0, _rxm.sin(t / 55.0 + 1)) * 0.7
        if b == 2:
            return 0.55 + 0.25 * _rxm.sin(t / 40.0)
        if b == 3:
            return 0.5 + 0.3 * _rxm.sin(t / 33.0)
        cyc = (t % 95.0)
        return 1.0 if cyc < 30 else 0.45 if cyc > 35 else 1.0 - (cyc - 30) / 5 * 0.55

    def storm_y(self) -> float:
        """Everything above this line (towards the peak) is inside the storm. -1 = not formed yet."""
        if self.t < RX_STORM_START:
            return -1.0
        return min(RX_H + 10, (self.t - RX_STORM_START) * RX_STORM_SPEED)

    def in_storm(self, y: float) -> bool:
        return y < self.storm_y()

    def storm_tick(self) -> float:
        """Seconds between two storm hits: the damage never grows, it comes faster and faster."""
        age = max(0.0, self.t - RX_STORM_START)
        return max(0.1, 1.0 * (0.9965 ** age))

    def sight(self, b: int) -> float:
        """How far anyone sees here, as a share of a clear day."""
        w = self.weather(b)
        s = [1.0 - 0.1 * w, 1.0 - 0.15 * w, 1.0 - 0.6 * w, 1.0 - 0.3 * w, 1.0 - 0.62 * w][b]
        return s * (1.0 - 0.55 * self.night())

    # -- the clock tick
    def step(self, dt: float, inp: dict) -> None:
        if self.done:
            return
        self.t += dt
        me = self.me
        me.biome = rx_biome_at(me.y)
        self.deepest = max(self.deepest, me.biome)
        self._me(dt, inp)
        for bt in self.bots:
            if not bt.alive:
                continue
            if bt.dropping > 0 or getattr(bt, "in_plane", False):
                continue
            d = abs(bt.y - me.y) + abs(bt.x - me.x) * 0.5
            if d < self.ACTIVE:
                self._bot(bt, dt)
            else:
                self._bot_far(bt, dt)
        for s in self.shots:
            s.t -= dt
        self.shots = [s for s in self.shots if s.t > 0]
        self._nades(dt)
        self._skirmish(dt)
        for bm in self.booms:
            bm[2] += dt
        self.booms = [bm for bm in self.booms if bm[2] < 1.2]
        self.flashes = [f for f in self.flashes if self.t - f[2] < 0.08]
        if len(self.prints) > 500:
            del self.prints[:100]
        if self.prints and self.t - self.prints[0][3] > 60:
            self.prints = [q for q in self.prints if self.t - q[3] < 60]
        if len(self.sfx) > 80:
            del self.sfx[:-80]
        self.sounds = [s for s in self.sounds if self.t - s[3] < 0.4]
        self.events = [e for e in self.events if self.t - e[2] < 4.0]
        i, j = int(me.x / 10), int(me.y / 10)
        W5 = RX_GW // 5 + 1
        for di in range(-4, 5):
            for dj in range(-4, 5):
                if di * di + dj * dj <= 16 and 0 <= i + di < W5 and 0 <= j + dj < RX_GH // 5 + 1:
                    self.reveal[(j + dj) * W5 + i + di] = 1
        self.storm_hit = max(0.0, self.storm_hit - dt)
        if self.t >= RX_MAX_RUN and me.alive:
            self._die(me, tr("the storm"), "storm")

    def say(self, text, col=None) -> None:
        self.events.append((text, col or "#E9EDF4", self.t))

    def _storm(self, a: RxActor, dt: float) -> None:
        if not self.in_storm(a.y):
            a.storm_t = 0.0
            return
        a.storm_t += dt
        tick = self.storm_tick()
        while a.storm_t >= tick and a.alive:
            a.storm_t -= tick
            self._hurt(a, 1.0, None, tr("the storm"), raw=True)
            if a is self.me:
                self.storm_hit = 0.12

    def _cold(self, a: RxActor, dt: float) -> None:
        b = rx_biome_at(a.y)
        base = RX_BIOMES[b]["cold"]
        if self.in_storm(a.y):
            base = max(base, 0.6) * 1.8
        if a.wet > 0:
            base = max(base, 0.12) * 1.9
        base *= 1.0 + 0.5 * self.night()
        if b >= 3:
            base *= 1.0 + 0.6 * max(0.0, self.weather(b) - 0.6) / 0.4
        if a.inside is not None:
            base *= 0.35
        base *= max(0.12, 1.0 - a.ins() / 110.0) * a.fx.get("cold", 1.0)
        heat = 0.0
        for f in self.world.fires:
            if f["until"] > self.t and (f["x"] - a.x) ** 2 + (f["y"] - a.y) ** 2 < 20:
                heat = 2.5 + 1.2 * b
        if base < 0.05 and a.wet <= 0:
            heat = max(heat, 0.6)
        a.warm = max(0.0, min(a.warm_max, a.warm - base * dt + heat * dt))
        a.wet = max(0.0, a.wet - dt * (1.0 + 2.0 * a.boot("dry")))
        if a.warm <= 0:
            self._hurt(a, 2.2 * dt, None, tr("the cold"), raw=True)

    def _move(self, a: RxActor, ax: float, ay: float, speed: float, dt: float) -> None:
        w = self.world
        t = w.g(a.x, a.y)
        slow = RX_SLOW.get(t, 1.0)
        if slow < 1.0:
            res = {T_MUD: "mud", T_WATER: "water", T_DEEP: "snow", T_SNOW: "snow"}.get(t)
            if res:
                slow = 1.0 - (1.0 - slow) * (1.0 - a.boot(res))
            speed *= slow
        elif t in RX_FIRM:
            speed *= a.boot("firm", 1.0)
        if a.warm <= 0:
            speed *= 0.85
        if rx_biome_at(a.y) == 4 and self.weather(4) > 0.9:
            speed *= 0.92
        tx_, ty_ = ax * speed, ay * speed
        grip = (2.2 + 11.8 * a.boot("ice")) if t == T_ICE else 14.0      # ice: you slide unless your boots grip
        k = min(1.0, grip * dt)
        a.vx += (tx_ - a.vx) * k
        a.vy += (ty_ - a.vy) * k
        nx, ny = a.x + a.vx * dt, a.y + a.vy * dt
        nx, ny = w.push_out(nx, ny, a.R)
        moved = _rxm.hypot(nx - a.x, ny - a.y)
        a.x, a.y = nx, ny
        a.moving = moved / max(dt, 1e-6)
        a.step_d += moved
        stride = 1.05 if a.sprint else 0.62 if a.crouch else 0.82
        if a.step_d >= stride:
            a.step_d = 0.0
            self._step_sound(a, t)
        if t == T_WATER:
            a.wet = max(a.wet, 30.0 * (1.0 - a.boot("dry") * 0.8))
        bd = w.building_at(a.x, a.y)
        a.inside = bd.idx if bd is not None else None

    def _step_sound(self, a: RxActor, t: int) -> None:
        """A footstep: what you walk on decides the sound; yours are quiet, everyone else's carry."""
        me = self.me
        if a is not me and (a.x - me.x) ** 2 + (a.y - me.y) ** 2 > 55 * 55:
            return
        surf = "wood" if a.inside is not None else {T_MUD: "mud", T_WATER: "water", T_SNOW: "snow", T_DEEP: "snow",
                                                    T_ICE: "ice", T_ROCK: "rock", T_CLIFF: "rock", T_PATH: "dirt",
                                                    T_FLOOR: "wood"}.get(t, "grass")
        vol = (0.16 if a is me else 0.9) * (1.5 if a.sprint else 0.4 if a.crouch else 1.0)
        self.sfx.append(("step_" + surf, a.x, a.y, vol))
        if surf in ("snow", "mud") and a.inside is None:
            a.foot = not getattr(a, "foot", False)
            self.prints.append([a.x, a.y, _rxm.atan2(a.vy, a.vx), self.t, a.foot, a is me])

    # -- you
    def _me(self, dt: float, inp: dict) -> None:
        me = self.me
        if me.dropping > 0:
            me.dropping -= dt
            return
        mx, my = inp.get("mx", 0.0), inp.get("my", 0.0)
        L = _rxm.hypot(mx, my)
        if L > 0:
            mx, my = mx / L, my / L
        me.crouch = bool(inp.get("crouch"))
        want_sprint = bool(inp.get("sprint")) and L > 0 and not me.crouch and me.using is None
        if want_sprint and me.stam > 1:
            me.sprint = True
            me.stam -= 18.0 / me.fx.get("stamina", 1.0) * dt
        else:
            me.sprint = False
            me.stam = min(100.0, me.stam + 12.0 * dt)
        sp = RX_SPRINT if me.sprint else RX_CROUCH if me.crouch else RX_WALK
        if me.using is not None:
            sp *= 0.5
        if inp.get("focus"):
            sp *= 0.7
        if self.fishing is not None:
            sp = 0.0
        self._move(me, mx, my, sp * me.speed_mult(), dt)
        me.face = inp.get("aim", me.face)
        me.loud = max(0.0, me.loud - dt)
        me.suppress = max(0.0, me.suppress - dt * 0.7)
        if me.sprint and self.rnd.random() < dt * 2:
            self.sounds.append((me.x, me.y, 9.0, self.t))
        self._cold(me, dt)
        self._storm(me, dt)
        self._gear_tick(me, dt)
        # using a medkit etc.
        if me.using is not None:
            st, left, tot = me.using
            left -= dt
            if left <= 0 or st not in me.hot:
                if st in me.hot:
                    self._apply_use(me, st)
                me.using = None
            else:
                me.using = (st, left, tot)
        # shooting
        g = me.gun()
        if g is not None and inp.get("fire") and me.reload <= 0 and me.cool <= 0 and not me.sprint and me.using is None:
            it = rx_item(g[0])
            if g[2] > 0:
                if it["auto"] or not inp.get("fire_held"):
                    self._fire(me, g, inp.get("aim", me.face), inp.get("focus", False), inp.get("aim_d", 30.0))
            elif not inp.get("fire_held"):
                self._start_reload(me)
        if inp.get("reload"):
            self._start_reload(me)
        # fishing
        if self.fishing is not None:
            f = self.fishing
            f["t"] -= dt
            if f["state"] == "wait" and f["t"] <= 0:
                f["state"], f["t"] = "bite", 0.9
            elif f["state"] == "bite" and f["t"] <= 0:
                self.say(tr("It got away"), "#8B95A8")
                self.fishing = None
            if L > 0 and self.fishing is not None:
                self.fishing = None
        # extraction
        pad = self.pad_near(me.x, me.y)
        if pad is not None and self.world.pad_open(pad, self.t)[0] and inp.get("interact"):
            self.pad_on = pad
            self.pad_hold += dt
            if self.rnd.random() < dt * 1.5:
                self.sounds.append((pad["x"], pad["y"], 60.0, self.t))
            if self.pad_hold >= 12.0:
                self.done = "extract"
                self.say(tr("Extracted"), "#4ADE80")
        else:
            self.pad_hold = max(0.0, self.pad_hold - dt * 3) if pad is not None and inp.get("interact") is False and \
                self.pad_hold > 0 and self.world.pad_open(pad, self.t)[0] else 0.0
            if pad is None or not self.world.pad_open(pad, self.t)[0]:
                self.pad_on = None

    def pad_near(self, x, y):
        for p in self.world.pads:
            if (p["x"] - x) ** 2 + (p["y"] - y) ** 2 < 9.0:
                return p
        return None

    def _gear_tick(self, a: RxActor, dt: float) -> None:
        a.cool = max(0.0, a.cool - dt)
        a.hit_flash = max(0.0, a.hit_flash - dt)
        rc = 10.0 if a.crouch else 7.5
        a.bloom = max(0.0, a.bloom - rc * dt)
        if a.reload > 0:
            a.reload -= dt
            if a.reload <= 0:
                g = a.gun()
                if g is not None:
                    need = rx_mag(g) - g[2]
                    got = a.take("ammo", need) if not a.bot else need
                    g[2] += got
                    if a is self.me or (a.x - self.me.x) ** 2 + (a.y - self.me.y) ** 2 < 900:
                        self.sfx.append(("reload_end", a.x, a.y, 0.5 if a is self.me else 0.7))

    def _start_reload(self, a: RxActor) -> None:
        g = a.gun()
        if g is None or a.reload > 0 or g[2] >= rx_mag(g):
            return
        if not a.bot and a.count("ammo") <= 0:
            if a is self.me:
                self.say(tr("No ammo"), "#FF5A5F")
                self.sfx.append(("dry", a.x, a.y, 0.5))
            return
        a.reload = rx_item(g[0])["reload"] * a.fx.get("reload", 1.0) * rx_gun_fx(g, "reload")
        if a is self.me or (a.x - self.me.x) ** 2 + (a.y - self.me.y) ** 2 < 900:
            self.sfx.append(("reload", a.x, a.y, 0.5 if a is self.me else 0.7))

    def use_selected(self, a: RxActor) -> None:
        st = a.hot[a.sel]
        if st is None or a.using is not None:
            return
        it = rx_item(st[0])
        if it["kind"] in ("heal", "shield", "warm"):
            if it["kind"] == "heal" and a.hp >= 100:
                return
            if it["kind"] == "shield" and a.shield >= 100:
                return
            a.using = (st, it["use"], it["use"])
            if a is self.me or (a.x - self.me.x) ** 2 + (a.y - self.me.y) ** 2 < 400:
                self.sfx.append(("heal", a.x, a.y, 0.5))
        elif it["kind"] == "rod" and a is self.me:
            self.fish()

    def _apply_use(self, a: RxActor, st) -> None:
        it = rx_item(st[0])
        amt = it.get("amount", 0)
        if it["kind"] == "heal":
            a.hp = min(100.0, a.hp + amt * a.fx.get("heal", 1.0))
        elif it["kind"] == "shield":
            a.shield = min(100.0, a.shield + amt)
        elif it["kind"] == "warm":
            a.warm = min(a.warm_max, a.warm + amt)
        st[1] -= 1
        if st[1] <= 0:
            for bag in (a.hot, a.inv):
                for i, s in enumerate(bag):
                    if s is st:
                        bag[i] = None

    # -- guns
    def spread_of(self, a: RxActor, g, focus=False) -> float:
        it = rx_item(g[0])
        s = it["spread"] + a.bloom
        if a.moving > 1.0:
            s *= 1.35
        if a.crouch:
            s *= 0.8
        if focus:
            s *= 0.7
        return s * a.fx.get("spread", 1.0) * rx_gun_fx(g, "spread")

    def _fire(self, a: RxActor, g, aim: float, focus: bool, aim_d: float = 99.0, extra_err: float = 0.0) -> None:
        it = rx_item(g[0])
        a.cool = 60.0 / it["rpm"]
        g[2] -= 1
        spread = self.spread_of(a, g, focus) + extra_err
        mx, my = a.x + _rxm.cos(aim) * 0.6, a.y + _rxm.sin(aim) * 0.6
        for _ in range(it["pellets"]):
            ang = aim + _rxm.radians(self.rnd.uniform(-spread / 2, spread / 2))
            rng = it["range"]
            ex, ey = a.x + _rxm.cos(ang) * rng, a.y + _rxm.sin(ang) * rng
            t = self.world.ray(mx, my, ex, ey)
            hit, ht = None, t
            for v in [self.me] + self.bots:
                if v is a or not v.alive or v.dropping > 0:
                    continue
                if abs(v.x - a.x) > rng + 2 or abs(v.y - a.y) > rng + 2:
                    continue
                fx, fy = mx - v.x, my - v.y
                dx, dy = ex - mx, ey - my
                A = dx * dx + dy * dy
                B = 2 * (fx * dx + fy * dy)
                C = fx * fx + fy * fy - v.R * v.R
                disc = B * B - 4 * A * C
                if disc >= 0:
                    tt = (-B - _rxm.sqrt(disc)) / (2 * A)
                    if 0 <= tt < ht:
                        hit, ht = v, tt
            hx, hy = mx + (ex - mx) * ht, my + (ey - my) * ht
            self.shots.append(RxShot(mx, my, hx, hy, a.bot))
            if hit is not None:
                dist = ht * rng
                dmg = it["dmg"] * (1.0 if dist < rng * 0.6 else 0.75) * rx_gun_fx(g, "dmg")
                self._hurt(hit, dmg, a, a.name)
            elif a is not self.me and self.me.alive:
                # a near miss: you hear the crack go past
                me = self.me
                dx, dy = hx - mx, hy - my
                L2 = dx * dx + dy * dy
                if L2 > 1e-6:
                    u = max(0.0, min(1.0, ((me.x - mx) * dx + (me.y - my) * dy) / L2))
                    cx, cy = mx + dx * u, my + dy * u
                    if (cx - me.x) ** 2 + (cy - me.y) ** 2 < 2.4 ** 2:
                        self.sfx.append(("crack", cx, cy, 0.9))
                        me.suppress = min(1.0, me.suppress + 0.35)
        a.bloom = min(14.0, a.bloom + it["recoil"] * a.fx.get("recoil", 1.0) * rx_gun_fx(g, "recoil"))
        quiet = rx_gun_fx(g, "quiet")
        self.sounds.append((a.x, a.y, (48.0 if it["key"] != "p9" else 38.0) * quiet, self.t))
        self.sfx.append(("supp" if quiet < 1 else "shot_" + it["key"], a.x, a.y, 1.0))
        self.flashes.append((mx, my, self.t, quiet < 1))
        a.loud = 0.6 if quiet >= 1 else 0.25
        if g[2] <= 0:
            self._start_reload(a)

    def _hurt(self, v: RxActor, dmg: float, by, name: str, raw=False) -> None:
        if not v.alive:
            return
        if not raw:
            dmg *= (1.0 - v.prot()) * v.fx.get("armor", 1.0)
            if v.shield > 0:
                s = min(v.shield, dmg)
                v.shield -= s
                dmg -= s
            v.hit_flash = 0.25
            if v is self.me or (v.x - self.me.x) ** 2 + (v.y - self.me.y) ** 2 < 1600:
                self.sfx.append(("hit_me" if v is self.me else "hit", v.x, v.y, 1.0))
            if by is not None:
                v.last_hit_from = (by.x, by.y, self.t)
                if v.bot:
                    v.sus = 1.0
                    v.lx, v.ly = by.x, by.y
                    v.seen_t = 0.0
                    if v.state not in ("fight",):
                        v.react = 0.25
                    v.state = "fight"
                    if v.target is None or not v.target.alive or v.target is not self.me or by is self.me:
                        v.target = by
        v.hp -= dmg
        if v is self.me and v.hp < 25 and v.fx.get("adren") and not self.adren_used and v.hp > 0:
            self.adren_used = True
            v.hp += 40
            self.say(tr("Adrenal Reserve: +40"), "#4ADE80")
        if v.hp <= 0:
            if v is self.me and v.fx.get("second") and not self.second_used:
                self.second_used = True
                v.hp = 1.0
                self.say(tr("Second Wind"), "#FFC94A")
                return
            self._die(v, name, "dead", by)
            if by is self.me:
                self.kills += 1
                self.say(tr("{n} down").format(n=v.name), "#FFC94A")

    def _die(self, v: RxActor, name: str, why: str, by=None) -> None:
        v.alive = False
        v.hp = 0
        v.killer = name
        if v is self.me:
            self.done = "storm" if name == tr("the storm") else why
            return
        v.dead_t = self.t
        items = [list(s) for s in v.all_stacks()]
        killer = by if by is not None and by is not self.me and by.alive else None
        if killer is not None and killer is not v:
            items = self._scavenge(killer, items)
        if (v.x - self.me.x) ** 2 + (v.y - self.me.y) ** 2 < 1600:
            self.sfx.append(("fall", v.x, v.y, 1.0))
        if items or killer is not None:
            self.world.cont.append({"kind": "body", "x": v.x, "y": v.y, "b": rx_biome_at(v.y), "bld": v.inside if v.inside is not None else -1,
                                    "items": items, "open": False, "search": 1.4, "id": len(self.world.cont),
                                    "name": v.name})

    def _scavenge(self, killer: RxActor, items: list) -> list:
        """A bot that wins a fight strips the body: what is left behind is little or nothing."""
        items.sort(key=lambda s: -rx_value(s))
        left = []
        for st in items:
            if rx_value(st) > 60 or rx_item(st[0])["kind"] in ("gun", "heal", "shield", "throw", "cash"):
                if killer.give(list(st)) is None:
                    continue
            if self.rnd.random() < 0.35 and rx_value(st) <= 60:
                if st[0] == "ammo":
                    st[1] = min(st[1], self.rnd.randint(4, 18))
                left.append(st)
        return left[:2]

    # -- grenades
    def throw(self, a: RxActor, tx: float, ty: float) -> bool:
        st = a.hot[a.sel] if a is self.me else None
        if a is self.me and (st is None or rx_item(st[0])["kind"] != "throw"):
            return False
        if a.cool > 0 or a.using is not None:
            return False
        it = rx_item("frag")
        d = _rxm.hypot(tx - a.x, ty - a.y) or 1.0
        reach = min(d, it["throw"])
        ex, ey = a.x + (tx - a.x) / d * reach, a.y + (ty - a.y) / d * reach
        t = self.world.ray(a.x, a.y, ex, ey)
        if t < 0.999:                                         # it bounces off the wall and drops in front of it
            t = max(0.0, t - 0.06)
            ex, ey = a.x + (ex - a.x) * t, a.y + (ey - a.y) * t
        if a is self.me:
            st[1] -= 1
            if st[1] <= 0:
                a.hot[a.sel] = None
        else:
            a.take("frag", 1)
        a.cool = 0.8
        self.nades.append({"x0": a.x, "y0": a.y, "x": a.x, "y": a.y, "x1": ex, "y1": ey, "t": 0.0, "fuse": it["fuse"],
                           "fly": 0.25 + reach / 30.0, "by": a})
        self.sfx.append(("pin", a.x, a.y, 0.8))
        self.sounds.append((a.x, a.y, 10.0, self.t))
        return True

    def _nades(self, dt: float) -> None:
        for n in self.nades:
            n["t"] += dt
            f = min(1.0, n["t"] / n["fly"])
            n["x"] = n["x0"] + (n["x1"] - n["x0"]) * f
            n["y"] = n["y0"] + (n["y1"] - n["y0"]) * f
            if n["t"] >= n["fuse"]:
                self.explode(n["x"], n["y"], n["by"])
        self.nades = [n for n in self.nades if n["t"] < n["fuse"]]

    def explode(self, x, y, by) -> None:
        it = rx_item("frag")
        R_ = it["radius"]
        for v in [self.me] + self.bots:
            if not v.alive or v.dropping > 0:
                continue
            d = _rxm.hypot(v.x - x, v.y - y)
            if d > R_:
                continue
            if self.world.ray(x, y, v.x, v.y, through_hide=True) < 0.98:
                continue                                       # walls and rocks take the blast
            dmg = it["dmg"] * (1.0 - (d / R_) ** 1.5)
            self._hurt(v, max(4.0, dmg), by, by.name if by is not None else tr("a grenade"))
        self.booms.append([x, y, 0.0])
        self.sfx.append(("boom", x, y, 1.0))
        self.sounds.append((x, y, 120.0, self.t))
        d = _rxm.hypot(self.me.x - x, self.me.y - y)
        if d < 30:
            self.me.suppress = min(1.0, self.me.suppress + (30 - d) / 25)

    # -- two bots far away fighting each other: you only hear it (and find what is left later)
    def _skirmish(self, dt: float) -> None:
        me = self.me
        sk = self.skirm
        if sk is None:
            self.skirm_t -= dt
            if self.skirm_t > 0 or self.t < 25:
                return
            self.skirm_t = self.rnd.uniform(70, 130)
            if sum(1 for b in self.bots if b.alive and not b.extracted) < 16:
                return
            far = [b for b in self.bots if b.alive and not b.extracted and b.dropping <= 0 and not getattr(b, "in_plane", False)
                   and abs(b.y - me.y) + abs(b.x - me.x) * 0.5 >= self.ACTIVE + 10 and not self.in_storm(b.y)]
            self.rnd.shuffle(far)
            for a in far:
                for b in far:
                    if b is not a and rx_biome_at(b.y) == rx_biome_at(a.y):
                        d = _rxm.hypot(b.x - a.x, b.y - a.y)
                        if d > 30:                                    # they found each other
                            k = (d - 22) / d
                            b.x, b.y = self.world.push_out(b.x - (b.x - a.x) * k, b.y - (b.y - a.y) * k, b.R)
                        self.skirm = {"a": a, "b": b, "left": self.rnd.uniform(5, 14), "shot": 0.0, "burst": 0,
                                      "nade": rx_biome_at(a.y) >= 1 and self.rnd.random() < 0.35}
                        return
            return
        a, b = sk["a"], sk["b"]
        sk["left"] -= dt
        sk["shot"] -= dt
        if not a.alive or not b.alive:
            self.skirm = None
            return
        if sk["shot"] <= 0:
            s = a if self.rnd.random() < 0.5 else b
            g = s.gun()
            key = g[0] if g is not None else "p9"
            quiet = rx_gun_fx(g, "quiet") if g is not None else 1.0
            n = self.rnd.randint(1, 5) if rx_item(key).get("auto") else 1
            for k in range(n):
                self.sfx.append(("supp" if quiet < 1 else "shot_" + key, s.x, s.y, 1.0, k * 60.0 / rx_item(key)["rpm"]))
            self.sounds.append((s.x, s.y, 48.0 * quiet, self.t))
            sk["shot"] = self.rnd.uniform(0.25, 1.4)
            if sk["nade"] and self.rnd.random() < 0.12:
                sk["nade"] = False
                self.sfx.append(("boom", (a.x + b.x) / 2, (a.y + b.y) / 2, 1.0, 0.0))
        if sk["left"] <= 0:
            pa = a.skill + a.prot() + a.hp / 200
            pb = b.skill + b.prot() + b.hp / 200
            loser, winner = (a, b) if self.rnd.random() * (pa + pb) < pb else (b, a)
            winner.hp = max(15.0, winner.hp - self.rnd.uniform(15, 60))
            self._die(loser, winner.name, "dead", winner)
            self.skirm = None

    # -- fishing and fires
    def fish(self) -> None:
        me = self.me
        if self.fishing is not None:
            if self.fishing["state"] == "bite":
                b = rx_biome_at(me.y)
                pool = [k for k in ("minnow", "perch", "trout", "salmon", "char") if rx_item(k)["lvl"] <= b]
                weights = [6, 5, 4, 3, 2][:len(pool)]
                key = self.rnd.choices(pool, weights=list(reversed(weights)) if b >= 3 else weights)[0]
                left = me.give([key, 1])
                self.say(tr("Caught a {f}").format(f=tr(rx_item(key)["name"])), "#4FA8FF")
                if left:
                    self.drop(me, left)
            self.fishing = None
            return
        if not self.world.water_near(me.x, me.y):
            self.say(tr("Stand next to water to fish"), "#8B95A8")
            return
        wait = self.rnd.uniform(5.0, 14.0) * me.fx.get("fish", 1.0)
        self.fishing = {"state": "wait", "t": wait}

    def fire_near(self, x, y):
        for f in self.world.fires:
            if (f["x"] - x) ** 2 + (f["y"] - y) ** 2 < 6.0:
                return f
        return None

    def light_fire(self, f) -> None:
        me = self.me
        if f["until"] > self.t:
            return
        dur = 60.0 if me.fx.get("fire") else 30.0
        if me.fx.get("fire"):
            pass
        elif me.take("wood", 1):
            pass
        elif me.count("cash") >= 30:
            me.take("cash", 30)
        else:
            self.say(tr("You need firewood or 30 R$ to light it"), "#FFA726")
            return
        f["until"] = self.t + dur
        self.say(tr("Fire lit: {s} s of warmth").format(s=int(dur)), "#FFA726")

    def drop(self, a: RxActor, st) -> None:
        for c in self.world.cont:
            if c["kind"] == "drop" and (c["x"] - a.x) ** 2 + (c["y"] - a.y) ** 2 < 2.5:
                c["items"].append(st)
                return
        self.world.cont.append({"kind": "drop", "x": a.x, "y": a.y, "b": rx_biome_at(a.y), "bld": a.inside if a.inside is not None else -1,
                                "items": [st], "open": True, "search": 0.0, "id": len(self.world.cont)})

    def cont_near(self, x, y):
        best, bd = None, 2.3 ** 2
        for c in self._conts_near(x, y):
            d = (c["x"] - x) ** 2 + (c["y"] - y) ** 2
            if d < bd and (c["items"] or not c["open"]):
                best, bd = c, d
        return best

    def _conts_near(self, x, y, d=4.0):
        return [c for c in self.world.cont if abs(c["x"] - x) < d and abs(c["y"] - y) < d]

    # -- bots
    def _bot_far(self, bt: RxActor, dt: float) -> None:
        """Asleep (far from you): no fights, but it still loots its biome now and then so the map empties out."""
        sy = self.storm_y()
        w = self.world
        # late in the raid, or with the storm close: head down to a pad and leave like a player would
        if self.t > 560 + bt.home_b * 45 or (sy > 0 and bt.y < sy + 120):
            pad = min(w.pads, key=lambda q: abs(q["x"] - bt.x) + abs(q["y"] - bt.y))
            dx, dy = pad["x"] - bt.x, pad["y"] - bt.y
            d = _rxm.hypot(dx, dy) or 1.0
            if d < 4.0:
                if w.pad_open(pad, self.t)[0]:
                    bt.search_t += dt
                    if bt.search_t > 12:
                        bt.alive = False
                        bt.extracted = True
                return
            sp = RX_WALK * 0.9 * dt
            ux, uy = dx / d, dy / d
            if bt.detour > 0:                    # stuck on a rock or a wall: walk around it for a moment
                bt.detour -= dt
                ux, uy = _rxm.cos(bt.detour_a), _rxm.sin(bt.detour_a)
            ox, oy = bt.x, bt.y
            bt.x, bt.y = w.push_out(bt.x + ux * sp, bt.y + uy * sp, bt.R)
            if _rxm.hypot(bt.x - ox, bt.y - oy) < sp * 0.3 and bt.detour <= 0:
                bt.detour = 1.5
                bt.detour_a = _rxm.atan2(dy, dx) + self.rnd.choice((-1, 1)) * self.rnd.uniform(1.2, 1.9)
            self._storm(bt, dt)
            self._cold(bt, dt)
            return
        if sy > 0 and bt.y < sy + 50:
            bt.y = min(RX_H - 30, bt.y + RX_WALK * 0.9 * dt)
            bt.x, bt.y = self.world.push_out(bt.x, bt.y, bt.R)
            self._storm(bt, dt)
            if not bt.alive:
                return
        bt.path_t -= dt
        if bt.path_t <= 0:
            bt.path_t = self.rnd.uniform(70, 110)
            cs = [c for c in self.world.cont if c["b"] == rx_biome_at(bt.y) and not c["open"] and c["kind"] != "body"
                  and abs(c["y"] - self.me.y) > self.ACTIVE and abs(c["y"] - bt.y) < 120 and not self.in_storm(c["y"] - 40)]
            if cs and self.rnd.random() < 0.3:
                c = self.rnd.choice(cs)
                c["open"] = True
                for st in c["items"][: self.rnd.randint(1, 2)]:
                    bt.give(st)
                    c["items"].remove(st)
                bt.x, bt.y = c["x"] + self.rnd.uniform(-2, 2), c["y"] + self.rnd.uniform(-2, 2)
                bt.x, bt.y = self.world.push_out(bt.x, bt.y, bt.R)

    def _sees(self, bt: RxActor, v: RxActor, dt: float) -> float:
        """How fast the bot's ? fills (per second) looking at v right now, 0 if it can't see v."""
        if not v.alive or v.dropping > 0:
            return 0.0
        dx, dy = v.x - bt.x, v.y - bt.y
        d = _rxm.hypot(dx, dy)
        b = rx_biome_at(bt.y)
        rng = 36.0 * self.sight(b) * bt.sight_bonus() * (0.45 if self.in_storm(bt.y) else 1.0)
        ang = abs((_rxm.atan2(dy, dx) - bt.face + _rxm.pi) % (2 * _rxm.pi) - _rxm.pi)
        cone = _rxm.radians(65 if bt.sus < 0.3 else 110)
        boost = 1.0
        n = self.night()
        if n > 0.2:
            if v.lit():                                      # a beam in the dark is seen from far, from any side
                rng = max(rng, 62.0)
                cone = _rxm.radians(150)
                boost = 2.5
            elif v.loud > 0:                                 # so is a muzzle flash
                rng = max(rng, 45.0)
            lt = bt.light() if bt.light_on else None
            if lt is not None and ang < _rxm.radians(lt[0] / 2) and d < lt[1]:
                rng = max(rng, lt[1])
                boost *= 1.4
        if d > rng:
            return 0.0
        if d > 3.0 and ang > cone:
            return 0.0
        if self.world.ray(bt.x, bt.y, v.x, v.y) < 0.999:
            return 0.0
        vis = 1.0
        if v.crouch:
            vis *= 0.6
        hide = self.world.hide_at(v.x, v.y)
        if v.cloak is not None:
            ci = rx_item(v.cloak[0])
            if self.world.g(v.x, v.y) in ci.get("on", []):
                hide = 1.0 - (1.0 - hide) * (1.0 - ci["hide"])
        if hide > 0:
            vis *= (1.0 - hide) * v.fx.get("cover", 1.0)
        if v.inside is not None and v.inside != bt.inside:
            vis *= 0.6
        if v.sprint:
            vis *= 1.4
        elif v.moving < 0.3:
            vis *= 0.7
        if v.loud > 0:
            vis *= 2.0
        vis *= v.fx.get("spot", 1.0) * boost
        return vis * 1.6 / (0.6 + d / 10.0) * (0.85 + 0.3 * bt.skill)

    def _bot(self, bt: RxActor, dt: float) -> None:
        me, w, rnd = self.me, self.world, self.rnd
        bt.biome = rx_biome_at(bt.y)
        bt.loud = max(0.0, bt.loud - dt)
        self._cold(bt, dt)
        self._storm(bt, dt)
        self._gear_tick(bt, dt)
        if bt.using is not None:
            st, left, tot = bt.using
            left -= dt
            if left <= 0:
                self._apply_use(bt, st)
                bt.using = None
            else:
                bt.using = (st, left, tot)
        # senses: you first, then the other bots (they fight each other too, now and then)
        tgt = bt.target if bt.target is not None and bt.target.alive and not bt.target.extracted else None
        rate = self._sees(bt, me, dt)
        if rate > 0:
            bt.sus = min(1.0, bt.sus + rate * dt)
            if bt.sus >= 0.35:
                bt.lx, bt.ly = me.x, me.y
            if bt.sus >= 1.0:
                if bt.state != "fight" or tgt is not me:
                    bt.react = max(0.18, 0.55 - 0.3 * bt.skill + rnd.uniform(-0.08, 0.12)) + (RX_NB - 1 - bt.home_b) * 0.07
                bt.state = "fight"
                bt.target = tgt = me
                bt.seen_t = 0.0
                bt.lx, bt.ly = me.x, me.y
        elif tgt is me or tgt is None:
            bt.seen_t += dt
            if bt.state != "fight":
                bt.sus = max(0.0, bt.sus - 0.22 * dt)
        if tgt is not None and tgt is not me:
            if self._sees(bt, tgt, dt) > 0 or (tgt.x - bt.x) ** 2 + (tgt.y - bt.y) ** 2 < 9:
                bt.seen_t = 0.0
                bt.lx, bt.ly = tgt.x, tgt.y
            else:
                bt.seen_t += dt
        bt.scan_t -= dt
        late = self.t > 560 + bt.home_b * 45
        if bt.scan_t <= 0 and bt.state != "fight" and not late:
            bt.scan_t = rnd.uniform(0.8, 1.4)
            for o in self.bots:
                if o is bt or not o.alive or o.extracted or o.dropping > 0 or getattr(o, "in_plane", False):
                    continue
                if (o.x - bt.x) ** 2 + (o.y - bt.y) ** 2 < 26 * 26 and rnd.random() < 0.035 and self._sees(bt, o, dt) > 0:
                    bt.target = tgt = o
                    bt.state = "fight"
                    bt.react = rnd.uniform(0.3, 0.7)
                    bt.seen_t = 0.0
                    bt.lx, bt.ly = o.x, o.y
                    break
        if bt.state == "fight" and tgt is None:
            bt.state = "check"
            bt.sus = 0.6
            bt.target = None
        # lights at night: on when searching or fighting, and the careless ones keep them on
        if bt.light() is not None:
            want = self.night() > 0.35 and (bt.state in ("check", "fight") or bt.skill < 0.55)
            if want != bt.light_on:
                bt.light_on = want
        for sx, sy, sr, st_ in self.sounds:
            d2 = (sx - bt.x) ** 2 + (sy - bt.y) ** 2
            if d2 < sr * sr and bt.state != "fight":
                bt.sus = max(bt.sus, 0.6 if d2 > 400 else 0.95)
                bt.lx, bt.ly = sx, sy
                bt.state = "check"
        if bt.state == "fight" and bt.seen_t > 7.0:
            bt.state = "check"
            bt.sus = 0.7
        if bt.state == "check" and bt.sus <= 0.05:
            bt.state = "loot"
        # wants
        g = bt.gun()
        if bt.hp < 45 and bt.using is None and bt.state != "fight" or (bt.hp < 35 and bt.seen_t > 1.5 and bt.using is None):
            for i, s in enumerate(bt.hot):
                if s is not None and rx_item(s[0])["kind"] == "heal":
                    bt.sel = i
                    self.use_selected(bt)
                    bt.sel = 0
                    break
        if bt.warm < 35 and bt.using is None:
            for i, s in enumerate(bt.hot):
                if s is not None and rx_item(s[0])["kind"] == "warm":
                    bt.sel = i
                    self.use_selected(bt)
                    bt.sel = 0
                    break
        speed = RX_WALK * bt.speed_mult()
        tx_, ty_ = None, None
        sy = self.storm_y()
        fleeing = sy > 0 and bt.y < sy + 70 and not (bt.state == "fight" and bt.seen_t < 1.0)
        if fleeing:
            tx_, ty_ = max(20, min(RX_W - 20, bt.x + _rxm.sin(bt.skill * 40) * 10)), min(RX_H - 30, max(bt.y, sy) + 60)
            bt.face = _rxm.atan2(ty_ - bt.y, tx_ - bt.x)
            speed = RX_SPRINT * bt.speed_mult() if bt.y < sy + 20 else speed
        elif bt.state == "fight":
            tg = bt.target if bt.target is not None else me
            d = _rxm.hypot(tg.x - bt.x, tg.y - bt.y)
            if bt.seen_t < 0.3:
                bt.face = _rxm.atan2(tg.y - bt.y, tg.x - bt.x)
            else:
                bt.face = _rxm.atan2(bt.ly - bt.y, bt.lx - bt.x)
            want = (rx_item(g[0])["range"] * 0.55) if g is not None else 15
            bt.strafe_t -= dt
            if bt.strafe_t <= 0:
                bt.strafe_t = rnd.uniform(0.8, 2.0)
                bt.strafe = rnd.choice((-1, 1))
            if bt.seen_t < 0.5:
                px, py = -_rxm.sin(bt.face) * bt.strafe, _rxm.cos(bt.face) * bt.strafe
                fwd = 0.0 if abs(d - want) < 4 else (1.0 if d > want else -0.8)
                tx_, ty_ = bt.x + (px * 0.7 + _rxm.cos(bt.face) * fwd) * 4, bt.y + (py * 0.7 + _rxm.sin(bt.face) * fwd) * 4
                speed *= 0.8
            else:
                tx_, ty_ = bt.lx, bt.ly
            # lost sight of you behind cover: a grenade to flush you out
            bt.nade_t = max(0.0, bt.nade_t - dt)
            ld = _rxm.hypot(bt.lx - bt.x, bt.ly - bt.y)
            if 1.0 < bt.seen_t < 6.0 and 7.0 < ld < 20.0 and bt.nade_t <= 0 and bt.count("frag") > 0 and rnd.random() < dt * 0.6:
                if self.throw(bt, bt.lx + rnd.uniform(-1.5, 1.5), bt.ly + rnd.uniform(-1.5, 1.5)):
                    bt.nade_t = 10.0
            # shoot only at what it can see, after its reaction time, in bursts, with honest spread
            if bt.react > 0:
                bt.react -= dt
            elif g is not None and bt.seen_t < 0.25 and bt.reload <= 0 and bt.cool <= 0 and bt.using is None:
                if bt.burst_pause > 0:
                    bt.burst_pause -= dt
                elif g[2] > 0:
                    err = (5.5 - 3.5 * bt.skill) * (1.0 + min(tg.moving, 6.0) / 5.0) + d * 0.04
                    err *= 1.3 - 0.075 * bt.home_b                  # plains bots are the clumsiest
                    aim = _rxm.atan2(tg.y - bt.y, tg.x - bt.x) + _rxm.radians(rnd.gauss(0, err * 0.35))
                    if w.ray(bt.x, bt.y, tg.x, tg.y) > 0.995:
                        self._fire(bt, g, aim, d > 25, 99.0, extra_err=err * 0.4)
                        bt.burst += 1
                        it = rx_item(g[0])
                        if not it["auto"] or bt.burst >= rnd.randint(3, 6):
                            bt.burst = 0
                            bt.burst_pause = rnd.uniform(0.35, 0.9) if it["auto"] else rnd.uniform(0.25, 0.6)
                else:
                    self._start_reload(bt)
            elif g is not None and bt.cool <= 0:
                bt.burst_pause = max(0.0, bt.burst_pause - dt)
        elif bt.state == "check":
            tx_, ty_ = bt.lx, bt.ly
            bt.face = _rxm.atan2(bt.ly - bt.y, bt.lx - bt.x)
            speed *= 0.75
            if _rxm.hypot(bt.lx - bt.x, bt.ly - bt.y) < 2.0:
                bt.face += dt * 1.6
                bt.sus = max(0.0, bt.sus - 0.12 * dt)
        else:
            # loot: walk to an unopened container in this biome, search it; extract once it has enough or late
            late = self.t > 560 + (bt.home_b * 45)
            if late or len([s for s in bt.inv if s is not None]) >= 8:
                pads = w.pads
                if pads:
                    p = min(pads, key=lambda p: (p["x"] - bt.x) ** 2 + (p["y"] - bt.y) ** 2)
                    tx_, ty_ = p["x"], p["y"]
                    if (p["x"] - bt.x) ** 2 + (p["y"] - bt.y) ** 2 < 6 and w.pad_open(p, self.t)[0]:
                        bt.search_t += dt
                        if bt.search_t > 12:
                            bt.alive = False
                            bt.extracted = True
                        tx_ = None
            if tx_ is None and bt.alive and not bt.extracted:
                c = bt.cont
                if c is None or c["open"] or rnd.random() < dt * 0.02:
                    cs = [c for c in w.cont if not c["open"] and c["kind"] != "body" and
                          abs(c["y"] - bt.y) < 70 and abs(c["x"] - bt.x) < 90]
                    c = bt.cont = min(cs, key=lambda c: (c["x"] - bt.x) ** 2 + (c["y"] - bt.y) ** 2 + rnd.uniform(0, 400)) if cs else None
                if c is not None:
                    tx_, ty_ = c["x"], c["y"]
                    if (c["x"] - bt.x) ** 2 + (c["y"] - bt.y) ** 2 < 3.2:
                        tx_ = None
                        bt.search_t += dt
                        if bt.search_t >= c["search"]:
                            bt.search_t = 0.0
                            c["open"] = True
                            for st in list(c["items"]):
                                if rx_item(st[0])["kind"] in ("valuable", "cash", "heal", "warm", "ammo", "shield"):
                                    if bt.give(st) is None:
                                        c["items"].remove(st)
                            bt.cont = None
                else:
                    if bt.goal is None or rnd.random() < dt * 0.05:
                        bt.goal = (max(15, min(RX_W - 15, bt.x + rnd.uniform(-40, 40))), bt.y + rnd.uniform(-40, 40))
                    tx_, ty_ = bt.goal
            if tx_ is not None:
                bt.face = _rxm.atan2(ty_ - bt.y, tx_ - bt.x)
            else:
                bt.face += _rxm.sin(self.t * 0.7 + bt.skill * 9) * dt * 0.8
        if tx_ is not None:
            self._steer(bt, tx_, ty_, speed, dt)
        else:
            self._move(bt, 0.0, 0.0, 0.0, dt)

    def _steer(self, bt, tx_, ty_, speed, dt) -> None:
        w = self.world
        # into or out of a building: through its door
        bd_t = w.building_at(tx_, ty_)
        here = bt.inside
        if bd_t is not None and here != bd_t.idx:
            dx_, dy_ = min(bd_t.doors, key=lambda d: (d[0] - bt.x) ** 2 + (d[1] - bt.y) ** 2)
            ox = 1.6 if dx_ >= bd_t.x + bd_t.w - 0.1 else -1.6 if dx_ <= bd_t.x + 0.1 else 0
            oy = 1.6 if dy_ >= bd_t.y + bd_t.h - 0.1 else -1.6 if dy_ <= bd_t.y + 0.1 else 0
            if (bt.x - dx_ - ox) ** 2 + (bt.y - dy_ - oy) ** 2 > 1.0 and (bt.x - dx_) ** 2 + (bt.y - dy_) ** 2 > 0.6:
                tx_, ty_ = dx_ + ox, dy_ + oy
            else:
                tx_, ty_ = dx_ - ox, dy_ - oy
        elif here is not None and (bd_t is None or bd_t.idx != here):
            bd = w.bld[here]
            dx_, dy_ = min(bd.doors, key=lambda d: (d[0] - tx_) ** 2 + (d[1] - ty_) ** 2)
            ox = 1.6 if dx_ >= bd.x + bd.w - 0.1 else -1.6 if dx_ <= bd.x + 0.1 else 0
            oy = 1.6 if dy_ >= bd.y + bd.h - 0.1 else -1.6 if dy_ <= bd.y + 0.1 else 0
            tx_, ty_ = dx_ + ox, dy_ + oy
        dx, dy = tx_ - bt.x, ty_ - bt.y
        L = _rxm.hypot(dx, dy)
        if L < 0.4:
            self._move(bt, 0.0, 0.0, 0.0, dt)
            return
        a0 = _rxm.atan2(dy, dx)
        if bt.detour > 0:
            bt.detour -= dt
            a0 = bt.detour_a
        best = a0
        for off in (0, 0.6, -0.6, 1.2, -1.2, 1.8, -1.8):
            a = a0 + off
            if not w.solid_at(bt.x + _rxm.cos(a) * 1.4, bt.y + _rxm.sin(a) * 1.4, bt.R) and \
                    w.g(bt.x + _rxm.cos(a) * 1.6, bt.y + _rxm.sin(a) * 1.6) != T_WATER or off == 1.8:
                best = a
                break
        self._move(bt, _rxm.cos(best), _rxm.sin(best), speed, dt)
        bt.stuck_t += dt
        if bt.stuck_t > 1.2:
            if _rxm.hypot(bt.x - bt.sx, bt.y - bt.sy) < 0.6:
                bt.detour = 1.4
                bt.detour_a = a0 + self.rnd.choice((-1, 1)) * self.rnd.uniform(1.3, 2.2)
            bt.stuck_t = 0.0
            bt.sx, bt.sy = bt.x, bt.y

    # -- what you bring home
    def haul(self) -> list:
        return rx_flat(self.me.all_stacks())

    def lock_pocket(self) -> bool:
        me = self.me
        if me.pocket is None or me.pocket_locked or not me.alive:
            return False
        me.pocket_locked = True
        self.say(tr("Safe pocket locked: {i} is yours even if you die").format(i=tr(rx_item(me.pocket[0])["name"])), "#FFC94A")
        return True

    def kept_on_death(self) -> list:
        me = self.me
        return [list(me.pocket[:2])] if me.pocket is not None and me.pocket_locked else []

    def haul_value(self) -> int:
        return sum(rx_value(s) for s in self.haul())

    def gained_value(self) -> int:
        """Value of what you bring home minus what you brought in."""
        have = {}
        for k, n in self.haul():
            have[k] = have.get(k, 0) + n
        for k, n in self.loadout_stacks:
            have[k] = have.get(k, 0) - n
        return sum(max(0, n) * rx_item(k)["sell"] for k, n in have.items())
