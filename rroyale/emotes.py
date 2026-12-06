"""15.4: the emote library. The NUMBER of an emote never changes (battles and replays store it); new ones are added at
the end. tone: chill / cool / toxic. gate: best trophies needed (0 = free)."""
LIB = [
    # 0-11: the originals (8-11 unlock with best trophies)
    ("👑", "Good game!", "chill", 0), ("👏", "GG!", "chill", 0), ("😅", "Oops!", "chill", 0), ("😮", "Wow!", "chill", 0),
    ("🙏", "Thanks!", "chill", 0), ("👋", "Hello!", "chill", 0), ("🤔", "Hmm…", "chill", 0), ("😏", "Nice try!", "toxic", 0),
    ("💪", "Here comes the Giant!", "cool", 1000), ("🏰", "Not my towers!", "cool", 2000),
    ("✨", "Crown me!", "cool", 3000), ("😰", "That was close!", "chill", 4000),
    # 12+: new
    ("🍀", "Good luck!", "chill", 0), ("🤝", "Well played!", "chill", 0), ("☕", "Take your time.", "chill", 0),
    ("🙇", "Sorry!", "chill", 0), ("💙", "Thanks for the game!", "chill", 0), ("😱", "Nooo!", "chill", 0),
    ("😂", "LOL", "chill", 0), ("🙈", "Oh no…", "chill", 0),
    ("🔥", "Let's gooo!", "cool", 0), ("😎", "Too easy.", "cool", 0), ("🧠", "Calculated.", "cool", 0),
    ("📐", "I planned that.", "cool", 0), ("🧊", "Smooth.", "cool", 0), ("🎯", "Clutch!", "cool", 0),
    ("🧩", "Big brain.", "cool", 0), ("🚀", "To the top!", "cool", 0),
    ("🥱", "Is that all?", "toxic", 0), ("💢", "Try harder!", "toxic", 0), ("🗑️", "Uninstall.", "toxic", 0),
    ("😭", "Cry about it.", "toxic", 0), ("🐌", "Too slow!", "toxic", 0), ("🏆", "Free trophies!", "toxic", 0),
    ("📉", "Skill issue.", "toxic", 0), ("🪑", "Sit down.", "toxic", 0), ("👵", "My grandma plays better.", "toxic", 0),
    ("🚪", "Bye bye!", "toxic", 0),
]
N = len(LIB)
ICON = [e[0] for e in LIB]
TEXT = [e[1] for e in LIB]
TONE = [e[2] for e in LIB]
DEFAULT = [0, 1, 2, 3, 4, 5, 6, 7]
SLOTS = 8
TONES = ("chill", "cool", "toxic")
FREE = [i for i, e in enumerate(LIB) if e[3] == 0]


def unlocked(i: int, best: int) -> bool:
    return 0 <= i < N and best >= LIB[i][3]


def loadout(cfg: dict, best: int) -> list:
    """The 8 emotes the player chose (only ones they have unlocked); the rest of the slots fall back to the defaults."""
    raw = cfg.get("rr_emotes")
    out = []
    if isinstance(raw, list):
        for v in raw:
            try:
                v = int(v)
            except (TypeError, ValueError):
                continue
            if unlocked(v, best) and v not in out:
                out.append(v)
    for d in DEFAULT:
        if len(out) >= SLOTS:
            break
        if d not in out and unlocked(d, best):
            out.append(d)
    return out[:SLOTS]


def by_tone(tone: str, free_only: bool = True) -> list:
    return [i for i, e in enumerate(LIB) if e[2] == tone and (e[3] == 0 or not free_only)]
