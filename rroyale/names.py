"""15.2.9: Ruben Royale bot names: a first name and a second name, mixed at random every battle. A bot's name is
always shown with an AI tag (see is_bot_name)."""
from __future__ import annotations

import random
from collections import deque

FIRST = (
    "Adolphe", "Alcide", "Alphonse", "Amédée", "Anatole", "Archibald", "Aristide", "Armand", "Barnabé", "Barthélemy",
    "Basile", "Baudouin", "Bernard", "Bertrand", "Bob", "Bogart", "Boris", "Célestin", "Clotaire", "Clovis",
    "Cunégonde", "Dagobert", "Désiré", "Didi", "Dieudonné", "Edmond", "Églantine", "Eugène", "Eustache", "Fernand",
    "Firmin", "Fulbert", "Gaston", "Gédéon", "Gontran", "Gustave", "Hector", "Hippolyte", "Honoré", "Hubert",
    "Ignace", "Jean-Bob", "Jean-Kévin", "Léopold", "Marcel", "Nestor", "Octave", "Pacôme", "Philibert", "Théodule",
    "Alfie", "Barnaby", "Bart", "Biff", "Billy-Bob", "Boomer", "Bubba", "Bucky", "Buford", "Buster",
    "Cheddar", "Chico", "Chip", "Cletus", "Coco", "Cosmo", "Dingle", "Dipper", "Django", "Elmer",
    "Elvis", "Ernest", "Félix", "Filou", "Gigi", "Gino", "Goober", "Gordo", "Gus", "Igor",
    "Kiki", "Loulou", "Norbert", "Waldo",
    "Ewenn", "Jules", "Ruben", "Jaouen", "Clément", "Spyro", "Titouan", "Eric", "Kelly",
)

SECOND = (
    "Abricot", "Ananas", "Babouche", "Baguette", "Balcon", "Banane", "Bidon", "Bifteck", "Biscuit", "Bocaux",
    "Boomerang", "Bouchon", "Boulon", "Brioche", "Brocoli", "Cacahuète", "Camembert", "Canard", "Carotte", "Chaussette",
    "Choufleur", "Citron", "Cornichon", "Crapaud", "Croissant", "Dindon", "Escargot", "Fiasco", "Fromage", "Galette",
    "Gaufre", "Girafe", "Gratin", "Jambon", "Ketchup", "Lapin", "Macaron", "Marmotte", "Moustache", "Navet",
    "Nougat", "Pantoufle", "Patate", "Pingouin", "Poireau", "Praline", "Radis", "Saucisse", "Tartine", "Zèbre",
    "Booger", "Boulette", "Bumble", "Butterpants", "Crumpet", "Doodle", "Flapdoodle", "Fondue", "Fudd", "Gobble",
    "Gump", "Hogwash", "Mayo", "McCheese", "McMuffin", "Muffintop", "Noodleman", "Pants", "Pickle", "Pigeon",
    "Pumpernickel", "Raclette", "Snickerdoodle", "Winkle",
    "Goulas", "Le-Faou", "Jannier", "Emmett",
)

_F, _S = frozenset(FIRST), frozenset(SECOND)
_recent: deque = deque(maxlen=30)          # never the same name again soon on this PC


def bot_name(rng: random.Random = None) -> str:
    """A fresh 'First Second' (both parts picked on their own, so every battle mixes them)."""
    rng = rng or random.Random()
    for _ in range(40):
        nm = rng.choice(FIRST) + " " + rng.choice(SECOND)
        if nm not in _recent:
            break
    _recent.append(nm)
    return nm


def is_bot_name(name) -> bool:
    """True for a bot's name: a name from these lists, or the old 'Bot 1234'."""
    s = str(name or "")
    if s.startswith("Bot ") and s[4:].isdigit():
        return True
    first, _, second = s.partition(" ")
    return first in _F and second in _S
