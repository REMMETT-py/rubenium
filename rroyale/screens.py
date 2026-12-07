"""Ruben Royale: the pages (one per tab) and the battles (against a bot, a person, a friend; replays, watching
live). Rubenium's helpers come in through bind()."""
from __future__ import annotations

import json
import random
import time

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QLineEdit, QPushButton, QWidget

from . import art, book, econ, emotes, hub, net, testmode, view
from . import bots as B
from .names import is_bot_name
from .cards import arena_of, RARITY_COLOUR, ARENAS, CARDS, CARD_IDS, cards_unlocked, deck_avg, deck_ok, deck_warnings
from .hub import (fold, reset_folds, CardGrid, CardInfo, CardStrip, ChestRow, ArenaHero, QuestRow, Tabs, call, cname, deck_of, fr, fmt_time,
                  load, my_level, rar_name, show_reward, state)

R = None


def bind(mod) -> None:
    global R
    R = mod
    hub.bind(mod)
    view.bind(mod)
    net.bind(mod)
    book.bind(mod)
    testmode.bind(mod)


def tr(_text: str, **kw) -> str:
    return R.tr(_text, **kw)


def S(v: float) -> int:
    return R.S(v)


TABS = [("battle", "Battle"), ("cards", "Cards"), ("decks", "Decks"), ("road", "Arenas"), ("social", "Social"),
        ("shop", "Shop"), ("help", "Book")]


# ------------------------------------------------------------------------------------------------ the page
def build(page, lay) -> None:
    ctx = page.ctx
    W = page.W
    if not getattr(ctx, "rr_in", False):                   # 14.0.2: the doors open on Ruben Royale
        ctx.rr_in = True
        host = getattr(getattr(ctx.window, "body", None), "host", None)
        if host is not None and not getattr(ctx, "selftest_quiet", False):
            try:
                hub.Curtain(host, True)
            except Exception:  # noqa: BLE001
                pass
    top = R.hbox(spacing=8)                                # 14.0.2: the EXIT button on the left replaces the back arrow
    top.addWidget(R.Label(tr("Ruben Royale"), 17, "#FFD34D", bold=True), 1)
    st = state(ctx)
    admin = bool(getattr(ctx.econ, "admin", False))
    if admin and not testmode.active(ctx):
        tb = R.Button("Test mode", "ghost", 30)
        tb.setToolTip("Admin: a copy of your account to try cheats on. Revert all changes is in Admin > Dev > Ruben Royale.")
        tb.clicked.connect(lambda: (testmode.enter(ctx), ctx.reload_page("games")))
        top.addWidget(tb)
    if admin and not getattr(R, "ADMIN_HIDE", False):    # 15.2.5: one tap switches autoplay on and off, from the game
        am = auto_mode(ctx)
        ab = R.Button("Auto: " + AUTO_NAMES[am], "primary" if am != "off" else "ghost", 30)
        ab.setToolTip("Admin autoplay. Tap to change: Off, Plays my battles, Legit player, God bot.")
        ab.clicked.connect(lambda: (auto_cycle(ctx), ctx.reload_page("games")))
        top.addWidget(ab)
    gear = R.Button("⚙", "ghost", 30)
    gear.setToolTip(tr("Battle settings"))
    gear.setFixedWidth(S(36))
    gear.clicked.connect(lambda: settings_menu(ctx))
    top.addWidget(gear)
    if st:
        top.addWidget(Purse(ctx, st))
    lay.addLayout(top)
    if R.lock_strip(ctx, lay, "royale", W):                 # paused from the admin menu: say so, nothing else
        lay.addWidget(R.Label(tr("Your cards, chests and trophies are safe. Come back in a little while."), 11, R.TEXT_DIM, wrap_w=W))
        return
    if testmode.active(ctx):
        test_bar(ctx, lay, W)
    if not st:
        load(ctx)
        msg = tr("Ruben Royale needs the server update. It is on its way.") if getattr(ctx, "rr_missing", False) else tr("Loading…")
        lay.addWidget(R.Label(msg, 12, R.TEXT_DIM, wrap_w=W))
        lay.addWidget(R._Poll(4000, lambda: load(ctx)))
        return
    tab = getattr(ctx, "rr_tab", "battle")
    dots = hub.has_claimable(ctx)
    if book.new_pages(ctx, state(ctx)):
        dots["help"] = True                                   # a strategy page just opened

    def pick(k: str) -> None:
        ctx.rr_tab = k
        ctx.rr_card = None
        reset_folds(ctx)                                       # 14.0.2: dropdowns close when you change tab
        ctx.reload_page("games")
    lay.addWidget(Tabs(ctx, [(k, tr(n), dots.get(k, False)) for k, n in TABS], tab, W, pick))
    lay.addSpacing(S(4))
    {"battle": tab_battle, "cards": tab_cards, "decks": tab_decks, "road": tab_road, "social": tab_social,
     "shop": tab_shop, "help": tab_help}.get(tab, tab_battle)(page, lay, ctx, W)
    lay.addWidget(R._Poll(15000, lambda: load(ctx)))


def fmt_num(n) -> str:
    try:
        return "{:,}".format(int(n)).replace(",", " ")
    except (TypeError, ValueError):
        return str(n)


# ------------------------------------------------------------------------------------------------ admin test mode
def test_bar(ctx, lay, W) -> None:
    """The pink strip of the admin test mode, with the test tools and the way out."""
    bar = QWidget()
    bl = R.hbox(bar, 8, (S(10), S(6), S(10), S(6)))
    bl.addWidget(R.Label("" if getattr(R, "ADMIN_HIDE", False) else "TEST MODE", 11, "#FF9AE8", bold=True), 1)
    tools = R.Button("Admin tools", "primary", 32)
    tools.clicked.connect(lambda: test_tools(ctx))
    bl.addWidget(tools)
    out = R.Button("Leave test mode", "ghost", 32)
    out.clicked.connect(lambda: (testmode.leave(ctx), ctx.reload_page("games")))
    bl.addWidget(out)
    bar.setStyleSheet(("background: transparent;" if getattr(R, "ADMIN_HIDE", False) else "background: rgba(255, 79, 216, 38);")
                      + " border-radius: %dpx;" % S(10))
    lay.addWidget(bar)


def tools_panel(ctx, lay, W, after=None, go_game=None) -> None:
    """15.2.2: the test cheats, drawn straight into the admin menu (Admin > Dev > Ruben Royale). They only change the
    test copy. `after` redraws the admin page; `go_game` opens Ruben Royale before a battle starts."""
    tm = ctx.rr_test
    lay.addWidget(R.Label("In a test battle: F5 win now · F6 lose now · F7 full Rubium · F8 speed x4.", 10, R.TEXT_DIM, wrap_w=W))
    rv = R.Button("Revert all changes", "primary", 34)
    rv.setToolTip("Puts your real account's cards, gold, trophies, chests and settings back, as they were when test mode opened.")

    def revert() -> None:
        tm.revert()
        ctx.toast("All test changes reverted", "ok")
        if after is not None:
            after()
    rv.clicked.connect(revert)
    lay.addWidget(rv)

    def act(fn, then_battle=None):
        def go() -> None:
            fn()
            if then_battle is not None:
                if go_game is not None:
                    go_game()
                QTimer.singleShot(500, then_battle)
            elif after is not None:
                after()
        return go

    def row(items):
        r = R.hbox(spacing=6)
        for label, fn in items:
            b = R.Button(label, "ghost", 32)
            b.clicked.connect(fn)
            r.addWidget(b, 1)
        lay.addLayout(r)
    lay.addWidget(R.heading("Trophies and arenas"))
    row([(str(t), act(lambda t=t: tm.set_trophies(t))) for t in (0, 500, 1000, 1500, 2000, 2500)])
    row([(str(t), act(lambda t=t: tm.set_trophies(t))) for t in (3000, 3500, 4000, 4500, 4990, 5000)])
    row([("Next win: +600 (new arena screen)", act(lambda: setattr(tm, "next_win_delta", 600)))])
    lay.addWidget(R.heading("Cards, gold and chests"))
    row([("Unlock every card", act(tm.unlock_all)), ("+100 000 gold, +50 Wild Cards", act(tm.riches))])
    row([("Fill the chest slots", act(tm.fill_chests)), ("Starter account", act(tm.starter))])
    lay.addWidget(R.heading("Screens"))
    row([("Brand-new player (tutorial first)", act(tm.fresh_player)),
         ("Tutorial", act(lambda: None, lambda: Battle.tutorial(ctx)))])
    row([("Queue + VS + ranked battle", act(lambda: None, lambda: Battle.ranked(ctx))),
         ("Every book page", act(lambda: tm.st.update(best=5000)))])
    lay.addWidget(R.heading("Practice against a bot (any arena)"))
    row([("A%d" % a, act(lambda: None, lambda a=a: Battle.practice(ctx, a * 500 - 250))) for a in range(1, 6)])
    row([("A%d" % a, act(lambda: None, lambda a=a: Battle.practice(ctx, a * 500 - 250))) for a in range(6, 11)])


def test_tools(ctx) -> None:
    """The old in-game window: it now sends you to the admin menu, where the tools live."""
    try:
        st = getattr(ctx, "admin_state", None)
        if st is None:
            st = ctx.admin_state = {}
        st.setdefault("dev", {})["sub"] = "royale"
        ctx.admin_tab = 7
        ctx.window.nav("admin")
    except Exception:  # noqa: BLE001
        ctx.toast(tr("Open Admin > Dev > Ruben Royale for the test tools."), "warn")


# Online player-vs-player (lockstep over Supabase Realtime) is built but switched off until it has been tested between two
# real PCs: ranked battles are against bots of your level until then.
PVP_ON = True


# ------------------------------------------------------------------------------------------------ tutorial gate
def autoplay_ok(ctx, kind: str) -> bool:
    """15.2.2: the admin autoplay (switched on in Admin > Dev > Ruben Royale) runs in practice, training, ranked and
    every test mode battle (admins only)."""
    if auto_mode(ctx) == "off":
        return False
    return kind in ("practice", "drill", "ranked") or testmode.active(ctx)


AUTO_MODES = ("off", "assist", "legit", "god")
AUTO_NAMES = {"off": "Off", "assist": "Plays my battles", "legit": "Legit player", "god": "God bot"}


def auto_mode(ctx) -> str:
    """15.2.5: ONE autoplay switch (admins only). off; assist: the best bot plays the battles you start; legit: queues ranked
    battles by itself, plays evenly with its opponent, a little better, wins and loses; god: queues by itself, wins every game."""
    if not getattr(ctx.econ, "admin", False):
        return "off"
    m = getattr(ctx, "rr_auto_mode", "off") or "off"
    return m if m in AUTO_MODES else "off"


AUTO_SPEEDS = (1, 2, 5, 10)


def auto_speed(ctx) -> float:
    """15.3.2: how fast the admin bot's ranked battle against a BOT runs (1x, 2x, 5x, 10x). Never against a real player."""
    if not getattr(ctx.econ, "admin", False) or auto_mode(ctx) == "off":
        return 1.0
    v = int(getattr(ctx, "rr_auto_speed", 1) or 1)
    return float(v if v in AUTO_SPEEDS else 1)


def auto_go(ctx) -> bool:
    """15.3.2: Legit and God only queue after you pressed GO once (they used to start the moment you picked them)."""
    return bool(getattr(ctx, "rr_auto_go", False))


def auto_press_go(ctx) -> None:
    ctx.rr_auto_go = True
    ctx.rr_auto_try = 0.0
    ctx.rr_bt = None
    ctx.rr_bt_need = True
    auto_tick(ctx)


def auto_set(ctx, mode: str) -> None:
    """Switches autoplay; 'off' really stops it: the queue loop, and the bot already playing in a battle."""
    mode = mode if mode in AUTO_MODES else "off"
    if mode != getattr(ctx, "rr_auto_mode", "off"):
        ctx.rr_auto_go = False                                   # 15.3.2: a new mode waits for GO
    ctx.rr_auto_mode = mode
    ctx.rr_autoplay = mode != "off"
    t = getattr(ctx, "rr_auto_t", None)
    if mode in ("legit", "god"):
        if t is None:
            t = ctx.rr_auto_t = QTimer()
            t.setInterval(800)
            t.timeout.connect(lambda: auto_tick(ctx))
        ctx.rr_auto_try = 0.0
        ctx.rr_bt = None
        ctx.rr_bt_need = True                                    # 15.2.7: first the butler looks after the account, then it queues
        t.start()
        if auto_go(ctx):
            auto_tick(ctx)
    else:
        ctx.rr_bt = None
        if t is not None:
            t.stop()
        b = Battle.cur
        if mode == "off" and b is not None and b.view is not None:
            b.view.auto = None                                   # the bot lets go of the battle at once
        q = getattr(ctx, "rr_queue", None)
        if mode == "off" and q is not None and getattr(q, "alive", False) and getattr(q, "friend", "") == "":
            try:
                q.stop(False)                                   # a ranked search it started
            except Exception:  # noqa: BLE001
                pass


def auto_cycle(ctx) -> str:
    m = AUTO_MODES[(AUTO_MODES.index(auto_mode(ctx)) + 1) % len(AUTO_MODES)]
    auto_set(ctx, m)
    return m


def auto_tick(ctx) -> None:
    try:
        if auto_mode(ctx) not in ("legit", "god"):
            return auto_set(ctx, auto_mode(ctx))                 # no longer a queuing mode: the loop stops
        b = Battle.cur
        if b is not None and not b.closed:
            if b.result is not None and b.kind in ("ranked", "pvp", "practice", "tutorial"):
                now = time.monotonic()
                if getattr(b, "_auto_at", None) is None:
                    b._auto_at = now
                elif now - b._auto_at > 4.0:              # the result card was shown a few seconds: the butler, then the next battle
                    ctx.rr_bt_need = True
                    b.close()
            return
        if not auto_go(ctx):                                  # 15.3.2: armed, waiting for GO in the admin panel
            return
        q = getattr(ctx, "rr_queue", None)
        if not state(ctx):                                    # Ruben Royale was never opened: fetch the account first
            return load(ctx)
        if (q is not None and q.alive) or lock_busy(ctx):
            return
        now = time.monotonic()
        if not tut_ok(ctx):                                   # a new account: the bot plays the lesson first
            if now - getattr(ctx, "rr_auto_try", 0.0) >= 12.0:
                ctx.rr_auto_try = now
                Battle.tutorial(ctx)
            return
        bt = getattr(ctx, "rr_bt", None)
        if bt is None and getattr(ctx, "rr_bt_need", True):
            ctx.rr_bt = bt = butler(ctx)                       # between games it looks after the account, in the real menus
            ctx.rr_bt_wait = 0.0
        if bt is not None:
            if now < getattr(ctx, "rr_bt_wait", 0.0):
                return
            try:
                ctx.rr_bt_wait = now + float(next(bt) or 1.0)
            except StopIteration:
                ctx.rr_bt = None
                ctx.rr_bt_need = False
                ctx.rr_auto_try = 0.0
            except Exception:  # noqa: BLE001
                R.log.exception("Ruben Royale auto manager")
                ctx.rr_bt = None
                ctx.rr_bt_need = False
            return
        if now - getattr(ctx, "rr_auto_try", 0.0) < 12.0:       # a failed start waits: never hammer the Battle button
            return
        ctx.rr_auto_try = now
        Battle.ranked(ctx)
    except Exception:  # noqa: BLE001
        R.log.exception("Ruben Royale auto player")


def _bt_show(ctx, tab: str, card=None) -> None:
    """The butler opens a tab of Ruben Royale for real (so you can watch it work)."""
    ctx.rr_tab = tab
    ctx.rr_card = card
    try:
        reset_folds(ctx)
        if ctx.window.showing("admin"):                       # you are in the admin panel: it does the work without pulling you away
            return
        R.open_games_part(ctx, "royale", back="games")
    except Exception:  # noqa: BLE001
        pass


def _bt_say(ctx, text: str) -> None:
    if not getattr(R, "ADMIN_HIDE", False):
        ctx.toast("Auto: " + text, "ok")


def _deck_power(ctx, deck) -> float:
    cap = econ_cap(ctx)
    return float(sum(min(int(my_level(ctx, c) or 1), cap) for c in deck))


def best_deck(ctx):
    """The strongest sensible deck from your cards at your arena: every archetype is built, the one whose cards are the
    highest level (at the arena cap) wins; the same cards always give the same deck."""
    pool = [c for c in (state(ctx).get("cards") or {}) if c in CARDS]
    best, arch_b, sc_b = None, "", -1.0
    for arch in B.ARCHETYPES:
        nd = B.build_deck(pool, arch, random.Random(11), 0.95)
        if deck_ok(nd):
            continue
        sc = _deck_power(ctx, nd) + 0.01 * sum(1 for c in nd if "wincon" in CARDS[c]["tags"])
        if sc > sc_b:
            best, arch_b, sc_b = nd, arch, sc
    return best, arch_b


def butler(ctx):
    """15.2.7: what the admin autoplay does between two battles, in the real menus, step by step (each yield is a pause):
    claims the chests, quests, road and season, upgrades every card it can, picks the best deck and saves it, then the
    next battle. It never sells anything and never spends gems."""
    _bt_show(ctx, "battle")
    yield 1.6
    st = state(ctx)
    for c in [c for c in (st.get("chests") or []) if isinstance(c, dict) and c.get("left") is not None and int(c["left"]) <= 0][:4]:
        _bt_say(ctx, tr("Chest opened"))
        call(ctx, "rb_rr_chest_open", {"cid_": c["id"], "keys_ok": False}, lambda ok, d: None)
        yield 2.2
    for which, key in (("free", "free_in"), ("crown", "crown_in")):
        if state(ctx).get(key) is not None and int(state(ctx).get(key) or 1) <= 0:
            _bt_say(ctx, tr("Chest opened"))
            hub.bonus(ctx, which)
            yield 2.2
    for i, qq in enumerate(list(state(ctx).get("quests") or [])):
        if not qq.get("claimed") and int(qq.get("got") or 0) >= int(qq.get("n") or 1):
            _bt_say(ctx, tr("Quest claimed"))
            call(ctx, "rb_rr_quest_claim", {"i": i}, lambda ok, d: None)
            yield 2.0
    if int(state(ctx).get("week_wins") or 0) >= 20 and not state(ctx).get("week_claimed"):
        call(ctx, "rb_rr_quest_claim", {"i": -1}, lambda ok, d: None)
        yield 2.0
    # the cards: upgrade everything that can be upgraded, the deck's cards first
    tried = set()
    for _ in range(14):
        deck = deck_of(ctx)
        ready = [c for c in CARD_IDS if c not in tried and _ready(ctx, c)]
        if not ready:
            break
        ready.sort(key=lambda c: (c not in deck, int(my_level(ctx, c) or 1)))
        cid = ready[0]
        tried.add(cid)
        ctx.rr_sort = "up"
        _bt_show(ctx, "cards", cid)
        yield 1.6
        _bt_say(ctx, tr("{c} is now level {n}!", c=cname(cid), n=int(my_level(ctx, cid) or 1) + 1))
        call(ctx, "rb_rr_upgrade", {"card": cid}, lambda ok, d: None)
        yield 2.2
    # the deck: the best one from the cards it has, saved and in use
    _bt_show(ctx, "decks")
    yield 1.4
    st = state(ctx)
    sel = int(st.get("deck_sel") or 0)
    cur = deck_of(ctx)
    nd, arch = best_deck(ctx)
    if nd is not None and (deck_ok(cur) or _deck_power(ctx, nd) >= _deck_power(ctx, cur) + 2) and list(nd) != list(cur):
        ctx.rr_deck_i = sel
        ctx.rr_work = (sel, nd)
        ctx.rr_dirty = sel
        ctx.rr_why = (sel, arch, list(nd))
        _bt_say(ctx, tr("A {a} deck from your cards, saved and in use.", a=tr(arch_name(arch))))
        _bt_show(ctx, "decks")
        yield 2.6
    # the road and the season
    st = state(ctx)
    best = int(st.get("best") or 0)
    claimed = set(st.get("road") or [])
    todo = [t for t, _rw in econ.road() if t <= best and t not in claimed][:6]
    sc = int(st.get("season_crowns") or 0)
    got = set(st.get("season_claimed") or [])
    tiers = [t for t in range(1, econ.SEASON_TIERS + 1) if t * econ.CROWNS_PER_TIER <= sc and t not in got][:3]
    if todo or tiers:
        _bt_show(ctx, "road")
        yield 1.4
        for t in todo:
            call(ctx, "rb_rr_road_claim", {"t": t}, lambda ok, d: None)
            yield 1.2
        for t in tiers:
            call(ctx, "rb_rr_season_claim", {"tier": t}, lambda ok, d: None)
            yield 1.2
    _bt_show(ctx, "battle")
    yield 1.2


def lock_busy(ctx) -> bool:
    return bool(getattr(ctx, "rr_loading", False))


def tut_ok(ctx) -> bool:
    """The tutorial was finished once (the server knows; this PC remembers too, for the moment before the server answers)."""
    st = state(ctx)
    if "tut" in st:
        return bool(st.get("tut"))
    try:
        return bool(R.tut_done(ctx, "royale"))
    except Exception:  # noqa: BLE001
        return False


def tut_mark(ctx) -> None:
    try:
        R.tut_mark(ctx, "royale")
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------------------------------------------ Battle
def tab_battle(page, lay, ctx, W) -> None:
    st = state(ctx)
    lay.addWidget(ArenaHero(ctx, W))
    q = getattr(ctx, "rr_queue", None)
    if not tut_ok(ctx):
        # the tutorial comes first, once: battles open when it is done (then it lives in Settings > General, like Hoops and Karting)
        b = hub.BattleButton(tr("BATTLE"), W, 68, sub=tr("Your first battle: we show you how"))
        b.clicked.connect(lambda: Battle.tutorial(ctx))
        lay.addWidget(b)
    elif q is not None and q.alive:
        lay.addWidget(QueuePanel(ctx, q, W))
    else:
        play = hub.BattleButton(tr("BATTLE"), W, 68)
        play.clicked.connect(lambda: Battle.ranked(ctx))
        lay.addWidget(play)
        row = R.hbox(spacing=8)                          # 15.2.8: each mode says what it is, no trophies on any of them
        tiles = [("🎯", tr("Practice"), tr("Against a bot"), lambda: practice_menu(ctx))]
        if PVP_ON:
            tiles.append(("🤝", tr("Friendly battle"), tr("Invite a friend"), lambda: friendly_menu(ctx)))
        tiles.append(("📘", tr("Training camp"), tr("Short lessons"), lambda: training_menu(ctx)))
        for icon, title, sub, fn in tiles:
            t = ModeTile(icon, title, sub)
            t.clicked.connect(fn)
            row.addWidget(t, 1)
        lay.addLayout(row)
        lay.addWidget(R.Label(tr("These three never change your trophies."), 9.5, R.TEXT_FAINT, wrap_w=W))
    lay.addWidget(R.heading(tr("Chests")))
    lay.addWidget(ChestRow(ctx, W))
    lay.addWidget(R.Label(tr("Chests open one at a time, by themselves. Tap a waiting chest to open it now with keys."), 9.5, R.TEXT_FAINT, wrap_w=W))
    # 14.0.2: the deck right under the chests (it is what you battle with), the quests in a dropdown that opens by
    # itself when something is ready to claim, and the rules in one more dropdown at the bottom
    lay.addWidget(R.heading(tr("Your deck")))
    d = deck_of(ctx)
    levels = {c: my_level(ctx, c) for c in d}
    lay.addWidget(CardStrip(d, W, levels, per_row=8))
    cap_ = econ_cap(ctx)
    over = [c for c in d if levels.get(c, 1) > cap_]
    if over:                                               # 15.2.2: why strong cards seem weak in a low arena
        lay.addWidget(R.Label("⚠  " + tr("Arena {n} caps every card at level {c}: your {k} stronger cards play at level {c} here. "
                                         "Reach a higher arena to use their full level.",
                                         n=int(state(ctx).get("trophies") or 0) // 500 + 1, c=cap_, k=len(over)),
                              10, "#F5C04A", wrap_w=W))
    info = R.hbox(spacing=8)
    info.addWidget(R.Label(tr("Average cost {a}", a=f"{deck_avg(d):.1f}"), 10.5, R.TEXT_DIM), 1)
    ups = sum(1 for c in d if _ready(ctx, c))
    if ups:
        ub = R.Button(tr("{n} cards can be upgraded", n=ups) if ups > 1 else tr("1 card can be upgraded"), "primary", 30)
        ub.clicked.connect(lambda: (setattr(ctx, "rr_tab", "cards"), setattr(ctx, "rr_sort", "up"), setattr(ctx, "rr_card", None),
                                    reset_folds(ctx), ctx.reload_page("games")))
        info.addWidget(ub)
    ed = R.Button(tr("Edit decks"), "ghost", 30)
    ed.clicked.connect(lambda: (setattr(ctx, "rr_tab", "decks"), reset_folds(ctx), ctx.reload_page("games")))
    info.addWidget(ed)
    lay.addLayout(info)
    # 14.0.2: trophies after each ranked battle, like the other ranked games
    hist = getattr(ctx, "rr_hist", None)
    if hist is None and not getattr(ctx, "rr_hist_asked", False):
        ctx.rr_hist_asked = True
        ctx.econ.call("rb_rr_history", {"name": ""}, lambda ok, d: (setattr(ctx, "rr_hist", d if ok and isinstance(d, list) else []),
                                                                  setattr(ctx, "rr_hist_asked", False), hub.refresh(ctx)))
    lay.addWidget(R.heading(tr("Trophies")))
    lay.addWidget(trophy_graph(hist or [], W))
    qs = st.get("quests") or []
    ww = int(st.get("week_wins") or 0)
    week_ready = ww >= 20 and not st.get("week_claimed")
    q_ready = sum(1 for qq in qs if int(qq.get("got") or 0) >= int(qq.get("n") or 1) and not qq.get("claimed")) \
        + (1 if week_ready else 0)
    done = sum(1 for qq in qs if int(qq.get("got") or 0) >= int(qq.get("n") or 1))
    summ = tr("{n} ready to claim", n=q_ready) if q_ready else tr("{a} of {b} done", a=done, b=len(qs))
    if fold(ctx, lay, "quests", tr("Today's quests"), W, summ, default=q_ready > 0, hot=q_ready > 0):
        for i, qq in enumerate(qs):
            lay.addWidget(QuestRow(ctx, i, qq, W))
        wk = R.hbox(spacing=8)
        wk.addWidget(R.Label(tr("This week: {n}/20 ranked wins for a Magic Chest", n=min(20, ww)), 10.5,
                             "#7CF29A" if week_ready else R.TEXT_DIM), 1)
        if week_ready:
            cb = R.Button(tr("Claim"), "primary", 30)
            cb.clicked.connect(lambda: call(ctx, "rb_rr_quest_claim", {"i": -1},
                                            lambda ok, d: show_reward(ctx, (d or {}).get("got") or {}, tr("Weekly quest")) if ok else None))
            wk.addWidget(cb)
        lay.addLayout(wk)


_GRAPH = None


def trophy_graph(hist: list, width: int):
    """14.0.2: Rubenium's rank graph, with arenas instead of ranks: trophies after each ranked battle, the days underneath,
    hover a battle for who, the crowns and what moved."""
    global _GRAPH
    if _GRAPH is None:
        import datetime as _dt

        class TrophyGraph(R.RankGraph):
            def _rank(self, v) -> dict:
                a = max(1, min(10, int(v) // 500 + 1))
                return {"colour": ARENAS[a - 1]["accent"], "label": tr("Arena {n}", n=a), "mmr": int(v)}

            def _floors(self) -> list:
                return [((a - 1) * 500, tr("Arena {n}", n=a)) for a in range(1, 11)]

            def empty_text(self) -> str:
                return tr("No ranked battles yet")

            def _lines(self, g: dict, rk: dict) -> list:
                d = int(g.get("delta") or 0)
                return [(str(g.get("opp") or ""), R.TEXT_DIM),
                        ("👑 %d - %d" % (int(g.get("c_me") or 0), int(g.get("c_op") or 0)), R.TEXT),
                        ("🏆 " + str(int(g.get("before") or 0) + d), rk["colour"]),
                        ((f"+{d}" if d >= 0 else f"{d}"), "#3DDC84" if d >= 0 else "#FF6B78")]
        _GRAPH = TrophyGraph
    games = []
    for h in reversed(hist or []):
        if h.get("kind") not in ("ranked", "pvp") or h.get("delta") is None:
            continue
        try:
            t = int(_dt_parse(str(h.get("at") or "")))
        except Exception:  # noqa: BLE001
            t = 0
        games.append({"before": int(h.get("t_me") or 0), "delta": int(h.get("delta") or 0), "t": t, "won": bool(h.get("won")),
                      "opp": h.get("opp"), "c_me": h.get("c_me"), "c_op": h.get("c_op")})
    return _GRAPH(games, width)


def _dt_parse(s: str) -> float:
    import datetime as _dt
    s = s.replace("Z", "+00:00")
    if "." in s:
        head, rest = s.split(".", 1)
        tz = ""
        for k in ("+", "-"):
            if k in rest:
                tz = k + rest.split(k, 1)[1]
                break
        s = head + tz
    return _dt.datetime.fromisoformat(s).timestamp()


def econ_cap(ctx) -> int:
    from .cards import level_cap
    return level_cap(int(state(ctx).get("trophies") or 0))


def _ready(ctx, c) -> bool:
    """A card of yours with enough copies and gold for its next level."""
    st = state(ctx)
    m = (st.get("cards") or {}).get(c)
    if not m:
        return False
    nx = econ.next_upgrade(c, int(m["l"]))
    return bool(nx) and int(m.get("c") or 0) >= nx[0] and int(st.get("gold") or 0) >= nx[1]


class QueuePanel(QWidget):
    """Looking for a player: the time, how wide the search is now, and Cancel."""

    def __init__(self, ctx, q, width: int) -> None:
        super().__init__()
        self.ctx, self.q = ctx, q
        self.setFixedSize(width, S(110))
        self._t = QTimer(self)
        self._t.setInterval(100)
        self._t.timeout.connect(self.update)
        self._t.start()
        self.cancel = R.Button(tr("Cancel"), "ghost", 30, parent=self)
        self.cancel.setGeometry(width - S(110), S(70), S(100), S(30))
        self.cancel.clicked.connect(lambda: q.stop(True))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        R.paint_surface(p, r, S(16), 0.06, 0.0, edge=QColor(255, 211, 77, 120))
        t = time.monotonic() - self.q.t0
        for k in range(3):
            a = (t * 2 + k * 0.33) % 1.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 211, 77, int(220 * (1 - a))))
            p.drawEllipse(QPointF(r.left() + S(40), r.center().y()), S(10) + a * S(26), S(10) + a * S(26))
        p.setFont(R.font(15, R.QFont.Weight.Black))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(r.left() + S(84), r.top() + S(14), r.width() - S(100), S(26)), int(Qt.AlignmentFlag.AlignVCenter),
                   (tr("Waiting for {f}…", f=self.q.friend) if self.q.friend else tr("Finding an opponent…")) + "  " + fmt_time(int(t)))
        p.setFont(R.font(10))
        p.setPen(QColor(210, 210, 220))
        p.drawText(QRectF(r.left() + S(84), r.top() + S(42), r.width() - S(100), S(20)), int(Qt.AlignmentFlag.AlignVCenter),
                   tr("They got your invite. No trophies are won or lost.") if self.q.friend
                   else tr("Looking for real players within 2,500 trophies of you"))



# ------------------------------------------------------------------------------------------------ Cards
def tab_cards(page, lay, ctx, W) -> None:
    cur = getattr(ctx, "rr_card", None)
    if cur:
        lay.addWidget(CardInfo(ctx, cur, W, lambda: (setattr(ctx, "rr_card", None), reset_folds(ctx), ctx.reload_page("games"))))
        return
    st = state(ctx)
    mine = st.get("cards") or {}
    filt = getattr(ctx, "rr_filter", "all")
    sort = getattr(ctx, "rr_sort", "up")
    chips = RarityChips(ctx, filt, W)
    lay.addWidget(chips)
    row = R.hbox(spacing=6)
    row.addWidget(R.Label(tr("Sort by"), 10, R.TEXT_DIM).fit())
    for k, n in (("rar", tr("Rarity")), ("cost", tr("Cost")), ("arena", tr("Arena")), ("lvl", tr("Level")), ("up", tr("Ready to upgrade"))):
        b = R.Button(n, "primary" if sort == k else "ghost", 26)
        b.clicked.connect(lambda _=False, k=k: (setattr(ctx, "rr_sort", k), ctx.reload_page("games")))
        row.addWidget(b)
    row.addStretch(1)
    lay.addLayout(row)
    ids = list(CARD_IDS)
    if filt == "locked":
        ids = [c for c in ids if c not in mine]
    elif filt != "all":
        ids = [c for c in ids if CARDS[c]["rar"] == filt]
    rk = {"C": 0, "R": 1, "E": 2, "L": 3, "M": 4}

    def ready(c):
        return 1 if _ready(ctx, c) else 0
    keyf = {"arena": lambda c: (c not in mine, CARDS[c]["arena"], CARDS[c]["cost"]),
            "cost": lambda c: (c not in mine, CARDS[c]["cost"], CARDS[c]["arena"]),
            "rar": lambda c: (c not in mine, rk[CARDS[c]["rar"]], CARDS[c]["cost"], CARDS[c]["arena"]),
            "lvl": lambda c: (c not in mine, -(int(mine[c]["l"]) if c in mine else 0)),
            "up": lambda c: (c not in mine, -ready(c), CARDS[c]["arena"])}[sort]
    ids.sort(key=keyf)
    got = sum(1 for c in CARD_IDS if c in mine)
    lay.addWidget(R.Label(tr("Found {a} of {b} cards  ·  Wild Cards: {w}", a=got, b=len(CARD_IDS),
                             w=", ".join(f"{rar_name(k)} {v}" for k, v in (st.get("wild") or {}).items() if int(v) > 0) or "0"),
                          10.5, R.TEXT_DIM, wrap_w=W))
    grid = CardGrid(ctx, ids, W, per=5)
    grid.picked.connect(lambda c: (setattr(ctx, "rr_card", c), reset_folds(ctx), ctx.reload_page("games")))
    lay.addWidget(grid)


class RarityChips(QWidget):
    """The rarity filter, each chip in its rarity's colour (the colour key for the whole collection)."""

    def __init__(self, ctx, cur: str, width: int) -> None:
        super().__init__()
        self.ctx, self.cur = ctx, cur
        self.items = [("all", tr("All"), "#FFFFFF")] + [(k, rar_name(k), RARITY_COLOUR[k]) for k in "CRELM"] + \
            [("locked", tr("Locked"), "#8A8594")]
        self.setFixedSize(width, S(34))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e) -> None:
        w = self.width() / len(self.items)
        i = int(e.position().x() // w)
        if 0 <= i < len(self.items):
            R.sfx.play("pick")
            self.ctx.rr_filter = self.items[i][0]
            self.ctx.reload_page("games")

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width() / len(self.items)
        for i, (k, n, col) in enumerate(self.items):
            r = QRectF(i * w + S(2), S(2), w - S(4), self.height() - S(4))
            c = QColor(col)
            on = k == self.cur
            p.setPen(QPen(c, S(1.5) if on else 1))
            p.setBrush(art.a_(c, 0.32 if on else 0.08))
            p.drawRoundedRect(r, S(10), S(10))
            if k in "CRELM" and len(k) == 1:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c)
                p.drawEllipse(QPointF(r.left() + S(11), r.center().y()), S(4), S(4))
            p.setFont(R.font(9, R.QFont.Weight.Bold))
            p.setPen(QColor("#FFFFFF") if on else art.mx(c, QColor("#FFFFFF"), 0.35))
            p.drawText(r.adjusted(S(12) if len(k) == 1 else 0, 0, 0, 0), int(Qt.AlignmentFlag.AlignCenter), n)


# ------------------------------------------------------------------------------------------------ Decks
def deck_code(d) -> str:
    return "RR-" + ".".join(str(CARD_IDS.index(c)) for c in d)


def parse_code(s: str):
    try:
        s = s.strip()
        if not s.startswith("RR-"):
            return None
        ids = [CARD_IDS[int(x)] for x in s[3:].split(".")]
        return ids if not deck_ok(ids) else None
    except (ValueError, IndexError):
        return None


def explain_deck(ctx, deck, arch: str) -> list:
    """15.2.2: why a suggested deck is good, in a few short real facts about this very deck (translated by tr)."""
    out = []
    cs = [CARDS[c] for c in deck if c in CARDS]
    names = lambda sel: ", ".join(cname(c["id"]) for c in sel[:3])
    av = deck_avg(deck)
    cyc = sum(sorted(c["cost"] for c in cs)[:4])
    pace = tr("fast: you come back to your best cards quickly") if av <= 3.3 else (
        tr("balanced: steady Rubium use") if av <= 4.0 else tr("heavy: slow to start but hits hard"))
    out.append(tr("Average cost {a}, 4-card cycle {c}: {p}.", a=f"{av:.1f}", c=cyc, p=pace))
    win = [c for c in cs if "wincon" in c["tags"]]
    out.append((tr("Wins towers with {n}.", n=names(win)) if win else tr("No single win condition: it wins by pressure with many troops.")))
    air = [c for c in cs if ("antiair" in c["tags"] or "air" in c["tags"] or (c["spec"].get("tgt") == "ga" and c["kind"] != "spell"))]
    spl = [c for c in cs if "splash" in c["tags"]]
    defs = []
    if air:
        defs.append(tr("{n} cards hit flying troops", n=len(air)))
    if spl:
        defs.append(tr("{n} deal splash damage to swarms", n=len(spl)))
    if defs:
        out.append(tr("Defence: {d}.", d=" · ".join(defs)))
    sp = [c for c in cs if c["kind"] == "spell"]
    if sp:
        out.append(tr("Spells to finish towers or clear a push: {n}.", n=names(sp)))
    lv = sorted(((my_level(ctx, c["id"]), c["id"]) for c in cs), reverse=True)
    if lv:
        out.append(tr("Built around your strongest cards: {n} is level {l}.", n=cname(lv[0][1]), l=lv[0][0]))
    return out


def tab_decks(page, lay, ctx, W) -> None:
    st = state(ctx)
    mine = st.get("cards") or {}
    sel = int(st.get("deck_sel") or 0)
    edit = getattr(ctx, "rr_deck_i", sel)
    work = getattr(ctx, "rr_work", None)
    if work is None or work[0] != edit:
        work = (edit, deck_of(ctx, edit))
        ctx.rr_work = work
    d = list(work[1])
    row = R.hbox(spacing=6)
    for i in range(5):
        b = R.Button(tr("Deck {n}", n=i + 1) + (" ★" if i == sel else ""), "primary" if i == edit else "ghost", 30)
        b.clicked.connect(lambda _=False, i=i: (setattr(ctx, "rr_deck_i", i), setattr(ctx, "rr_work", None), ctx.reload_page("games")))
        row.addWidget(b)
    lay.addLayout(row)
    slot = getattr(ctx, "rr_slot", -1)
    levels = {c: my_level(ctx, c) for c in d}
    strip = CardStrip(d, W, levels, per_row=4, glow={d[slot]} if 0 <= slot < 8 else set())

    def tap(i: int) -> None:
        ctx.rr_slot = -1 if getattr(ctx, "rr_slot", -1) == i else i
        ctx.reload_page("games")
    strip.clicked.connect(tap)
    lay.addWidget(strip)
    av = deck_avg(d)
    info = R.hbox(spacing=8)
    info.addWidget(R.Label(tr("Average cost {a}  ·  4-card cycle {c}", a=f"{av:.1f}",
                              c=sum(sorted(CARDS[c]["cost"] for c in d)[:4])), 11, "#FFD34D", bold=True), 1)
    lay.addLayout(info)
    for wmsg in deck_warnings(d):
        lay.addWidget(R.Label("⚠  " + tr(wmsg), 10, "#F5C04A", wrap_w=W))
    # 15.2.2: nothing to remember: every change to a valid deck is saved and used at once
    if not deck_ok(d) and getattr(ctx, "rr_dirty", None) == edit:
        ctx.rr_dirty = None
        call(ctx, "rb_rr_deck_save", {"slot": edit, "cards": d, "sel": True}, None, once=False)
        ctx.toast(tr("Deck saved and in use"), "ok")
    saved = [c for c in deck_of(ctx, edit)] == d
    lay.addWidget(R.Label(("✔  " + tr("Saved. This is the deck you battle with.")) if (saved and edit == sel)
                          else ("✔  " + tr("Saved. Press ★ to use it.")) if saved else "…  " + tr("Saving…"),
                          10.5, "#7CF29A" if saved else R.TEXT_DIM, bold=True))
    btns = R.hbox(spacing=8)
    use = R.Button(tr("Use this deck") if edit != sel else tr("In use ★"), "primary" if edit != sel else "ghost", 38)

    def pick_use() -> None:
        call(ctx, "rb_rr_deck_save", {"slot": edit, "cards": d, "sel": True},
             lambda ok, _d: ctx.toast(tr("Deck saved and in use"), "ok") if ok else None)
    use.clicked.connect(pick_use)
    btns.addWidget(use, 1)
    sg = R.Button(tr("Suggest a deck"), "ghost", 38)

    def suggest() -> None:
        pool = [c for c in mine if c in CARDS]
        arch = random.choice(list(B.ARCHETYPES))
        nd = B.build_deck(pool, arch, random.Random(), 0.9)
        if not deck_ok(nd):
            ctx.rr_work = (edit, nd)
            ctx.rr_dirty = edit
            ctx.rr_why = (edit, arch, list(nd))
            ctx.toast(tr("A {a} deck from your cards, saved and in use.", a=tr(arch_name(arch))), "ok")
            ctx.reload_page("games")
    sg.clicked.connect(suggest)
    btns.addWidget(sg, 1)
    lay.addLayout(btns)
    why = getattr(ctx, "rr_why", None)
    if why and why[0] == edit and list(why[2]) == list(d):
        box = QWidget()
        bl = R.vbox(box, 3, (S(12), S(8), S(12), S(8)))
        bl.addWidget(R.Label(tr("Why this deck works") + "  ·  " + tr(arch_name(why[1])), 11.5, "#FFD34D", bold=True, wrap_w=W - S(30)))
        for line in explain_deck(ctx, d, why[1]):
            bl.addWidget(R.Label("•  " + line, 10.5, R.TEXT, wrap_w=W - S(30)))
        box.setStyleSheet("background: rgba(255, 211, 77, 22); border-radius: %dpx;" % S(10))
        lay.addWidget(box)
    if fold(ctx, lay, "codes", tr("Share a deck with a code"), W):            # 14.0.2: used now and then: a dropdown
        code_row = R.hbox(spacing=8)
        code = QLineEdit()
        code.setPlaceholderText(tr("Paste a deck code"))
        code.setText("")
        code.setFixedHeight(S(32))
        code_row.addWidget(code, 1)
        cp = R.Button(tr("Copy my code"), "ghost", 32)

        def copy() -> None:
            from PyQt6.QtWidgets import QApplication
            QApplication.clipboard().setText(deck_code(d))
            ctx.toast(tr("Deck code copied: {c}", c=deck_code(d)), "ok")
        cp.clicked.connect(copy)
        code_row.addWidget(cp)
        ps = R.Button(tr("Use code"), "ghost", 32)

        def use() -> None:
            nd = parse_code(code.text())
            if nd is None:
                return ctx.toast(tr("That is not a deck code"), "warn")
            missing = [c for c in nd if c not in mine]
            if missing:
                return ctx.toast(tr("You don't have {list} yet", list=", ".join(cname(c) for c in missing)), "warn")
            ctx.rr_work = (edit, nd)
            ctx.rr_dirty = edit
            ctx.reload_page("games")
        ps.clicked.connect(use)
        code_row.addWidget(ps)
        lay.addLayout(code_row)
    if 0 <= slot < 8:
        lay.addWidget(R.Label("⇄  " + cname(d[slot]), 11, "#7CF29A", bold=True))
    others = [c for c in CARD_IDS if c in mine and c not in d]
    others.sort(key=lambda c: ("CRELM".index(CARDS[c]["rar"]), CARDS[c]["cost"], CARDS[c]["arena"]))
    grid = CardGrid(ctx, others, W, per=6)

    def swap(c: str) -> None:
        s_ = getattr(ctx, "rr_slot", -1)
        if not (0 <= s_ < 8):
            ctx.rr_card = c
            ctx.rr_tab = "cards"
            return ctx.reload_page("games")
        nd = list(d)
        nd[s_] = c
        err = deck_ok(nd)
        if err:
            return ctx.toast(tr(err), "warn")
        ctx.rr_work = (edit, nd)
        ctx.rr_dirty = edit
        ctx.rr_slot = -1
        ctx.reload_page("games")
    grid.picked.connect(swap)
    lay.addWidget(grid)


def arch_name(a: str) -> str:
    return {"beatdown": "heavy push", "cycle": "fast cycle", "control": "control", "siege": "siege", "bait": "bait",
            "air": "air", "split": "split lanes", "spell": "spell"}.get(a, a)


# ------------------------------------------------------------------------------------------------ Arenas (the Trophy Road and the season)
class ArenaCard(QWidget):
    def __init__(self, ctx, n: int, width: int) -> None:
        super().__init__()
        self.ctx, self.n = ctx, n
        self.setFixedSize(width, S(120))
        self.t = random.random() * 10

    def paintEvent(self, _e) -> None:
        st = state(self.ctx)
        best = int(st.get("best") or 0)
        a = ARENAS[self.n - 1]
        locked = best < a["at"]
        here = int(st.get("trophies") or 0) // 500 + 1 == self.n or (self.n == 10 and int(st.get("trophies") or 0) >= 4500)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        pic = QRectF(r.left(), r.top(), S(150), r.height())
        art.paint_arena_card(p, pic, self.n, self.t, locked)
        R.paint_surface(p, QRectF(pic.right() + S(8), r.top(), r.width() - pic.width() - S(8), r.height()), S(14), 0.04, 0.0,
                        edge=QColor(a["accent"]) if here else None)
        x = pic.right() + S(20)
        p.setFont(R.font(9, R.QFont.Weight.Bold, 1.0))
        p.setPen(QColor(a["accent"]))
        p.drawText(QRectF(x, r.top() + S(8), S(300), S(16)), int(Qt.AlignmentFlag.AlignVCenter),
                   tr("ARENA {n}", n=self.n) + ("  ·  " + tr("YOU ARE HERE") if here else ""))
        p.setFont(R.font(14, R.QFont.Weight.Black))
        p.setPen(QColor("#FFFFFF") if not locked else QColor(150, 150, 160))
        p.drawText(QRectF(x, r.top() + S(24), r.width() - S(180), S(24)), int(Qt.AlignmentFlag.AlignVCenter), a["fr" if fr() else "en"])
        p.setFont(R.font(9.5))
        p.setPen(QColor(210, 210, 220))
        p.drawText(QRectF(x, r.top() + S(48), r.width() - S(180), S(18)), int(Qt.AlignmentFlag.AlignVCenter),
                   tr("From {t} trophies  ·  cards up to level {c}", t=a["at"], c=a["cap"]))
        new = [c for c in CARD_IDS if CARDS[c]["arena"] == self.n]
        cw = S(30)
        dev = max(1.0, self.devicePixelRatioF())
        for i, c in enumerate(new):
            rr = QRectF(x + i * (cw + S(4)), r.top() + S(72), cw, cw * 1.25)
            art.paint_card(p, rr, c, None, None, locked, 0.0, False, fr(), True, dev)


def tab_road(page, lay, ctx, W) -> None:
    st = state(ctx)
    best = int(st.get("best") or 0)
    claimed = set(st.get("road") or [])
    ready = [(t, rw) for t, rw in econ.road() if t <= best and t not in claimed]
    if ready:
        b = R.Button(tr("Claim {n} rewards on the road", n=len(ready)), "primary", 40)

        def claim_all() -> None:
            for t, _rw in ready[:6]:
                call(ctx, "rb_rr_road_claim", {"t": t},
                     lambda ok, d, t=t: show_reward(ctx, (d or {}).get("got") or {}, tr("{t} trophies", t=t)) if ok else None)
        b.clicked.connect(claim_all)
        lay.addWidget(b)
    # 14.0.2: the season sits on top (its claim button was at the very bottom, under ten arenas)
    sc = int(st.get("season_crowns") or 0)
    got = set(st.get("season_claimed") or [])
    lay.addWidget(R.heading(tr("Royal Season")))
    lay.addWidget(SeasonBar(ctx, W))
    nxt = [t for t in range(1, econ.SEASON_TIERS + 1) if t * econ.CROWNS_PER_TIER <= sc and t not in got]
    if nxt:
        b = R.Button(tr("Claim season tier {n}", n=nxt[0]), "primary", 36)
        b.clicked.connect(lambda: call(ctx, "rb_rr_season_claim", {"tier": nxt[0]},
                                       lambda ok, d: show_reward(ctx, (d or {}).get("got") or {}, tr("Season reward")) if ok else None))
        lay.addWidget(b)
    lay.addWidget(R.heading(tr("Trophy Road")))
    for n in range(10, 0, -1):
        lay.addWidget(ArenaCard(ctx, n, W))
        steps = [(t, rw) for t, rw in econ.road() if ARENAS[n - 1]["at"] < t <= ARENAS[n - 1]["at"] + 500]
        txt = []
        for t, rw in steps:
            mark = "✓" if t in claimed else ("🎁" if t <= best else "·")
            what = rw.get("chest") and econ.CHESTS[rw["chest"]][1 if fr() else 0] or tr("{g} gold", g=rw.get("gold"))
            txt.append(f"{mark} {t}: {what}")
        lay.addWidget(R.Label("   ".join(txt), 9, R.TEXT_FAINT, wrap_w=W))


class SeasonBar(QWidget):
    def __init__(self, ctx, width: int) -> None:
        super().__init__()
        self.ctx = ctx
        self.setFixedSize(width, S(64))

    def paintEvent(self, _e) -> None:
        st = state(self.ctx)
        sc = int(st.get("season_crowns") or 0)
        got = set(st.get("season_claimed") or [])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(S(10), S(10), -S(10), -S(10))
        n = econ.SEASON_TIERS
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(QRectF(r.left(), r.center().y() - S(4), r.width(), S(8)), S(4), S(4))
        f = min(1.0, sc / (n * econ.CROWNS_PER_TIER))
        p.setBrush(QColor("#FFD34D"))
        p.drawRoundedRect(QRectF(r.left(), r.center().y() - S(4), r.width() * f, S(8)), S(4), S(4))
        for t in range(1, n + 1):
            x = r.left() + r.width() * t / n
            rw = econ.season_reward(t)
            big = "chest" in rw
            col = QColor("#7CF29A") if t in got else (QColor("#FFD34D") if t * econ.CROWNS_PER_TIER <= sc else QColor(90, 90, 100))
            p.setBrush(col)
            p.drawEllipse(QPointF(x, r.center().y()), S(7) if big else S(4), S(7) if big else S(4))
        p.setFont(R.font(9, R.QFont.Weight.Bold))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(r.left(), r.top() - S(8), r.width(), S(14)), int(Qt.AlignmentFlag.AlignLeft),
                   tr("👑 {n} crowns", n=sc))


# ------------------------------------------------------------------------------------------------ Social: history, the top, live, profiles
def tab_social(page, lay, ctx, W) -> None:
    sub = getattr(ctx, "rr_social", "history")
    row = R.hbox(spacing=6)
    for k, n in (("history", tr("My battles")), ("live", tr("Watch live")), ("find", tr("Find a player"))):
        b = R.Button(n, "primary" if sub == k else "ghost", 30)
        b.clicked.connect(lambda _=False, k=k: (setattr(ctx, "rr_social", k), setattr(ctx, "rr_prof", None), ctx.reload_page("games")))
        row.addWidget(b, 1)
    lay.addLayout(row)
    prof = getattr(ctx, "rr_prof", None)
    if prof:
        return profile_page(ctx, lay, W, prof)
    if sub == "history":
        row = R.hbox(spacing=8)                              # 14.0.2: watch a replay by its code (was under the Book)
        box = QLineEdit()
        box.setPlaceholderText(tr("Replay code (RRR-…)"))
        box.setFixedHeight(S(32))
        row.addWidget(box, 1)
        wb = R.Button(tr("Watch"), "ghost", 32)
        wb.clicked.connect(lambda: Battle.replay(ctx, box.text().strip().replace("RRR-", "")) if box.text().strip() else None)
        row.addWidget(wb)
        lay.addLayout(row)
        hist = getattr(ctx, "rr_hist", None)
        if hist is None:
            ctx.econ.call("rb_rr_history", {"name": ""}, lambda ok, d: (setattr(ctx, "rr_hist", d if ok and isinstance(d, list) else []),
                                                                      hub.refresh(ctx)))
            lay.addWidget(R.Label(tr("Loading…"), 11, R.TEXT_DIM))
            return
        if not hist:
            lay.addWidget(R.Label(tr("No battles yet"), 11, R.TEXT_DIM))
        for h in hist:
            lay.addWidget(HistoryRow(ctx, h, W))
        lay.addWidget(R._Poll(20000, lambda: ctx.econ.call("rb_rr_history", {"name": ""},
                                                            lambda ok, d: (setattr(ctx, "rr_hist", d), hub.refresh(ctx))
                                                            if ok and d != getattr(ctx, "rr_hist", None) else None)))
    elif sub == "top":
        scope = getattr(ctx, "rr_top_scope", "all")
        row = R.hbox(spacing=6)
        for k, n in (("all", tr("Everyone")), ("friends", tr("Friends")), (str(state(ctx).get("arena", 1)), tr("My arena"))):
            b = R.Button(n, "primary" if scope == k else "ghost", 28)
            b.clicked.connect(lambda _=False, k=k: (setattr(ctx, "rr_top_scope", k), setattr(ctx, "rr_top", None), ctx.reload_page("games")))
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        top = getattr(ctx, "rr_top", None)
        if top is None:
            ctx.econ.call("rb_rr_top", {"scope": scope}, lambda ok, d: (setattr(ctx, "rr_top", d if ok else {}), hub.refresh(ctx)))
            lay.addWidget(R.Label(tr("Loading…"), 11, R.TEXT_DIM))
            return
        rows = top.get("rows") or []
        lay.addWidget(R.Label(tr("Your rank: #{n}", n=top.get("my_rank", "?")), 11, "#FFD34D", bold=True))
        for i, rr in enumerate(rows):
            lay.addWidget(TopRow(ctx, i + 1, rr, W))
        if not rows:
            lay.addWidget(R.Label(tr("Nobody here yet. Be the first."), 11, R.TEXT_DIM))
        season = top.get("season") or []
        if season:
            lay.addWidget(R.heading(tr("Most crowns this season")))
            for i, s in enumerate(season):
                lay.addWidget(R.Label(f"{i + 1}.  {s['name']}  ·  👑 {s['crowns']}", 10.5, R.TEXT))
    elif sub == "live":
        live = getattr(ctx, "rr_live", None)
        if live is None:
            ctx.econ.call("rb_rr_live_list", {}, lambda ok, d: (setattr(ctx, "rr_live", d if ok else []), hub.refresh(ctx)))
            lay.addWidget(R.Label(tr("Loading…"), 11, R.TEXT_DIM))
            return
        if not live:
            lay.addWidget(R.Label(tr("No battle right now"), 11, R.TEXT_DIM))
        for m in live:
            row = R.hbox(spacing=8)
            nm = f"{m.get('n1')} ({m.get('t1')}) " + tr("vs") + f" {m.get('n2')} ({m.get('t2')})"
            row.addWidget(R.Label(("👥 " if m.get("friend") else "") + nm, 11, R.TEXT, bold=True), 1)
            row.addWidget(R.Label(tr("Arena {n}", n=m.get("arena")) + f"  ·  👁 {m.get('watchers', 0)}", 10, R.TEXT_DIM).fit())
            b = R.Button(tr("Watch"), "primary", 30)
            b.clicked.connect(lambda _=False, i=m["id"]: Battle.watch(ctx, i))
            row.addWidget(b)
            lay.addLayout(row)
        lay.addWidget(R._Poll(8000, lambda: ctx.econ.call("rb_rr_live_list", {},
                                                           lambda ok, d: (setattr(ctx, "rr_live", d), hub.refresh(ctx))
                                                           if ok and d != getattr(ctx, "rr_live", None) else None)))
    else:
        lay.addWidget(R.Label(tr("Click a player to see their profile."), 11, R.TEXT_DIM))
        from PyQt6.QtWidgets import QScrollArea                  # 15.4.4: own scroll area, the rows were piling up
        sc = QScrollArea()
        sc.setFixedHeight(S(400))
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none}")
        inner = R.PlayerList(ctx, None, lambda n: (setattr(ctx, "rr_prof", n), setattr(ctx, "rr_prof_d", None),
                                                   ctx.reload_page("games")), W - S(30))
        inner.setStyleSheet("background:transparent")
        sc.setWidget(inner)
        lay.addWidget(sc)


class HistoryRow(QWidget):
    def __init__(self, ctx, h: dict, width: int) -> None:
        super().__init__()
        self.ctx, self.h = ctx, h
        lay = R.vbox(self, 4, (S(10), S(8), S(10), S(8)))
        won = h.get("won")
        res = tr("Victory") if won else (tr("Draw") if won is None else tr("Defeat"))
        col = "#7CF29A" if won else ("#C9C4D6" if won is None else "#FF6B78")
        top = R.hbox(spacing=8)
        top.addWidget(R.Label(res, 12, col, bold=True).fit())
        top.addWidget(R.Label(f"{h.get('c_me', 0)} - {h.get('c_op', 0)}", 12, "#FFD34D", bold=True).fit())
        opp = str(h.get("opp") or "?") + ("  [AI]" if h.get("bot") or is_bot_name(h.get("opp")) else "")
        top.addWidget(R.Label(tr("vs {n}", n=opp), 11, R.TEXT), 1)
        d = h.get("delta")
        kind = {"practice": tr("Practice"), "friendly": tr("Friendly"), "placement": tr("Placement")}.get(h.get("kind"), "")
        if h.get("kind") == "placement":
            top.addWidget(R.Label(tr("Placement"), 10, R.TEXT_DIM).fit())
        elif d is not None and h.get("kind") in ("ranked", "pvp"):
            top.addWidget(R.Label(("+" if d >= 0 else "") + str(d) + " 🏆", 11, "#7CF29A" if d >= 0 else "#FF6B78", bold=True).fit())
        elif kind:
            top.addWidget(R.Label(kind, 10, R.TEXT_DIM).fit())
        lay.addLayout(top)
        cw = (width - S(40)) / 2
        decks = R.hbox(spacing=12)
        decks.addWidget(CardStrip(h.get("deck_me") or [], int(cw), per_row=8, small=True))
        decks.addWidget(CardStrip(h.get("deck_op") or [], int(cw), per_row=8, small=True))
        lay.addLayout(decks)
        btns = R.hbox(spacing=6)
        btns.addWidget(R.Label(str(h.get("at", ""))[:16].replace("T", "  "), 9, R.TEXT_FAINT), 1)
        if h.get("replay"):
            b = R.Button(tr("Replay"), "ghost", 26)
            b.clicked.connect(lambda: Battle.replay(ctx, h["id"], h.get("won")))
            btns.addWidget(b)
            cp = R.Button(tr("Share code"), "ghost", 26)

            def share() -> None:
                from PyQt6.QtWidgets import QApplication
                QApplication.clipboard().setText("RRR-" + str(h["id"]))
                ctx.toast(tr("Replay code copied. A friend can paste it in Social > My battles."), "ok")
            cp.clicked.connect(share)
            btns.addWidget(cp)
        if not h.get("bot") and h.get("opp"):
            pb = R.Button(tr("Profile"), "ghost", 26)
            pb.clicked.connect(lambda: (setattr(ctx, "rr_prof", h["opp"]), setattr(ctx, "rr_prof_d", None), ctx.reload_page("games")))
            btns.addWidget(pb)
        lay.addLayout(btns)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        won = self.h.get("won")
        R.paint_surface(p, QRectF(self.rect()).adjusted(0, 2, 0, -2), S(12), 0.04, 0.0,
                        edge=art.a_(QColor("#7CF29A" if won else ("#C9C4D6" if won is None else "#FF6B78")), 0.4))


class TopRow(QWidget):
    def __init__(self, ctx, n: int, row: dict, width: int) -> None:
        super().__init__()
        self.ctx, self.n, self.row = ctx, n, row
        self.setFixedSize(width, S(44))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, _e) -> None:
        self.ctx.rr_prof = self.row.get("name")
        self.ctx.rr_prof_d = None
        self.ctx.reload_page("games")

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0, 2, 0, -2)
        me = self.row.get("me")
        R.paint_surface(p, r, S(10), 0.05 if me else 0.03, 0.0, edge=QColor("#FFD34D") if me else None)
        p.setFont(R.font(11, R.QFont.Weight.Black))
        col = {1: "#FFD34D", 2: "#C9D3DE", 3: "#E0A060"}.get(self.n, "#FFFFFF")
        p.setPen(QColor(col))
        p.drawText(QRectF(r.left() + S(8), r.top(), S(34), r.height()), int(Qt.AlignmentFlag.AlignCenter), str(self.n))
        a = int(self.row.get("arena") or 1)
        p.setPen(QColor(ARENAS[a - 1]["accent"]))
        p.setFont(R.font(8.5, R.QFont.Weight.Bold))
        p.drawText(QRectF(r.left() + S(46), r.top(), S(40), r.height()), int(Qt.AlignmentFlag.AlignCenter), tr("A{n}", n=a))
        p.setFont(R.font(11, R.QFont.Weight.DemiBold))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(r.left() + S(90), r.top(), r.width() * 0.4, r.height()), int(Qt.AlignmentFlag.AlignVCenter),
                   str(self.row.get("name")))
        d = self.row.get("deck") or []
        dev = max(1.0, self.devicePixelRatioF())
        cw = S(20)
        x0 = r.right() - S(110) - 8 * (cw + S(2))
        for i, c in enumerate(d[:8]):
            if c in CARDS:
                art.paint_card(p, QRectF(x0 + i * (cw + S(2)), r.top() + S(6), cw, cw * 1.25), c, None, None, False, 0.0, False,
                               fr(), True, dev)
        p.setFont(R.font(11, R.QFont.Weight.Black))
        p.setPen(QColor("#FFD34D"))
        p.drawText(QRectF(r.right() - S(100), r.top(), S(92), r.height()), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                   "🏆 " + str(self.row.get("trophies")))


def profile_page(ctx, lay, W, name: str) -> None:
    d = getattr(ctx, "rr_prof_d", None)
    if d is None or d.get("_for") != name:
        def got(ok, data):
            ctx.rr_prof_d = dict(data, _for=name) if ok and isinstance(data, dict) else {"_for": name, "error": str(data)}
            hub.refresh(ctx)
        ctx.econ.call("rb_rr_profile", {"name": name}, got)
        lay.addWidget(R.Label(tr("Loading…"), 11, R.TEXT_DIM))
        return
    if d.get("error"):
        lay.addWidget(R.Label(tr(d["error"]), 11, "#FF9AA6"))
        return
    if d.get("none"):
        lay.addWidget(R.Label(tr("{n} hasn't played Ruben Royale yet.", n=name), 12, R.TEXT_DIM))
        return
    top = R.hbox(spacing=8)
    top.addWidget(R.Label(str(d.get("name")), 17, "#FFFFFF", bold=True), 1)
    top.addWidget(R.Label("🏆 " + str(d.get("trophies")), 14, "#FFD34D", bold=True).fit())
    lay.addLayout(top)
    a = int(d.get("arena") or 1)
    w, l_ = int(d.get("wins") or 0), int(d.get("losses") or 0)
    lay.addWidget(R.Label(tr("Arena {n}: {name}  ·  best {b}  ·  King level {k}", n=a, name=econ.arena_name(a, fr()),
                             b=d.get("best"), k=d.get("king")), 10.5, ARENAS[a - 1]["accent"], wrap_w=W))
    lay.addWidget(R.Label(tr("{w} wins, {l} losses ({p} %)  ·  {t} three-crown wins  ·  {c} towers taken  ·  {n} cards found",
                             w=w, l=l_, p=int(100 * w / max(1, w + l_)), t=d.get("three"), c=d.get("towers"), n=d.get("cards")),
                          10.5, R.TEXT_DIM, wrap_w=W))
    lay.addWidget(R.heading(tr("Current deck")))
    deck = d.get("deck") or []
    lv = d.get("levels") or {}
    mine = state(ctx).get("cards") or {}
    lay.addWidget(CardStrip(deck, W, {c: lv.get(c) for c in deck}, per_row=8, dim={c for c in deck if c not in mine}))
    row = R.hbox(spacing=8)
    if deck and not d.get("me"):
        cp = R.Button(tr("Copy this deck"), "primary", 34)

        def copy() -> None:
            missing = [c for c in deck if c not in mine]
            if missing:
                ctx.toast(tr("Copied. Missing for you (greyed): {list}", list=", ".join(cname(c) for c in missing)), "warn")
                ctx.rr_work = (int(state(ctx).get("deck_sel") or 0), [c if c in mine else None for c in deck])
                return
            ctx.rr_work = (int(state(ctx).get("deck_sel") or 0), list(deck))
            ctx.rr_tab = "decks"
            ctx.reload_page("games")
        cp.clicked.connect(copy)
        row.addWidget(cp)
    if d.get("live"):
        wb = R.Button(tr("Watch live"), "primary", 34)
        wb.clicked.connect(lambda: Battle.watch(ctx, d["live"]))
        row.addWidget(wb)
    if d.get("friend") and PVP_ON:
        fb = R.Button(tr("Friendly battle"), "ghost", 34)
        fb.clicked.connect(lambda: Battle.friendly(ctx, d.get("name")))
        row.addWidget(fb)
    row.addStretch(1)
    lay.addLayout(row)
    if d.get("top"):
        lay.addWidget(R.heading(tr("Plays most")))
        lay.addWidget(CardStrip(d["top"], W, per_row=8, small=True))
    hist = getattr(ctx, "rr_prof_h", None)
    if hist is None or hist[0] != name:
        ctx.econ.call("rb_rr_history", {"name": name}, lambda ok, h: (setattr(ctx, "rr_prof_h", (name, h if ok else [])), hub.refresh(ctx)))
        return
    if hist[1]:
        lay.addWidget(R.heading(tr("Last battles")))
        for h in hist[1][:10]:
            lay.addWidget(HistoryRow(ctx, h, W))


# ------------------------------------------------------------------------------------------------ Shop
def shop_clock(ctx) -> tuple:
    """15.4.4: (period key, seconds until the offers change). Every 2 hours once the server has the 15.4.4 shop update
    (Paris time, like the server), once a day before that."""
    import datetime
    try:
        from zoneinfo import ZoneInfo
        now = datetime.datetime.now(ZoneInfo("Europe/Paris"))
    except Exception:  # noqa: BLE001
        now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1)))
    if getattr(ctx, "rr_shop_2h", False):
        h0 = (now.hour // 2) * 2
        start = now.replace(hour=h0, minute=0, second=0, microsecond=0)
        left = int((start + datetime.timedelta(hours=2) - now).total_seconds())
        return now.strftime("%Y%m%d-") + str(now.hour // 2), left
    nxt = (now + datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return now.strftime("%Y%m%d"), int((nxt - now).total_seconds())


def tab_shop(page, lay, ctx, W) -> None:
    st = state(ctx)
    if getattr(ctx, "rr_shop_2h", None) is None:               # does the server have the 2 hour shop? (asked once)
        ctx.rr_shop_2h = False
        ctx.online.ask("rb_rr_shop_key", {}, lambda ok, d: (setattr(ctx, "rr_shop_2h", bool(ok)), setattr(ctx, "rr_shop", None),
                                                           ctx.reload_page("games") if ok else None))
    key = shop_clock(ctx)[0]
    offers = getattr(ctx, "rr_shop", None)
    if offers is None or getattr(ctx, "rr_shop_key", None) != key:
        ctx.rr_shop_key = key
        ctx.rr_shop_day = st.get("shop_day")
        ctx.econ.call("rb_rr_shop", {}, lambda ok, d: (setattr(ctx, "rr_shop", d if ok else []),
                                                       hub.refresh(ctx), hub.load(ctx) if ok else None))
        lay.addWidget(R.Label(tr("Loading…"), 11, R.TEXT_DIM))
        return
    bought = set(st.get("shop_bought") or [])
    lay.addWidget(ShopInfo(ctx, W))                        # 14.0.2: your money and the clock, in one bar on top
    tw = (W - S(10)) // 2
    allo = [(j, o) for j, o in enumerate(offers or []) if isinstance(o, dict) and not o.get("none")]
    free = [(j, o) for j, o in allo if o.get("cur") == "free" or o.get("chest")]       # 15.4.4: always on top
    cards = [(j, o) for j, o in allo if (j, o) not in free]
    for title, items in ((tr("Free and chests"), free), (tr("Cards"), cards)):
        if not items:
            continue
        lay.addSpacing(S(4))
        lay.addWidget(R.Label(title.upper(), 10.5, "#FFD34D" if items is free else R.TEXT_DIM, bold=True))
        for i in range(0, len(items), 2):
            row = R.hbox(spacing=10)
            for j, o in items[i:i + 2]:
                row.addWidget(ShopTile(ctx, j, o, j in bought, tw))
            if len(items[i:i + 2]) == 1:
                row.addStretch(1)
            lay.addLayout(row)


class Purse(QWidget):
    """14.0.2: your gold and keys, big and bright at the top of every Ruben Royale page. Click: the shop."""

    def __init__(self, ctx, st: dict) -> None:
        super().__init__()
        self.ctx = ctx
        self.gold, self.keys = int(st.get("gold") or 0), int(st.get("keys") or 0)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        f = R.font(13, R.QFont.Weight.Black)
        from PyQt6.QtGui import QFontMetrics
        fm = QFontMetrics(f)
        self.wg = fm.horizontalAdvance(fmt_num(self.gold)) + S(52)
        self.wk = fm.horizontalAdvance(str(self.keys)) + S(48)
        self.setFixedSize(self.wg + self.wk + S(8), S(36))
        self.setToolTip(tr("Shop"))

    def mousePressEvent(self, _e) -> None:
        self.ctx.rr_tab = "shop"
        self.ctx.rr_card = None
        reset_folds(self.ctx)
        self.ctx.reload_page("games")

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h = self.height()
        for x, w, col, txt, kind in ((0, self.wg, "#FFD34D", fmt_num(self.gold), "gold"),
                                     (self.wg + S(8), self.wk, "#7FD4FF", str(self.keys), "key")):
            r = QRectF(x + 1, 1, w - 2, h - 2)
            c = QColor(col)
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0, art.a_(c, 0.30))
            g.setColorAt(1, art.a_(c, 0.14))
            p.setPen(QPen(art.a_(c, 0.8), 1.4))
            p.setBrush(g)
            p.drawRoundedRect(r, h / 2, h / 2)
            ic = QRectF(r.left() + S(6), r.top() + S(5), h - S(12), h - S(12))
            p.setPen(Qt.PenStyle.NoPen)
            if kind == "gold":                                  # a little stack of gold bars
                for k, (dx, dy) in enumerate(((0.0, 0.5), (0.5, 0.5), (0.25, 0.1))):
                    b = QRectF(ic.left() + ic.width() * dx * 0.9, ic.top() + ic.height() * dy, ic.width() * 0.5, ic.height() * 0.36)
                    bg = QLinearGradient(b.topLeft(), b.bottomLeft())
                    bg.setColorAt(0, QColor("#FFE88A"))
                    bg.setColorAt(1, QColor("#E0A21E"))
                    p.setBrush(bg)
                    p.drawRoundedRect(b, S(2), S(2))
            else:                                               # a key
                p.setBrush(c)
                p.drawEllipse(QRectF(ic.left(), ic.top() + ic.height() * 0.2, ic.height() * 0.6, ic.height() * 0.6))
                p.drawRect(QRectF(ic.left() + ic.height() * 0.5, ic.center().y() - S(2), ic.width() * 0.5, S(4)))
                p.drawRect(QRectF(ic.right() - S(6), ic.center().y(), S(3), S(6)))
                p.setBrush(QColor(20, 30, 40))
                p.drawEllipse(QRectF(ic.left() + ic.height() * 0.18, ic.top() + ic.height() * 0.38, ic.height() * 0.24, ic.height() * 0.24))
            p.setFont(R.font(13, R.QFont.Weight.Black))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(ic.right() + S(6), r.top(), r.right() - ic.right() - S(14), r.height()),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), txt)


class ShopInfo(QWidget):
    """14.0.2: one bar above the offers: when they change, your gold, your keys and your Wild Cards. Icons, no sentences."""

    def __init__(self, ctx, width: int) -> None:
        super().__init__()
        self.ctx = ctx
        self.setFixedSize(width, S(46))
        self._t = QTimer(self)
        self._t.setInterval(1000)
        self._t.timeout.connect(self.update)
        self._t.start()

    def paintEvent(self, _e) -> None:
        import datetime
        st = state(self.ctx)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        R.paint_surface(p, r, S(12), 0.04, 0.0)
        left = shop_clock(self.ctx)[1]
        if left > getattr(self, "_left", 0) + 5 and getattr(self, "_left", 0) > 0:      # 15.4.4: a new set of offers
            self._left = left
            QTimer.singleShot(200, lambda: self.ctx.reload_page("games"))
        self._left = left
        p.setFont(R.font(11, R.QFont.Weight.Bold))
        x = r.left() + S(14)
        for txt, col in (("⏱ " + tr("New offers in {t}", t=fmt_time(left)), "#C9C4D6"),):
            p.setPen(QColor(col))
            w = p.fontMetrics().horizontalAdvance(txt) + S(22)
            p.drawText(QRectF(x, r.top(), w, r.height()), int(Qt.AlignmentFlag.AlignVCenter), txt)
            x += w
        p.setFont(R.font(10, R.QFont.Weight.Bold))
        xr = r.right() - S(10)
        for k, v in reversed([(k, v) for k, v in (st.get("wild") or {}).items() if int(v or 0) > 0]):
            col = QColor(RARITY_COLOUR.get(k, "#FFFFFF"))
            chip = QRectF(xr - S(56), r.center().y() - S(12), S(56), S(24))
            p.setPen(QPen(col, 1))
            p.setBrush(art.a_(col, 0.15))
            p.drawRoundedRect(chip, S(8), S(8))
            p.setPen(col)
            p.drawText(chip, int(Qt.AlignmentFlag.AlignCenter), f"🃏 {v}")
            xr -= S(62)


class ShopTile(QWidget):
    """One offer: a big picture (the card, the chest or a pile of gold), what it is, and its price as the button."""

    def __init__(self, ctx, slot: int, o: dict, bought: bool, width: int) -> None:
        super().__init__()
        self.ctx, self.slot, self.o, self.bought = ctx, slot, o, bought
        self.setFixedSize(width, S(150))
        self.setCursor(Qt.CursorShape.ArrowCursor if bought else Qt.CursorShape.PointingHandCursor)
        self.hover = False

    def enterEvent(self, _e) -> None:
        self.hover = True
        self.update()

    def leaveEvent(self, _e) -> None:
        self.hover = False
        self.update()

    def _short(self) -> int:
        """How much is missing to pay for it (0 when you can)."""
        st = state(self.ctx)
        cur, price = self.o.get("cur"), int(self.o.get("price") or 0)
        have = {"gold": st.get("gold"), "keys": st.get("keys"), "coins": st.get("coins")}.get(cur)
        if cur == "free" or have is None:
            return 0
        return max(0, price - int(have or 0))

    def _what(self) -> str:
        o = self.o
        if o.get("cid"):
            return f"{cname(o['cid'])} x{o.get('n')}"
        if o.get("chest"):
            return econ.CHESTS[o["chest"]][1 if fr() else 0]
        return tr("{n} gold", n=o.get("gold"))

    def mousePressEvent(self, _e) -> None:
        if self.bought:
            return
        short = self._short()
        cur, price = self.o.get("cur"), int(self.o.get("price") or 0)
        if short > 0:
            R.sfx.play("off")
            unit = {"gold": tr("gold"), "keys": tr("keys"), "coins": tr("coins")}.get(cur, "")
            self.ctx.toast(tr("You need {n} more {u}", n=fmt_num(short), u=unit), "warn")
            return
        R.sfx.play("pick")

        def buy() -> None:
            call(self.ctx, "rb_rr_shop_buy", {"slot": self.slot},
                 lambda ok, d: show_reward(self.ctx, (d or {}).get("got") or {}, tr("Bought!")) if ok else None)
        if cur == "free":
            return buy()
        price_txt = {"gold": tr("{n} gold", n=fmt_num(price)), "keys": tr("{n} Rubenium keys", n=price),
                     "coins": tr("{n} Rubenium coins", n=fmt_num(price))}.get(cur, str(price))
        try:
            self.ctx.window.confirm(tr("Buy {what} for {price}?", what=self._what(), price=price_txt), buy, yes=tr("Buy"))
        except Exception:  # noqa: BLE001
            buy()

    def paintEvent(self, _e) -> None:
        o = self.o
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        st = state(self.ctx)
        if o.get("cid"):
            col = QColor(RARITY_COLOUR[CARDS[o["cid"]]["rar"]])
            name = f"{cname(o['cid'])}  x{o.get('n')}"
            sub = rar_name(CARDS[o["cid"]]["rar"])
            mine = (st.get("cards") or {}).get(o["cid"]) or {}
            nxt = econ.next_upgrade(o["cid"], int(mine.get("l") or 1)) if mine else None
            have = int(mine.get("c") or 0)
            if not nxt:
                detail = tr("Copies to level this card up")
            elif have >= nxt[0]:
                detail = tr("Ready for level {l} ({h}/{n} copies)", h=have, n=nxt[0], l=int(mine.get("l")) + 1)
            else:
                detail = tr("You have {h}/{n} copies for level {l}", h=have, n=nxt[0], l=int(mine.get("l")) + 1)
        elif o.get("chest"):
            col = QColor(econ.CHEST_COL.get(o["chest"], "#FFFFFF"))
            name = econ.CHESTS[o["chest"]][1 if fr() else 0]
            sub = tr("Opens right away")
            arena = max(1, min(10, int(st.get("trophies") or 0) // 500 + 1))
            detail = tr("{n} cards, at least 1 Epic", n=econ.chest_cards(o["chest"], arena))
        else:
            col = QColor("#FFD34D")
            name = tr("{n} gold", n=o.get("gold"))
            two = getattr(self.ctx, "rr_shop_2h", False)
            sub = (tr("Free this round") if two else tr("Free today")) if o.get("cur") == "free" else tr("Gold pack")
            detail = (tr("A free gift every 2 hours, more in higher arenas") if two else tr("A daily gift: tap to collect")) if o.get("cur") == "free" else \
                tr("Turn Rubenium coins into gold, once a day")
        R.paint_surface(p, r, S(14), 0.06 if self.hover else 0.04, 0.0, edge=art.a_(col, 0.35 if self.bought else 0.75),
                        tint=col, tint_a=0.08)
        pic = QRectF(r.left() + S(12), r.top() + S(12), S(72), S(90))
        dev = max(1.0, self.devicePixelRatioF())
        if o.get("cid"):
            art.paint_card(p, pic, o["cid"], None, None, False, 0.5 if self.bought else 0.0, False, fr(), True, dev)
        elif o.get("chest"):
            hub.paint_chest(p, pic.center(), S(26), o["chest"], 0.0)
        else:
            # gold bars (Ruben Royale gold), so it never looks like Rubenium coins
            from PyQt6.QtGui import QPolygonF
            for k, (dx, dy) in enumerate(((-S(16), 0), (S(16), 0), (0, -S(15)))):
                cx, cy = pic.center().x() + dx, pic.bottom() - S(22) + dy
                top_w, bot_w, hh = S(18), S(28), S(14)
                poly = QPolygonF([QPointF(cx - top_w / 2, cy - hh / 2), QPointF(cx + top_w / 2, cy - hh / 2),
                                  QPointF(cx + bot_w / 2, cy + hh / 2), QPointF(cx - bot_w / 2, cy + hh / 2)])
                g = QLinearGradient(QPointF(cx, cy - hh / 2), QPointF(cx, cy + hh / 2))
                g.setColorAt(0, QColor("#FFF1A8"))
                g.setColorAt(1, QColor("#D49A1C"))
                p.setPen(QPen(QColor("#8C6318"), 1))
                p.setBrush(g)
                p.drawPolygon(poly)
        p.setFont(R.font(11.5, R.QFont.Weight.Bold))
        p.setPen(QColor("#FFFFFF") if not self.bought else QColor(150, 150, 160))
        tx = pic.right() + S(12)
        p.drawText(QRectF(tx, r.top() + S(14), r.right() - tx - S(8), S(40)),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), name)
        p.setFont(R.font(9.5))
        p.setPen(col)
        p.drawText(QRectF(tx, r.top() + S(50), r.right() - tx - S(8), S(18)), int(Qt.AlignmentFlag.AlignVCenter), sub)
        p.setFont(R.font(9))
        p.setPen(QColor(200, 196, 214))
        p.drawText(QRectF(tx, r.top() + S(68), r.right() - tx - S(8), S(30)),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), detail)
        cur, price = o.get("cur"), int(o.get("price") or 0)
        short = 0 if self.bought else self._short()
        lab = tr("Bought") if self.bought else (tr("Free") if cur == "free" else (tr("{n} gold", n=fmt_num(price)) if cur == "gold" else
              (tr("{n} keys", n=price) if cur == "keys" else tr("{n} coins", n=fmt_num(price)))))
        if short > 0:
            lab = tr("Need {n} more", n=fmt_num(short))
        btn = QRectF(tx, r.bottom() - S(46), r.right() - tx - S(12), S(34))
        g = QLinearGradient(btn.topLeft(), btn.bottomLeft())
        if self.bought or short > 0:
            g.setColorAt(0, QColor(60, 58, 70))
            g.setColorAt(1, QColor(45, 43, 55))
        else:
            g.setColorAt(0, QColor("#7CF29A") if cur == "free" else QColor("#FFD34D"))
            g.setColorAt(1, QColor("#3FB866") if cur == "free" else QColor("#E8A51E"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(btn, S(10), S(10))
        p.setFont(R.font(11, R.QFont.Weight.Black))
        p.setPen(QColor(150, 150, 160) if self.bought else (QColor("#FF9AA6") if short > 0 else QColor("#1B1406")))
        p.drawText(btn, int(Qt.AlignmentFlag.AlignCenter), lab)


def _paint_chest_widget(w, kind) -> None:
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    hub.paint_chest(p, QPointF(w.width() / 2, w.height() / 2), S(20), kind, 0.0)


# ------------------------------------------------------------------------------------------------ Help
def tab_help(page, lay, ctx, W) -> None:
    """14.0.2: the Strategy Book, and nothing under it. Replays by code moved to Social > My battles, the battle settings
    to the ⚙ button at the top."""
    lay.addWidget(book.StrategyBook(ctx, state(ctx), W))


SETTINGS = (("rr_cb", "Colour-blind friendly enemy colour (orange instead of red)", False),
            ("rr_dmg", "Show damage numbers", True), ("rr_shake", "Screen shake on big hits", True),
            ("rr_coach", "Coach tips in my first battles and in practice", True))


def settings_menu(ctx) -> None:
    """14.0.2: the battle settings, in a small window from the ⚙ button."""
    body = QWidget()
    lay = R.vbox(body, 8)
    lay.addWidget(R.Label(tr("Battle settings"), 16, "#FFFFFF", bold=True))
    for key, label, default in SETTINGS:
        on = bool(ctx.cfg.get(key, default))
        b = R.Button(("✓  " if on else "○  ") + tr(label), "primary" if on else "ghost", 34)

        def flip(_=False, key=key, default=default, label=label, b=b) -> None:
            v = not bool(ctx.cfg.get(key, default))
            ctx.cfg[key] = v
            b.setText(("✓  " if v else "○  ") + tr(label))
            try:
                b.set_kind("primary" if v else "ghost")
            except AttributeError:
                pass
        b.clicked.connect(flip)
        lay.addWidget(b)
    eb = R.Button("💬  " + tr("My emotes"), "ghost", 34)
    eb.clicked.connect(lambda: emote_menu(ctx))
    lay.addWidget(eb)
    hub.Overlay(ctx.window, body, tr("Close"))


def emote_menu(ctx) -> None:
    """15.4: pick the 8 emotes you carry into battle. Click one in your loadout, then click a new one to swap it in."""
    best = int(state(ctx).get("best") or 0)
    sel = {"slot": 0}
    body = QWidget()
    lay = R.vbox(body, 8)
    lay.addWidget(R.Label(tr("My emotes"), 16, "#FFFFFF", bold=True))
    lay.addWidget(R.Label(tr("Click a slot, then click an emote to put in it. Chill, cool or toxic: your call."), 11, R.TEXT_DIM,
                          wrap_w=S(380)))
    holder = QWidget()
    hl = R.vbox(holder, 6)
    lay.addWidget(holder)
    TONE_COL = {"chill": "#8FD3FF", "cool": "#FFD34D", "toxic": "#FF6B78"}

    def draw() -> None:
        while hl.count():
            it = hl.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
            elif it.layout():
                while it.layout().count():
                    x = it.layout().takeAt(0)
                    if x.widget():
                        x.widget().deleteLater()
        cur = emotes.loadout(ctx.cfg, best)
        hl.addWidget(R.Label(tr("In battle").upper(), 10, R.TEXT_DIM, bold=True))
        for r0 in range(0, emotes.SLOTS, 2):
            row = R.hbox(spacing=6)
            for k in range(r0, min(r0 + 2, emotes.SLOTS)):
                i = cur[k] if k < len(cur) else 0
                b = R.Button(emotes.ICON[i] + " " + tr(emotes.TEXT[i]), "primary" if sel["slot"] == k else "ghost", 32)
                b.clicked.connect(lambda _c=False, k=k: (sel.update(slot=k), draw()))
                row.addWidget(b, 1)
            hl.addLayout(row)
        for tone in emotes.TONES:
            hl.addSpacing(S(4))
            hl.addWidget(R.Label(tr(tone.capitalize()).upper(), 10, TONE_COL[tone], bold=True))
            ids = [i for i, t in enumerate(emotes.TONE) if t == tone]
            for r0 in range(0, len(ids), 2):
                row = R.hbox(spacing=6)
                for i in ids[r0:r0 + 2]:
                    ok = emotes.unlocked(i, best)
                    need = emotes.LIB[i][3]
                    b = R.Button(emotes.ICON[i] + " " + tr(emotes.TEXT[i]) + ("" if ok else "  🔒 " + str(need)),
                                 "ghost", 30)
                    if ok:
                        b.clicked.connect(lambda _c=False, i=i: put(i))
                    else:
                        b.setEnabled(False)
                    row.addWidget(b, 1)
                if len(ids[r0:r0 + 2]) == 1:
                    row.addStretch(1)
                hl.addLayout(row)

    def put(i: int) -> None:
        cur = emotes.loadout(ctx.cfg, best)
        while len(cur) < emotes.SLOTS:
            cur.append(0)
        k = sel["slot"]
        if i in cur:
            j = cur.index(i)
            cur[j], cur[k] = cur[k], cur[j]
        else:
            cur[k] = i
        ctx.cfg["rr_emotes"] = cur
        sel["slot"] = (k + 1) % emotes.SLOTS
        draw()
    draw()
    hub.Overlay(ctx.window, body, tr("Close"))


class TrophyTable(QWidget):
    def __init__(self, width: int) -> None:
        super().__init__()
        self.rows = econ.table()
        self.setFixedSize(width, S(34) + S(24) * len(self.rows))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        R.paint_surface(p, r, S(12), 0.04, 0.0)
        cols = [tr("Gap"), tr("Higher wins"), tr("Higher loses"), tr("Lower wins"), tr("Lower loses")]
        w = r.width() / len(cols)
        p.setFont(R.font(9, R.QFont.Weight.Bold))
        p.setPen(QColor(210, 210, 220))
        for i, c in enumerate(cols):
            p.drawText(QRectF(i * w, S(6), w, S(20)), int(Qt.AlignmentFlag.AlignCenter), c)
        p.setFont(R.font(10, R.QFont.Weight.DemiBold))
        for j, row in enumerate(self.rows):
            y = S(30) + j * S(24)
            for i, v in enumerate(row):
                p.setPen(QColor("#FFFFFF") if i == 0 else (QColor("#7CF29A") if v > 0 else QColor("#FF6B78")))
                txt = str(v) if i == 0 else (("+" if v > 0 else "") + str(v))
                p.drawText(QRectF(i * w, y, w, S(22)), int(Qt.AlignmentFlag.AlignCenter), txt)


# ------------------------------------------------------------------------------------------------ menus for practice, friendly, training
def practice_menu(ctx) -> None:
    body = QWidget()
    lay = R.vbox(body, 8)
    lay.addWidget(R.Label(tr("Practice against a bot"), 16, "#FFFFFF", bold=True))
    st = state(ctx)
    ov = None
    mine_a = max(1, min(10, int(st.get("trophies") or 0) // 500 + 1))      # 14.0.2: only arenas you have reached
    for n in range(1, mine_a + 1):
        b = R.Button(tr("Arena {n}", n=n) + "  ·  " + econ.arena_name(n, fr()), "ghost", 30)

        def go(_=False, n=n) -> None:
            ov.close_me()
            Battle.practice(ctx, n * 500 - 250)
        b.clicked.connect(go)
        lay.addWidget(b)
    ov = hub.Overlay(ctx.window, body, tr("Close"))


class ModeTile(QPushButton):
    """15.2.8: a small mode button: an icon, its name, and one short line saying what it is."""

    def __init__(self, icon: str, title: str, sub: str) -> None:
        super().__init__()
        self.icon, self.title, self.sub = icon, title, sub
        self.setFixedHeight(S(58))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setToolTip(title + ": " + sub)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        hov = self.underMouse()
        p.setPen(QPen(QColor(255, 211, 77, 150 if hov else 60), 1.2))
        p.setBrush(QColor(255, 255, 255, 22 if hov else 12))
        p.drawRoundedRect(r, S(12), S(12))
        p.setFont(R.font(16))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(r.left() + S(10), r.top(), S(30), r.height()), int(Qt.AlignmentFlag.AlignCenter), self.icon)
        tx = QRectF(r.left() + S(46), r.top() + S(9), r.width() - S(52), S(22))
        p.setFont(R.font(11, R.QFont.Weight.Bold))
        p.drawText(tx, int(Qt.AlignmentFlag.AlignVCenter), p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(tx.width())))
        p.setFont(R.font(9))
        p.setPen(QColor(190, 190, 205))
        sx = QRectF(tx.left(), tx.bottom(), tx.width(), S(18))
        p.drawText(sx, int(Qt.AlignmentFlag.AlignVCenter), p.fontMetrics().elidedText(self.sub, Qt.TextElideMode.ElideRight, int(sx.width())))
        p.end()


def friendly_menu(ctx) -> None:
    """15.2.8: pick a friend who is online: they get an invite with Accept / Decline, you wait up to 2 minutes."""
    body = QWidget()
    lay = R.vbox(body, 8)
    lay.addWidget(R.Label(tr("Friendly battle"), 16, "#FFFFFF", bold=True))
    lay.addWidget(R.Label(tr("Pick a friend who is online. They get an invite to accept. No trophies are won or lost."),
                          10, R.TEXT_DIM, wrap_w=S(420)))
    wait = R.Label(tr("Loading your friends…"), 10, R.TEXT_FAINT)
    lay.addWidget(wait)
    holder = {"ov": None}

    def got(ok, data) -> None:
        try:
            wait.hide()
        except RuntimeError:
            return
        rows = [f for f in (data or []) if isinstance(f, dict) and f.get("state", "friend") == "friend"] if ok else []
        if not ok:
            lay.addWidget(R.Label(tr("Couldn't load your friends. Try again in a moment."), 11, R.TEXT_DIM))
            return
        if not rows:
            lay.addWidget(R.Label(tr("No friends yet: add some in Social."), 11, R.TEXT_DIM))
            return
        rows.sort(key=lambda f: (not f.get("online"), str(f.get("username") or "").lower()))
        for f in rows[:14]:
            nm = str(f.get("username") or f.get("name"))
            on = bool(f.get("online"))
            b = R.Button(("🟢  " + nm) if on else (nm + "  ·  " + tr("offline")), "ghost", 32)
            b.setEnabled(on)
            b.clicked.connect(lambda _=False, nm=nm: (holder["ov"].close_me(), Battle.friendly(ctx, nm)))
            lay.addWidget(b)
    ctx.online.ask("rb_friends_list", {}, got)
    holder["ov"] = hub.Overlay(ctx.window, body, tr("Close"))


def invite_poll(ctx) -> None:
    """15.2.8: called with the live poll. A friend waiting for you in a friendly battle shows a card: Accept / Decline."""
    try:
        if not ctx.online.logged_in():
            return
        now = time.monotonic()
        if now - getattr(ctx, "rr_inv_at", -99.0) < 4.0:
            return
        ctx.rr_inv_at = now
        q = getattr(ctx, "rr_queue", None)
        if Battle.busy(ctx) or (q is not None and q.alive) or getattr(ctx, "rr_inv_ov", None) is not None:
            return

        def got(ok, data) -> None:
            if not ok or not isinstance(data, list) or not data:
                return
            seen = getattr(ctx, "rr_inv_seen", set())
            ctx.rr_inv_seen = seen
            for inv in data:
                name = str(inv.get("name") or "")
                key = (name, int(now - int(inv.get("age") or 0)) // 30)
                if name and key not in seen:
                    seen.add(key)
                    return _invite_card(ctx, name)
        ctx.online.ask("rb_rr_invites", {}, got)
    except Exception:  # noqa: BLE001
        R.log.exception("Ruben Royale invites")


def _invite_card(ctx, name: str) -> None:
    if Battle.busy(ctx) or getattr(ctx, "rr_inv_ov", None) is not None:
        return
    R.sfx.play("on")
    body = QWidget()
    lay = R.vbox(body, 10)
    lay.addWidget(R.Label("🤝  " + tr("{f} wants a friendly battle", f=name), 15, "#FFFFFF", bold=True))
    lay.addWidget(R.Label(tr("Ruben Royale, with your current deck. No trophies are won or lost."), 10, R.TEXT_DIM, wrap_w=S(380)))
    row = R.hbox(spacing=8)
    no = R.Button(tr("Decline"), "ghost", 40)
    yes = R.Button(tr("Accept"), "primary", 40)
    row.addWidget(no, 1)
    row.addWidget(yes, 1)
    lay.addLayout(row)
    ov = hub.Overlay(ctx.window, body, "")
    ctx.rr_inv_ov = ov

    def close() -> None:
        ctx.rr_inv_ov = None
        try:
            ov.close_me()
        except RuntimeError:
            pass

    def decline() -> None:
        close()
        ctx.online.ask("rb_rr_invite_decline", {"name": name}, lambda ok, d: None)

    def accept() -> None:
        close()
        ctx.rr_tab = "battle"
        try:
            R.open_games_part(ctx, "royale", back="games")
        except Exception:  # noqa: BLE001
            pass
        if state(ctx):
            Battle.friendly(ctx, name)
        else:
            hub.load(ctx, lambda: Battle.friendly(ctx, name))
    no.clicked.connect(decline)
    yes.clicked.connect(accept)
    ov.destroyed.connect(lambda *_: setattr(ctx, "rr_inv_ov", None))


DRILLS = [
    ("defend", "Stop a push", "A Vault Giant with support is coming at your right tower. Answer it so your tower keeps more than half its health."),
    ("counter", "Counter-push", "Defend the knights on the left, then send what survives back over the bridge. Take a tower in 60 seconds."),
    ("spell", "Spell timing", "Groups of small troops keep coming. Catch at least 6 of them with your spells."),
    ("cycle", "Cycling", "Your Sled Courier is at the back of your cycle. Play cheap cards to bring it back and hit a tower 3 times."),
]


def training_menu(ctx) -> None:
    body = QWidget()
    lay = R.vbox(body, 8)
    lay.addWidget(R.Label(tr("Training camp"), 16, "#FFFFFF", bold=True))
    holder = {"ov": None}
    for key, title, text in DRILLS:
        b = R.Button(tr(title), "primary", 34)
        b.clicked.connect(lambda _=False, key=key: (holder["ov"].close_me(), Battle.drill(ctx, key)))
        lay.addWidget(b)
        lay.addWidget(R.Label(tr(text), 10, R.TEXT_DIM, wrap_w=S(420)))
    holder["ov"] = hub.Overlay(ctx.window, body, tr("Close"))


# ------------------------------------------------------------------------------------------------ a battle
def make_stage_class():
    class RoyaleStage(R.KartStage):
        """The battle over the menu (it widens first, like Karting and Hoops)."""
        ENGINES = False

        def __init__(self, link) -> None:
            super().__init__(link)
            self.wait_label.set_text(tr("Getting the arena ready…"))
            self.hide_btn.hide() if False else None

        def show_results(self, w: QWidget) -> None:
            if self.over is not None:
                self.over.setParent(None)
            self.over = ResultOverlay(self.body, w, self.link)
            self.over.setGeometry(self.body.rect())
            self.over.show()

        def close_stage(self) -> None:
            super().close_stage()

        def ask_leave(self) -> None:
            if not self.link.racing():
                return self.link.close()
            msg = self.link.leave_text() if hasattr(self.link, "leave_text") else tr("Leave the battle?")
            try:
                self.host.confirm(msg, self.link.leave, yes=tr("Leave"), on_no=self.focus)
                self.host.confirm_w.raise_()
            except Exception:  # noqa: BLE001
                self.link.leave()
    return RoyaleStage



TIPS = ("Play a tank first, then put damage behind it", "Defend in your half: your towers help",
        "Don't sit at 10 Rubium: what fills past it is lost", "Spells are best on a group, or to finish a tower",
        "Watch their cards: attack when their answer is out", "Flying troops ignore ground-only troops",
        "A building in the middle pulls Giants away from your towers", "Cheap cards bring your best card back faster",
        "Counter-push with what survives your defence", "In the last minute Rubium comes twice as fast")


class MatchIntro(QWidget):
    """Before a ranked battle: the search (a ring, the time, how wide the search is), then the VS screen with both
    players, their trophies and King levels and the arena, then the battle opens. Esc or Cancel leaves."""
    found = pyqtSignal()

    def __init__(self, battle, secs: float, st: dict) -> None:
        super().__init__()
        self.battle, self.secs, self.st = battle, secs, st
        self.t0 = time.monotonic()
        self.phase = "search"
        self.vs = None
        self.t_vs = 0.0
        self.done_cb = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.trophies = int(st.get("trophies") or 0)
        self.arena = max(1, min(10, self.trophies // 500 + 1)) if int(st.get("placed") or 0) >= 3 else 1
        lay = R.vbox(self, 0, (0, 0, 0, 0))
        lay.addStretch(1)
        row = R.hbox(spacing=0)
        row.addStretch(1)
        self.cancel = R.Button(tr("Cancel"), "ghost", 40)
        self.cancel.setFixedWidth(S(200))
        self.cancel.clicked.connect(battle.close)
        row.addWidget(self.cancel)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addSpacing(S(40))
        self._t = QTimer(self)
        self._t.setInterval(33)
        self._t.timeout.connect(self._tick)
        self._t.start()
        self.timer = self._t                                    # the stage stops view.timer when it closes
        R.sfx.play("on")

    def stop(self) -> None:
        self._t.stop()

    def _tick(self) -> None:
        now = time.monotonic()
        if self.phase == "search" and now - self.t0 >= self.secs:
            self.phase = "wait"                                    # asking the server for the battle
            self.found.emit()
        if self.phase == "vs" and now - self.t_vs >= 3.6:
            self.phase = "go"
            self._t.stop()
            if self.done_cb is not None:
                cb, self.done_cb = self.done_cb, None
                cb()
                return
        self.update()

    def show_vs(self, cfg: dict, king: int, king_bot: int, done) -> None:
        self.vs = (cfg, king, king_bot)
        self.arena = int(cfg.get("arena") or self.arena)
        self.phase = "vs"
        self.t_vs = time.monotonic()
        self.done_cb = done
        self.cancel.hide()
        R.sfx.play("unlock") if False else R.sfx.play("on")
        self.update()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape and self.phase in ("search", "wait"):
            self.battle.close()
            return
        super().keyPressEvent(e)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        r = QRectF(0, 0, w, h)
        art.paint_arena_card(p, r, self.arena, time.monotonic() - self.t0, False, max(1.0, self.devicePixelRatioF()), wide=True)
        p.fillRect(r, QColor(8, 6, 16, 175))
        now = time.monotonic()
        acc = QColor(ARENAS[self.arena - 1]["accent"])
        if self.phase in ("search", "wait"):
            c = QPointF(w / 2, h * 0.40)
            rad = min(w, h) * 0.11
            p.setPen(QPen(QColor(255, 255, 255, 30), max(3.0, rad * 0.1)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, rad, rad)
            a0 = int((now * 300) % 360)
            p.setPen(QPen(acc, max(3.0, rad * 0.1), cap=Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(c.x() - rad, c.y() - rad, 2 * rad, 2 * rad), -a0 * 16, 100 * 16)
            el = int(now - self.t0)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(R.font(26, True))
            p.drawText(QRectF(c.x() - rad, c.y() - rad, 2 * rad, 2 * rad), int(Qt.AlignmentFlag.AlignCenter), "%d:%02d" % (el // 60, el % 60))
            p.setFont(R.font(20, True))
            p.drawText(QRectF(0, c.y() + rad * 1.35, w, S(36)), int(Qt.AlignmentFlag.AlignCenter), tr("Finding an opponent…"))
            p.setFont(R.font(13, True))
            p.setPen(QColor(230, 210, 150))
            p.drawText(QRectF(0, c.y() + rad * 1.35 + S(40), w, S(24)), int(Qt.AlignmentFlag.AlignCenter), "🏆 " + str(self.trophies))
            tip = TIPS[int(self.t0 * 7 + (now - self.t0) / 5.0) % len(TIPS)]          # 15.0: a tip while you wait
            p.setFont(R.font(11))
            p.setPen(QColor(255, 226, 150))
            p.drawText(QRectF(w * 0.15, c.y() + rad * 1.35 + S(78), w * 0.7, S(44)),
                       int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), "💡 " + tr(tip))
            return
        if self.vs is None:
            return
        cfg, king, king_bot = self.vs
        k = min(1.0, (now - self.t_vs) / 0.45)
        ease = 1 - (1 - k) ** 3
        names, tro = cfg.get("names", ("", "")), cfg.get("trophies", (None, None))
        for side in (0, 1):
            col = QColor("#3D8BFF") if side == 0 else QColor("#FF4A5C")
            cx = w * (0.27 if side == 0 else 0.73) + (1 - ease) * (-w * 0.5 if side == 0 else w * 0.5)
            box = QRectF(cx - w * 0.19, h * 0.28, w * 0.38, h * 0.34)
            g = QLinearGradient(box.topLeft(), box.bottomLeft())
            g.setColorAt(0, QColor(col.red(), col.green(), col.blue(), 150))
            g.setColorAt(1, QColor(20, 16, 30, 230))
            p.setPen(QPen(col, 2))
            p.setBrush(g)
            p.drawRoundedRect(box, S(18), S(18))
            p.setPen(QColor("#FFFFFF"))
            p.setFont(R.font(22, True))
            p.drawText(QRectF(box.left(), box.top() + box.height() * 0.12, box.width(), box.height() * 0.25),
                       int(Qt.AlignmentFlag.AlignCenter), str(names[side]))
            p.setFont(R.font(16, True))
            p.setPen(QColor("#FFD34D"))
            t = tro[side]
            p.drawText(QRectF(box.left(), box.top() + box.height() * 0.42, box.width(), box.height() * 0.2),
                       int(Qt.AlignmentFlag.AlignCenter), ("🏆 %d" % t) if t is not None else "")
            p.setFont(R.font(12))
            p.setPen(QColor(225, 220, 240))
            p.drawText(QRectF(box.left(), box.top() + box.height() * 0.66, box.width(), box.height() * 0.2),
                       int(Qt.AlignmentFlag.AlignCenter), tr("King level {k}", k=king if side == 0 else king_bot))
        p.setOpacity(ease)
        p.setFont(R.font(44, True))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(0, h * 0.37, w, h * 0.12), int(Qt.AlignmentFlag.AlignCenter), tr("VS"))
        a = ARENAS[self.arena - 1]
        p.setFont(R.font(15, True))
        p.setPen(acc)
        p.drawText(QRectF(0, h * 0.68, w, S(30)), int(Qt.AlignmentFlag.AlignCenter),
                   tr("Arena {n}: {name}", n=self.arena, name=a["fr" if fr() else "en"]))
        left = max(0, 3.6 - (now - self.t_vs))
        p.setFont(R.font(12))
        p.setPen(QColor(220, 215, 235))
        p.drawText(QRectF(0, h * 0.68 + S(34), w, S(24)), int(Qt.AlignmentFlag.AlignCenter), str(int(left) + 1))

class ResultOverlay(QWidget):
    def __init__(self, parent, results: QWidget, link) -> None:
        super().__init__(parent)
        self.link = link
        lay = R.vbox(self, 12, (0, 0, 0, 0))
        lay.addStretch(1)
        row = R.hbox(spacing=0)
        row.addStretch(1)
        card = QWidget()
        cl = R.vbox(card, 12, (S(24), S(20), S(24), S(20)))
        cl.addWidget(results)
        btns = R.hbox(spacing=8)
        back = R.Button(tr("Back to Ruben Royale"), "primary", 42)
        back.clicked.connect(link.close)
        btns.addWidget(back, 1)
        if link.can_again():
            again = R.Button(tr("Battle again"), "ghost", 42)
            again.clicked.connect(link.again)
            btns.addWidget(again, 1)
        if link.replay_ok():
            rp = R.Button(tr("Watch the replay"), "ghost", 42)
            rp.clicked.connect(link.watch_replay)
            btns.addWidget(rp, 1)
        cl.addLayout(btns)
        self.card = card
        row.addWidget(card)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(1)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 130))
        r = QRectF(self.card.geometry()).adjusted(-2, -2, 2, 2)
        p.setPen(QPen(QColor(255, 211, 77, 110), 1))
        p.setBrush(QColor(14, 12, 22, 246))
        p.drawRoundedRect(r, S(20), S(20))


class Battle(QObject):
    """One battle, from asking the server to the result card."""
    cur = None

    # -- ways in
    @classmethod
    def busy(cls, ctx) -> bool:
        b = cls.cur
        return b is not None and b.alive

    def leave_text(self) -> str:
        """What leaving costs, said plainly before you confirm."""
        try:
            info = self.info or {}
            if self.kind == "placement":
                return tr("Leave the battle? It counts as a placement loss, and your starting trophies will be lower.")
            if self.kind == "ranked":
                me, opp = int(info.get("trophies") or 0), int(info.get("bot_t") or 0)
            elif self.kind == "pvp":
                side = int(info.get("side") or 0)
                t = (int(info.get("t1") or 0), int(info.get("t2") or 0))
                me, opp = t[side], t[1 - side]
            else:
                return tr("Leave the battle? Nothing is lost in this mode.")
            loss = -econ.trophy_change(me, opp, 0.0, 0)
            if loss <= 0:
                return tr("Leave the battle? It counts as a loss (no trophies lost under 100).")
            return tr("Leave the battle? It counts as a loss: you will lose {n} trophies.", n=loss)
        except Exception:  # noqa: BLE001
            return tr("Leave the battle? It counts as a loss.")

    @classmethod
    def need_tut(cls, ctx) -> bool:
        """Every battle waits for the tutorial, once."""
        if tut_ok(ctx):
            return False
        ctx.toast(tr("Play the tutorial first: battles open as soon as it is done"), "warn")
        cls.tutorial(ctx)
        return True

    @classmethod
    def ranked(cls, ctx) -> None:
        if cls.busy(ctx):
            return cls.cur.focus()
        if cls.need_tut(ctx):
            return
        st = state(ctx)
        if not PVP_ON or testmode.active(ctx) or getattr(ctx, "rr_test", None) is not None or auto_mode(ctx) in ("legit", "god"):
            return cls(ctx, "ranked").search()               # test mode has no other players: straight to a bot
        q = getattr(ctx, "rr_queue", None)
        if q is not None and q.alive:
            return
        ctx.rr_queue = net.Queue(ctx, int(st.get("deck_sel") or 0), "", on_match=lambda info: cls(ctx, "pvp").start_pvp(info),
                                 on_bot=lambda: cls(ctx, "ranked").start_bot(), trophies=int(st.get("trophies") or 0))
        hub.refresh(ctx)

    @classmethod
    def friendly(cls, ctx, name: str) -> None:
        if cls.busy(ctx) or cls.need_tut(ctx):
            return
        st = state(ctx)
        ctx.rr_queue = net.Queue(ctx, int(st.get("deck_sel") or 0), name, on_match=lambda info: cls(ctx, "friendly").start_pvp(info),
                                 on_bot=None, trophies=int(st.get("trophies") or 0))
        ctx.rr_tab = "battle"
        hub.refresh(ctx)

    @classmethod
    def practice(cls, ctx, bt: int) -> None:
        if cls.busy(ctx) or cls.need_tut(ctx):
            return
        b = cls(ctx, "practice")
        b.bt_want = bt
        b.start_bot()

    @classmethod
    def tutorial(cls, ctx) -> None:
        if cls.busy(ctx):
            return
        from .tutorial import Tutorial
        cls(ctx, "tutorial").start_local(Tutorial())

    @classmethod
    def drill(cls, ctx, key: str) -> None:
        if cls.busy(ctx) or cls.need_tut(ctx):
            return
        from .tutorial import Drill
        cls(ctx, "drill").start_local(Drill(key))

    @classmethod
    def replay(cls, ctx, mid: str, won=None) -> None:
        if cls.busy(ctx):
            return
        b = cls(ctx, "replay")
        b.expect = won
        ctx.econ.call("rb_rr_replay", {"mid": mid}, b._got_replay)

    @classmethod
    def watch(cls, ctx, mid: str) -> None:
        if cls.busy(ctx):
            return
        b = cls(ctx, "spectate")
        ctx.econ.call("rb_rr_watch", {"mid": mid}, b._got_replay)

    # -- the battle itself
    def __init__(self, ctx, kind: str) -> None:
        super().__init__()
        self.ctx, self.kind = ctx, kind
        Battle.cur = self
        self.alive = True
        self.win = None
        self.view = None
        self.mid = None
        self.info = None
        self.bot_info = None
        self.result = None
        self.sent = False
        self.bt_want = None
        self.netlink = None
        self.ranked = kind in ("ranked", "pvp")
        self.closed = False
        self._push = QTimer(self)
        self._push.setInterval(10000)
        self._push.timeout.connect(self._live_push)
        self._spec = None
        self.intro = None

    # what KartStage asks of its link
    def racing(self) -> bool:
        return self.view is not None and not self.view.m.over and self.kind not in ("replay", "spectate")

    def window_closed(self, _stage) -> None:
        self.win = None
        self.alive = False
        if Battle.cur is self:
            Battle.cur = None
        load(self.ctx)

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self._push.stop()
        if self.intro is not None:
            self.intro.stop()
        if self.mid and self.view is None and not self.sent and self.kind in ("ranked", "placement", "practice"):
            # left on the VS screen: the server voids a battle left in its first seconds
            self.sent = True
            self.ctx.econ.call("rb_rr_leave", {"mid": self.mid}, lambda ok, d: load(self.ctx))
        if self._spec is not None:
            self._spec.stop()
        if self.netlink is not None:
            self.netlink.close()
        if self.view is not None:
            self.view.stop()
        if self.win is not None:
            self.win.close_stage()
        else:
            self.window_closed(None)

    def leave(self) -> None:
        if self.view is not None and not self.view.m.over:
            if self.netlink is not None:
                self.netlink.leaving()
            self.view.m.forfeit(self.view.me)
            if self.mid and self.kind in ("ranked", "pvp", "placement"):
                self.ctx.econ.call("rb_rr_leave", {"mid": self.mid}, lambda ok, d: load(self.ctx))
                self.sent = True
            if self.kind in ("ranked", "placement", "practice", "pvp", "friendly", "tutorial", "drill"):
                return self.close()
        self.close()

    def focus(self) -> None:
        if self.win is not None:
            self.win.focus()

    def can_again(self) -> bool:
        return self.kind in ("ranked", "practice", "placement", "drill")

    def again(self) -> None:
        kind, bt = self.kind, self.bt_want
        ctx = self.ctx
        self.close()

        def go() -> None:
            if kind == "practice":
                Battle.practice(ctx, bt)
            elif kind == "drill":
                Battle.drill(ctx, self.drill_key)
            else:
                Battle.ranked(ctx)
        QTimer.singleShot(900, go)

    def replay_ok(self) -> bool:
        return self.view is not None and self.kind not in ("replay", "spectate", "tutorial", "drill")

    def watch_replay(self) -> None:
        cfg = dict(self.view.cfg)
        log = list(self.view.m.log)
        ctx = self.ctx
        self.close()

        def go() -> None:
            b = Battle(ctx, "replay")
            b._open_view(dict(cfg, mode="replay", log=log, bot=None, net=None, script=None))
        QTimer.singleShot(900, go)

    def _open_stage(self) -> None:
        if self.win is None:
            cls = make_stage_class()
            self.win = cls(self)
            self.win.open()

    def _open_view(self, cfg: dict) -> None:
        self._open_stage()
        cfg.setdefault("colourblind", bool(self.ctx.cfg.get("rr_cb", False)))
        cfg.setdefault("dmg_numbers", bool(self.ctx.cfg.get("rr_dmg", True)))
        cfg.setdefault("shake", bool(self.ctx.cfg.get("rr_shake", True)))
        cfg.setdefault("emotes", econ.emotes_unlocked(int(state(self.ctx).get("best") or 0)))
        cfg.setdefault("loadout", emotes.loadout(self.ctx.cfg, int(state(self.ctx).get("best") or 0)))      # 15.4
        cfg["test"] = testmode.active(self.ctx)
        st = state(self.ctx)
        played = int(st.get("wins") or 0) + int(st.get("losses") or 0) + int(st.get("draws") or 0)
        cfg["coach"] = self.kind in ("ranked", "placement", "practice") and self.ctx.cfg.get("rr_coach", True) is not False \
            and (played < 3 or self.kind == "practice")
        n_guided = int(self.ctx.cfg.get("rr_guide_n", 0) or 0)
        if self.kind in ("ranked", "placement", "practice", "pvp", "friendly") and n_guided < 3:
            cfg["guide_pulse"] = True                          # the ? pulses in your first battles
            self.ctx.cfg["rr_guide_n"] = n_guided + 1
        if self.kind == "tutorial" and auto_mode(self.ctx) != "off":
            cfg["tut_auto"] = True                           # 15.2.7: the admin autoplay plays the lesson itself
        if autoplay_ok(self.ctx, self.kind) and cfg.get("mode") not in ("replay", "spectate") and cfg.get("decks"):
            me = int(cfg.get("me", 0) or 0)                    # 14.0.2: admin autoplay: the best bot plays your cards
            mode = auto_mode(self.ctx)
            opp = float((self.bot_info or {}).get("skill", 0.7))
            if mode == "legit":                                 # even with its opponent, a little better, and human
                sk = max(0.05, min(1.0, opp + 0.05 + random.gauss(0.0, 0.07)))
            else:
                sk = 1.0
            cfg["auto"] = B.Bot(me, sk, list(cfg["decks"][me]), int(cfg.get("seed", 0)) + 977, "beatdown",
                                nerves=0.5 if mode != "legit" else 0.8)
            cfg["coach"] = False
            if self.kind == "ranked" and cfg.get("mode") == "bot" and cfg.get("net") is None and not testmode.active(self.ctx):
                cfg["auto_speed"] = lambda: auto_speed(self.ctx)        # 15.3.2: admin only, against a bot only
        v = view.RoyaleView(cfg)
        v.finished.connect(self._finished)
        v.quit_req.connect(self.win.ask_leave)
        self.view = v
        self.win.set_view(v)
        names = cfg.get("names", ("", ""))
        what = {"ranked": tr("Ranked"), "placement": tr("Placement"), "practice": tr("Practice"), "pvp": tr("Ranked"),
                "friendly": tr("Friendly"), "tutorial": tr("Tutorial"), "drill": tr("Training camp"), "replay": tr("Replay"),
                "spectate": tr("Watching live")}.get(cfg.get("mode") if cfg.get("mode") != "bot" else self.kind, "")
        self.win.title.set_text(tr("Ruben Royale") + "  ·  " + what + "  ·  " + str(names[0]) + " " + tr("vs") + " " + str(names[1]))

    # -- the queue screen, then the pre-match screen
    def search(self) -> None:
        """Ranked: a short search (longer the higher you are), the opponent appears on a VS screen, then the battle."""
        st = state(self.ctx)
        self._open_stage()
        t = int(st.get("trophies") or 0)
        placed = int(st.get("placed") or 0) >= 3
        rnd = random.Random()
        secs = (2.5 + 8.5 * min(1.0, t / 5000.0) + rnd.uniform(0.0, 2.5)) if placed else rnd.uniform(2.5, 4.0)
        self.intro = MatchIntro(self, secs, st)
        self.win.set_view(self.intro)
        self.intro.found.connect(self.start_bot)

    # -- against a bot
    def start_bot(self) -> None:
        st = state(self.ctx)
        self._open_stage()
        args = {"kind": "practice" if self.kind == "practice" else "ranked", "deck": int(st.get("deck_sel") or 0),
                "bt_want": self.bt_want}
        self.ctx.econ.call("rb_rr_start", args, self._started, once=True)

    def _started(self, ok: bool, d) -> None:
        if self.closed:
            return
        if not ok or not isinstance(d, dict):
            self.ctx.toast(tr(str(d)), "warn")
            return self.close()
        self.info = d
        self.mid = d.get("id")
        self.kind = d.get("kind", self.kind)
        self.ranked = self.kind in ("ranked", "placement")
        bt = int(d.get("bot_t") or 0)
        cap = int(d.get("cap") or 3)
        arena = max(1, min(10, bt // 500 + 1)) if self.kind == "placement" else int(d.get("arena") or 1)
        pool = cards_unlocked(arena) if self.kind != "placement" else cards_unlocked(max(2, arena))
        mem = [(m.get("arch"), tuple(m.get("deck") or ()), m.get("op")) for m in (d.get("bot_mem") or []) if isinstance(m, dict)]
        seed = int(d.get("seed") or 1)
        pick = B.pick_bot(bt, pool, mem, seed=seed)
        if autoplay_ok(self.ctx, self.kind) and auto_mode(self.ctx) == "god" and self.kind in ("ranked", "practice"):
            pick["skill"] = min(float(pick["skill"]), 0.12)     # the god bot never meets a real fight
        self.bot_info = pick
        my_deck = list(d.get("deck") or [])
        lv_me = {c: min(cap, int((d.get("levels") or {}).get(c, 1))) for c in my_deck}
        rnd = random.Random(seed ^ 0x5EED)
        king = int(d.get("king") or 1)
        # 15.2.2: every bot has levels of its own (its skill, its deck, its arena), never a copy of yours
        lv_bot, king_bot = B.bot_levels(pick["deck"], bt, pick["skill"], cap, rnd)
        if self.kind == "placement":
            lv_bot = {c: 9 for c in pick["deck"]}
            king_bot = king
        bot = B.Bot(1, pick["skill"], pick["deck"], pick["seed"], pick["arch"], name=pick["name"])
        self.bot = bot
        me_name = str(state(self.ctx).get("name") or tr("You"))
        cfg = dict(mode="bot", seed=seed, decks=[my_deck, pick["deck"]], levels=[lv_me, lv_bot], king_lvls=(king, king_bot), cap=cap,
                   me=0, arena=arena, names=(me_name, pick["name"]), trophies=(int(d.get("trophies") or 0), bt), bot=bot,
                   hint=self._hint())
        self.bot_lv = lv_bot
        self.bot_king = int(king_bot)
        intro = getattr(self, "intro", None)
        if intro is not None:
            intro.show_vs(cfg, king, king_bot, lambda: self._intro_done(cfg))
        else:
            self._open_view(cfg)

    def _intro_done(self, cfg: dict) -> None:
        if self.closed:
            return
        intro = getattr(self, "intro", None)
        if intro is not None:
            intro.stop()
            intro.setParent(None)
            intro.deleteLater()
            self.intro = None
        self._open_view(cfg)
        if self.kind in ("ranked", "placement"):
            self._push.start()
            QTimer.singleShot(1500, self._live_push)

    def _hint(self) -> str:
        tips = ["Defend on your side first: your towers help your troops.",
                "Let a tank walk in front and put your ranged cards behind it.",
                "Swarms of small troops melt big single-target hitters, and splash melts swarms.",
                "Building-hunters ignore troops: a building in the middle pulls them in front of both your towers.",
                "Watch the 'Their deck so far' panel: a card dimmed there can't come back for a while.",
                "Save a spell for the moment they bunch up.",
                "In the last minute Rubium comes twice as fast: that is the time for a big push."]
        return tr(random.choice(tips))

    def _live_push(self) -> None:
        if self.view is None or self.mid is None or self.view.m.over:
            return
        bt = None
        if self.bot_info is not None:
            bt = {"name": self.bot_info["name"], "deck": self.bot_info["deck"], "lv": dict(getattr(self, "bot_lv", {}), _king=int(getattr(self, "bot_king", 1))),
                  "arch": self.bot_info["arch"]}
        self.ctx.econ.call("rb_rr_live_push", {"mid": self.mid, "lg": json.dumps(self.view.m.log), "tk": self.view.m.tick,
                                               "bt": bt}, lambda ok, d: None)

    def _finished(self, res: dict) -> None:
        self.result = res
        self._push.stop()
        if self.kind in ("tutorial", "drill"):
            return self._local_done(res)
        if self.kind in ("replay", "spectate"):
            exp = getattr(self, "expect", None)
            if self.kind == "replay" and exp is not None and (res.get("winner") == 0) != bool(exp) and res.get("winner") != 2:
                self.ctx.toast(tr("This old replay does not match the real result: the recorded result is {r}.",
                                  r=tr("Victory") if exp else tr("Defeat")), "warn")
            return
        if self.kind in ("pvp", "friendly"):
            return self.netlink.report(res, self._pvp_reported)
        if self.sent or self.mid is None:
            return self._show({"delta": 0, "kind": self.kind})
        self.sent = True
        me = res
        spells = sum(1 for c in me["cards"] if CARDS[c]["kind"] == "spell")
        surge = self.view.m.teams[0].surge_used
        payload = {"winner": me["winner"], "c_me": me["crowns"][0], "c_op": me["crowns"][1], "ticks": me["ticks"],
                   "played": me["played"], "log": json.dumps(me["log"]), "hash": me["hash"], "spells": spells, "surge": surge,
                   "kills": me["kills"], "lost": me["lost"], "cards": me["cards"], "reason": me["reason"],
                   "botinfo": {"name": self.bot_info["name"], "deck": self.bot_info["deck"], "lv": getattr(self, "bot_lv", {}),
                               "arch": self.bot_info["arch"]} if self.bot_info else None,
                   "bot": {"arch": self.bot_info["arch"], "deck": sorted(self.bot_info["deck"]),
                           "op": (self.bot.plays[0][1] if self.bot.plays else "")} if self.bot_info else None}
        if str(self.mid or "").startswith("test-") and not testmode.active(self.ctx):
            return                                          # a test battle outlived test mode: never sent anywhere
        self.ctx.econ.call("rb_rr_finish", {"mid": self.mid, "res": payload}, self._finished_server, once=True)

    def _finished_server(self, ok: bool, d) -> None:
        if not ok:
            self.ctx.toast(tr(str(d)), "warn")
            d = {"delta": None}
        self._show(d or {})
        load(self.ctx)

    def _show(self, d: dict) -> None:
        if self.win is None:
            return
        self.win.show_results(ResultCard(self, d, S(560)))

    # -- against a person (lockstep over the fast online lane)
    def start_pvp(self, info: dict) -> None:
        self.info = info
        self.mid = info.get("match")
        self.kind = info.get("kind", self.kind)
        self.ranked = self.kind == "pvp"
        side = int(info.get("side") or 0)
        self.netlink = net.Lockstep(self.ctx, self.mid, side)
        self.netlink.failed.connect(self._pvp_failed)
        names = (str(info.get("n1")), str(info.get("n2")))
        cfg = dict(mode="pvp", seed=int(info["seed"]), decks=[info["deck1"], info["deck2"]],
                   levels=[{c: min(int(info["cap"]), int(v)) for c, v in (info.get("lv1") or {}).items()},
                           {c: min(int(info["cap"]), int(v)) for c, v in (info.get("lv2") or {}).items()}],
                   king_lvls=(int(info.get("king1") or 1), int(info.get("king2") or 1)), cap=int(info["cap"]), me=side,
                   arena=int(info.get("arena") or 1), names=names, trophies=(info.get("t1"), info.get("t2")), net=self.netlink,
                   arenas=(arena_of(int(info.get("t1") or 0)), arena_of(int(info.get("t2") or 0))))   # 15.2.8: each side its own arena
        self._open_view(cfg)
        self.view.countdown = 4.0
        self._push.start()

    def _pvp_failed(self, why: str) -> None:
        if self.view is not None and not self.view.m.over:
            if why == "gone":
                self.view.set_banner(tr("Your opponent left"), tr("You win"), "#7CF29A", 3)
                self.view.m.forfeit(1 - self.view.me)
            elif why == "desync":
                self.view.set_banner(tr("The two games stopped matching"), tr("No trophies move"), "#F5C04A", 3)
                self.view.m.over = True
                self.view.m.winner = 2
                self.view.m.end_reason = "desync"
            elif why == "nolink":
                self.view.set_banner(tr("Couldn't connect to your opponent"), tr("No trophies move"), "#F5C04A", 3)
                self.view.m.over = True
                self.view.m.winner = 2
                self.view.m.end_reason = "nolink"

    def _pvp_reported(self, ok: bool, d) -> None:
        if not ok:
            self.ctx.toast(tr(str(d)), "warn")
        self._show(d if isinstance(d, dict) else {})
        load(self.ctx)

    # -- local only (tutorial, drills)
    def start_local(self, script) -> None:
        self.script = script
        self.drill_key = getattr(script, "key", "")
        cfg = script.config(state(self.ctx))
        cfg["script"] = script
        self._open_view(cfg)

    def _local_done(self, res: dict) -> None:
        ok = self.script.passed(self.view)
        d = {"delta": None, "kind": self.kind, "local_ok": ok, "local_text": self.script.verdict(self.view)}
        if self.kind == "tutorial" and ok:
            tut_mark(self.ctx)
        if self.kind == "tutorial" and ok and not state(self.ctx).get("tut"):
            def got(ok2, dd):
                if ok2:
                    hub.apply_state(self.ctx, dd)
                    show_reward(self.ctx, (dd or {}).get("got") or {}, tr("Tutorial reward"))
            self.ctx.econ.call("rb_rr_bonus", {"which": "tutorial"}, got)
        self._show(d)

    # -- replays and watching
    def _got_replay(self, ok: bool, d) -> None:
        if not ok or not isinstance(d, dict):
            self.ctx.toast(tr(str(d)) if not ok else tr("That replay doesn't exist"), "warn")
            self.alive = False
            Battle.cur = None
            return
        try:
            log = [tuple(x) for x in json.loads(d.get("log") or "[]")]
        except ValueError:
            log = []
        lv1 = d.get("lv1") or {}
        lv2 = dict(d.get("lv2") or {})
        k2 = lv2.pop("_king", None)                      # 15.2.2: the opponent's king level, kept with its card levels
        deck2 = d.get("deck2") or []
        if not deck2:
            self.ctx.toast(tr("This battle can't be shown yet: try again in a few seconds"), "warn")
            self.alive = False
            Battle.cur = None
            return
        cfg = dict(mode=self.kind, seed=int(d["seed"]), decks=[d["deck1"], deck2], levels=[lv1, lv2],
                   king_lvls=(int(d.get("king1") or 1), int(k2 or d.get("king2") or 1)), cap=int(d.get("cap") or 12), me=0,
                   arena=int(d.get("arena") or 1), names=(str(d.get("n1")), str(d.get("n2"))),
                   trophies=(d.get("t1"), d.get("t2")), log=log)
        self._open_view(cfg)
        if self.kind == "spectate":
            self._spec = net.Spectator(self.ctx, d["id"], self.view)


class ResultCard(QWidget):
    """The end of a battle: who won, what moved, what came out, and why (the battle log)."""

    def __init__(self, battle: Battle, d: dict, width: int) -> None:
        super().__init__()
        res = battle.result or {}
        v = battle.view
        lay = R.vbox(self, 8)
        me = v.me if v is not None else 0
        w = res.get("winner", -1)
        won = w == me
        if battle.kind in ("tutorial", "drill"):
            ok = d.get("local_ok")
            if battle.kind == "tutorial":
                title, col = (tr("Tutorial complete!"), "#FFD34D") if ok else (tr("Tutorial not finished"), "#C9C4D6")
            else:
                title, col = (tr("Drill passed!"), "#FFD34D") if ok else (tr("Drill not passed yet"), "#C9C4D6")
            lay.addWidget(R.Label(title, 22, col, bold=True, align=Qt.AlignmentFlag.AlignCenter))
            lay.addWidget(R.Label(d.get("local_text") or "", 11, R.TEXT, wrap_w=width, align=Qt.AlignmentFlag.AlignCenter))
            return
        title = tr("Victory!") if won else (tr("Draw") if w == 2 else tr("Defeat"))
        lay.addWidget(R.Label(title, 26, "#FFD34D" if won else ("#C9C4D6" if w == 2 else "#FF6B78"), bold=True,
                              align=Qt.AlignmentFlag.AlignCenter))
        cr = res.get("crowns", (0, 0))
        lay.addWidget(R.Label("👑 " + str(cr[0]) + "  —  " + str(cr[1]) + " 👑", 18, "#FFFFFF", bold=True,
                              align=Qt.AlignmentFlag.AlignCenter))
        delta = d.get("delta")
        kind = d.get("kind") or battle.kind
        if d.get("void"):
            lay.addWidget(R.Label(tr("The two players' games disagreed: nothing moved."), 11, "#F5C04A", align=Qt.AlignmentFlag.AlignCenter))
        elif kind == "placement":
            placed = int(d.get("placed") or 0)
            if placed >= 3:
                lay.addWidget(R.Label(tr("Placed! You start at {t} trophies.", t=d.get("trophies")), 15, "#7CF29A", bold=True,
                                      align=Qt.AlignmentFlag.AlignCenter))
            else:
                lay.addWidget(R.Label(tr("Placement {n}/3 done", n=placed), 13, "#FFFFFF", bold=True, align=Qt.AlignmentFlag.AlignCenter))
        elif delta is not None and kind in ("ranked", "pvp"):
            opp = d.get("opp")
            st_t = int(d.get("trophies") or 0) - int(delta)
            gap = (int(opp) - st_t) if opp is not None else 0
            col = "#7CF29A" if delta >= 0 else "#FF6B78"
            lay.addWidget(R.Label(("+" if delta >= 0 else "") + str(delta) + " 🏆   →  " + str(d.get("trophies")), 18, col, bold=True,
                                  align=Qt.AlignmentFlag.AlignCenter))
            if int(d.get("bonus") or 0) > 0:                 # 15.4: win streak
                lay.addWidget(R.Label("🔥 " + tr("Win streak x{n}: +{b} bonus trophies", n=int(d.get("streak") or 0), b=int(d["bonus"])),
                                      12, "#FFB347", bold=True, align=Qt.AlignmentFlag.AlignCenter))
            na = int(d.get("arena") or 1)
            if na > max(1, st_t // 500 + 1):
                lay.addWidget(R.Label(tr("Welcome to Arena {n}: {name}!", n=na, name=econ.arena_name(na, fr())), 15,
                                      ARENAS[na - 1]["accent"], bold=True, align=Qt.AlignmentFlag.AlignCenter))
                lay.addWidget(ArenaCard(battle.ctx, na, width))
                R.sfx.play("levelup")
        ch = d.get("chest")
        if isinstance(ch, dict) and ch.get("kind"):
            lay.addWidget(R.Label("+ " + econ.CHESTS[ch["kind"]][1 if fr() else 0], 13, econ.CHEST_COL.get(ch["kind"], "#FFFFFF"), bold=True,
                                  align=Qt.AlignmentFlag.AlignCenter, wrap_w=width))
        elif won and kind in ("ranked", "pvp", "placement"):
            lay.addWidget(R.Label(tr("Chest slots full"), 11, "#F5C04A",
                                  align=Qt.AlignmentFlag.AlignCenter, wrap_w=width))
        if v is not None:
            op = v.m.teams[1 - me]
            seen = []
            for _t, c in op.cards_played:
                if c not in seen:
                    seen.append(c)
            if seen:
                lay.addWidget(CardStrip(seen[:8], width, per_row=8, small=True))
