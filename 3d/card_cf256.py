"""SanDisk CompactFlash card, 256 MB, blue and red label.  The pins are at the top."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import cards
import outline as ol

NAME = "sandisk-cf-256mb"
SIZE = (42.8, 36.4, 3.93)
OUTPUT = "accesoires/sandisk-cf-256mb/sandisk-cf-256mb.glb"
REQUIRED = ("card", "label", "contacts")
VIEWS = {"flat": {"table": (-24, 48)}, "flat-back": {"table": (24, 48), "face": "down"},
         "close": {"from": (-30, 35), "at": (12, 8, 3.3), "width": 20},
         "pins": {"from": (-14, 62), "at": (30, 0, 1.6), "width": 26}}
DRAWINGS = {"slot": "cf", "title": "SanDisk CompactFlash card, 256 MB", "sides": "front",
            "note": "The pins are at the top."}


def build(kit):
    card = cards.CF(kit, "top")
    kit.part("card", card.housing(cards.plate(rear=2.05, front=35.65)))
    cards.inks(kit, paper="#1b2c7c", red="#cf1f20", sky="#2f78d8", white_print="#f8f7f0")
    label = cards.Label(kit, (2.65, 1.55), (37.5, 32.0), card.top, 1.35)
    label.shape([ol.rect(-1, -1, 40, 11.25)], "red")
    wave = ol.spline([(-1.8, 12.7), (0, 12.03), (3.1, 11.48), (7.3, 11.41), (11.5, 12.37), (15.1, 14.4),
                      (18.1, 16.9), (21.6, 19.2), (25.9, 20.7), (30.0, 21.7), (33.6, 21.55),
                      (37.4, 20.6), (39.4, 19.8)], False, 10)
    label.shape([[*wave, (39.4, 10.25), (-1.8, 10.25)]], "sky")
    label.sandisk(2.05, 7.7, (1.176, 0.85), "white-print", "red")
    label.text("256", 1.82, 27.2, 7.18, 15.7, "white-print", "Muli_Regular.ttf", weight=0.29)
    label.shape([ol.circle(13.6, 23.05, 0.3, 24)], "white-print", 2)      # closes a nick in the 6
    label.text("MB", 18.0, 27.16, 2.34, 5.4, "white-print", "Muli_Regular.ttf", weight=0.09)
    label.text("CompactFlash", 1.76, 30.26, 1.87, 18.5, "white-print", "Muli_Regular.ttf",
               weight=0.08)
    label.registered(21.1, 28.75, 0.55, "white-print")
    label.done()
