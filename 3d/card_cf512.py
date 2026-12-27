"""Integral CompactFlash card, 512 MB, green label."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

import cards
import outline as ol

NAME = "integral-cf-512mb"
SIZE = (36.4, 42.8, 3.93)
OUTPUT = "accesoires/integral-cf-512mb/integral-cf-512mb.glb"
REQUIRED = ("card", "label", "contacts")
VIEWS = {"flat": {"table": (-24, 48)}, "flat-back": {"table": (24, 48), "face": "down"},
         "close": {"from": (-30, 35), "at": (12, 32, 3.3), "width": 22},
         "pins": {"from": (62, 14), "at": (36.4, 30, 1.6), "width": 22}}
WIDE = "OpenSans_Bold.ttf"
DRAWINGS = {"slot": "cf", "title": "Integral CompactFlash card, 512 MB", "sides": "front",
            "note": "The pins are at the right."}


def build(kit):
    card = cards.CF(kit, "right")
    kit.part("card", card.housing(cards.plate(side=2.35, front=34.7, wing=0.45, tongue=0.55)))
    cards.inks(kit, navy="#2a2f86", navy_dark="#12143a", orange="#ee4a22", white_print="#f7f7ee",
               shine="#8fb3dc", moss="#2f8a3c", ghost="#6cc05c")
    kit.material("paper", like="white", colour="#79c24a", **cards.PRINT, weave=(5.0, "#a5dc7c", 0.30),
                 ramp=("y", [(0, "#36a83f"), (9, "#45b041"), (18, "#74c049"), (25, "#a5d36a"),
                             (31, "#cbe494"), (37, "#dfedb0")]))
    label = cards.Label(kit, (1.90, 2.90), (32.4, 37.0), card.top, 0.8)
    for string, x, y, high, ink in (("0", 1.2, 19.5, 8.5, "ghost"), ("1", 10.4, 11.5, 7.5, "ghost"),
                                    ("0", 7.2, 20.0, 5.5, "ghost")):
        label.text(string, x, y, high, None, ink, "helvetica", 1, weight=-0.12)
    # corner with a perforated edge
    teeth = [(x, 6.9 + 0.12 * (index % 2)) for index, x in enumerate(np.arange(21.6, 34, 0.24))]
    label.shape([[(21.6, -1), (34, -1), *teeth[::-1]]], "orange")
    label.text("512", 23.2, 5.5, 3.72, 4.95, "white-print", "RobotoCondensed_Regular.ttf")
    label.text("MB", 28.7, 5.55, 1.5, 2.2, "white-print", "RobotoCondensed_Regular.ttf")
    label.shape([[(2.6, 1.5), (4.35, 2.62), (2.6, 3.75)]], "white-print")
    label.text("compact", 2.5, 10.4, 3.62, 18.1, "white-print", "PT_Sans_Web_Regular.ttf", weight=0.05)
    label.text("flash", 13.3, 18.95, 6.35, 17.0, "white-print", "PT_Sans_Web_Regular.ttf", weight=0.10)
    label.shape([ol.pill(13.05, 21.95, 20.5, 2.5)], "white-print")
    label.text("MEMORY CARD", 3.85, 22.6, 1.32, 18.6, "moss", WIDE)
    # the maker's sign: a ball, and an ellipse that makes room for it
    ball = np.array((5.95, 28.6))

    def drop(grow):
        """The ellipse without what lies within the ring round the ball."""
        shape = ol.ellipse(16.9, 28.62, 13.3 + grow, 3.62 + grow, 200)
        reach = 4.55 - grow
        kept = [p for p in shape if np.hypot(*(p - ball)) > reach and p[0] > 6.5]
        kept.sort(key=lambda p: np.arctan2(p[1] - 28.62, p[0] - 16.9) % (2 * np.pi))
        kept = [p for p in kept if p[1] >= 28.62] + [p for p in kept if p[1] < 28.62]
        ends = (kept[len([p for p in kept if p[1] >= 28.62]) - 1],
                kept[len([p for p in kept if p[1] >= 28.62])])
        low, high = (np.arctan2(*(p - ball)[::-1]) for p in ends)
        inner = [ball + reach * np.array((np.cos(t), np.sin(t))) for t in np.linspace(low, high, 40)]
        split = len([p for p in kept if p[1] >= 28.62])
        return [*kept[:split], *inner[1:-1], *kept[split:]]
    label.shape([drop(0.14)], "navy-dark", 1)
    label.shape([drop(-0.10)], "navy", 2)
    label.shape([ol.circle(*ball, 3.02, 80) * (1, 1)], "navy-dark", 1)
    label.shape([ol.circle(*ball, 2.78, 80)], "navy", 2)
    turn = np.linspace(-2.13, -0.36, 60)

    def shine(rx, ry, thick):
        fat = thick * np.sin(np.linspace(0, np.pi, 60)) ** 0.6
        outer = np.stack([16.9 + rx * np.cos(turn), 28.62 + ry * np.sin(turn)], axis=1)
        inner = np.stack([16.9 + (rx - fat * 1.6) * np.cos(turn),
                          28.62 + (ry - fat) * np.sin(turn)], axis=1)
        return np.vstack([outer, inner[::-1]])
    label.shape([shine(12.75, 3.18, 0.62)], "shine", 3)
    label.shape([shine(12.65, 3.08, 0.36)], "white-print", 4)
    turn = np.linspace(np.pi + 0.35, 2 * np.pi - 0.35, 40)
    label.shape([np.vstack([ball + np.stack([2.5 * np.cos(turn), 2.5 * np.sin(turn)], 1),
                            ball + np.stack([2.3 * np.cos(turn), 1.55 * np.sin(turn) - 0.3], 1)[::-1]])],
                "shine", 3)
    # the i is a small figure
    body = ol.spline([(-0.62, -1.05), (0.0, -0.72), (0.62, -1.05), (0.66, 0.3), (0.42, 1.6), (0.0, 2.35),
                      (-0.42, 1.6), (-0.66, 0.3)], True, 6)
    label.shape([body + ball], "white-print", 4)
    label.shape([ol.ellipse(ball[0], ball[1] - 1.52, 0.56, 0.52, 32)], "white-print", 4)
    label.text("integral", 12.0, 29.72, 2.22, 15.05, "white-print", WIDE, 5, weight=-0.02)
    label.text("www.integralmemory.com", 2.9, 34.3, 1.08, 27.1, "navy", WIDE, weight=-0.02)
    label.done()
