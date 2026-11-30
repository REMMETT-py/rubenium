

# ---------------------------------------------------------------------------------------------------- sound (3D)
# 11.13: R-Extraction gets its own little mixer: many sounds at once, each placed left or right and quieter with
# distance, far ones muffled and late (sound travels at 343 m/s). Everything is made in code, once, on a thread.
# Output: the Windows wave device (winmm), fed from a timer. Elsewhere it mixes silently (the tests use that).
try:
    import audioop as _rxa  # noqa: E402   (fast C mixing; gone in Python 3.13, then we mix in Python)
except Exception:  # noqa: BLE001
    _rxa = None
import array as _rxarr  # noqa: E402

RXA_RATE = 22050


class _RxWaveOut:
    """A few buffers queued on the default wave device; the mixer refills whichever the device is done with."""
    WHDR_INQUEUE = 0x10

    def __init__(self, frames: int, nbuf: int) -> None:
        import ctypes
        from ctypes import wintypes as Wt
        self.ok = False
        self.ct = ctypes

        class WAVEFORMATEX(ctypes.Structure):
            _fields_ = [("wFormatTag", Wt.WORD), ("nChannels", Wt.WORD), ("nSamplesPerSec", Wt.DWORD),
                        ("nAvgBytesPerSec", Wt.DWORD), ("nBlockAlign", Wt.WORD), ("wBitsPerSample", Wt.WORD),
                        ("cbSize", Wt.WORD)]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", Wt.DWORD), ("dwBytesRecorded", Wt.DWORD),
                        ("dwUser", ctypes.c_size_t), ("dwFlags", Wt.DWORD), ("dwLoops", Wt.DWORD),
                        ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]
        self.HDR = WAVEHDR
        wm = self.wm = ctypes.WinDLL("winmm")
        wm.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint, ctypes.POINTER(WAVEFORMATEX),
                                   ctypes.c_size_t, ctypes.c_size_t, Wt.DWORD]
        wm.waveOutOpen.restype = ctypes.c_uint
        for fn in ("waveOutPrepareHeader", "waveOutUnprepareHeader", "waveOutWrite"):
            getattr(wm, fn).argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
            getattr(wm, fn).restype = ctypes.c_uint
        for fn in ("waveOutReset", "waveOutClose"):
            getattr(wm, fn).argtypes = [ctypes.c_void_p]
            getattr(wm, fn).restype = ctypes.c_uint
        fmt = WAVEFORMATEX(1, 2, RXA_RATE, RXA_RATE * 4, 4, 16, 0)
        self.fmt = fmt
        h = ctypes.c_void_p()
        if wm.waveOutOpen(ctypes.byref(h), 0xFFFFFFFF, ctypes.byref(fmt), 0, 0, 0) != 0 or not h.value:
            return
        self.h = h
        self.nbytes = frames * 4
        self.bufs, self.hdrs = [], []
        for _ in range(nbuf):
            b = ctypes.create_string_buffer(self.nbytes)
            hd = WAVEHDR()
            hd.lpData = ctypes.cast(b, ctypes.c_void_p).value
            hd.dwBufferLength = self.nbytes
            if wm.waveOutPrepareHeader(h, ctypes.byref(hd), ctypes.sizeof(hd)) != 0:
                self.close()
                return
            self.bufs.append(b)
            self.hdrs.append(hd)
        self.ok = True

    def free(self) -> list:
        return [i for i, hd in enumerate(self.hdrs) if not (hd.dwFlags & self.WHDR_INQUEUE)]

    def write(self, i: int, data: bytes) -> None:
        ct = self.ct
        ct.memmove(self.bufs[i], data, min(len(data), self.nbytes))
        hd = self.hdrs[i]
        hd.dwFlags &= ~0x1
        self.wm.waveOutWrite(self.h, ct.byref(hd), ct.sizeof(hd))

    def close(self) -> None:
        ct = self.ct
        try:
            if getattr(self, "h", None) is not None:
                self.wm.waveOutReset(self.h)
                for hd in getattr(self, "hdrs", []):
                    self.wm.waveOutUnprepareHeader(self.h, ct.byref(hd), ct.sizeof(hd))
                self.wm.waveOutClose(self.h)
        except Exception as exc:  # noqa: BLE001
            log.debug("wave out close: %s", exc)
        self.h = None
        self.ok = False


def _rxs_lp(src: list, fc: float) -> list:
    a = 1.0 - _rxm.exp(-2 * _rxm.pi * fc / RXA_RATE)
    y = 0.0
    out = []
    for x in src:
        y += a * (x - y)
        out.append(y)
    return out


def _rxs_hp(src: list, fc: float) -> list:
    lo = _rxs_lp(src, fc)
    return [x - l_ for x, l_ in zip(src, lo)]


def _rxs_bp(src: list, f: float, q: float) -> list:
    r = _rxm.exp(-_rxm.pi * f / (q * RXA_RATE))
    c1, c2 = 2 * r * _rxm.cos(2 * _rxm.pi * f / RXA_RATE), -r * r
    y1 = y2 = 0.0
    out = []
    for x in src:
        y = (1 - r) * x + c1 * y1 + c2 * y2
        out.append(y)
        y1, y2 = y, y1
    return out


def _rxs_norm(buf: list, peak: float) -> list:
    m = max(1e-6, max(abs(x) for x in buf))
    k = peak / m
    return [x * k for x in buf]


def _rxs_echo(buf: list, taps) -> list:
    n = len(buf) + int(max(d for d, _g in taps) * RXA_RATE) + 1
    out = buf + [0.0] * (n - len(buf))
    for d, g in taps:
        o = int(d * RXA_RATE)
        for i, x in enumerate(buf):
            out[i + o] += x * g
    return out


def rx_synth(name: str) -> list:
    """The samples (floats, mono) of one R-Extraction sound."""
    R = RXA_RATE
    rnd = _rxr.Random(hash(name) & 0xFFFFFF)

    def noise(sec):
        return [rnd.uniform(-1, 1) for _ in range(int(sec * R))]

    def env(buf, att, dec, hold=0.0):
        out = []
        for i, x in enumerate(buf):
            t = i / R
            e = min(1.0, t / att) if att > 0 else 1.0
            if t > hold:
                e *= _rxm.exp(-(t - hold) / dec)
            out.append(x * e)
        return out

    def tone(f0, f1, sec, dec):
        out, ph = [], 0.0
        n = int(sec * R)
        for i in range(n):
            t = i / n
            ph += 2 * _rxm.pi * (f0 + (f1 - f0) * t) / R
            out.append(_rxm.sin(ph) * _rxm.exp(-i / R / dec))
        return out

    def add(*bufs):
        n = max(len(b) for b in bufs)
        out = [0.0] * n
        for b in bufs:
            for i, x in enumerate(b):
                out[i] += x
        return out

    def gun(crack, body_f, body_dec, thump_f, thump_g, tail, peak=0.95):
        c = env(_rxs_hp(noise(0.03), 1800), 0.0003, 0.004)
        b = env(_rxs_lp(noise(body_dec * 5), body_f), 0.0008, body_dec)
        th = [x * thump_g for x in tone(thump_f * 1.6, thump_f, 0.25, 0.06)]
        tl = env(_rxs_lp(noise(tail * 4), 1300), 0.01, tail)
        tl = [x * 0.3 for x in tl]
        return _rxs_norm(add([x * crack for x in c], b, th, tl), peak)

    far = name.startswith("far_")
    base = name[4:] if far else name
    if base.startswith("shot_"):
        k = base[5:]
        spec = {"p9": (1.4, 2600, 0.035, 110, 0.5, 0.18), "scout": (1.1, 2900, 0.03, 120, 0.35, 0.16),
                "breacher": (1.0, 1500, 0.09, 70, 1.1, 0.35), "ranger": (1.6, 2200, 0.05, 95, 0.7, 0.28),
                "longbow": (2.0, 1900, 0.08, 75, 1.0, 0.5), "warden": (1.5, 2000, 0.06, 85, 0.85, 0.3)}.get(k, (1.4, 2400, 0.04, 100, 0.6, 0.2))
        buf = gun(*spec)
    elif base == "supp":
        buf = _rxs_norm(add(env(_rxs_lp(noise(0.25), 900), 0.001, 0.03), [x * 0.6 for x in tone(240, 120, 0.08, 0.02)],
                            [x * 0.25 for x in env(_rxs_bp(noise(0.05), 3200, 4), 0.0005, 0.008)]), 0.6)
    elif base == "boom":
        crack = env(_rxs_hp(noise(0.05), 900), 0.0005, 0.01)
        rumble = env(_rxs_lp(_rxs_lp(noise(2.0), 220), 160), 0.004, 0.45)
        low = [x * 1.4 for x in tone(70, 32, 1.0, 0.35)]
        debris = env(_rxs_bp(noise(1.2), 2500, 2), 0.15, 0.3, 0.1)
        buf = _rxs_norm(add([x * 1.3 for x in crack], [x * 3 for x in rumble], low, [x * 0.25 for x in debris]), 1.0)
    elif base.startswith("step_"):
        surf = base[5:].rstrip("0123456789")
        if surf == "grass":
            buf = env(_rxs_bp(noise(0.14), 3000, 1.2), 0.012, 0.03)
            buf = add(buf, [x * 0.4 for x in env(_rxs_lp(noise(0.08), 300), 0.002, 0.02)])
        elif surf == "dirt":
            buf = add(env(_rxs_lp(noise(0.1), 700), 0.002, 0.025), [x * 0.6 for x in tone(140, 90, 0.08, 0.02)])
        elif surf == "mud":
            sq = env(_rxs_bp(noise(0.22), 520, 3), 0.02, 0.06)
            buf = add(sq, [x * 0.5 for x in tone(300, 140, 0.18, 0.05)], [x * 0.5 for x in env(_rxs_lp(noise(0.08), 250), 0.002, 0.02)])
        elif surf == "water":
            buf = add(env(_rxs_bp(noise(0.3), 1800, 0.9), 0.008, 0.08), [x * 0.3 for x in tone(900, 1500, 0.06, 0.02)],
                      [x * 0.3 for x in tone(700, 1200, 0.2, 0.03)])
        elif surf == "snow":
            buf = [0.0] * int(0.18 * R)
            for g in range(9):
                o = int(rnd.uniform(0, 0.12) * R)
                gr = env(_rxs_bp(noise(0.03), rnd.uniform(2500, 5500), 2.5), 0.0005, 0.006)
                for i, x in enumerate(gr):
                    if o + i < len(buf):
                        buf[o + i] += x
            buf = add(buf, [x * 0.5 for x in env(_rxs_lp(noise(0.1), 400), 0.004, 0.03)])
        elif surf == "ice":
            buf = add(env(_rxs_hp(noise(0.02), 3000), 0.0003, 0.003), env(_rxs_bp(noise(0.12), 5200, 6), 0.002, 0.03))
        elif surf == "rock":
            buf = add(env(_rxs_bp(noise(0.06), 1800, 3), 0.0004, 0.012), [x * 0.7 for x in tone(180, 120, 0.06, 0.015)])
        else:                                        # wood floor: a hollow knock
            buf = add(env(_rxs_bp(noise(0.12), 320, 6), 0.001, 0.035), [x * 0.5 for x in env(_rxs_bp(noise(0.06), 950, 5), 0.001, 0.015)])
        buf = _rxs_norm(buf, 0.55)
    elif base in ("reload", "reload_end", "dry"):
        buf = [0.0] * int(0.5 * R)
        clicks = {"reload": [(0.0, 2300), (0.16, 1500), (0.34, 1900)], "reload_end": [(0.0, 1700), (0.1, 2600)],
                  "dry": [(0.0, 3200)]}[base]
        for t0, f in clicks:
            c = env(_rxs_bp(noise(0.04), f, 7), 0.0003, 0.006)
            o = int(t0 * R)
            for i, x in enumerate(c):
                if o + i < len(buf):
                    buf[o + i] += x
        buf = _rxs_norm(buf[: int((max(t for t, _f in clicks) + 0.06) * R)], 0.45)
    elif base == "crack":
        buf = _rxs_norm(add(env(_rxs_hp(noise(0.012), 4000), 0.0002, 0.002),
                            [x * 0.35 for x in env(_rxs_bp(noise(0.15), 2400, 1.5), 0.03, 0.03)]), 0.75)
    elif base in ("hit", "hit_me"):
        buf = add(env(_rxs_lp(noise(0.12), 500 if base == "hit" else 350), 0.001, 0.025), tone(110, 60, 0.1, 0.03))
        if base == "hit_me":
            buf = add(buf, [x * 0.4 for x in env(_rxs_bp(noise(0.05), 1800, 3), 0.001, 0.01)])
        buf = _rxs_norm(buf, 0.6)
    elif base == "fall":
        buf = _rxs_norm(add(env(_rxs_lp(noise(0.3), 300), 0.004, 0.06), tone(80, 45, 0.25, 0.07)), 0.55)
    elif base == "pin":
        buf = _rxs_norm(add(tone(2600, 2580, 0.4, 0.12), [x * 0.5 for x in tone(3900, 3880, 0.3, 0.06)],
                            env(_rxs_hp(noise(0.01), 3000), 0.0002, 0.002)), 0.35)
    elif base in ("open", "pickup", "heal"):
        f, sec = {"open": (1400, 0.35), "pickup": (2400, 0.12), "heal": (1900, 0.5)}[base]
        buf = env(_rxs_bp(noise(sec), f, 1.4), 0.02, sec / 3)
        if base == "open":
            buf = add(buf, [x * 0.3 for x in tone(180, 260, 0.3, 0.1)])
        buf = _rxs_norm(buf, 0.4)
    elif base == "heart":
        b1 = tone(62, 45, 0.12, 0.04)
        b2 = [0.0] * int(0.22 * R) + [x * 0.7 for x in tone(58, 42, 0.12, 0.04)]
        buf = _rxs_norm(add(b1, b2), 0.7)
    elif base == "beep":
        buf = _rxs_norm(tone(1320, 1320, 0.12, 0.05), 0.3)
    elif base in ("wind", "rain", "fire", "storm", "hum"):
        sec = 4.0
        n = int(sec * R)
        if base in ("wind", "storm"):
            src = _rxs_lp(noise(sec), 520 if base == "wind" else 900)
            buf = [x * (0.55 + 0.45 * _rxm.sin(2 * _rxm.pi * i / n * (2 if base == "wind" else 3) + 1.3)) for i, x in enumerate(src)]
            if base == "storm":
                hs = _rxs_hp(noise(sec), 2500)
                buf = [a_ + 0.18 * b_ for a_, b_ in zip(buf, hs)]
        elif base == "rain":
            buf = [x * 0.5 for x in _rxs_hp(noise(sec), 1500)]
            for _ in range(140):
                o = rnd.randint(0, n - 300)
                d = env(_rxs_bp(noise(0.012), rnd.uniform(2000, 6000), 4), 0.0003, 0.003)
                for i, x in enumerate(d):
                    buf[o + i] += x * 0.8
        elif base == "fire":
            buf = [x * 0.35 for x in _rxs_lp(noise(sec), 600)]
            for _ in range(70):
                o = rnd.randint(0, n - 400)
                d = env(_rxs_hp(noise(0.015), 1500), 0.0002, 0.003)
                g = rnd.uniform(0.6, 1.6)
                for i, x in enumerate(d):
                    buf[o + i] += x * g
        else:
            buf = [0.5 * _rxm.sin(2 * _rxm.pi * 60 * i / R) + 0.25 * _rxm.sin(2 * _rxm.pi * 120 * i / R) for i in range(n)]
        # loop seamlessly: cross-fade the end into the start
        m = int(0.25 * R)
        for i in range(m):
            f = i / m
            buf[i] = buf[i] * f + buf[n - m + i] * (1 - f)
        buf = _rxs_norm(buf[: n - m], 0.5)
    else:
        buf = [0.0] * 10
    if far:
        # far away: the highs are gone, the echo off the mountain stays
        buf = _rxs_lp(_rxs_lp(buf, 650), 900)
        buf = _rxs_echo(buf, [(0.14, 0.45), (0.33, 0.3), (0.61, 0.18)])
        buf = _rxs_norm(buf, 0.8)
    return buf


class RxAudio(QObject):
    """The mixer. play() places a sound in the world; set_loop() keeps a bed of wind, rain or fire going."""
    FRAMES = 384
    NBUF = 5
    # name: (reference distance m, farthest m it is heard, distance where it turns into the far version)
    REACH = {"shot": (14.0, 650.0, 75.0), "supp": (6.0, 60.0, 999.0), "boom": (22.0, 900.0, 90.0),
             "step": (3.0, 38.0, 999.0), "crack": (2.0, 10.0, 999.0)}
    SOUNDS = (["shot_" + k for k in ("p9", "scout", "breacher", "ranger", "longbow", "warden")] +
              ["far_shot_" + k for k in ("p9", "scout", "breacher", "ranger", "longbow", "warden")] +
              ["supp", "boom", "far_boom", "reload", "reload_end", "dry", "crack", "hit", "hit_me", "fall", "pin",
               "open", "pickup", "heal", "heart", "beep", "wind", "rain", "fire", "storm", "hum"] +
              ["step_%s%d" % (s, v) for s in ("grass", "dirt", "mud", "water", "snow", "ice", "rock", "wood") for v in (0, 1)])

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        import threading
        self.snd: dict = {}
        self.voices: list = []
        self.loops: dict = {}                       # name: [pos, gain_l, gain_r]
        self.lx = self.ly = 0.0
        self.master = 0.85
        self.out = None
        self.closed = False
        self.sink = None                            # tests: a list that collects mixed blocks
        if win.IS_WIN:
            try:
                self.out = _RxWaveOut(self.FRAMES, self.NBUF)
                if not self.out.ok:
                    self.out = None
            except Exception as exc:  # noqa: BLE001
                log.info("rx audio off: %s", exc)
                self.out = None
        self.th = threading.Thread(target=self._make, name="rx-audio", daemon=True)
        self.th.start()
        RX_WORKERS.add(self)
        self.tm = QTimer(self)
        self.tm.setTimerType(Qt.TimerType.PreciseTimer)
        self.tm.setInterval(8)
        self.tm.timeout.connect(self.pump)
        self.tm.start()

    def _make(self) -> None:
        for nm in self.SOUNDS:
            if self.closed:
                return
            try:
                buf = rx_synth(nm)
                a = _rxarr.array("h", (int(max(-1.0, min(1.0, x)) * 32000) for x in buf))
                self.snd[nm] = a.tobytes()
            except Exception as exc:  # noqa: BLE001
                log.warning("rx sound %s: %s", nm, exc)

    def close(self) -> None:
        if self.closed and self.out is None:
            return
        self.closed = True
        try:
            self.tm.stop()
        except RuntimeError:                         # the Qt side is already gone (app exit)
            pass
        if self.out is not None:
            self.out.close()
            self.out = None
        if self.th.is_alive() and threading_current() is not self.th:
            self.th.join(2.0)

    def listener(self, x: float, y: float) -> None:
        self.lx, self.ly = x, y

    def _place(self, x, y, ref, vol):
        dx, dy = x - self.lx, y - self.ly
        d = _rxm.hypot(dx, dy)
        g = vol / (1.0 + (d / ref) ** 1.5)
        pan = max(-1.0, min(1.0, dx / 16.0)) * min(1.0, d / 3.0)
        a = (pan + 1) * _rxm.pi / 4
        return d, g * _rxm.cos(a) * 1.41, g * _rxm.sin(a) * 1.41

    def play(self, name: str, x: float, y: float, vol: float = 1.0, delay: float = 0.0) -> None:
        if self.closed or not sfx.enabled:
            return
        kind = "shot" if name.startswith("shot_") else "step" if name.startswith("step_") else name
        ref, far_d, far_at = self.REACH.get(kind, (4.0, 40.0, 999.0))
        d, gl, gr = self._place(x, y, ref, vol)
        if d > far_d:
            return
        key = name
        if kind == "step":
            key = name + str(int(x * 7 + y * 3) % 2)
        elif d > far_at and "far_" + name in self.snd:
            key = "far_" + name
            k = min(1.0, (d - far_at) / 60.0)
            gl, gr = gl * (1.0 + 1.5 * k), gr * (1.0 + 1.5 * k)    # the far take is quieter already
        data = self.snd.get(key)
        if data is None:
            return
        if max(gl, gr) < 0.008:
            return
        lag = delay + (d / 343.0 if d > 30 else 0.0)
        self.voices.append([data, 0, min(1.5, gl), min(1.5, gr), int(lag * RXA_RATE)])
        if len(self.voices) > 26:
            self.voices.sort(key=lambda v: -(v[2] + v[3]))
            del self.voices[26:]

    def set_loop(self, name: str, gain: float, pan: float = 0.0) -> None:
        if gain <= 0.003 or not sfx.enabled:
            self.loops.pop(name, None)
            return
        a = (pan + 1) * _rxm.pi / 4
        lp = self.loops.setdefault(name, [0, 0.0, 0.0])
        lp[1] += (gain * _rxm.cos(a) * 1.41 - lp[1]) * 0.2
        lp[2] += (gain * _rxm.sin(a) * 1.41 - lp[2]) * 0.2

    def stop_loops(self) -> None:
        self.loops.clear()

    def _mix(self, n: int) -> bytes:
        nb = n * 4
        if _rxa is not None:
            acc = bytes(nb)
            keep = []
            for v in self.voices:
                data, pos, gl, gr, lag = v
                if lag >= n:
                    v[4] -= n
                    keep.append(v)
                    continue
                take = n - lag
                chunk = data[pos: pos + take * 2]
                if not chunk:
                    continue
                st = _rxa.tostereo(chunk, 2, gl * self.master, gr * self.master)
                st = bytes(lag * 4) + st
                if len(st) < nb:
                    st += bytes(nb - len(st))
                acc = _rxa.add(acc, st, 2)
                v[1] = pos + take * 2
                v[4] = 0
                if v[1] < len(data):
                    keep.append(v)
            self.voices = keep
            for nm, lp in list(self.loops.items()):
                data = self.snd.get(nm)
                if not data:
                    continue
                pos = lp[0]
                chunk = data[pos: pos + n * 2]
                while len(chunk) < n * 2:
                    chunk += data[: n * 2 - len(chunk)]
                lp[0] = (pos + n * 2) % len(data)
                acc = _rxa.add(acc, _rxa.tostereo(chunk, 2, lp[1] * self.master, lp[2] * self.master), 2)
            return acc
        # pure Python (slow, but only where audioop is missing)
        L = [0.0] * n
        Rr = [0.0] * n
        keep = []
        for v in self.voices:
            data, pos, gl, gr, lag = v
            if lag >= n:
                v[4] -= n
                keep.append(v)
                continue
            take = n - lag
            a = _rxarr.array("h")
            a.frombytes(data[pos: pos + take * 2])
            for i, s in enumerate(a):
                L[lag + i] += s * gl
                Rr[lag + i] += s * gr
            v[1] = pos + take * 2
            v[4] = 0
            if v[1] < len(data):
                keep.append(v)
        self.voices = keep
        out = _rxarr.array("h", bytes(nb))
        m = self.master
        for i in range(n):
            out[2 * i] = int(max(-32767, min(32767, L[i] * m)))
            out[2 * i + 1] = int(max(-32767, min(32767, Rr[i] * m)))
        return out.tobytes()

    def pump(self) -> None:
        if self.closed:
            return
        if self.out is not None:
            try:
                for i in self.out.free():
                    self.out.write(i, self._mix(self.FRAMES))
            except Exception as exc:  # noqa: BLE001
                log.warning("rx audio stopped: %s", exc)
                self.out.close()
                self.out = None
        elif self.sink is not None:
            self.sink.append(self._mix(self.FRAMES))
        else:
            # nowhere to play: still let voices run out so the list never grows
            self.voices = [v for v in self.voices if v[1] < len(v[0])]
            for v in self.voices:
                v[1] += self.FRAMES * 2
