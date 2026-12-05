"""Ruben Royale: how everything looks. Qt painting only (QPainter), no game rules.

Every unit is drawn from a small description (its LOOK): a body shape, two colours, a hat, a weapon and an emblem,
so each card has its own silhouette and colours, readable at a small size. Sprites are drawn once per size and
screen scale into pixmaps (with a white copy for the hit flash) and only copied on each frame.
"""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
                         QRadialGradient)

from .cards import ARENAS, CARDS, RARITY_COLOUR

BLUE = QColor("#3D8BFF")
RED = QColor("#FF4A5C")
BLUE_CB = QColor("#3D8BFF")
ORANGE_CB = QColor("#FF9A1F")         # colour-blind safe enemy colour
_cb = {"on": False}


def set_colourblind(on: bool) -> None:
    _cb["on"] = bool(on)
    _SPR.clear()


def team_col(team_rel: int) -> QColor:
    """team_rel 0 = mine (blue), 1 = theirs (red, or orange for colour-blind players)."""
    if team_rel == 0:
        return BLUE
    return ORANGE_CB if _cb["on"] else RED


def C(h: str) -> QColor:
    return QColor(h)


def a_(c: QColor, a: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def mx(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t), round(a.alpha() + (b.alpha() - a.alpha()) * t))


# (shape, size, main, trim, hat, weapon, emblem)
LOOK = {
    "key_knight": ("knight", 1.0, "#8FA3B8", "#FFD34D", "helm", "key", ""),
    "coin_archers": ("slim", 0.85, "#E0518F", "#FFD34D", "hood", "bow", "coin"),
    "pocket_bomber": ("round", 0.85, "#5A6170", "#FF9A3D", "cap", "bomb", ""),
    "vault_giant": ("giant", 1.45, "#C9A36B", "#6E5B3C", "none", "fists", "vault"),
    "crystal_sharpshooter": ("slim", 0.95, "#3BB6C9", "#B8F4FF", "tricorn", "rifle", "crystal"),
    "gilded_brute": ("brute", 1.0, "#F0B92E", "#7A4C12", "horns", "blade", ""),
    "ribbon_imps": ("imp", 0.7, "#6FCF4F", "#FF4F8B", "none", "claws", "ribbon"),
    "spear_sprites": ("imp", 0.65, "#9BD84A", "#C98A42", "leaf", "spear", ""),
    "frost_moths": ("moth", 0.55, "#BFE9FF", "#6FB4E8", "none", "none", ""),
    "tin_soldiers": ("soldier", 0.6, "#B9C0C9", "#E04848", "shako", "sword", ""),
    "whirl_maiden": ("knight", 1.0, "#D96A3B", "#FFD34D", "braids", "chain", ""),
    "sled_courier": ("rider", 1.1, "#7E5536", "#3FA2FF", "cap", "parcel", ""),
    "frost_wisp": ("orb", 0.55, "#AEE8FF", "#FFFFFF", "none", "none", "snow"),
    "gift_gargoyles": ("gargoyle", 0.75, "#7D7F94", "#FF4F8B", "horns", "none", "ribbon"),
    "frost_drakeling": ("drake", 1.05, "#7FD4FF", "#E8FBFF", "none", "none", "snow"),
    "winter_yeti": ("yeti", 1.4, "#EEF4FA", "#7FB6DB", "none", "fists", "snow"),
    "burrow_banker": ("round", 0.95, "#35543A", "#FFD34D", "tophat", "pick", "coin"),
    "jackpot_princess": ("slim", 0.85, "#FF6FB5", "#FFD34D", "crown", "bow", "star"),
    "golden_golem": ("giant", 1.6, "#E9B93B", "#8C6318", "none", "fists", "coin"),
    "tinker_wizard": ("robe", 0.95, "#6F5BD8", "#FF9A3D", "pointy", "staff", "flame"),
    "pickpocket": ("slim", 0.85, "#3A3D57", "#B678FF", "mask", "dagger", ""),
    "ember_spirits": ("orb", 0.55, "#FF7A2E", "#FFE08A", "none", "none", "flame"),
    "arc_wagon": ("cart", 1.3, "#4C5566", "#6FE8FF", "none", "coil", "bolt"),
    "foundry_titan": ("giant", 1.4, "#555E6E", "#FF7A2E", "visor", "hammer", ""),
    "spark_drone": ("drone", 0.8, "#C9CED8", "#FFE34D", "none", "none", "bolt"),
    "storm_caller": ("robe", 0.95, "#2F4C8F", "#8FE3FF", "hood", "staff", "bolt"),
    "cloud_whale": ("whale", 1.75, "#DDE6F2", "#8FA9CF", "none", "none", ""),
    "storm_riders": ("rider", 0.95, "#4D5F86", "#8FE3FF", "helm", "lance", "bolt"),
    "battering_key": ("ram", 1.2, "#8C6A44", "#FFD34D", "none", "none", "key"),
    "gust_ranger": ("slim", 0.8, "#4F9A6E", "#E8FFF2", "feather", "bow", ""),
    "storm_trio": ("slim", 0.9, "#3E6E9C", "#E8F6FF", "tricorn", "rifle", "bolt"),
    "crystal_monarch": ("knight", 1.25, "#B57BFF", "#F0E1FF", "crown", "sword", "crystal"),
    "prism_wizard": ("robe", 0.95, "#8EC9FF", "#FFFFFF", "pointy", "staff", "crystal"),
    "crystal_lancer": ("rider", 1.1, "#7E5BD8", "#D8C8FF", "helm", "lance", "crystal"),
    "crystal_guards": ("soldier", 0.7, "#6D58B8", "#C9B8FF", "helm", "spear", "shield"),
    "geode_witch": ("robe", 0.95, "#3B2F5A", "#C08CFF", "pointy", "staff", "crystal"),
    "star_queen": ("slim", 1.0, "#2B3A78", "#FFE38A", "crown", "bow", "star"),
    "rune_roller": ("giant", 1.2, "#6C7A8C", "#7CF2D6", "none", "boulder", "rune"),
    "nova_wyrm": ("drake", 1.05, "#4A2F8F", "#FF8AE0", "horns", "none", "star"),
    "moon_colossus": ("giant", 1.45, "#9AA6C2", "#E8EEFF", "visor", "fists", "moon"),
    "starlight_medic": ("robe", 0.9, "#F4F2FF", "#7CE3A0", "halo", "staff", "star"),
    "core_warden": ("knight", 1.25, "#5A1F7A", "#FF4FD8", "crown", "staff", "core"),
    "vault_phantom": ("ghost", 1.0, "#2A2440", "#7CF2FF", "hood", "dagger", ""),
    "core_legion": ("soldier", 0.75, "#3E2A5E", "#FF4FD8", "helm", "spear", "shield"),
    "core_twins": ("brute", 0.95, "#5A2A7A", "#FF4FD8", "horns", "blade", "core"),
    # tokens
    "golem_shard": ("giant", 1.05, "#E9B93B", "#8C6318", "none", "fists", ""),
    "cloudlet": ("orb", 0.55, "#E8EEF8", "#9FB4D8", "none", "none", ""),
    "bat": ("moth", 0.5, "#4A3570", "#C08CFF", "none", "none", ""),
    "key_brawler": ("brute", 0.9, "#8C6A44", "#FFD34D", "cap", "key", ""),
    "star_sprite": ("orb", 0.5, "#FFE38A", "#FFFFFF", "none", "none", "star"),
    "gift_imp": ("imp", 0.7, "#6FCF4F", "#FF4F8B", "none", "claws", "ribbon"),
}
# buildings: (shape, main, trim)
BLOOK = {
    "coin_cannon": ("cannon", "#6E5B3C", "#FFD34D"),
    "toy_chest": ("chest", "#C0533B", "#FFD34D"),
    "thermal_beacon": ("beacon", "#5A6170", "#FF5A2E"),
    "forge_furnace": ("furnace", "#4A4F5C", "#FF7A2E"),
    "conduit_mortar": ("mortar", "#4C5566", "#6FE8FF"),
    "lightning_rod": ("rod", "#5A6377", "#8FE3FF"),
    "resonance_hut": ("hut", "#5C4A8C", "#C08CFF"),
    "rubium_well": ("well", "#5A4C7A", "#FF4FD8"),
    "star_ballista": ("ballista", "#3B4A78", "#FFE38A"),
}
SPELL_COL = {
    "spark_arrows": "#FFE08A", "ember_orb": "#FF7A2E", "static_snap": "#8FE3FF", "winter_case": "#BFE9FF",
    "coin_rocket": "#FFD34D", "gift_drop": "#FF4F8B", "lightning_ledger": "#9FD8FF", "whirlwind": "#B8F4E8",
    "shard_storm": "#C08CFF", "comet_shower": "#FFE38A", "nebula_log": "#B678FF", "overflow": "#FF4FD8",
}


# ---------------------------------------------------------------------------- one unit, drawn in a box of size u
def _hat(p: QPainter, kind: str, x: float, y: float, r: float, main: QColor, trim: QColor) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    if kind == "helm":
        p.setBrush(mx(main, C("#DDE3EA"), 0.5))
        p.drawChord(QRectF(x - r * 1.05, y - r * 1.15, r * 2.1, r * 2.0), 0, 180 * 16)
        p.setBrush(trim)
        p.drawRect(QRectF(x - r * 0.12, y - r * 1.25, r * 0.24, r * 0.5))
    elif kind == "crown":
        p.setBrush(C("#FFD34D"))
        pts = [QPointF(x - r * 0.8, y - r * 0.55), QPointF(x - r * 0.8, y - r * 1.25), QPointF(x - r * 0.4, y - r * 0.85),
               QPointF(x, y - r * 1.45), QPointF(x + r * 0.4, y - r * 0.85), QPointF(x + r * 0.8, y - r * 1.25),
               QPointF(x + r * 0.8, y - r * 0.55)]
        p.drawPolygon(QPolygonF(pts))
        p.setBrush(trim)
        p.drawEllipse(QPointF(x, y - r * 0.85), r * 0.15, r * 0.15)
    elif kind in ("hood", "mask"):
        p.setBrush(mx(main, C("#000000"), 0.25))
        path = QPainterPath()
        path.moveTo(x - r * 1.1, y + r * 0.2)
        path.quadTo(x - r * 1.1, y - r * 1.5, x, y - r * 1.4)
        path.quadTo(x + r * 1.1, y - r * 1.5, x + r * 1.1, y + r * 0.2)
        path.quadTo(x, y - r * 0.5, x - r * 1.1, y + r * 0.2)
        p.drawPath(path)
        if kind == "mask":
            p.setBrush(C("#14121E"))
            p.drawRoundedRect(QRectF(x - r * 0.8, y - r * 0.35, r * 1.6, r * 0.4), r * 0.2, r * 0.2)
    elif kind == "pointy":
        p.setBrush(mx(main, C("#000000"), 0.2))
        p.drawPolygon(QPolygonF([QPointF(x - r * 1.1, y - r * 0.5), QPointF(x + r * 1.1, y - r * 0.5),
                                 QPointF(x + r * 0.25, y - r * 2.2)]))
        p.setBrush(trim)
        p.drawEllipse(QPointF(x + r * 0.25, y - r * 2.2), r * 0.18, r * 0.18)
    elif kind == "tophat":
        p.setBrush(C("#1E1E26"))
        p.drawRect(QRectF(x - r * 0.65, y - r * 1.8, r * 1.3, r * 1.2))
        p.drawRect(QRectF(x - r * 1.0, y - r * 0.7, r * 2.0, r * 0.22))
        p.setBrush(trim)
        p.drawRect(QRectF(x - r * 0.65, y - r * 0.95, r * 1.3, r * 0.2))
    elif kind == "cap":
        p.setBrush(trim)
        p.drawChord(QRectF(x - r * 0.95, y - r * 1.1, r * 1.9, r * 1.5), 0, 180 * 16)
        p.drawRect(QRectF(x, y - r * 0.45, r * 1.1, r * 0.18))
    elif kind == "horns":
        p.setBrush(C("#F2E8D5"))
        for s in (-1, 1):
            p.drawPolygon(QPolygonF([QPointF(x + s * r * 0.5, y - r * 0.7), QPointF(x + s * r * 0.9, y - r * 0.45),
                                     QPointF(x + s * r * 1.25, y - r * 1.45)]))
    elif kind == "tricorn":
        p.setBrush(C("#2A2433"))
        p.drawPolygon(QPolygonF([QPointF(x - r * 1.2, y - r * 0.6), QPointF(x + r * 1.2, y - r * 0.6),
                                 QPointF(x + r * 0.6, y - r * 1.3), QPointF(x - r * 0.6, y - r * 1.3)]))
        p.setBrush(trim)
        p.drawEllipse(QPointF(x, y - r * 1.0), r * 0.16, r * 0.16)
    elif kind == "shako":
        p.setBrush(trim)
        p.drawRect(QRectF(x - r * 0.6, y - r * 1.9, r * 1.2, r * 1.3))
        p.setBrush(C("#FFD34D"))
        p.drawEllipse(QPointF(x, y - r * 1.25), r * 0.2, r * 0.2)
    elif kind == "braids":
        p.setBrush(trim)
        p.drawEllipse(QPointF(x - r * 1.0, y + r * 0.3), r * 0.35, r * 0.6)
        p.drawEllipse(QPointF(x + r * 1.0, y + r * 0.3), r * 0.35, r * 0.6)
    elif kind == "leaf":
        p.setBrush(C("#3E9A3A"))
        p.drawEllipse(QPointF(x + r * 0.3, y - r * 1.2), r * 0.35, r * 0.7)
    elif kind == "visor":
        p.setBrush(mx(main, C("#000000"), 0.3))
        p.drawChord(QRectF(x - r * 1.0, y - r * 1.05, r * 2.0, r * 1.9), 0, 180 * 16)
        p.setBrush(trim)
        p.drawRect(QRectF(x - r * 0.7, y - r * 0.35, r * 1.4, r * 0.22))
    elif kind == "feather":
        p.setBrush(trim)
        p.drawEllipse(QPointF(x + r * 0.6, y - r * 1.2), r * 0.18, r * 0.8)
    elif kind == "halo":
        p.setPen(QPen(C("#FFE38A"), max(1.0, r * 0.18)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x, y - r * 1.25), r * 0.75, r * 0.25)
        p.setPen(Qt.PenStyle.NoPen)


def _weapon(p: QPainter, kind: str, x: float, y: float, s: float, trim: QColor) -> None:
    lw = max(1.0, s * 0.09)
    steel = C("#D8DEE6")
    wood = C("#8C5E34")
    if kind == "none" or kind == "fists" or kind == "claws":
        return
    p.save()
    if kind in ("sword", "blade"):
        p.setPen(QPen(steel, lw * (1.6 if kind == "blade" else 1.0), cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(x + s * 0.25, y - s * 0.7))
        p.setPen(QPen(trim, lw))
        p.drawLine(QPointF(x - s * 0.12, y - s * 0.05), QPointF(x + s * 0.12, y + s * 0.05))
    elif kind == "dagger":
        p.setPen(QPen(steel, lw, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(x + s * 0.18, y - s * 0.35))
    elif kind == "key":
        p.setPen(QPen(C("#FFD34D"), lw * 1.2, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(x + s * 0.2, y - s * 0.62))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x + s * 0.24, y - s * 0.72), s * 0.12, s * 0.12)
        p.drawLine(QPointF(x + s * 0.03, y - s * 0.1), QPointF(x + s * 0.13, y - s * 0.08))
    elif kind == "bow":
        p.setPen(QPen(wood, lw, cap=Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(x - s * 0.15, y - s * 0.45, s * 0.3, s * 0.9), -90 * 16, 180 * 16)
        p.setPen(QPen(C("#F2F2F2"), max(0.6, lw * 0.4)))
        p.drawLine(QPointF(x, y - s * 0.45), QPointF(x, y + s * 0.45))
    elif kind in ("staff", "spear", "lance"):
        ln = 0.95 if kind != "lance" else 1.15
        p.setPen(QPen(wood if kind != "lance" else trim, lw, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y + s * 0.3), QPointF(x + s * 0.12, y - s * ln * 0.75))
        if kind == "staff":
            p.setPen(Qt.PenStyle.NoPen)
            g = QRadialGradient(QPointF(x + s * 0.12, y - s * ln * 0.78), s * 0.2)
            g.setColorAt(0, C("#FFFFFF"))
            g.setColorAt(0.4, trim)
            g.setColorAt(1, a_(trim, 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(x + s * 0.12, y - s * ln * 0.78), s * 0.2, s * 0.2)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(steel)
            tx, ty = x + s * 0.12, y - s * ln * 0.75
            p.drawPolygon(QPolygonF([QPointF(tx - s * 0.07, ty + s * 0.05), QPointF(tx + s * 0.07, ty + s * 0.05),
                                     QPointF(tx + s * 0.02, ty - s * 0.18)]))
    elif kind == "rifle":
        p.setPen(QPen(C("#3A3240"), lw * 1.3, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x - s * 0.1, y + s * 0.1), QPointF(x + s * 0.3, y - s * 0.55))
        p.setPen(QPen(trim, lw * 0.7))
        p.drawLine(QPointF(x + s * 0.18, y - s * 0.35), QPointF(x + s * 0.3, y - s * 0.55))
    elif kind == "bomb":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#1E1E26"))
        p.drawEllipse(QPointF(x + s * 0.05, y - s * 0.1), s * 0.17, s * 0.17)
        p.setBrush(trim)
        p.drawEllipse(QPointF(x + s * 0.15, y - s * 0.28), s * 0.05, s * 0.05)
    elif kind == "hammer":
        p.setPen(QPen(wood, lw, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y + s * 0.2), QPointF(x + s * 0.15, y - s * 0.55))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#4A4F5C"))
        p.drawRoundedRect(QRectF(x - s * 0.05, y - s * 0.75, s * 0.4, s * 0.22), s * 0.04, s * 0.04)
        p.setBrush(trim)
        p.drawRect(QRectF(x + s * 0.1, y - s * 0.72, s * 0.05, s * 0.16))
    elif kind == "chain":
        p.setPen(QPen(C("#FFD34D"), lw, cap=Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(x - s * 0.5, y - s * 0.5, s * 1.0, s * 0.8), 20 * 16, 140 * 16)
    elif kind == "pick":
        p.setPen(QPen(wood, lw, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y + s * 0.2), QPointF(x + s * 0.15, y - s * 0.5))
        p.setPen(QPen(steel, lw * 1.2, cap=Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(x - s * 0.15, y - s * 0.65, s * 0.6, s * 0.3), 20 * 16, 140 * 16)
    elif kind == "parcel":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#C98A42"))
        p.drawRect(QRectF(x - s * 0.15, y - s * 0.3, s * 0.32, s * 0.28))
        p.setBrush(C("#FF4F8B"))
        p.drawRect(QRectF(x - s * 0.02, y - s * 0.3, s * 0.06, s * 0.28))
    elif kind == "boulder":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#7A8494"))
        p.drawEllipse(QPointF(x + s * 0.05, y - s * 0.15), s * 0.25, s * 0.22)
        p.setBrush(trim)
        p.drawRect(QRectF(x - s * 0.02, y - s * 0.22, s * 0.12, s * 0.04))
    elif kind == "coil":
        p.setPen(QPen(trim, lw, cap=Qt.PenCapStyle.RoundCap))
        for k in range(3):
            p.drawEllipse(QPointF(x, y - s * (0.2 + k * 0.12)), s * 0.15, s * 0.05)
    p.restore()


def _emblem(p: QPainter, kind: str, x: float, y: float, r: float) -> None:
    if not kind:
        return
    p.setPen(Qt.PenStyle.NoPen)
    if kind == "coin":
        p.setBrush(C("#FFD34D"))
        p.drawEllipse(QPointF(x, y), r, r)
        p.setBrush(C("#C99A1E"))
        p.drawEllipse(QPointF(x, y), r * 0.55, r * 0.55)
    elif kind == "crystal":
        p.setBrush(C("#C9F4FF"))
        p.drawPolygon(QPolygonF([QPointF(x, y - r * 1.3), QPointF(x + r * 0.8, y), QPointF(x, y + r * 1.3),
                                 QPointF(x - r * 0.8, y)]))
    elif kind == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rr = r * (1.2 if i % 2 == 0 else 0.5)
            pts.append(QPointF(x + math.cos(ang) * rr, y + math.sin(ang) * rr))
        p.setBrush(C("#FFE38A"))
        p.drawPolygon(QPolygonF(pts))
    elif kind == "bolt":
        p.setBrush(C("#FFE34D"))
        p.drawPolygon(QPolygonF([QPointF(x + r * 0.2, y - r * 1.2), QPointF(x - r * 0.6, y + r * 0.1),
                                 QPointF(x - r * 0.05, y + r * 0.1), QPointF(x - r * 0.25, y + r * 1.2),
                                 QPointF(x + r * 0.6, y - r * 0.2), QPointF(x + r * 0.05, y - r * 0.2)]))
    elif kind == "flame":
        p.setBrush(C("#FFB03A"))
        path = QPainterPath()
        path.moveTo(x, y - r * 1.3)
        path.quadTo(x + r, y, x, y + r)
        path.quadTo(x - r, y, x, y - r * 1.3)
        p.drawPath(path)
    elif kind == "snow":
        p.setPen(QPen(C("#FFFFFF"), max(0.8, r * 0.3)))
        for k in range(3):
            ang = k * math.pi / 3
            dx, dy = math.cos(ang) * r, math.sin(ang) * r
            p.drawLine(QPointF(x - dx, y - dy), QPointF(x + dx, y + dy))
    elif kind in ("ribbon", "gift"):
        p.setBrush(C("#FF4F8B"))
        p.drawEllipse(QPointF(x - r * 0.5, y), r * 0.55, r * 0.35)
        p.drawEllipse(QPointF(x + r * 0.5, y), r * 0.55, r * 0.35)
        p.drawEllipse(QPointF(x, y), r * 0.25, r * 0.25)
    elif kind == "vault":
        p.setBrush(C("#7A8494"))
        p.drawRoundedRect(QRectF(x - r, y - r, r * 2, r * 2), r * 0.2, r * 0.2)
        p.setPen(QPen(C("#FFD34D"), max(0.8, r * 0.25)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x, y), r * 0.55, r * 0.55)
    elif kind == "shield":
        p.setBrush(C("#C9B8FF"))
        path = QPainterPath()
        path.moveTo(x - r, y - r)
        path.lineTo(x + r, y - r)
        path.lineTo(x + r, y)
        path.quadTo(x, y + r * 1.5, x - r, y)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "rune":
        p.setPen(QPen(C("#7CF2D6"), max(0.8, r * 0.3)))
        p.drawLine(QPointF(x, y - r), QPointF(x, y + r))
        p.drawLine(QPointF(x, y - r * 0.3), QPointF(x + r * 0.7, y - r))
    elif kind == "moon":
        p.setBrush(C("#E8EEFF"))
        p.drawEllipse(QPointF(x, y), r, r)
        p.setBrush(C("#9AA6C2"))
        p.drawEllipse(QPointF(x + r * 0.4, y - r * 0.2), r * 0.8, r * 0.8)
    elif kind == "core":
        g = QRadialGradient(QPointF(x, y), r * 1.3)
        g.setColorAt(0, C("#FFFFFF"))
        g.setColorAt(0.4, C("#FF4FD8"))
        g.setColorAt(1, a_(C("#7A2FFF"), 0))
        p.setBrush(g)
        p.drawEllipse(QPointF(x, y), r * 1.3, r * 1.3)


def draw_unit(p: QPainter, uid: str, cx: float, cy: float, u: float, team: QColor, anim: float = 0.0) -> None:
    """Draw one unit centred on (cx, cy) in a box about u wide (u: the unit's size in pixels)."""
    look = LOOK.get(uid, ("round", 1.0, "#9AA0AA", "#FFFFFF", "none", "none", ""))
    shape, _sz, main_h, trim_h, hat, weapon, emb = look
    main, trim = C(main_h), C(trim_h)
    dark = mx(main, C("#000000"), 0.35)
    light = mx(main, C("#FFFFFF"), 0.35)
    skin = C("#F2C9A0")
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    s = u
    outline = QPen(a_(C("#0B0A12"), 0.85), max(1.0, s * 0.045))
    if shape in ("knight", "slim", "robe", "soldier", "brute", "round", "giant", "yeti", "ghost"):
        bw = {"knight": 0.62, "slim": 0.5, "robe": 0.56, "soldier": 0.48, "brute": 0.66, "round": 0.66,
              "giant": 0.78, "yeti": 0.82, "ghost": 0.56}[shape]
        bh = {"knight": 0.5, "slim": 0.5, "robe": 0.56, "soldier": 0.46, "brute": 0.46, "round": 0.48,
              "giant": 0.56, "yeti": 0.6, "ghost": 0.6}[shape]
        hr = {"knight": 0.2, "slim": 0.18, "robe": 0.18, "soldier": 0.17, "brute": 0.17, "round": 0.2,
              "giant": 0.17, "yeti": 0.2, "ghost": 0.2}[shape]
        top = cy - s * 0.12
        # legs
        if shape not in ("robe", "ghost"):
            p.setBrush(dark)
            leg = s * 0.07 * anim
            p.drawRoundedRect(QRectF(cx - s * 0.17, top + bh * s * 0.65 + leg, s * 0.13, s * 0.2), s * 0.04, s * 0.04)
            p.drawRoundedRect(QRectF(cx + s * 0.04, top + bh * s * 0.65 - leg, s * 0.13, s * 0.2), s * 0.04, s * 0.04)
        # body
        body = QPainterPath()
        if shape == "robe":
            body.moveTo(cx - s * bw / 2, top + s * bh)
            body.lineTo(cx - s * bw * 0.3, top)
            body.lineTo(cx + s * bw * 0.3, top)
            body.lineTo(cx + s * bw / 2, top + s * bh)
            body.closeSubpath()
        elif shape == "ghost":
            body.moveTo(cx - s * bw / 2, top + s * bh)
            body.quadTo(cx - s * bw / 2, top - s * 0.1, cx, top - s * 0.05)
            body.quadTo(cx + s * bw / 2, top - s * 0.1, cx + s * bw / 2, top + s * bh)
            for k in range(4):
                xx = cx + s * bw / 2 - (k + 1) * s * bw / 4
                body.quadTo(xx + s * bw / 8, top + s * bh * (0.8 if k % 2 else 1.05), xx, top + s * bh)
            body.closeSubpath()
        else:
            body.addRoundedRect(QRectF(cx - s * bw / 2, top, s * bw, s * bh), s * bw * 0.32, s * bw * 0.32)
        g = QLinearGradient(QPointF(cx - s * bw / 2, top), QPointF(cx + s * bw / 2, top + s * bh))
        g.setColorAt(0, light)
        g.setColorAt(1, dark)
        p.setPen(outline)
        p.setBrush(g)
        p.drawPath(body)
        p.setPen(Qt.PenStyle.NoPen)
        # belt / trim
        p.setBrush(trim)
        if shape not in ("ghost", "yeti"):
            p.drawRect(QRectF(cx - s * bw / 2 + s * 0.04, top + s * bh * 0.55, s * bw - s * 0.08, s * 0.05))
        # team sash
        p.setBrush(a_(team, 0.9))
        p.drawRect(QRectF(cx - s * bw / 2 + s * 0.05, top + s * 0.06, s * 0.08, s * bh * 0.42))
        # arms (big ones get fists)
        if shape in ("giant", "yeti", "brute"):
            p.setBrush(main if shape != "yeti" else light)
            for sgn in (-1, 1):
                p.setPen(outline)
                p.drawEllipse(QPointF(cx + sgn * s * (bw / 2 + 0.04), top + s * bh * 0.45 + sgn * s * 0.02 * anim),
                              s * 0.11, s * 0.11)
                p.setPen(Qt.PenStyle.NoPen)
        # head
        hy = top - s * hr * 0.55
        p.setPen(outline)
        p.setBrush(skin if shape not in ("yeti", "ghost", "giant") else (light if shape != "giant" else mx(main, skin, 0.3)))
        p.drawEllipse(QPointF(cx, hy), s * hr, s * hr)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#1B1722") if shape != "ghost" else trim)
        p.drawEllipse(QPointF(cx - s * hr * 0.38, hy + s * hr * 0.05), s * hr * 0.14, s * hr * 0.16)
        p.drawEllipse(QPointF(cx + s * hr * 0.38, hy + s * hr * 0.05), s * hr * 0.14, s * hr * 0.16)
        _hat(p, hat, cx, hy, s * hr, main, trim)
        _weapon(p, weapon, cx + s * (bw / 2 + 0.02), top + s * bh * 0.5, s, trim)
        _emblem(p, emb, cx, top + s * bh * 0.32, s * 0.07)
    elif shape in ("imp", "gargoyle"):
        r = s * 0.28
        p.setPen(outline)
        if shape == "gargoyle":
            p.setBrush(dark)
            for sgn in (-1, 1):
                wing = QPainterPath()
                wing.moveTo(cx, cy)
                wing.quadTo(cx + sgn * s * 0.55, cy - s * (0.45 + 0.1 * anim), cx + sgn * s * 0.5, cy + s * 0.1)
                wing.closeSubpath()
                p.drawPath(wing)
        p.setBrush(main)
        p.drawEllipse(QPointF(cx, cy), r, r * 1.05)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#1B1722"))
        p.drawEllipse(QPointF(cx - r * 0.35, cy - r * 0.15), r * 0.14, r * 0.18)
        p.drawEllipse(QPointF(cx + r * 0.35, cy - r * 0.15), r * 0.14, r * 0.18)
        p.setBrush(C("#FFFFFF"))
        p.drawRect(QRectF(cx - r * 0.25, cy + r * 0.3, r * 0.5, r * 0.12))
        p.setBrush(a_(team, 0.9))
        p.drawEllipse(QPointF(cx, cy + r * 0.85), r * 0.35, r * 0.15)
        p.setBrush(main)
        for sgn in (-1, 1):
            p.drawPolygon(QPolygonF([QPointF(cx + sgn * r * 0.6, cy - r * 0.6), QPointF(cx + sgn * r * 1.1, cy - r * 1.1),
                                     QPointF(cx + sgn * r * 0.9, cy - r * 0.3)]))
        _hat(p, hat, cx, cy - r * 0.2, r, main, trim)
        _weapon(p, weapon, cx + r * 0.9, cy, s * 0.8, trim)
        _emblem(p, emb, cx, cy + r * 0.55, r * 0.3)
    elif shape in ("moth", "drone", "orb"):
        r = s * 0.24
        if shape == "moth":
            p.setBrush(a_(mx(main, C("#FFFFFF"), 0.3), 0.9))
            fl = 0.65 + 0.35 * anim
            for sgn in (-1, 1):
                p.drawEllipse(QPointF(cx + sgn * r * 1.1, cy - r * 0.2), r * 1.0 * fl, r * 0.75)
                p.drawEllipse(QPointF(cx + sgn * r * 0.8, cy + r * 0.6), r * 0.6 * fl, r * 0.5)
            p.setBrush(dark)
            p.drawEllipse(QPointF(cx, cy), r * 0.35, r * 0.9)
        elif shape == "drone":
            p.setBrush(C("#2A2E38"))
            for sgn in (-1, 1):
                p.drawEllipse(QPointF(cx + sgn * r * 1.3, cy - r * 0.6), r * 0.6 * (0.6 + 0.4 * anim), r * 0.15)
            p.setPen(outline)
            p.setBrush(main)
            p.drawRoundedRect(QRectF(cx - r, cy - r * 0.7, r * 2, r * 1.4), r * 0.4, r * 0.4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(trim)
            p.drawEllipse(QPointF(cx, cy), r * 0.4, r * 0.4)
            p.setBrush(a_(team, 0.9))
            p.drawRect(QRectF(cx - r * 0.8, cy + r * 0.5, r * 1.6, r * 0.15))
        else:
            g = QRadialGradient(QPointF(cx, cy), r * 1.6)
            g.setColorAt(0, C("#FFFFFF"))
            g.setColorAt(0.35, main)
            g.setColorAt(1, a_(main, 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), r * 1.6, r * 1.6)
            p.setBrush(C("#1B1722"))
            p.drawEllipse(QPointF(cx - r * 0.3, cy - r * 0.05), r * 0.13, r * 0.16)
            p.drawEllipse(QPointF(cx + r * 0.3, cy - r * 0.05), r * 0.13, r * 0.16)
            p.setBrush(a_(team, 0.85))
            p.drawEllipse(QPointF(cx, cy + r * 1.0), r * 0.5, r * 0.15)
        _emblem(p, emb, cx, cy - r * 0.1, r * 0.35)
    elif shape in ("rider", "ram", "cart"):
        if shape == "rider":
            p.setPen(outline)
            p.setBrush(C("#8C6A44") if main_h != "#4D5F86" else C("#3A4258"))
            p.drawEllipse(QPointF(cx, cy + s * 0.12), s * 0.3, s * 0.2)          # the mount
            p.drawEllipse(QPointF(cx + s * 0.26, cy + s * 0.02), s * 0.12, s * 0.1)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C("#2A2433"))
            for k in (-1, 1):
                p.drawRect(QRectF(cx + k * s * 0.16, cy + s * 0.25 + k * s * 0.03 * anim, s * 0.06, s * 0.12))
            p.setPen(outline)
            p.setBrush(main)
            p.drawRoundedRect(QRectF(cx - s * 0.14, cy - s * 0.22, s * 0.28, s * 0.3), s * 0.08, s * 0.08)
            p.setBrush(skin)
            p.drawEllipse(QPointF(cx, cy - s * 0.3), s * 0.12, s * 0.12)
            p.setPen(Qt.PenStyle.NoPen)
            _hat(p, hat, cx, cy - s * 0.3, s * 0.12, main, trim)
            _weapon(p, weapon, cx + s * 0.16, cy - s * 0.08, s * 0.8, trim)
            p.setBrush(a_(team, 0.9))
            p.drawRect(QRectF(cx - s * 0.28, cy + s * 0.08, s * 0.56, s * 0.05))
            _emblem(p, emb, cx, cy - s * 0.08, s * 0.05)
        elif shape == "ram":
            p.setPen(outline)
            p.setBrush(C("#C98A42"))
            p.drawRoundedRect(QRectF(cx - s * 0.12, cy - s * 0.45, s * 0.24, s * 0.8), s * 0.08, s * 0.08)
            p.setBrush(C("#FFD34D"))
            p.drawEllipse(QPointF(cx, cy - s * 0.48), s * 0.14, s * 0.14)
            p.setPen(Qt.PenStyle.NoPen)
            for sgn in (-1, 1):
                p.setBrush(C("#8C6A44"))
                p.drawEllipse(QPointF(cx + sgn * s * 0.25, cy + s * (0.05 + 0.03 * sgn * anim)), s * 0.13, s * 0.13)
                p.setBrush(a_(team, 0.9))
                p.drawEllipse(QPointF(cx + sgn * s * 0.25, cy + s * 0.15), s * 0.08, s * 0.04)
        else:
            p.setPen(outline)
            p.setBrush(main)
            p.drawRoundedRect(QRectF(cx - s * 0.36, cy - s * 0.18, s * 0.72, s * 0.36), s * 0.08, s * 0.08)
            p.setBrush(C("#2A2433"))
            for sgn in (-1, 1):
                p.drawEllipse(QPointF(cx + sgn * s * 0.3, cy + s * 0.2), s * 0.11, s * 0.11)
            p.setPen(Qt.PenStyle.NoPen)
            _weapon(p, weapon, cx, cy - s * 0.08, s * 1.0, trim)
            p.setBrush(a_(team, 0.9))
            p.drawRect(QRectF(cx - s * 0.3, cy + s * 0.02, s * 0.6, s * 0.06))
            _emblem(p, emb, cx - s * 0.2, cy - s * 0.02, s * 0.06)
    elif shape in ("drake", "whale"):
        if shape == "whale":
            p.setPen(outline)
            g = QLinearGradient(QPointF(cx, cy - s * 0.3), QPointF(cx, cy + s * 0.3))
            g.setColorAt(0, light)
            g.setColorAt(1, dark)
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), s * 0.45, s * 0.28)
            p.drawPolygon(QPolygonF([QPointF(cx - s * 0.4, cy), QPointF(cx - s * 0.62, cy - s * (0.18 + 0.05 * anim)),
                                     QPointF(cx - s * 0.6, cy + s * 0.15)]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(a_(C("#FFFFFF"), 0.8))
            for k in range(3):
                p.drawEllipse(QPointF(cx - s * 0.1 + k * s * 0.15, cy - s * 0.3), s * 0.12, s * 0.07)
            p.setBrush(C("#1B1722"))
            p.drawEllipse(QPointF(cx + s * 0.28, cy - s * 0.04), s * 0.035, s * 0.04)
            p.setBrush(a_(team, 0.9))
            p.drawRect(QRectF(cx - s * 0.2, cy + s * 0.12, s * 0.4, s * 0.05))
        else:
            fl = 0.6 + 0.4 * anim
            p.setPen(outline)
            p.setBrush(dark)
            for sgn in (-1, 1):
                wing = QPainterPath()
                wing.moveTo(cx, cy - s * 0.05)
                wing.quadTo(cx + sgn * s * 0.55, cy - s * 0.5 * fl, cx + sgn * s * 0.5, cy + s * 0.12)
                wing.closeSubpath()
                p.drawPath(wing)
            p.setBrush(main)
            p.drawEllipse(QPointF(cx, cy + s * 0.05), s * 0.2, s * 0.26)
            p.drawEllipse(QPointF(cx, cy - s * 0.26), s * 0.15, s * 0.14)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(trim)
            p.drawEllipse(QPointF(cx, cy + s * 0.1), s * 0.1, s * 0.15)
            p.setBrush(C("#1B1722"))
            p.drawEllipse(QPointF(cx - s * 0.06, cy - s * 0.28), s * 0.03, s * 0.035)
            p.drawEllipse(QPointF(cx + s * 0.06, cy - s * 0.28), s * 0.03, s * 0.035)
            _hat(p, hat, cx, cy - s * 0.27, s * 0.14, main, trim)
            p.setBrush(a_(team, 0.9))
            p.drawRect(QRectF(cx - s * 0.12, cy + s * 0.3, s * 0.24, s * 0.05))
            _emblem(p, emb, cx, cy + s * 0.04, s * 0.05)
    else:
        p.setBrush(main)
        p.drawEllipse(QPointF(cx, cy), s * 0.3, s * 0.3)
    p.restore()


def draw_building(p: QPainter, uid: str, cx: float, cy: float, u: float, team: QColor, t: float = 0.0) -> None:
    shape, main_h, trim_h = BLOOK.get(uid, ("hut", "#666", "#FFF"))
    main, trim = C(main_h), C(trim_h)
    dark = mx(main, C("#000000"), 0.35)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = u
    outline = QPen(a_(C("#0B0A12"), 0.85), max(1.0, s * 0.03))
    # a stone base in the team colour
    p.setPen(outline)
    p.setBrush(mx(C("#6B6E78"), team, 0.25))
    p.drawEllipse(QPointF(cx, cy + s * 0.12), s * 0.46, s * 0.3)
    p.setBrush(a_(team, 0.85))
    p.drawEllipse(QPointF(cx, cy + s * 0.12), s * 0.36, s * 0.22)
    p.setBrush(main)
    if shape == "cannon":
        p.drawEllipse(QPointF(cx, cy), s * 0.25, s * 0.22)
        p.setBrush(dark)
        p.drawRoundedRect(QRectF(cx - s * 0.08, cy - s * 0.42, s * 0.16, s * 0.4), s * 0.05, s * 0.05)
        p.setBrush(trim)
        p.drawEllipse(QPointF(cx, cy), s * 0.08, s * 0.08)
    elif shape == "chest":
        p.drawRoundedRect(QRectF(cx - s * 0.32, cy - s * 0.2, s * 0.64, s * 0.36), s * 0.06, s * 0.06)
        p.setBrush(mx(main, C("#FFFFFF"), 0.2))
        p.drawChord(QRectF(cx - s * 0.32, cy - s * 0.38, s * 0.64, s * 0.36), 0, 180 * 16)
        p.setBrush(trim)
        p.drawRect(QRectF(cx - s * 0.05, cy - s * 0.3, s * 0.1, s * 0.46))
    elif shape == "beacon":
        p.drawPolygon(QPolygonF([QPointF(cx - s * 0.25, cy + s * 0.1), QPointF(cx + s * 0.25, cy + s * 0.1),
                                 QPointF(cx + s * 0.1, cy - s * 0.45), QPointF(cx - s * 0.1, cy - s * 0.45)]))
        g = QRadialGradient(QPointF(cx, cy - s * 0.48), s * 0.22)
        g.setColorAt(0, C("#FFFFFF"))
        g.setColorAt(0.4, trim)
        g.setColorAt(1, a_(trim, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy - s * 0.48), s * 0.22, s * 0.22)
    elif shape == "furnace":
        p.drawRoundedRect(QRectF(cx - s * 0.3, cy - s * 0.32, s * 0.6, s * 0.48), s * 0.1, s * 0.1)
        p.setBrush(dark)
        p.drawRect(QRectF(cx + s * 0.1, cy - s * 0.55, s * 0.12, s * 0.25))
        g = QRadialGradient(QPointF(cx, cy - s * 0.04), s * 0.2)
        g.setColorAt(0, C("#FFE08A"))
        g.setColorAt(1, trim)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy - s * 0.04), s * 0.16, s * 0.12)
    elif shape == "mortar":
        p.drawEllipse(QPointF(cx, cy - s * 0.05), s * 0.3, s * 0.25)
        p.setBrush(dark)
        p.drawEllipse(QPointF(cx, cy - s * 0.15), s * 0.16, s * 0.13)
        p.setBrush(trim)
        p.drawEllipse(QPointF(cx, cy - s * 0.15), s * 0.07, s * 0.06)
    elif shape == "rod":
        p.drawRect(QRectF(cx - s * 0.06, cy - s * 0.6, s * 0.12, s * 0.7))
        p.setBrush(trim)
        p.drawEllipse(QPointF(cx, cy - s * 0.62), s * 0.12, s * 0.12)
    elif shape == "hut":
        p.drawRect(QRectF(cx - s * 0.28, cy - s * 0.2, s * 0.56, s * 0.34))
        p.setBrush(trim)
        p.drawPolygon(QPolygonF([QPointF(cx - s * 0.36, cy - s * 0.18), QPointF(cx + s * 0.36, cy - s * 0.18),
                                 QPointF(cx, cy - s * 0.55)]))
        p.setBrush(dark)
        p.drawRoundedRect(QRectF(cx - s * 0.08, cy - s * 0.05, s * 0.16, s * 0.19), s * 0.05, s * 0.05)
    elif shape == "well":
        p.drawEllipse(QPointF(cx, cy - s * 0.05), s * 0.3, s * 0.22)
        g = QRadialGradient(QPointF(cx, cy - s * 0.08), s * 0.2)
        g.setColorAt(0, C("#FFFFFF"))
        g.setColorAt(0.5, trim)
        g.setColorAt(1, a_(trim, 0.2))
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy - s * 0.08), s * 0.2, s * 0.13)
        p.setBrush(dark)
        p.drawRect(QRectF(cx - s * 0.3, cy - s * 0.5, s * 0.05, s * 0.4))
        p.drawRect(QRectF(cx + s * 0.25, cy - s * 0.5, s * 0.05, s * 0.4))
        p.drawRect(QRectF(cx - s * 0.32, cy - s * 0.52, s * 0.64, s * 0.06))
    elif shape == "ballista":
        p.drawRoundedRect(QRectF(cx - s * 0.16, cy - s * 0.28, s * 0.32, s * 0.4), s * 0.05, s * 0.05)
        p.setPen(QPen(trim, max(1.0, s * 0.05)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(cx - s * 0.42, cy - s * 0.5, s * 0.84, s * 0.4), 20 * 16, 140 * 16)
        p.drawLine(QPointF(cx, cy - s * 0.1), QPointF(cx, cy - s * 0.58))
    p.restore()


# ---------------------------------------------------------------------------- sprites (cached pixmaps)
_SPR = {}


def sprite(uid: str, team_rel: int, px: int, dev: float, building: bool = False):
    """(pixmap, white flash pixmap) for a unit px pixels wide, drawn at the screen's real pixels."""
    key = (uid, team_rel, px, round(dev, 2), building, _cb["on"])
    got = _SPR.get(key)
    if got is not None:
        return got
    if len(_SPR) > 700:
        _SPR.clear()
    w = max(4, int(px * 1.6))
    pm = QPixmap(int(w * dev), int(w * dev))
    pm.setDevicePixelRatio(dev)
    pm.fill(QColor(0, 0, 0, 0))
    q = QPainter(pm)
    if building:
        draw_building(q, uid, w / 2, w / 2, px, team_col(team_rel))
    else:
        draw_unit(q, uid, w / 2, w / 2, px, team_col(team_rel), 0.0)
    q.end()
    wh = QPixmap(pm.size())
    wh.setDevicePixelRatio(dev)
    wh.fill(QColor(0, 0, 0, 0))
    q = QPainter(wh)
    q.drawPixmap(0, 0, pm)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    q.fillRect(QRectF(0, 0, w, w), QColor(255, 255, 255, 235))
    q.end()
    _SPR[key] = (pm, wh)
    return pm, wh


def unit_px(uid: str, ts: float) -> int:
    look = LOOK.get(uid)
    sz = look[1] if look else 1.0
    return max(6, int(ts * 1.55 * sz))


# ---------------------------------------------------------------------------- cards
_CARDS_PM = {}


_CARD_CACHE: dict = {}


def paint_card(p: QPainter, r: QRectF, cid: str, level: int = None, cost: int = None, locked: bool = False,
               dim: float = 0.0, selected: bool = False, fr: bool = False, small: bool = False, dev: float = 1.0,
               glow: float = 0.0) -> None:
    """15.0: a card is drawn once into a picture and reused (the battle draws a dozen cards 60 times a second).
    Same look as _paint_card, which does the drawing."""
    w, h = r.width(), r.height()
    if w < 4 or h < 4:
        return
    key = (cid, round(w, 1), round(h, 1), level, cost, locked, round(dim, 2), selected, fr, small, round(dev, 2), round(glow, 2))
    pm = _CARD_CACHE.get(key)
    m = w * 0.45                                       # room for the glow around a selected card
    if pm is None:
        from PyQt6.QtGui import QPixmap
        pm = QPixmap(max(1, int((w + 2 * m) * dev + 0.999)), max(1, int((h + 2 * m) * dev + 0.999)))
        pm.setDevicePixelRatio(dev)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        _paint_card(q, QRectF(m, m, w, h), cid, level, cost, locked, dim, selected, fr, small, dev, glow)
        q.end()
        if len(_CARD_CACHE) > 600:
            _CARD_CACHE.clear()
        _CARD_CACHE[key] = pm
    p.drawPixmap(QPointF(r.left() - m, r.top() - m), pm)


def _paint_card(p: QPainter, r: QRectF, cid: str, level: int = None, cost: int = None, locked: bool = False,
                dim: float = 0.0, selected: bool = False, fr: bool = False, small: bool = False, dev: float = 1.0,
                glow: float = 0.0) -> None:
    """A card: a rarity frame, the unit's portrait, a Rubium cost gem and (when given) the level."""
    c = CARDS.get(cid)
    if c is None:
        return
    rc = C(RARITY_COLOUR[c["rar"]])
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    rad = max(4.0, r.width() * 0.1)
    if selected or glow > 0:
        g = QRadialGradient(r.center(), r.width() * 0.9)
        g.setColorAt(0, a_(rc, 0.55 * max(glow, 1.0 if selected else 0.0)))
        g.setColorAt(1, a_(rc, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(r.center(), r.width() * 0.9, r.height() * 0.75)
    bg = QLinearGradient(r.topLeft(), r.bottomLeft())
    if locked:
        bg.setColorAt(0, C("#2A2733"))
        bg.setColorAt(1, C("#18161E"))
    else:
        bg.setColorAt(0, mx(rc, C("#1A1626"), 0.55))
        bg.setColorAt(1, mx(rc, C("#0E0C14"), 0.82))
    p.setPen(QPen(rc if not locked else C("#4A4656"), max(1.5, r.width() * 0.045)))
    p.setBrush(bg)
    p.drawRoundedRect(r, rad, rad)
    inner = r.adjusted(r.width() * 0.08, r.height() * 0.08, -r.width() * 0.08, -r.height() * 0.2)
    p.setPen(Qt.PenStyle.NoPen)
    rg = QRadialGradient(inner.center(), inner.width() * 0.7)
    rg.setColorAt(0, a_(rc if not locked else C("#55505F"), 0.35))
    rg.setColorAt(1, a_(C("#000000"), 0.0))
    p.setBrush(rg)
    p.drawRoundedRect(inner, rad * 0.6, rad * 0.6)
    px = int(inner.width() * 0.8)
    if c["kind"] == "spell":
        _spell_icon(p, cid, inner.center(), inner.width() * 0.36, locked)
    else:
        pm, _w = sprite(cid, 0, px, dev, building=c["kind"] == "building")
        if locked:
            p.setOpacity(0.25)
        w = pm.width() / pm.devicePixelRatio()
        p.drawPixmap(QPointF(inner.center().x() - w / 2, inner.center().y() - w / 2 + inner.height() * 0.04), pm)
        p.setOpacity(1.0)
        n = int(c["spec"].get("n", 1))
        if n > 1 and not small:
            p.setFont(_f(max(7, r.width() * 0.13), True))
            p.setPen(C("#FFFFFF"))
            p.drawText(QRectF(inner.right() - r.width() * 0.32, inner.top(), r.width() * 0.3, r.height() * 0.15),
                       int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop), f"x{n}")
    if locked:
        _lock(p, inner.center(), r.width() * 0.16)
    # the cost gem
    cost = c["cost"] if cost is None else cost
    gr = r.width() * 0.17
    gc = QPointF(r.left() + gr * 0.9, r.top() + gr * 0.9)
    paint_gem(p, gc, gr, str(cost))
    # the name band / level
    band = QRectF(r.left() + 2, r.bottom() - r.height() * 0.2, r.width() - 4, r.height() * 0.18)
    if not small:
        base = max(6.5, r.width() * 0.1)
        p.setPen(C("#FFFFFF") if not locked else C("#8A8594"))
        name = c["fr" if fr else "en"]
        for k in (1.0, 0.92, 0.85, 0.78, 0.72):              # long names shrink to fit before anything is cut
            p.setFont(_f(max(6.0, base * k), True))
            if p.fontMetrics().horizontalAdvance(name) <= band.width() - 2:
                break
        fm = p.fontMetrics()
        name = fm.elidedText(name, Qt.TextElideMode.ElideRight, int(band.width()))
        p.drawText(band, int(Qt.AlignmentFlag.AlignCenter), name)
    if level is not None and not locked:
        lv = QRectF(r.center().x() - r.width() * 0.24, r.bottom() - r.height() * 0.33, r.width() * 0.48, r.height() * 0.13)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(a_(C("#0B0A12"), 0.8))
        p.drawRoundedRect(lv, lv.height() / 2, lv.height() / 2)
        p.setFont(_f(max(6, r.width() * 0.095), True))
        p.setPen(rc)
        p.drawText(lv, int(Qt.AlignmentFlag.AlignCenter), ("Niv. " if fr else "Lvl ") + str(level))
    if dim > 0:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, int(150 * dim)))
        p.drawRoundedRect(r, rad, rad)
    p.restore()


def _f(px: float, bold: bool = False) -> QFont:
    f = QFont()
    f.setFamilies(["Segoe UI Variable", "Segoe UI", "Helvetica Neue", "Arial"])
    f.setPixelSize(max(6, int(px)))
    f.setBold(bold)
    return f


def paint_gem(p: QPainter, c: QPointF, r: float, text: str = "", dim: bool = False) -> None:
    """The Rubium crystal (magenta and blue), with a number on it."""
    p.save()
    p.setPen(QPen(a_(C("#14081E"), 0.9), max(1.0, r * 0.12)))
    g = QLinearGradient(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
    g.setColorAt(0, C("#FF7BE5") if not dim else C("#7A6A80"))
    g.setColorAt(0.5, C("#C23CFF") if not dim else C("#5A4A66"))
    g.setColorAt(1, C("#3D7BFF") if not dim else C("#3A3F55"))
    p.setBrush(g)
    pts = [QPointF(c.x(), c.y() - r), QPointF(c.x() + r * 0.85, c.y() - r * 0.3), QPointF(c.x() + r * 0.6, c.y() + r * 0.8),
           QPointF(c.x() - r * 0.6, c.y() + r * 0.8), QPointF(c.x() - r * 0.85, c.y() - r * 0.3)]
    p.drawPolygon(QPolygonF(pts))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(a_(C("#FFFFFF"), 0.35))
    p.drawPolygon(QPolygonF([pts[0], pts[1], QPointF(c.x(), c.y() - r * 0.1), pts[4]]))
    if text:
        p.setFont(_f(r * 1.05, True))
        p.setPen(a_(C("#14081E"), 0.7))
        tr_ = QRectF(c.x() - r, c.y() - r * 0.75, r * 2, r * 1.7)
        p.drawText(tr_.translated(0, r * 0.08), int(Qt.AlignmentFlag.AlignCenter), text)
        p.setPen(C("#FFFFFF"))
        p.drawText(tr_, int(Qt.AlignmentFlag.AlignCenter), text)
    p.restore()


def _lock(p: QPainter, c: QPointF, r: float) -> None:
    p.save()
    p.setPen(QPen(C("#C9C4D6"), max(1.5, r * 0.25)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(c.x() - r * 0.6, c.y() - r * 1.2, r * 1.2, r * 1.3), 0, 180 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(C("#C9C4D6"))
    p.drawRoundedRect(QRectF(c.x() - r * 0.85, c.y() - r * 0.5, r * 1.7, r * 1.3), r * 0.25, r * 0.25)
    p.restore()


def _spell_icon(p: QPainter, cid: str, c: QPointF, r: float, locked: bool) -> None:
    col = C(SPELL_COL.get(cid, "#FFFFFF"))
    if locked:
        col = C("#55505F")
    p.save()
    g = QRadialGradient(c, r * 1.3)
    g.setColorAt(0, C("#FFFFFF") if not locked else C("#77727F"))
    g.setColorAt(0.35, col)
    g.setColorAt(1, a_(col, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(c, r * 1.3, r * 1.3)
    sp = CARDS[cid]["spec"]
    p.setPen(QPen(C("#FFFFFF") if not locked else C("#9A95A3"), max(1.0, r * 0.12), cap=Qt.PenCapStyle.RoundCap))
    if cid == "spark_arrows":
        for k in range(3):
            x = c.x() - r * 0.5 + k * r * 0.5
            p.drawLine(QPointF(x, c.y() - r * 0.6), QPointF(x, c.y() + r * 0.5))
            p.drawLine(QPointF(x, c.y() + r * 0.5), QPointF(x - r * 0.15, c.y() + r * 0.3))
            p.drawLine(QPointF(x, c.y() + r * 0.5), QPointF(x + r * 0.15, c.y() + r * 0.3))
    elif "summon" in sp:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#C0533B"))
        p.drawRect(QRectF(c.x() - r * 0.6, c.y() - r * 0.4, r * 1.2, r * 0.9))
        p.setBrush(C("#FF4F8B"))
        p.drawRect(QRectF(c.x() - r * 0.12, c.y() - r * 0.4, r * 0.24, r * 0.9))
        p.drawEllipse(QPointF(c.x() - r * 0.3, c.y() - r * 0.55), r * 0.3, r * 0.18)
        p.drawEllipse(QPointF(c.x() + r * 0.3, c.y() - r * 0.55), r * 0.3, r * 0.18)
    elif "roll" in sp:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#6E4FA8"))
        p.drawRoundedRect(QRectF(c.x() - r * 0.8, c.y() - r * 0.3, r * 1.6, r * 0.6), r * 0.3, r * 0.3)
        p.setBrush(C("#E8D8FF"))
        p.drawEllipse(QPointF(c.x() + r * 0.65, c.y()), r * 0.18, r * 0.28)
    elif "pull" in sp:
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(3):
            rr = r * (0.3 + 0.25 * k)
            p.drawArc(QRectF(c.x() - rr, c.y() - rr, rr * 2, rr * 2), k * 60 * 16, 220 * 16)
    elif "freeze" in sp or cid == "winter_case":
        for k in range(3):
            ang = k * math.pi / 3
            dx, dy = math.cos(ang) * r * 0.7, math.sin(ang) * r * 0.7
            p.drawLine(QPointF(c.x() - dx, c.y() - dy), QPointF(c.x() + dx, c.y() + dy))
    elif "stun" in sp or "top3" in sp:
        _emblem(p, "bolt", c.x(), c.y(), r * 0.6)
    elif "shower" in sp:
        _emblem(p, "star", c.x(), c.y(), r * 0.45)
        p.drawLine(QPointF(c.x() + r * 0.3, c.y() - r * 0.3), QPointF(c.x() + r * 0.8, c.y() - r * 0.8))
    elif "dot" in sp:
        p.setPen(Qt.PenStyle.NoPen)
        rnd = random.Random(cid)
        p.setBrush(C("#FFFFFF"))
        for _ in range(7):
            p.drawEllipse(QPointF(c.x() + rnd.uniform(-0.6, 0.6) * r, c.y() + rnd.uniform(-0.6, 0.6) * r), r * 0.1, r * 0.1)
    elif cid == "coin_rocket":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#D8DEE6"))
        p.drawRoundedRect(QRectF(c.x() - r * 0.2, c.y() - r * 0.7, r * 0.4, r * 1.2), r * 0.2, r * 0.2)
        p.setBrush(C("#FF7A2E"))
        p.drawEllipse(QPointF(c.x(), c.y() + r * 0.65), r * 0.2, r * 0.3)
        _emblem(p, "coin", c.x(), c.y() - r * 0.2, r * 0.15)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#FFF2C8"))
        p.drawEllipse(c, r * 0.45, r * 0.45)
    p.restore()


# ---------------------------------------------------------------------------- towers
TOWER_SKIN = {1: ("#8C6A44", "#C9A36B"), 2: ("#7A7F88", "#A6AEB8"), 3: ("#C9A15F", "#E8C98A"),
              4: ("#A9C8E0", "#E8F6FF"), 5: ("#B8902E", "#FFD34D"), 6: ("#4A4F5C", "#FF7A2E"),
              7: ("#4D5F86", "#8FB6FF"), 8: ("#5A3F8F", "#C08CFF"), 9: ("#2B3A78", "#9FE7FF"),
              10: ("#3A1F5A", "#FF4FD8")}


def draw_tower(p: QPainter, kind: str, cx: float, cy: float, ts: float, team_rel: int, arena: int, t: float,
               awake: bool = True, hit: float = 0.0, aim=None) -> None:
    """A princess or king tower, in the arena's stone and the team's colour (cx, cy: its centre, ts: tile)."""
    base_h, top_h = TOWER_SKIN.get(arena, TOWER_SKIN[1])
    base, top = C(base_h), C(top_h)
    team = team_col(team_rel)
    big = kind == "king"
    w = ts * (3.6 if big else 2.8)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 70))
    p.drawEllipse(QPointF(cx + ts * 0.15, cy + w * 0.3), w * 0.55, w * 0.25)
    shake = math.sin(t * 90) * ts * 0.06 * hit
    cx += shake
    outline = QPen(a_(C("#0B0A12"), 0.85), max(1.0, ts * 0.06))
    p.setPen(outline)
    g = QLinearGradient(QPointF(cx - w / 2, cy), QPointF(cx + w / 2, cy))
    g.setColorAt(0, mx(base, C("#FFFFFF"), 0.15))
    g.setColorAt(1, mx(base, C("#000000"), 0.3))
    p.setBrush(g)
    body = QRectF(cx - w * 0.42, cy - w * 0.28, w * 0.84, w * 0.62)
    p.drawRoundedRect(body, w * 0.08, w * 0.08)
    # battlements
    p.setBrush(top)
    for k in range(4):
        p.drawRect(QRectF(cx - w * 0.42 + k * w * 0.245, cy - w * 0.38, w * 0.13, w * 0.12))
    p.setBrush(mx(top, team, 0.55))
    p.drawRoundedRect(QRectF(cx - w * 0.45, cy - w * 0.3, w * 0.9, w * 0.1), w * 0.03, w * 0.03)
    # the gate
    p.setBrush(C("#1B1722"))
    p.drawChord(QRectF(cx - w * 0.12, cy + w * 0.05, w * 0.24, w * 0.4), 0, 180 * 16)
    p.drawRect(QRectF(cx - w * 0.12, cy + w * 0.25, w * 0.24, w * 0.09))
    # the shooter on top
    if big:
        p.setBrush(team)
        p.drawEllipse(QPointF(cx, cy - w * 0.12), w * 0.17, w * 0.17)
        p.setBrush(C("#FFD34D"))
        crown = [QPointF(cx - w * 0.14, cy - w * 0.2), QPointF(cx - w * 0.14, cy - w * 0.36), QPointF(cx - w * 0.07, cy - w * 0.27),
                 QPointF(cx, cy - w * 0.4), QPointF(cx + w * 0.07, cy - w * 0.27), QPointF(cx + w * 0.14, cy - w * 0.36),
                 QPointF(cx + w * 0.14, cy - w * 0.2)]
        p.drawPolygon(QPolygonF(crown))
        if not awake:
            p.setPen(C("#FFFFFF"))
            p.setFont(_f(ts * 0.7, True))
            k = (t * 0.8) % 1.0
            p.setOpacity(1.0 - k)
            p.drawText(QPointF(cx + w * 0.2, cy - w * 0.35 - k * ts), "z")
            p.setOpacity(1.0)
    else:
        p.setBrush(mx(team, C("#FFFFFF"), 0.15))
        p.drawEllipse(QPointF(cx, cy - w * 0.12), w * 0.13, w * 0.13)
        p.setBrush(C("#2A2433"))
        ang = 0.0
        if aim is not None:
            ang = math.atan2(aim[1] - (cy - w * 0.12), aim[0] - cx)
        else:
            ang = -math.pi / 2 if team_rel == 0 else math.pi / 2
        p.save()
        p.translate(cx, cy - w * 0.12)
        p.rotate(math.degrees(ang))
        p.drawRoundedRect(QRectF(0, -w * 0.035, w * 0.2, w * 0.07), w * 0.02, w * 0.02)
        p.restore()
    p.restore()


def draw_rubble(p: QPainter, cx: float, cy: float, ts: float, big: bool) -> None:
    w = ts * (3.4 if big else 2.6)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    rnd = random.Random(int(cx * 10 + cy))
    for _ in range(9):
        x = cx + rnd.uniform(-0.4, 0.4) * w
        y = cy + rnd.uniform(-0.2, 0.3) * w
        p.setBrush(QColor(70 + rnd.randrange(40), 64 + rnd.randrange(30), 60 + rnd.randrange(30)))
        p.drawEllipse(QPointF(x, y), w * rnd.uniform(0.06, 0.13), w * rnd.uniform(0.05, 0.1))
    p.restore()


# ---------------------------------------------------------------------------- the arena floor (drawn once)
def arena_floor(n: int, w: float, h: float, ts: float, dev: float) -> QPixmap:
    """The board of arena n (1..10): ground, tiles, the river and its bridges, and decorations along the sides."""
    a = ARENAS[max(0, min(9, n - 1))]
    pm = QPixmap(max(1, int(w * dev)), max(1, int(h * dev)))
    pm.setDevicePixelRatio(dev)
    pm.fill(QColor(0, 0, 0))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g1, g2 = C(a["ground"][0]), C(a["ground"][1])
    acc = C(a["accent"])
    gr = QLinearGradient(QPointF(0, 0), QPointF(0, h))
    gr.setColorAt(0, mx(g1, C("#000000"), 0.1))
    gr.setColorAt(0.5, g1)
    gr.setColorAt(1, mx(g1, C("#000000"), 0.1))
    p.fillRect(QRectF(0, 0, w, h), gr)
    rnd = random.Random(n * 977)
    _pattern(p, n, w, h, ts, g1, g2, acc, rnd)
    p.setPen(Qt.PenStyle.NoPen)
    # ground detail per arena
    for _ in range(int(140 + n * 10) if n < 6 else 0):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        if 15 * ts < y < 17 * ts:
            continue
        if n in (1, 2):
            p.setBrush(a_(mx(g1, C("#FFFFFF"), 0.3), 0.35))
            p.drawEllipse(QPointF(x, y), ts * 0.06, ts * 0.12)
        elif n == 3:
            p.setBrush(a_(C("#8C6A44"), 0.25))
            p.drawEllipse(QPointF(x, y), ts * 0.12, ts * 0.06)
        elif n == 4:
            p.setBrush(a_(C("#FFFFFF"), 0.45))
            p.drawEllipse(QPointF(x, y), ts * 0.05, ts * 0.05)
        elif n == 5:
            p.setBrush(a_(C("#FFD34D"), 0.18))
            p.drawRect(QRectF(x, y, ts * 0.5, ts * 0.04))
        elif n == 6:
            p.setBrush(a_(C("#FF7A2E"), 0.12))
            p.drawRect(QRectF(x, y, ts * 0.04, ts * 0.4))
        elif n == 7:
            p.setBrush(a_(C("#8FB6FF"), 0.12))
            p.drawEllipse(QPointF(x, y), ts * 0.15, ts * 0.05)
        elif n == 8:
            p.setBrush(a_(acc, 0.22))
            p.drawPolygon(QPolygonF([QPointF(x, y - ts * 0.15), QPointF(x + ts * 0.07, y), QPointF(x, y + ts * 0.15),
                                     QPointF(x - ts * 0.07, y)]))
        elif n == 9:
            p.setBrush(a_(C("#FFFFFF"), rnd.uniform(0.15, 0.6)))
            p.drawEllipse(QPointF(x, y), ts * 0.03, ts * 0.03)
        else:
            p.setBrush(a_(mx(acc, C("#3D7BFF"), rnd.random()), 0.18))
            p.drawEllipse(QPointF(x, y), ts * 0.05, ts * 0.05)
    # glowing lane lines from Arena 6 up
    if n >= 6:
        p.setPen(QPen(a_(acc, 0.18), max(1.0, ts * 0.06)))
        for lx in (3.5, 14.5):
            p.drawLine(QPointF(lx * ts, 2 * ts), QPointF(lx * ts, 30 * ts))
        p.setPen(Qt.PenStyle.NoPen)
    # the river
    river = a["river"]
    rc = {"water": ("#3BA7E6", "#2B86C9"), "mud": ("#8C6A44", "#6E5233"), "ice": ("#BFE9FF", "#8FCBEA"),
          "gold": ("#C99A1E", "#8C6318"), "lava": ("#FF5A1E", "#B8320E"), "storm": ("#2F4C8F", "#1E3366"),
          "crystal": ("#8E5BFF", "#5A2FBF"), "light": ("#9FE7FF", "#5AB8E6"), "core": ("#FF4FD8", "#3D7BFF")}[river]
    rg = QLinearGradient(QPointF(0, 15 * ts), QPointF(0, 17 * ts))
    rg.setColorAt(0, C(rc[1]))
    rg.setColorAt(0.5, C(rc[0]))
    rg.setColorAt(1, C(rc[1]))
    p.fillRect(QRectF(0, 15 * ts, w, 2 * ts), rg)
    p.setBrush(a_(C("#FFFFFF"), 0.18))
    for _ in range(40):
        x = rnd.uniform(0, w)
        p.drawRoundedRect(QRectF(x, rnd.uniform(15.2, 16.6) * ts, ts * rnd.uniform(0.4, 1.4), ts * 0.06), ts * 0.03, ts * 0.03)
    if n >= 6:
        _river_hi(p, n, w, ts, rnd)
    p.fillRect(QRectF(0, 15 * ts - ts * 0.12, w, ts * 0.12), a_(C("#000000"), 0.25))
    p.fillRect(QRectF(0, 17 * ts, w, ts * 0.1), a_(C("#FFFFFF"), 0.12))
    # bridges
    bcol = {1: "#9C7246", 2: "#8C9096", 3: "#C9A15F", 4: "#DDEFFA", 5: "#C99A1E", 6: "#5A6070", 7: "#5C6E95",
            8: "#7A5BC9", 9: "#3B4A8F", 10: "#6A2FA0"}[n]
    for bx in (3.5, 14.5):
        br = QRectF((bx - 1.5) * ts, 14.75 * ts, 3 * ts, 2.5 * ts)
        p.setBrush(QColor(0, 0, 0, 80))
        p.drawRect(br.translated(ts * 0.1, ts * 0.12))
        p.setBrush(C(bcol))
        p.drawRect(br)
        p.setPen(QPen(a_(C("#000000"), 0.25), max(1.0, ts * 0.05)))
        for k in range(6):
            y = br.top() + (k + 0.5) * br.height() / 6
            p.drawLine(QPointF(br.left(), y), QPointF(br.right(), y))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(mx(C(bcol), C("#000000"), 0.35))
        p.drawRect(QRectF(br.left() - ts * 0.15, br.top(), ts * 0.2, br.height()))
        p.drawRect(QRectF(br.right() - ts * 0.05, br.top(), ts * 0.2, br.height()))
        if n >= 5:
            p.setBrush(a_(acc, 0.55))
            for yy in (br.top(), br.bottom()):
                p.drawEllipse(QPointF(br.left(), yy), ts * 0.14, ts * 0.14)
                p.drawEllipse(QPointF(br.right(), yy), ts * 0.14, ts * 0.14)
    # side decorations
    if n in (7, 8, 10):
        for side in (0, 1):
            for k in range(8):
                y = (1.6 + k * 3.9 + rnd.uniform(-0.6, 0.6)) * ts
                if 13.6 * ts < y < 18.4 * ts:
                    continue
                _prop_hi(p, n, (0.55 if side == 0 else 17.45) * ts, y, ts * 0.8, side, rnd)
    elif n in (6, 9):                                      # gutters / windows on the sides: props in the back corners
        for cx in (1.7, 16.3):
            for cy in (1.4, 30.6):
                _prop_hi(p, n, cx * ts, cy * ts, ts * 0.75, 0 if cx < 9 else 1, rnd)
    for side in (0, 1) if n < 6 else ():
        for k in range(9):
            y = rnd.uniform(1, 31) * ts
            if 14 * ts < y < 18 * ts:
                continue
            x = (rnd.uniform(-0.2, 0.35) if side == 0 else rnd.uniform(17.65, 18.2)) * ts
            _deco(p, n, x, y, ts, rnd)
    # the middle line markers
    p.setPen(QPen(a_(C("#FFFFFF"), 0.1), max(1.0, ts * 0.05), Qt.PenStyle.DashLine))
    p.drawLine(QPointF(0, 17.05 * ts), QPointF(w, 17.05 * ts))
    p.drawLine(QPointF(0, 14.95 * ts), QPointF(w, 14.95 * ts))
    # a vignette
    vg = QRadialGradient(QPointF(w / 2, h / 2), max(w, h) * 0.75)
    vg.setColorAt(0.6, QColor(0, 0, 0, 0))
    vg.setColorAt(1, QColor(0, 0, 0, 110))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(vg)
    p.drawRect(QRectF(0, 0, w, h))
    p.end()
    return pm


def _pattern(p: QPainter, n: int, w: float, h: float, ts: float, g1: QColor, g2: QColor, acc: QColor, rnd) -> None:
    """Each arena's floor: richer and stranger the higher you go."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    if n in (1, 4):                                            # grass / snow: a soft checker
        for ty in range(32):
            for tx in range(18):
                if (tx + ty) % 2 == 0:
                    p.setBrush(a_(g2, 0.55))
                    p.drawRect(QRectF(tx * ts, ty * ts, ts, ts))
        if n == 1:                                             # flowers
            for _ in range(70):
                x, y = rnd.uniform(0, w), rnd.uniform(0, h)
                if 14.5 * ts < y < 17.5 * ts:
                    continue
                c = rnd.choice(("#FFFFFF", "#FFE34D", "#FF8AC8", "#8FC2FF"))
                for k in range(5):
                    a = k * 1.2566
                    p.setBrush(a_(C(c), 0.8))
                    p.drawEllipse(QPointF(x + math.cos(a) * ts * 0.07, y + math.sin(a) * ts * 0.07), ts * 0.05, ts * 0.05)
                p.setBrush(C("#FFB020"))
                p.drawEllipse(QPointF(x, y), ts * 0.035, ts * 0.035)
        else:                                                  # snow drifts
            for _ in range(60):
                x, y = rnd.uniform(0, w), rnd.uniform(0, h)
                p.setBrush(a_(C("#FFFFFF"), 0.35))
                p.drawEllipse(QPointF(x, y), ts * rnd.uniform(0.4, 1.2), ts * rnd.uniform(0.15, 0.35))
    elif n == 2:                                               # flagstones with moss
        for ty in range(0, 32):
            off = (ty % 2) * 0.5
            for tx in range(-1, 19):
                r = QRectF((tx + off) * ts + 1, ty * ts + 1, ts - 2, ts - 2)
                p.setBrush(a_(mx(g2, C("#FFFFFF"), rnd.uniform(0.0, 0.15)), 0.75))
                p.drawRoundedRect(r, ts * 0.18, ts * 0.18)
                if rnd.random() < 0.18:
                    p.setBrush(a_(C("#5E9A4A"), 0.55))
                    p.drawEllipse(QPointF(r.left() + rnd.uniform(0, ts), r.top() + rnd.uniform(0, ts)), ts * 0.25, ts * 0.12)
    elif n == 3:                                               # sand ripples and rugs
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(48):
            y = k * h / 48
            p.setPen(QPen(a_(C("#B8864A"), 0.25), max(1.0, ts * 0.05)))
            path = QPainterPath()
            path.moveTo(0, y)
            for i in range(19):
                path.lineTo(i * ts, y + math.sin(i * 0.9 + k) * ts * 0.12)
            p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        for cy in (6.5, 25.5):
            for cx in (9.0,):
                rug = QRectF((cx - 3) * ts, (cy - 1.6) * ts, 6 * ts, 3.2 * ts)
                p.setBrush(a_(C("#9C2F3B"), 0.45))
                p.drawRoundedRect(rug, ts * 0.2, ts * 0.2)
                p.setPen(QPen(a_(C("#FFB84A"), 0.6), max(1.0, ts * 0.08)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rug.adjusted(ts * 0.25, ts * 0.25, -ts * 0.25, -ts * 0.25), ts * 0.1, ts * 0.1)
                p.setPen(Qt.PenStyle.NoPen)
    elif n == 5:                                               # gold diamond tiles
        for ty in range(32):
            for tx in range(18):
                c = QPointF((tx + 0.5) * ts, (ty + 0.5) * ts)
                p.setBrush(a_(C("#FFD34D") if (tx + ty) % 2 else g2, 0.18 if (tx + ty) % 2 else 0.7))
                p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - ts * 0.48), QPointF(c.x() + ts * 0.48, c.y()),
                                         QPointF(c.x(), c.y() + ts * 0.48), QPointF(c.x() - ts * 0.48, c.y())]))
    else:                                                      # 14.0: the high arenas have their own floors
        _floor_hi(p, n, w, h, ts, g1, g2, acc, rnd)
    # the Rubenium twist: a faint R crest in the middle of each half, finer in higher arenas
    for cy in (8.5, 23.5):
        c = QPointF(9 * ts, cy * ts)
        g = QRadialGradient(c, ts * 3.2)
        g.setColorAt(0, a_(acc, 0.10 + 0.012 * n))
        g.setColorAt(1, a_(acc, 0.0))
        p.setBrush(g)
        p.drawEllipse(c, ts * 3.2, ts * 3.2)
        p.setPen(QPen(a_(acc, 0.12 + 0.015 * n), max(1.0, ts * 0.07)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, ts * 1.6, ts * 1.6)
        if n >= 5:
            p.drawEllipse(c, ts * 2.2, ts * 2.2)
        f = QFont()
        f.setPixelSize(max(6, int(ts * 1.8)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(a_(acc, 0.14 + 0.012 * n))
        p.drawText(QRectF(c.x() - ts * 2, c.y() - ts * 1.2, ts * 4, ts * 2.4), int(Qt.AlignmentFlag.AlignCenter), "R")
        p.setPen(Qt.PenStyle.NoPen)
    # the frame along the long sides
    frame = {1: "#7A5532", 2: "#5E6168", 3: "#A97B3A", 4: "#BFD9EC", 5: "#C99A1E", 6: "#3A3E48", 7: "#2E3646",
             8: "#5A3F8F", 9: "#2B3A78", 10: "#5A1F7A"}[n]
    for x in (0.0, w - ts * 0.22):
        g = QLinearGradient(QPointF(x, 0), QPointF(x + ts * 0.22, 0))
        g.setColorAt(0, mx(C(frame), C("#000000"), 0.3))
        g.setColorAt(1, C(frame))
        p.setBrush(g)
        p.drawRect(QRectF(x, 0, ts * 0.22, h))
        if n >= 5:
            p.setBrush(a_(acc, 0.7))
            for k in range(8):
                p.drawEllipse(QPointF(x + ts * 0.11, (k + 0.5) * h / 8), ts * 0.09, ts * 0.09)
    p.restore()


def _deco(p: QPainter, n: int, x: float, y: float, ts: float, rnd: random.Random) -> None:
    s = ts * rnd.uniform(0.7, 1.1)
    p.setPen(Qt.PenStyle.NoPen)
    if n == 1:
        p.setBrush(C("#2F7A2A"))
        p.drawEllipse(QPointF(x, y), s * 0.6, s * 0.6)
        p.setBrush(C("#4FA63F"))
        p.drawEllipse(QPointF(x - s * 0.15, y - s * 0.15), s * 0.4, s * 0.4)
    elif n == 2:
        p.setBrush(C("#6E747C"))
        p.drawEllipse(QPointF(x, y), s * 0.55, s * 0.4)
        p.setBrush(C("#5E9A4A"))
        p.drawEllipse(QPointF(x - s * 0.1, y - s * 0.2), s * 0.35, s * 0.18)
    elif n == 3:
        p.setBrush(C("#B8864A"))
        p.drawRect(QRectF(x - s * 0.3, y - s * 0.3, s * 0.6, s * 0.6))
        p.setBrush(C("#E04848") if rnd.random() < 0.5 else C("#3FA2FF"))
        p.drawPolygon(QPolygonF([QPointF(x - s * 0.4, y - s * 0.3), QPointF(x + s * 0.4, y - s * 0.3), QPointF(x, y - s * 0.7)]))
    elif n == 4:
        p.setBrush(C("#F2F8FF"))
        p.drawEllipse(QPointF(x, y), s * 0.55, s * 0.45)
        p.setBrush(C("#BFD9EC"))
        p.drawEllipse(QPointF(x + s * 0.1, y + s * 0.1), s * 0.35, s * 0.25)
    elif n == 5:
        p.setBrush(C("#FFD34D"))
        for k in range(3):
            p.drawEllipse(QPointF(x + k * s * 0.12, y - k * s * 0.08), s * 0.25, s * 0.12)
    elif n == 6:
        p.setBrush(C("#3A3E48"))
        p.drawEllipse(QPointF(x, y), s * 0.45, s * 0.45)
        p.setBrush(C("#FF7A2E"))
        p.drawEllipse(QPointF(x, y), s * 0.12, s * 0.12)
    elif n == 7:
        p.setBrush(C("#2E3646"))
        p.drawRect(QRectF(x - s * 0.15, y - s * 0.6, s * 0.3, s * 0.9))
        p.setBrush(C("#8FB6FF"))
        p.drawPolygon(QPolygonF([QPointF(x + s * 0.15, y - s * 0.6), QPointF(x + s * 0.6, y - s * 0.45), QPointF(x + s * 0.15, y - s * 0.3)]))
    elif n == 8:
        p.setBrush(C("#B57BFF"))
        p.drawPolygon(QPolygonF([QPointF(x, y - s * 0.7), QPointF(x + s * 0.25, y), QPointF(x, y + s * 0.2),
                                 QPointF(x - s * 0.25, y)]))
        p.setBrush(C("#8EC9FF"))
        p.drawPolygon(QPolygonF([QPointF(x + s * 0.3, y - s * 0.4), QPointF(x + s * 0.45, y), QPointF(x + s * 0.2, y)]))
    elif n == 9:
        p.setBrush(C("#2B3A78"))
        p.drawEllipse(QPointF(x, y), s * 0.45, s * 0.45)
        p.setPen(QPen(C("#9FE7FF"), max(1.0, s * 0.06)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x, y), s * 0.3, s * 0.3)
        p.setPen(Qt.PenStyle.NoPen)
    else:
        g = QRadialGradient(QPointF(x, y), s * 0.6)
        g.setColorAt(0, C("#FFFFFF"))
        g.setColorAt(0.3, C("#FF4FD8"))
        g.setColorAt(1, a_(C("#3D7BFF"), 0))
        p.setBrush(g)
        p.drawEllipse(QPointF(x, y), s * 0.6, s * 0.6)


class Ambient:
    """The moving extras of an arena (a few dozen at most; half with Lighter effects): butterflies, birds,
    shimmer, snow, glints, sparks, rain and lightning, pulsing crystals, shooting stars, the core's rings."""

    def __init__(self, n: int, lite: bool = False) -> None:
        self.n = n
        self.lite = lite
        rnd = random.Random(n)
        cnt = {1: 10, 2: 10, 3: 14, 4: 50, 5: 18, 6: 24, 7: 60, 8: 18, 9: 30, 10: 26}[n]
        if lite:
            cnt //= 3
        self.parts = [[rnd.random(), rnd.random(), rnd.uniform(0.5, 1.5), rnd.random()] for _ in range(cnt)]
        self.flash = 0.0
        self.next_flash = 4.0
        self.t = 0.0

    def step(self, dt: float) -> None:
        self.t += dt
        if self.n == 7:
            self.next_flash -= dt
            if self.next_flash <= 0:
                self.flash = 1.0
                self.next_flash = random.uniform(5, 11)
            self.flash = max(0.0, self.flash - dt * 2.5)

    def draw(self, p: QPainter, w: float, h: float, ts: float) -> None:
        n, t = self.n, self.t
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        if n == 1:                                    # butterflies
            for x, y, s, ph in self.parts:
                xx = (x * w + math.sin(t * 0.7 * s + ph * 6) * ts * 3) % w
                yy = (y * h + math.cos(t * 0.5 * s + ph * 6) * ts * 2) % h
                fl = abs(math.sin(t * 9 * s + ph * 10))
                p.setBrush(QColor(255, 236, 120, 200))
                p.drawEllipse(QPointF(xx - ts * 0.12 * fl, yy), ts * 0.12 * fl, ts * 0.1)
                p.drawEllipse(QPointF(xx + ts * 0.12 * fl, yy), ts * 0.12 * fl, ts * 0.1)
        elif n == 2:                                  # birds overhead and dust
            for x, y, s, ph in self.parts:
                xx = ((x + t * 0.03 * s) % 1.2 - 0.1) * w
                yy = y * h * 0.9
                p.setPen(QPen(QColor(30, 30, 30, 120), max(1.0, ts * 0.06)))
                wing = math.sin(t * 8 * s + ph * 9) * ts * 0.15
                p.drawLine(QPointF(xx - ts * 0.25, yy - wing), QPointF(xx, yy))
                p.drawLine(QPointF(xx, yy), QPointF(xx + ts * 0.25, yy - wing))
            p.setPen(Qt.PenStyle.NoPen)
        elif n == 3:                                  # lanterns along the sides, glowing
            for x, y, s, ph in self.parts:
                xx = (0.3 if x < 0.5 else 17.7) * ts
                yy = y * h
                a = 0.5 + 0.5 * math.sin(t * 2 * s + ph * 7)
                g = QRadialGradient(QPointF(xx, yy), ts * 0.7)
                g.setColorAt(0, QColor(255, 190, 80, int(160 * a)))
                g.setColorAt(1, QColor(255, 190, 80, 0))
                p.setBrush(g)
                p.drawEllipse(QPointF(xx, yy), ts * 0.7, ts * 0.7)
        elif n == 4:                                  # snow
            for x, y, s, ph in self.parts:
                xx = (x * w + math.sin(t + ph * 6) * ts * 0.5) % w
                yy = ((y + t * 0.05 * s) % 1.0) * h
                p.setBrush(QColor(255, 255, 255, 190))
                p.drawEllipse(QPointF(xx, yy), ts * 0.07 * s, ts * 0.07 * s)
        elif n == 5:                                  # coins glinting
            for x, y, s, ph in self.parts:
                a = max(0.0, math.sin(t * 1.6 * s + ph * 9)) ** 6
                if a < 0.05:
                    continue
                xx, yy = x * w, y * h
                p.setBrush(QColor(255, 240, 170, int(230 * a)))
                p.drawPolygon(QPolygonF([QPointF(xx, yy - ts * 0.3 * a), QPointF(xx + ts * 0.06, yy), QPointF(xx, yy + ts * 0.3 * a),
                                         QPointF(xx - ts * 0.06, yy)]))
                p.drawPolygon(QPolygonF([QPointF(xx - ts * 0.3 * a, yy), QPointF(xx, yy + ts * 0.06), QPointF(xx + ts * 0.3 * a, yy),
                                         QPointF(xx, yy - ts * 0.06)]))
        elif n == 6:                                  # sparks rising from the lava, the grates breathing heat
            for k, (cx, cy) in enumerate(((9.0, 12.0), (9.0, 20.0), (5.5, 5.0), (12.5, 5.0), (5.5, 27.0), (12.5, 27.0))):
                a = 0.5 + 0.5 * math.sin(t * 1.7 + k * 1.3)
                g = QRadialGradient(QPointF(cx * ts, cy * ts), ts * 1.6)
                g.setColorAt(0, QColor(255, 140, 50, int(70 * a)))
                g.setColorAt(1, QColor(255, 140, 50, 0))
                p.setBrush(g)
                p.drawEllipse(QPointF(cx * ts, cy * ts), ts * 1.6, ts * 1.6)
            for x, y, s, ph in self.parts:
                k = (t * 0.35 * s + ph) % 1.0
                xx = x * w + math.sin(k * 8 + ph * 5) * ts * 0.4
                yy = 16 * ts - (k - 0.5) * ts * 6
                p.setBrush(QColor(255, 160, 60, int(220 * (1 - abs(k - 0.5) * 2))))
                p.drawEllipse(QPointF(xx, yy), ts * 0.06, ts * 0.06)
        elif n == 7:                                  # rain and lightning
            p.setPen(QPen(QColor(180, 205, 255, 110), max(1.0, ts * 0.04)))
            for x, y, s, ph in self.parts:
                xx = (x * w + t * ts * 3 * s) % w
                yy = ((y + t * 0.9 * s) % 1.0) * h
                p.drawLine(QPointF(xx, yy), QPointF(xx - ts * 0.15, yy + ts * 0.55))
            p.setPen(Qt.PenStyle.NoPen)
            if self.flash > 0:
                p.fillRect(QRectF(0, 0, w, h), QColor(220, 230, 255, int(90 * self.flash)))
        elif n == 8:                                  # crystals pulsing to a beat, spores
            beat = 0.5 + 0.5 * math.sin(t * 2.4)
            for x, y, s, ph in self.parts:
                xx = (0.4 if x < 0.5 else 17.6) * ts
                yy = y * h
                g = QRadialGradient(QPointF(xx, yy), ts * 1.1)
                g.setColorAt(0, QColor(192, 140, 255, int(130 * beat)))
                g.setColorAt(1, QColor(192, 140, 255, 0))
                p.setBrush(g)
                p.drawEllipse(QPointF(xx, yy), ts * 1.1, ts * 1.1)
                sx = (x * w + math.sin(t * 0.4 + ph * 7) * ts) % w
                sy = ((y - t * 0.02 * s) % 1.0) * h
                p.setBrush(QColor(220, 200, 255, 120))
                p.drawEllipse(QPointF(sx, sy), ts * 0.05, ts * 0.05)
        elif n == 9:                                  # shooting stars and twinkles
            for x, y, s, ph in self.parts:
                a = 0.3 + 0.7 * abs(math.sin(t * s + ph * 9))
                p.setBrush(QColor(255, 255, 255, int(160 * a)))
                p.drawEllipse(QPointF(x * w, y * h), ts * 0.04, ts * 0.04)
            k = (t * 0.25) % 1.0
            if k < 0.35:
                f = k / 0.35
                sx, sy = w * (0.1 + 0.8 * f), h * (0.05 + 0.25 * f)
                gl = QLinearGradient(QPointF(sx, sy), QPointF(sx - ts * 3, sy - ts * 1.0))
                gl.setColorAt(0, QColor(255, 255, 255, 220))
                gl.setColorAt(1, QColor(159, 231, 255, 0))
                p.setPen(QPen(QBrush(gl), max(1.5, ts * 0.1), cap=Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(sx, sy), QPointF(sx - ts * 3, sy - ts * 1.0))
                p.setPen(Qt.PenStyle.NoPen)
        else:                                         # the core: rings, drifting motes, pulses up the conduits
            for k in range(8):
                lx = 3.5 if k % 2 == 0 else 14.5
                f = (t * 0.22 + k * 0.137) % 1.0
                yy = (2.0 + f * 12.6) if k < 4 else (30.0 - f * 12.6)
                g = QRadialGradient(QPointF(lx * ts, yy * ts), ts * 0.5)
                g.setColorAt(0, QColor(255, 255, 255, 200))
                g.setColorAt(0.4, QColor(255, 79, 216, 140))
                g.setColorAt(1, QColor(255, 79, 216, 0))
                p.setBrush(g)
                p.drawEllipse(QPointF(lx * ts, yy * ts), ts * 0.5, ts * 0.5)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for k in range(3):
                rr = (ts * (6 + k * 4) + t * ts * 1.5) % (ts * 18)
                p.setPen(QPen(QColor(255, 79, 216, int(70 * (1 - rr / (ts * 18)))), max(1.0, ts * 0.08)))
                p.drawEllipse(QPointF(w / 2, h / 2), rr, rr * 0.55)
            p.setPen(Qt.PenStyle.NoPen)
            for x, y, s, ph in self.parts:
                ang = t * 0.3 * s + ph * 6.28
                xx = w / 2 + math.cos(ang) * w * 0.45 * x
                yy = h / 2 + math.sin(ang) * h * 0.4 * y
                p.setBrush(QColor(255, 140, 240, 150) if ph < 0.5 else QColor(120, 170, 255, 150))
                p.drawEllipse(QPointF(xx, yy), ts * 0.06, ts * 0.06)
        p.restore()


_ARENA_PM = {}


def paint_arena_card(p: QPainter, r: QRectF, n: int, t: float, locked: bool = False, dev: float = 1.0,
                     wide: bool = False) -> None:
    """A window on arena n itself: its river and bridges with a tower each side, its moving extras, and when it is
    still locked, a dimmed look with a small padlock (so you can see what is coming)."""
    a = ARENAS[n - 1]
    ts = r.width() / 14.0 if not wide else r.height() / 8.2
    key = (n, round(ts, 2), round(dev, 2))
    pm = _ARENA_PM.get(key)
    if pm is None:
        if len(_ARENA_PM) > 40:
            _ARENA_PM.clear()
        pm = arena_floor(n, 18 * ts, 32 * ts, ts, dev)
        _ARENA_PM[key] = pm
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(r, r.height() * 0.1, r.height() * 0.1)
    p.setClipPath(clip)
    ox = r.left() - 2.0 * ts if not wide else r.center().x() - 9.0 * ts
    oy = r.top() + r.height() / 2 - 16.0 * ts
    if wide:                                           # the sides beyond the board: the arena's colours, darker
        a2 = ARENAS[n - 1]
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, mx(C(a2["ground"][1]), C("#000000"), 0.65))
        g.setColorAt(0.5, mx(C(a2["ground"][0]), C("#000000"), 0.35))
        g.setColorAt(1, mx(C(a2["ground"][1]), C("#000000"), 0.65))
        p.fillRect(r, g)
    p.drawPixmap(QPointF(ox, oy), pm)
    amb = Ambient(n, lite=True)
    amb.t = t
    p.save()
    p.translate(ox, oy)
    amb.draw(p, 18 * ts, 32 * ts, ts)
    p.restore()
    draw_tower(p, "princess", ox + 3.5 * ts, oy + 13.0 * ts, ts * 0.8, 1, n, t)
    draw_tower(p, "princess", ox + 14.5 * ts, oy + 13.0 * ts, ts * 0.8, 1, n, t)
    draw_tower(p, "princess", ox + 3.5 * ts, oy + 19.4 * ts, ts * 0.8, 0, n, t)
    draw_tower(p, "princess", ox + 14.5 * ts, oy + 19.4 * ts, ts * 0.8, 0, n, t)
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor(0, 0, 0, 0))
    g.setColorAt(1, QColor(0, 0, 0, 90))
    p.fillRect(r, g)
    if locked:
        p.fillRect(r, QColor(10, 8, 16, 120))
        _lock(p, QPointF(r.right() - r.height() * 0.16, r.top() + r.height() * 0.2), r.height() * 0.08)
    p.restore()
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(a_(C(a["accent"]), 0.35 if locked else 0.8), 1.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), r.height() * 0.1, r.height() * 0.1)
    p.restore()


# ------------------------------------------------------------------------------------------------ Arenas 6-10 (14.0)
# The high arenas each get a floor with real structure, props along the sides and a river of their own, so the
# climb keeps looking new. Everything here is drawn once into the cached floor; the moving parts are in Ambient.

def _glow(p: QPainter, c: QPointF, r: float, col: QColor, a: float) -> None:
    g = QRadialGradient(c, r)
    g.setColorAt(0, a_(col, a))
    g.setColorAt(1, a_(col, 0.0))
    p.setBrush(g)
    p.drawEllipse(c, r, r)


def _hazard(p: QPainter, r: QRectF, ts: float) -> None:
    """Yellow and black stripes inside r."""
    p.save()
    p.setClipRect(r)
    p.fillRect(r, C("#E8B21E"))
    p.setBrush(C("#1B1C20"))
    step = ts * 0.5
    x = r.left() - r.height()
    while x < r.right() + r.height():
        p.drawPolygon(QPolygonF([QPointF(x, r.bottom()), QPointF(x + step * 0.5, r.bottom()),
                                 QPointF(x + step * 0.5 + r.height(), r.top()), QPointF(x + r.height(), r.top())]))
        x += step
    p.restore()


def _floor_hi(p: QPainter, n: int, w: float, h: float, ts: float, g1: QColor, g2: QColor, acc: QColor, rnd) -> None:
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    lw = max(1.0, ts * 0.05)
    if n == 6:                                             # Neon Foundry: tread plates, molten gutters, grates
        for ty in range(0, 32, 2):
            for tx in range(0, 18, 3):
                r = QRectF(tx * ts + 1.5, ty * ts + 1.5, 3 * ts - 3, 2 * ts - 3)
                gr = QLinearGradient(r.topLeft(), r.bottomRight())
                gr.setColorAt(0, mx(g2, C("#FFFFFF"), 0.10))
                gr.setColorAt(1, mx(g2, C("#000000"), 0.15))
                p.setBrush(gr)
                p.drawRect(r)
                p.setPen(QPen(a_(C("#FFFFFF"), 0.06), lw))          # diamond tread
                for i in range(6):
                    for j in range(4):
                        cx = r.left() + (i + 0.5 + (j % 2) * 0.5) * r.width() / 6.5
                        cy = r.top() + (j + 0.5) * r.height() / 4
                        if (i + j) % 2:
                            p.drawLine(QPointF(cx - ts * 0.12, cy + ts * 0.06), QPointF(cx + ts * 0.12, cy - ts * 0.06))
                        else:
                            p.drawLine(QPointF(cx - ts * 0.12, cy - ts * 0.06), QPointF(cx + ts * 0.12, cy + ts * 0.06))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(a_(C("#B7BDC8"), 0.55))
                for qx, qy in ((r.left() + ts * 0.15, r.top() + ts * 0.15), (r.right() - ts * 0.15, r.top() + ts * 0.15),
                               (r.left() + ts * 0.15, r.bottom() - ts * 0.15), (r.right() - ts * 0.15, r.bottom() - ts * 0.15)):
                    p.drawEllipse(QPointF(qx, qy), ts * 0.07, ts * 0.07)
        for x0 in (0.22, 17.0):                            # molten gutters down both sides, under grates
            r = QRectF(x0 * ts, 0, 0.78 * ts, h)
            gr = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
            gr.setColorAt(0, C("#7A1A06"))
            gr.setColorAt(0.5, C("#FF8A2E"))
            gr.setColorAt(1, C("#7A1A06"))
            p.setBrush(gr)
            p.drawRect(r)
            p.setBrush(a_(C("#FFE08A"), 0.55))
            for _ in range(40):
                yy = rnd.uniform(0, h)
                p.drawEllipse(QPointF(r.center().x() + rnd.uniform(-0.2, 0.2) * ts, yy), ts * 0.12, ts * 0.04)
            p.setBrush(C("#2A2C33"))
            y = 0.0
            while y < h:
                p.drawRect(QRectF(r.left(), y, r.width(), ts * 0.12))
                y += ts * 0.45
        for y0 in (0.0, 31.55):                            # hazard stripes at both back walls
            _hazard(p, QRectF(ts, y0 * ts, w - 2 * ts, 0.45 * ts), ts)
        for cx, cy in ((9.0, 12.0), (9.0, 20.0), (5.5, 5.0), (12.5, 5.0), (5.5, 27.0), (12.5, 27.0)):   # glowing floor grates
            c = QPointF(cx * ts, cy * ts)
            _glow(p, c, ts * 1.4, C("#FF7A2E"), 0.45)
            r = QRectF(c.x() - ts * 0.75, c.y() - ts * 0.5, ts * 1.5, ts * 1.0)
            p.setBrush(C("#17181C"))
            p.drawRoundedRect(r, ts * 0.12, ts * 0.12)
            p.setBrush(a_(C("#FF9A3E"), 0.85))
            for k in range(5):
                p.drawRect(QRectF(r.left() + ts * 0.12 + k * ts * 0.27, r.top() + ts * 0.15, ts * 0.12, r.height() - ts * 0.3))
        p.setPen(QPen(a_(C("#2EE6FF"), 0.55), max(1.5, ts * 0.09)))       # neon tubes on the lane edges
        for y in (8.0, 24.0):
            p.drawLine(QPointF(1.3 * ts, y * ts), QPointF(5.5 * ts, y * ts))
            p.drawLine(QPointF(12.5 * ts, y * ts), QPointF(16.7 * ts, y * ts))
        p.setPen(Qt.PenStyle.NoPen)
    elif n == 7:                                           # Storm Spire: cut stone, rune circles, scorched cracks
        for ty in range(0, 32):
            off = rnd.uniform(0, 1.2)
            x = -off * ts
            while x < w:
                bw = rnd.uniform(1.2, 2.4) * ts
                r = QRectF(x + 1, ty * ts + 1, bw - 2, ts - 2)
                p.setBrush(mx(g2, C("#000000") if rnd.random() < 0.5 else C("#9FB4D8"), rnd.uniform(0.0, 0.18)))
                p.drawRoundedRect(r, ts * 0.08, ts * 0.08)
                p.setBrush(a_(C("#FFFFFF"), 0.05))
                p.drawRect(QRectF(r.left(), r.top(), r.width(), ts * 0.12))
                x += bw
        for _ in range(22):                                # puddles with a sky reflection
            cx, cy = rnd.uniform(1.5, 16.5) * ts, rnd.uniform(1, 31) * ts
            if 13.5 * ts < cy < 18.5 * ts:
                continue
            rw, rh = ts * rnd.uniform(0.7, 1.6), ts * rnd.uniform(0.25, 0.5)
            gr = QLinearGradient(QPointF(cx, cy - rh), QPointF(cx, cy + rh))
            gr.setColorAt(0, a_(C("#BFD4FF"), 0.35))
            gr.setColorAt(1, a_(C("#3E5A8F"), 0.25))
            p.setBrush(gr)
            p.drawEllipse(QPointF(cx, cy), rw, rh)
        p.setBrush(Qt.BrushStyle.NoBrush)                  # lightning scorch: glowing branching cracks
        for _ in range(9):
            x, y = rnd.uniform(2, 16) * ts, rnd.uniform(1.5, 30.5) * ts
            if 13 * ts < y < 19 * ts:
                continue
            for width, col in ((ts * 0.22, a_(C("#8FB6FF"), 0.18)), (ts * 0.07, a_(C("#E6F0FF"), 0.55))):
                p.setPen(QPen(col, width, cap=Qt.PenCapStyle.RoundCap))
                r2 = random.Random(int(x * 7 + y * 13))
                px, py = x, y
                for _k in range(5):
                    nx, ny = px + r2.uniform(-0.8, 0.8) * ts, py + r2.uniform(0.3, 0.8) * ts
                    p.drawLine(QPointF(px, py), QPointF(nx, ny))
                    if r2.random() < 0.4:
                        p.drawLine(QPointF(nx, ny), QPointF(nx + r2.uniform(-0.6, 0.6) * ts, ny + r2.uniform(0.2, 0.5) * ts))
                    px, py = nx, ny
        for cy in (8.5, 23.5):                             # engraved rune circles around each crest
            c = QPointF(9 * ts, cy * ts)
            p.setPen(QPen(a_(C("#8FB6FF"), 0.35), max(1.0, ts * 0.08)))
            p.drawEllipse(c, ts * 3.4, ts * 3.4)
            p.setPen(QPen(a_(C("#8FB6FF"), 0.22), max(1.0, ts * 0.05)))
            p.drawEllipse(c, ts * 2.9, ts * 2.9)
            for k in range(12):
                a = k * math.pi / 6
                q = QPointF(c.x() + math.cos(a) * ts * 3.15, c.y() + math.sin(a) * ts * 3.15)
                p.drawLine(QPointF(q.x() - ts * 0.12, q.y() - ts * 0.12), QPointF(q.x() + ts * 0.05, q.y()))
                p.drawLine(QPointF(q.x() + ts * 0.05, q.y()), QPointF(q.x() - ts * 0.08, q.y() + ts * 0.14))
        p.setPen(Qt.PenStyle.NoPen)
    elif n == 8:                                           # Crystal Caverns: cave rock, glowing veins, mushrooms
        for _ in range(420):
            cx, cy = rnd.uniform(0, w), rnd.uniform(0, h)
            p.setBrush(a_(mx(g2, C("#000000") if rnd.random() < 0.6 else C("#6A5AA8"), rnd.uniform(0.05, 0.35)), 0.55))
            p.drawEllipse(QPointF(cx, cy), ts * rnd.uniform(0.3, 1.1), ts * rnd.uniform(0.2, 0.7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for _ in range(8):                                 # crystal veins: jagged and glowing
            x, y = rnd.uniform(1, 17) * ts, rnd.uniform(1, 31) * ts
            if 13 * ts < y < 19 * ts:
                continue
            pts = [QPointF(x, y)]
            for _k in range(7):
                pts.append(QPointF(pts[-1].x() + rnd.uniform(-1.0, 1.0) * ts, pts[-1].y() + rnd.uniform(-0.6, 0.6) * ts))
            for width, col in ((ts * 0.35, a_(acc, 0.14)), (ts * 0.12, a_(acc, 0.45)), (ts * 0.04, a_(C("#FFFFFF"), 0.7))):
                p.setPen(QPen(col, width, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
                p.drawPolyline(QPolygonF(pts))
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(26):                                # glowing mushrooms in clumps
            cx, cy = rnd.uniform(1.2, 16.8) * ts, rnd.uniform(1, 31) * ts
            if 13.5 * ts < cy < 18.5 * ts or abs(cx - 9 * ts) < 2 * ts:
                continue
            col = C(rnd.choice(("#5CF2E0", "#7FD4FF", "#C08CFF")))
            _glow(p, QPointF(cx, cy), ts * 0.7, col, 0.3)
            for k in range(rnd.randint(2, 4)):
                mx_, my_ = cx + rnd.uniform(-0.3, 0.3) * ts, cy + rnd.uniform(-0.2, 0.2) * ts
                s = ts * rnd.uniform(0.12, 0.22)
                p.setBrush(C("#E8E0FF"))
                p.drawRect(QRectF(mx_ - s * 0.2, my_, s * 0.4, s * 0.9))
                p.setBrush(col)
                p.drawChord(QRectF(mx_ - s, my_ - s * 0.7, s * 2, s * 1.4), 0, 180 * 16)
        for cx, cy in ((4.5, 2.2), (13.5, 2.2), (4.5, 29.8), (13.5, 29.8)):      # crystal pools behind the towers
            c = QPointF(cx * ts, cy * ts)
            gr = QRadialGradient(c, ts * 1.2)
            gr.setColorAt(0, a_(C("#E0C8FF"), 0.7))
            gr.setColorAt(1, a_(acc, 0.15))
            p.setBrush(gr)
            p.drawEllipse(c, ts * 1.2, ts * 0.6)
    elif n == 9:                                           # Starfall Observatory: marble, brass astrolabes, star windows
        for ty in range(0, 32, 2):
            for tx in range(0, 18, 2):
                r = QRectF(tx * ts + 1, ty * ts + 1, 2 * ts - 2, 2 * ts - 2)
                dark = (tx // 2 + ty // 2) % 2
                gr = QLinearGradient(r.topLeft(), r.bottomRight())
                base = C("#4A5384") if not dark else C("#2C3460")
                gr.setColorAt(0, mx(base, C("#FFFFFF"), 0.12))
                gr.setColorAt(1, mx(base, C("#000000"), 0.12))
                p.setBrush(gr)
                p.drawRect(r)
                p.setPen(QPen(a_(C("#B8C2EE") if not dark else C("#6A7AC8"), 0.3), max(1.0, ts * 0.03)))
                vx = r.left() + rnd.uniform(0.2, 0.8) * r.width()
                p.drawPolyline(QPolygonF([QPointF(vx, r.top()), QPointF(vx + rnd.uniform(-0.4, 0.4) * ts, r.center().y()),
                                          QPointF(vx + rnd.uniform(-0.6, 0.6) * ts, r.bottom())]))
                p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(a_(C("#0B1020"), 0.25))                 # a little darker so units still stand out
        p.drawRect(QRectF(0, 0, w, h))
        for x0 in (0.22, 16.9):                            # tall windows full of stars on both sides
            r = QRectF(x0 * ts, 0, 0.88 * ts, h)
            gr = QLinearGradient(QPointF(0, 0), QPointF(0, h))
            gr.setColorAt(0, C("#0A1030"))
            gr.setColorAt(0.5, C("#1B2A66"))
            gr.setColorAt(1, C("#0A1030"))
            p.setBrush(gr)
            p.drawRect(r)
            for _ in range(70):
                p.setBrush(a_(C("#FFFFFF"), rnd.uniform(0.3, 0.9)))
                p.drawEllipse(QPointF(rnd.uniform(r.left(), r.right()), rnd.uniform(0, h)), ts * 0.03, ts * 0.03)
            p.setBrush(C("#B08A3E"))
            y = 0.0
            while y < h:
                p.drawRect(QRectF(r.left(), y, r.width(), ts * 0.1))
                y += ts * 2.0
        p.setBrush(Qt.BrushStyle.NoBrush)                  # brass astrolabes around each crest
        for cy in (8.5, 23.5):
            c = QPointF(9 * ts, cy * ts)
            for rr, al in ((3.6, 0.7), (3.2, 0.45), (2.6, 0.3)):
                p.setPen(QPen(a_(C("#D8B25A"), al), max(1.0, ts * 0.07)))
                p.drawEllipse(c, rr * ts, rr * ts)
            p.setPen(QPen(a_(C("#D8B25A"), 0.6), max(1.0, ts * 0.04)))
            for k in range(36):
                a = k * math.pi / 18
                r0 = 3.2 if k % 3 else 2.95
                p.drawLine(QPointF(c.x() + math.cos(a) * r0 * ts, c.y() + math.sin(a) * r0 * ts),
                           QPointF(c.x() + math.cos(a) * 3.6 * ts, c.y() + math.sin(a) * 3.6 * ts))
            p.setPen(QPen(a_(C("#9FE7FF"), 0.35), max(1.0, ts * 0.05)))   # the ecliptic, tilted
            p.drawEllipse(QRectF(c.x() - 3.4 * ts, c.y() - 1.3 * ts, 6.8 * ts, 2.6 * ts))
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(4):                             # four little planets on the rings
                a = k * 1.7 + cy
                p.setBrush(C(("#FFB020", "#9FE7FF", "#FF8AC8", "#B9F27C")[k]))
                p.drawEllipse(QPointF(c.x() + math.cos(a) * 3.2 * ts, c.y() + math.sin(a) * 3.2 * ts), ts * 0.14, ts * 0.14)
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(a_(C("#D8B25A"), 0.35), max(1.0, ts * 0.05)))      # brass meridian lines along the lanes
        for lx in (3.5, 14.5):
            p.drawLine(QPointF(lx * ts, 1.5 * ts), QPointF(lx * ts, 13.5 * ts))
            p.drawLine(QPointF(lx * ts, 18.5 * ts), QPointF(lx * ts, 30.5 * ts))
        p.setPen(Qt.PenStyle.NoPen)
    else:                                                  # The Rubenium Core: reactor plating, circuits, conduits
        for ty in range(0, 32, 2):
            for tx in range(0, 18, 2):
                r = QRectF(tx * ts + 1, ty * ts + 1, 2 * ts - 2, 2 * ts - 2)
                p.setBrush(mx(g2, C("#2A1540"), rnd.uniform(0.0, 0.5)))
                p.drawRect(r)
                p.setBrush(a_(C("#FFFFFF"), 0.035))
                p.drawRect(QRectF(r.left(), r.top(), r.width(), ts * 0.1))
        p.setBrush(Qt.BrushStyle.NoBrush)                  # circuit traces with nodes
        for _ in range(46):
            x, y = round(rnd.uniform(1, 17)) * ts, round(rnd.uniform(1, 31)) * ts
            if 13.5 * ts < y < 18.5 * ts:
                continue
            col = C("#FF4FD8") if rnd.random() < 0.55 else C("#3D7BFF")
            pts = [QPointF(x, y)]
            for _k in range(rnd.randint(2, 4)):
                if rnd.random() < 0.5:
                    pts.append(QPointF(pts[-1].x() + rnd.choice((-1, 1)) * rnd.randint(1, 3) * ts * 0.5, pts[-1].y()))
                else:
                    pts.append(QPointF(pts[-1].x(), pts[-1].y() + rnd.choice((-1, 1)) * rnd.randint(1, 3) * ts * 0.5))
            p.setPen(QPen(a_(col, 0.18), ts * 0.2, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline(QPolygonF(pts))
            p.setPen(QPen(a_(col, 0.6), max(1.0, ts * 0.05), cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline(QPolygonF(pts))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(a_(mx(col, C("#FFFFFF"), 0.4), 0.8))
            p.drawEllipse(pts[-1], ts * 0.09, ts * 0.09)
            p.setBrush(Qt.BrushStyle.NoBrush)
        for lx in (3.5, 14.5):                             # energy conduits from the King to the river, under each lane
            for y0, y1 in ((2.0, 14.6), (17.4, 30.0)):
                r = QRectF((lx - 0.28) * ts, y0 * ts, 0.56 * ts, (y1 - y0) * ts)
                gr = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
                gr.setColorAt(0, a_(C("#3D7BFF"), 0.15))
                gr.setColorAt(0.5, a_(C("#FF4FD8"), 0.45))
                gr.setColorAt(1, a_(C("#3D7BFF"), 0.15))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(gr)
                p.drawRoundedRect(r, ts * 0.2, ts * 0.2)
                p.setBrush(a_(C("#1A0F2A"), 0.9))
                y = r.top() + ts * 0.6
                while y < r.bottom() - ts * 0.3:
                    p.drawRect(QRectF(r.left(), y, r.width(), ts * 0.1))
                    y += ts * 1.2
        p.setBrush(Qt.BrushStyle.NoBrush)                  # segmented reactor rings around each crest
        for cy in (8.5, 23.5):
            c = QPointF(9 * ts, cy * ts)
            for rr, segs, col in ((3.5, 16, C("#FF4FD8")), (2.9, 10, C("#3D7BFF"))):
                p.setPen(QPen(a_(col, 0.5), ts * 0.18, cap=Qt.PenCapStyle.FlatCap))
                box = QRectF(c.x() - rr * ts, c.y() - rr * ts, 2 * rr * ts, 2 * rr * ts)
                span = 360 / segs
                for k in range(segs):
                    p.drawArc(box, int((k * span + 3) * 16), int((span - 6) * 16))
        p.setPen(Qt.PenStyle.NoPen)
        for y0 in (14.35, 17.25):                          # warning chevrons along the river banks
            for k in range(36):
                x = k * 0.5 * ts
                p.setBrush(a_(C("#FF4FD8") if k % 2 else C("#1A0F2A"), 0.75))
                p.drawPolygon(QPolygonF([QPointF(x, y0 * ts), QPointF(x + 0.25 * ts, (y0 + 0.2) * ts),
                                         QPointF(x + 0.5 * ts, y0 * ts), QPointF(x + 0.5 * ts, (y0 + 0.2) * ts),
                                         QPointF(x + 0.25 * ts, (y0 + 0.4) * ts), QPointF(x, (y0 + 0.2) * ts)]))
    p.restore()


def _river_hi(p: QPainter, n: int, w: float, ts: float, rnd) -> None:
    """The special rivers of Arenas 6-10, drawn over the plain band."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    top, bot = 15 * ts, 17 * ts
    if n == 6:                                             # lava with a dark cooling crust
        for _ in range(28):
            x, y = rnd.uniform(0, w), rnd.uniform(15.2, 16.8) * ts
            pts = [QPointF(x + math.cos(a) * ts * rnd.uniform(0.3, 0.7), y + math.sin(a) * ts * rnd.uniform(0.15, 0.3))
                   for a in (0.2, 1.3, 2.4, 3.3, 4.4, 5.5)]
            p.setBrush(a_(C("#3A1408"), 0.75))
            p.drawPolygon(QPolygonF(pts))
        for _ in range(30):
            _glow(p, QPointF(rnd.uniform(0, w), rnd.uniform(15.3, 16.7) * ts), ts * 0.35, C("#FFE08A"), 0.6)
    elif n == 7:                                           # a storm channel: white caps and a lightning streak
        p.setBrush(a_(C("#E6F0FF"), 0.55))
        for _ in range(50):
            x, y = rnd.uniform(0, w), rnd.uniform(15.2, 16.8) * ts
            p.drawChord(QRectF(x, y, ts * rnd.uniform(0.4, 0.9), ts * 0.25), 0, 180 * 16)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(a_(C("#BFD4FF"), 0.6), max(1.0, ts * 0.06)))
        pts = [QPointF(0, 16 * ts)]
        while pts[-1].x() < w:
            pts.append(QPointF(pts[-1].x() + ts * rnd.uniform(0.5, 1.0), 16 * ts + rnd.uniform(-0.5, 0.5) * ts))
        p.drawPolyline(QPolygonF(pts))
    elif n == 8:                                           # a crystal-choked stream: shards sticking out
        for _ in range(24):
            x = rnd.uniform(0, w)
            if any(abs(x - bx * ts) < 1.7 * ts for bx in (3.5, 14.5)):
                continue
            y = rnd.choice((top + ts * 0.15, bot - ts * 0.15))
            s = ts * rnd.uniform(0.3, 0.6)
            up = -1 if y > 16 * ts else 1
            p.setBrush(C("#D8B8FF"))
            p.drawPolygon(QPolygonF([QPointF(x - s * 0.35, y), QPointF(x, y + up * s * 1.4), QPointF(x + s * 0.35, y)]))
            p.setBrush(a_(C("#FFFFFF"), 0.6))
            p.drawPolygon(QPolygonF([QPointF(x - s * 0.1, y), QPointF(x, y + up * s * 1.2), QPointF(x + s * 0.08, y)]))
    elif n == 9:                                           # a river of starlight
        for _ in range(140):
            p.setBrush(a_(C("#FFFFFF"), rnd.uniform(0.3, 0.95)))
            p.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(15.15, 16.85) * ts), ts * 0.035, ts * 0.035)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(a_(C("#FFFFFF"), 0.3), max(1.0, ts * 0.04)))
        for k in range(3):
            path = QPainterPath()
            path.moveTo(0, (15.5 + k * 0.5) * ts)
            for i in range(37):
                path.lineTo(i * 0.5 * ts, (15.5 + k * 0.5) * ts + math.sin(i * 0.7 + k * 2) * ts * 0.12)
            p.drawPath(path)
    else:                                                  # the core beam: a hot white centre between pink and blue
        gr = QLinearGradient(QPointF(0, top), QPointF(0, bot))
        gr.setColorAt(0, a_(C("#3D7BFF"), 0.0))
        gr.setColorAt(0.5, a_(C("#FFFFFF"), 0.85))
        gr.setColorAt(1, a_(C("#3D7BFF"), 0.0))
        p.setBrush(gr)
        p.drawRect(QRectF(0, 15.7 * ts, w, 0.6 * ts))
        p.setBrush(a_(C("#FF4FD8"), 0.7))
        for k in range(10):
            p.drawEllipse(QPointF((k + 0.5) * w / 10, 16 * ts), ts * 0.12, ts * 0.12)
    p.restore()


def _prop_hi(p: QPainter, n: int, x: float, y: float, ts: float, side: int, rnd: random.Random) -> None:
    """Bigger props along the sides of Arenas 6-10 (in the 1-tile margin, never on the lanes)."""
    s = ts * rnd.uniform(0.85, 1.1)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    if n == 6:                                             # a crucible pouring, or a pipe with a valve
        if rnd.random() < 0.5:
            _glow(p, QPointF(x, y), s * 1.0, C("#FF7A2E"), 0.45)
            p.setBrush(C("#3A3E48"))
            p.drawRoundedRect(QRectF(x - s * 0.45, y - s * 0.35, s * 0.9, s * 0.7), s * 0.15, s * 0.15)
            p.setBrush(C("#FF9A3E"))
            p.drawEllipse(QPointF(x, y - s * 0.3), s * 0.36, s * 0.12)
            p.setBrush(C("#FFE08A"))
            p.drawEllipse(QPointF(x, y - s * 0.3), s * 0.18, s * 0.06)
        else:
            p.setBrush(C("#5A6070"))
            p.drawRoundedRect(QRectF(x - s * 0.15, y - s * 0.8, s * 0.3, s * 1.6), s * 0.1, s * 0.1)
            p.setBrush(C("#2EE6FF"))
            p.drawEllipse(QPointF(x, y), s * 0.25, s * 0.25)
            p.setBrush(C("#1B1C20"))
            p.drawRect(QRectF(x - s * 0.22, y - s * 0.04, s * 0.44, s * 0.08))
    elif n == 7:                                           # a lightning rod with a glowing tip, or a torn banner
        if rnd.random() < 0.6:
            p.setBrush(C("#B87333"))
            p.drawRect(QRectF(x - s * 0.06, y - s * 0.9, s * 0.12, s * 1.2))
            p.setBrush(C("#2E3646"))
            p.drawEllipse(QPointF(x, y + s * 0.3), s * 0.3, s * 0.14)
            _glow(p, QPointF(x, y - s * 0.95), s * 0.5, C("#BFD4FF"), 0.8)
            p.setBrush(C("#FFFFFF"))
            p.drawEllipse(QPointF(x, y - s * 0.95), s * 0.08, s * 0.08)
        else:
            p.setBrush(C("#2E3646"))
            p.drawRect(QRectF(x - s * 0.05, y - s * 0.8, s * 0.1, s * 1.4))
            p.setBrush(C("#3D5AA8"))
            d = 1 if side == 0 else -1
            p.drawPolygon(QPolygonF([QPointF(x, y - s * 0.75), QPointF(x + d * s * 0.7, y - s * 0.6), QPointF(x + d * s * 0.5, y - s * 0.4),
                                     QPointF(x + d * s * 0.75, y - s * 0.2), QPointF(x, y - s * 0.25)]))
    elif n == 8:                                           # a big crystal cluster
        _glow(p, QPointF(x, y), s * 1.1, C("#C08CFF"), 0.35)
        for k, (dx, hh, ww) in enumerate(((0, 1.2, 0.3), (-0.3, 0.8, 0.22), (0.3, 0.9, 0.24), (0.12, 0.6, 0.16))):
            bx = x + dx * s
            col = C(("#B57BFF", "#8EC9FF", "#D8B8FF", "#FF8AD8")[k])
            p.setBrush(col)
            p.drawPolygon(QPolygonF([QPointF(bx - ww * s, y), QPointF(bx - ww * s * 0.7, y - hh * s * 0.75),
                                     QPointF(bx, y - hh * s), QPointF(bx + ww * s * 0.7, y - hh * s * 0.75), QPointF(bx + ww * s, y)]))
            p.setBrush(a_(C("#FFFFFF"), 0.45))
            p.drawPolygon(QPolygonF([QPointF(bx - ww * s * 0.5, y), QPointF(bx - ww * s * 0.35, y - hh * s * 0.7),
                                     QPointF(bx, y - hh * s), QPointF(bx - ww * s * 0.05, y)]))
    elif n == 9:                                           # a brass telescope on a tripod, or a little orrery
        if rnd.random() < 0.5:
            p.setPen(QPen(C("#8A6A2E"), max(1.0, s * 0.07)))
            p.drawLine(QPointF(x, y), QPointF(x - s * 0.35, y + s * 0.5))
            p.drawLine(QPointF(x, y), QPointF(x + s * 0.35, y + s * 0.5))
            p.drawLine(QPointF(x, y), QPointF(x, y + s * 0.55))
            p.setPen(Qt.PenStyle.NoPen)
            p.save()
            p.translate(x, y)
            p.rotate(-35 if side == 0 else 35)
            gr = QLinearGradient(QPointF(0, -s * 0.15), QPointF(0, s * 0.15))
            gr.setColorAt(0, C("#F2D58A"))
            gr.setColorAt(1, C("#9A7430"))
            p.setBrush(gr)
            p.drawRoundedRect(QRectF(-s * 0.6, -s * 0.13, s * 1.2, s * 0.26), s * 0.08, s * 0.08)
            p.setBrush(C("#9FE7FF"))
            p.drawEllipse(QPointF(s * 0.6 if side == 0 else -s * 0.6, 0), s * 0.06, s * 0.14)
            p.restore()
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(C("#D8B25A"), max(1.0, s * 0.05)))
            p.drawEllipse(QPointF(x, y), s * 0.55, s * 0.55)
            p.drawEllipse(QPointF(x, y), s * 0.32, s * 0.32)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C("#FFD34D"))
            p.drawEllipse(QPointF(x, y), s * 0.14, s * 0.14)
            p.setBrush(C("#9FE7FF"))
            p.drawEllipse(QPointF(x + s * 0.55, y), s * 0.08, s * 0.08)
            p.setBrush(C("#FF8AC8"))
            p.drawEllipse(QPointF(x - s * 0.2, y - s * 0.25), s * 0.06, s * 0.06)
    else:                                                  # a floating Rubium shard over a pylon
        p.setBrush(C("#2A1540"))
        p.drawRoundedRect(QRectF(x - s * 0.3, y + s * 0.1, s * 0.6, s * 0.35), s * 0.08, s * 0.08)
        p.setBrush(a_(C("#FF4FD8"), 0.8))
        p.drawRect(QRectF(x - s * 0.22, y + s * 0.18, s * 0.44, s * 0.05))
        _glow(p, QPointF(x, y - s * 0.4), s * 0.9, C("#FF4FD8"), 0.5)
        gr = QLinearGradient(QPointF(x, y - s * 0.9), QPointF(x, y))
        gr.setColorAt(0, C("#FFB8F0"))
        gr.setColorAt(1, C("#C2187E"))
        p.setBrush(gr)
        p.drawPolygon(QPolygonF([QPointF(x, y - s * 0.95), QPointF(x + s * 0.25, y - s * 0.45), QPointF(x, y - s * 0.05),
                                 QPointF(x - s * 0.25, y - s * 0.45)]))
        p.setBrush(a_(C("#FFFFFF"), 0.6))
        p.drawPolygon(QPolygonF([QPointF(x, y - s * 0.9), QPointF(x + s * 0.08, y - s * 0.45), QPointF(x, y - s * 0.15)]))
    p.restore()
