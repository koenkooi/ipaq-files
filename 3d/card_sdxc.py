"""SDXC card, 64 GB, with the second row of contacts (UHS-II)."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

import cards
import outline as ol

NAME = "sdxc-64gb"
SIZE = cards.SD_SIZE
OUTPUT = "accesoires/sdxc-64gb/sdxc-64gb.glb"
REQUIRED = ("card", "label", "contacts", "lock")
VIEWS = {"flat": {"table": (-24, 48)}, "flat-back": {"table": (24, 48), "face": "down"},
         "contacts": {"from": (200, 38), "at": (13, 6, 0), "width": 24}}
DRAWINGS = {"slot": "sd", "title": "SDXC card, 64 GB, with a second row of contacts", "sides": "front back",
            "note": "The front was not photographed and is plain; the numbers are zeros."}


def ring(centre, radius, width, opening):
    """Open ring, the opening to the right."""
    turn = np.radians(np.linspace(opening, 360 - opening, 48))
    return ol.stroke(np.stack([centre[0] + radius * np.cos(turn), centre[1] + radius * np.sin(turn)], 1),
                     width)


def build(kit):
    kit.material("blackish", like="black", colour="#151517", roughness=0.40, grain=(0.12, 0.0020))
    cards.inks(kit, etched="#4d4b48", etched_low="#403f3d")
    back = cards.Print(kit, (24, 0), 0.0, "back")
    # FCC mark: the F, and two open rings one in the other
    back.shape([ol.polygon([(1.55, 16.35), (4.3, 16.35), (4.3, 16.95), (2.25, 16.95), (2.25, 18.05),
                            (3.9, 18.05), (3.9, 18.65), (2.25, 18.65), (2.25, 20.7), (1.55, 20.7)])],
               "etched")
    back.shape(ring((5.0, 18.45), 1.95, 0.55, 45), "etched", 2)
    back.shape(ring((5.0, 18.45), 0.95, 0.5, 45), "etched", 2)
    for x in (10.5, 14.6):                                          # CE mark
        back.shape(ring((x, 18.1), 1.55, 0.5, 80), "etched")
    back.shape([ol.rect(13.2, 17.86, 1.3, 0.48)], "etched", 2)
    for grow in (0.0, 0.62):                                        # mark in two frames
        frame = ol.rect(16.4 + grow, 16.6 + grow, 4.9 - 2 * grow, 3.6 - 2 * grow, 0.5)
        back.shape([frame, ol.offset(ol.positive(frame), -0.1)], "etched-low", 1, False)
    back.text("KC", 18.85, 18.95, 1.0, 1.7, "etched-low", "helvetica", align="centre")
    for string, base, width in (("000000000AYS", 23.1, 9.4), ("00000-C10-64GB", 25.3, 11.6),
                                ("00000", 27.5, 3.9), ("MADE IN KOREA", 30.0, 10.4)):
        back.text(string, 12.0, base, 1.15, width, "etched-low", "RobotoMono_Regular.ttf",
                  align="centre")
    floor = cards.sd_card(kit, "blackish", (1.2, 3.1, 20.95, 26.7), (4.0, 19.4, 30.7), "#f1f1ee",
                          cards.PADS_TWO, cards.WINDOWS_TWO, back.things)
    # the front was never photographed: a plain label, with the mark for the lock
    cards.inks(kit, paper="#2a2b2d", mark="#c9c8c0")
    label = cards.Label(kit, (1.95, 3.75), (20.1, 25.5), floor, 1.5, 0.08)
    label.shape([[(1.05, 9.35), (2.0, 9.35), (1.52, 10.2)]], "mark")
    label.text("LOCK", 1.08, 10.75, 0.86, 3.0, "mark", "Muli_Regular.ttf", turn=-90)
    label.done()
