"""SanDisk Ultra SDHC card, 8 GB."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

import cards
import outline as ol

NAME = "sandisk-ultra-sd-8gb"
SIZE = cards.SD_SIZE
OUTPUT = "accesoires/sandisk-ultra-sd-8gb/sandisk-ultra-sd-8gb.glb"
REQUIRED = ("card", "label", "contacts", "lock")
VIEWS = {"flat": {"table": (-24, 48)}, "flat-back": {"table": (24, 48), "face": "down"},
         "close": {"from": (-30, 35), "at": (8, 11, 2.1), "width": 18},
         "contacts": {"from": (205, 30), "at": (13, 5, 0), "width": 22}}
BOLD = "Muli_Regular.ttf"
DRAWINGS = {"slot": "sd", "title": "SanDisk Ultra SDHC card, 8 GB", "sides": "front back",
            "note": "The back was not photographed and is plain."}


def build(kit):
    kit.material("blackish", like="black", colour="#18181a", roughness=0.38, grain=(0.12, 0.0018))
    floor = cards.sd_card(kit, "blackish", (1.2, 3.1, 20.95, 26.7), (4.0, 19.4, 30.7), "#a7a69a")
    cards.inks(kit, paper="#50534f", red="#d42a1c", white_print="#f5f4ec", red_print="#cc2420")
    kit.material("blank", like="white", colour="#f3f0de", roughness=0.55)
    kit.material("line", like="ink", colour="#33342f")
    label = cards.Label(kit, (1.95, 3.75), (20.1, 25.5), floor, 1.5, 0.08)
    label.shape([ol.rect(-1, -1, 23, 7.15)], "red")
    label.text("SanDisk", 1.0, 2.4, 1.18, 6.4, "white-print", "OpenSans_Italic.ttf", weight=-0.012)
    label.text("Ultra", 0.98, 5.5, 2.72, 9.2, "white-print", "Roboto_BoldItalic.ttf", weight=0.03)
    label.text("15MB/s", 0.98, 8.72, 1.5, 6.0, "white-print", BOLD, weight=0.055)
    label.text("*", 7.05, 8.85, 1.5, 0.62, "white-print", BOLD, weight=0.04)
    # speed class: 4 in an open ring
    middle = np.array((10.64, 8.64))
    turn = np.radians(np.linspace(38, 322, 60))
    arc = middle + 1.45 * np.stack([np.cos(turn), np.sin(turn)], axis=1)
    label.shape(ol.stroke(arc, 0.40), "white-print", 1, False)
    label.text("4", 10.68, 9.42, 1.55, 1.5, "white-print", "Roboto_BoldItalic.ttf", align="centre",
               weight=0.05)
    label.sd_logo(13.5, 8.72, 1.75, "white-print")
    label.shape([ol.rect(13.45, 8.92, 5.55, 1.48, 0.12)], "white-print", 1)
    for x, y, w, h in ((13.95, 9.17, 0.16, 0.98), (15.7, 9.17, 0.16, 0.98), (13.95, 9.58, 1.9, 0.16),
                       (16.3, 9.17, 0.16, 0.98), (16.3, 9.17, 2.3, 0.16), (16.3, 9.99, 2.3, 0.16)):
        label.shape([ol.rect(x, y, w, h)], "paper", 2, False)
    label.shape([[(1.05, 9.35), (2.0, 9.35), (1.52, 10.2)]], "white-print")
    label.text("LOCK", 1.08, 10.75, 0.86, 3.0, "white-print", BOLD, turn=-90)
    label.text("8", 11.1, 14.9, 3.72, 3.3, "white-print", "OpenSans_Bold.ttf", weight=0.05)
    label.text("GB", 14.65, 14.86, 1.98, 4.3, "white-print", BOLD, weight=0.02)
    label.sandisk(4.65, 18.65, (0.725, 0.455), "red-print", None, 1, 0.05)
    label.shape([ol.rect(0.85, 19.8, 18.1, 4.9, 0.55, 8)], "blank", 1)
    label.shape([ol.rect(1.55, 24.08, 16.75, 0.11)], "line")
    label.done()
