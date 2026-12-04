"""Headless: bots think as long as they need in one tick (no frame budget)."""
from rroyale import bots as B
_orig = B.Bot.__init__
def _init(self, *a, **k):
    _orig(self, *a, **k)
    self.budget = 0
B.Bot.__init__ = _init
