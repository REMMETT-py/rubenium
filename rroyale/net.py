"""Ruben Royale online: the queue, lockstep play over Rubenium's fast online lane (a Supabase Realtime channel), and
watching a battle live. Only inputs travel; both PCs run the same match and compare a checksum every 2 seconds."""
from __future__ import annotations

import json
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from .sim import TPS

R = None


def bind(mod) -> None:
    global R
    R = mod


class Queue(QObject):
    """Waiting for a player. The server widens the search every few seconds; after `limit` seconds without anyone,
    a bot of your level takes over (on_bot). Friendly battles wait for the friend instead (no bot)."""

    def __init__(self, ctx, deck: int, friend: str, on_match, on_bot, trophies: int) -> None:
        super().__init__()
        self.ctx, self.deck, self.friend = ctx, deck, friend
        self.on_match, self.on_bot = on_match, on_bot
        self.t0 = time.monotonic()
        self.window = 150
        self.alive = True
        self.limit = 120 if friend else int(min(50, 27 + trophies / 250))     # 15.2.8: +15 s, so real players find each other
        self.busy = False
        self._t = QTimer(self)
        self._t.setInterval(1000)
        self._t.timeout.connect(self._poll)
        self.ctx.econ.call("rb_rr_queue", {"action": "join", "deck": deck, "friend": friend or ""}, self._got)
        self._t.start()
        R.sfx.play("on")

    def _poll(self) -> None:
        if not self.alive:
            return
        if time.monotonic() - self.t0 > self.limit:
            return self._timeout()
        if self.busy:
            return
        self.busy = True
        self.ctx.econ.call("rb_rr_queue", {"action": "poll", "deck": self.deck, "friend": self.friend or ""}, self._got)

    def _got(self, ok: bool, d) -> None:
        self.busy = False
        if not self.alive:
            return
        if not ok:
            self.ctx.toast(R.tr(str(d)), "warn")
            return self.stop(False)
        if isinstance(d, dict):
            if d.get("match"):
                self.alive = False
                self._t.stop()
                self.ctx.rr_queue = None
                R.sfx.play("unlock") if hasattr(R.sfx, "tune") is False else R.sfx.play("on")
                self.on_match(d)
                return
            if d.get("none"):
                if self.friend:                                   # 15.2.8: the friend said no (or the invite ran out)
                    self.ctx.toast(R.tr("{f} said no to the friendly battle", f=self.friend), "warn")
                return self.stop(False)
            self.window = int(d.get("window") or self.window)
        self._refresh()

    def _timeout(self) -> None:
        self.stop(False)
        if self.on_bot is not None:
            self.on_bot()
        else:
            self.ctx.toast(R.tr("Your friend didn't join"), "warn")

    def stop(self, user: bool) -> None:
        if not self.alive and not user:
            return
        self.alive = False
        self._t.stop()
        self.ctx.econ.call("rb_rr_queue", {"action": "leave", "deck": self.deck, "friend": ""}, lambda ok, d: None)
        if getattr(self.ctx, "rr_queue", None) is self:
            self.ctx.rr_queue = None
        self._refresh()

    def _refresh(self) -> None:
        from . import hub
        hub.refresh(self.ctx)


class Lockstep(QObject):
    """Both players run the same match. Each PC sends, 20 times a second, the inputs it made (played a few ticks in
    the future: the input delay) and how far it promises to have no more; a PC only steps a tick both promised.
    Every 40 ticks the two state checksums are compared."""
    failed = pyqtSignal(str)

    def __init__(self, ctx, mid: str, side: int, delay: int = 5) -> None:
        super().__init__()
        self.ctx, self.mid, self.side = ctx, mid, side
        self.delay = delay
        self.mine = []                  # my inputs (tick, team, kind, a, b, qx, qy)
        self.theirs = {}                # key -> input
        self.pushed = set()
        self.remote_c = -1
        self.my_tick = 0
        self.hashes = {}
        self.remote_hashes = {}
        self.last_in = time.monotonic()
        self.t0 = time.monotonic()
        self.rtt = 0.12
        self.q_echo = 0.0
        self.dead = False
        self.bye = False
        self.joined_once = False
        self.ch = R.RtChannel(ctx, "rr:" + str(mid))
        self.ch.got.connect(self._got)
        self._t = QTimer(self)
        self._t.setInterval(50)
        self._t.timeout.connect(self._beat)
        self._t.start()

    # -- what the view asks
    def ready_to(self, tick: int) -> bool:
        return self.remote_c >= tick

    def send(self, inp) -> None:
        self.mine.append(tuple(inp))
        self._beat()

    def pull(self, m) -> None:
        for k, inp in list(self.theirs.items()):
            if k in self.pushed:
                continue
            if inp[0] >= m.tick:
                m.push_input(inp)
                self.pushed.add(k)

    def after_step(self, m) -> None:
        self.my_tick = m.tick
        if m.tick % 40 == 0:
            self.hashes[m.tick] = m.state_hash()
            self._check()

    def ping_ms(self) -> float:
        return self.rtt * 1000.0

    # -- the wire
    def _beat(self) -> None:
        if self.dead:
            return
        now = time.monotonic()
        if not self.ch.joined:
            if now - self.t0 > 10 and not self.joined_once:
                self.dead = True
                self.failed.emit("nolink")
            return
        self.joined_once = True
        recent = [list(i) for i in self.mine if i[0] >= self.my_tick - 3 * TPS]
        hs = [[t, h] for t, h in sorted(self.hashes.items())[-3:]]
        self.ch.send("s", {"s": self.side, "c": self.my_tick + self.delay - 1, "i": recent, "h": hs, "p": now, "q": self.q_echo,
                           "bye": self.bye})
        if now - self.last_in > 12 and self.remote_c >= 0:
            self.dead = True
            self.failed.emit("gone")
        elif now - self.last_in > 15 and self.remote_c < 0 and now - self.t0 > 20:
            self.dead = True
            self.failed.emit("nolink")

    def _got(self, ev: str, pl) -> None:
        if ev != "s" or not isinstance(pl, dict) or int(pl.get("s", -1)) == self.side:
            return
        self.last_in = time.monotonic()
        try:
            self.remote_c = max(self.remote_c, int(pl.get("c", -1)))
            for i in pl.get("i") or []:
                inp = (int(i[0]), int(i[1]), str(i[2]), int(i[3]), str(i[4]), int(i[5]), int(i[6]))
                if inp[1] != 1 - self.side:
                    continue
                self.theirs.setdefault(json.dumps(inp), inp)
            for t, h in pl.get("h") or []:
                self.remote_hashes[int(t)] = int(h)
            self.q_echo = float(pl.get("p") or 0.0)
            q = float(pl.get("q") or 0.0)
            if q > 0:
                self.rtt = self.rtt * 0.8 + max(0.0, time.monotonic() - q) * 0.2
            if pl.get("bye") and not self.dead:
                self.dead = True
                self.failed.emit("gone")
        except (TypeError, ValueError, IndexError):
            return
        self._check()

    def _check(self) -> None:
        for t, h in list(self.remote_hashes.items()):
            mine = self.hashes.get(t)
            if mine is not None and mine != h and not self.dead:
                self.dead = True
                self.failed.emit("desync")
                return

    def leaving(self) -> None:
        self.bye = True
        self._beat()

    def report(self, res: dict, done) -> None:
        """Tell the server how it ended; it waits for the other report (or decides alone after a while)."""
        me = self.side
        winner = res.get("winner")
        c = res.get("crowns", (0, 0))
        c1, c2 = (c[0], c[1]) if me == 0 else (c[1], c[0])
        payload = {"winner": winner, "c1": c1, "c2": c2, "hash": res.get("hash"), "ticks": res.get("ticks"),
                   "log": json.dumps(res.get("log") or []), "why": "left" if res.get("reason") == "left" else "done"}
        tries = {"n": 0}

        def back(ok, d) -> None:
            if ok and isinstance(d, dict) and d.get("waiting") and tries["n"] < 40:
                tries["n"] += 1
                QTimer.singleShot(2000, lambda: self.ctx.econ.call("rb_rr_pvp_report", {"mid": self.mid, "res": payload}, back))
                return
            done(ok, d)
        if res.get("reason") in ("desync", "nolink"):
            return done(True, {"void": True})
        self.ctx.econ.call("rb_rr_pvp_report", {"mid": self.mid, "res": payload}, back)

    def close(self) -> None:
        self.dead = True
        self._t.stop()
        try:
            self.ch.close()
        except Exception:  # noqa: BLE001
            pass


class Spectator(QObject):
    """Watching a battle: the inputs come from the server every few seconds and the view runs 20 seconds behind."""
    BEHIND = 20 * TPS

    def __init__(self, ctx, mid: str, view) -> None:
        super().__init__()
        self.ctx, self.mid, self.view = ctx, mid, view
        self.n = len(view.replay_log)
        self.live_tick = 0
        self.at = time.monotonic()
        self.done = False
        self._t = QTimer(self)
        self._t.setInterval(3000)
        self._t.timeout.connect(self._poll)
        self._t.start()
        self._g = QTimer(self)
        self._g.setInterval(200)
        self._g.timeout.connect(self._govern)
        self._g.start()
        self._poll()

    def _poll(self) -> None:
        self.ctx.econ.call("rb_rr_replay", {"mid": self.mid}, self._got)

    def _got(self, ok: bool, d) -> None:
        if not ok or not isinstance(d, dict):
            return
        try:
            log = [tuple(x) for x in json.loads(d.get("log") or "[]")]
        except ValueError:
            return
        for inp in log[self.n:]:
            self.view.m.push_input(inp)
            self.view.replay_log.append(inp)
        self.n = len(log)
        self.live_tick = int(d.get("tick") or 0)
        self.at = time.monotonic()
        if d.get("state") in ("done", "void"):
            self.done = True

    def _govern(self) -> None:
        v = self.view
        if self.done:
            v.paused = False
            v.speed = 1.0 if v.speed < 1 else v.speed
            return
        est = self.live_tick + int((time.monotonic() - self.at) * TPS)
        target = est - self.BEHIND
        if v.m.tick < target - 2 * TPS:
            v.speed = 6.0
            v.paused = False
        elif v.m.tick >= target:
            v.paused = True
        else:
            v.speed = 1.0
            v.paused = False

    def stop(self) -> None:
        self._t.stop()
        self._g.stop()
