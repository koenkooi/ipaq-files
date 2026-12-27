"""SanDisk SD card, 2 GB, blue, with the sticker of a development kit on it."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import cards
import outline as ol

NAME = "sandisk-sd-2gb"
SIZE = cards.SD_SIZE
OUTPUT = "accesoires/sandisk-sd-2gb/sandisk-sd-2gb.glb"
REQUIRED = ("card", "label", "contacts", "lock", "sticker")
VIEWS = {"flat": {"table": (-24, 48)}, "flat-back": {"table": (24, 48), "face": "down"},
         "bare": {"side": "front", "clips": {"sticker-off": 1}},
         "close": {"from": (-30, 35), "at": (6, 8, 2.1), "width": 16},
         "contacts": {"from": (205, 30), "at": (13, 5, 0), "width": 22}}
BOLD = "Muli_Regular.ttf"
DRAWINGS = {"slot": "sd", "title": "SanDisk SD card, 2 GB", "sides": "front back",
            "note": "The part numbers are zeros."}


def build(kit):
    kit.material("blue", like="black", colour="#2831a2", roughness=0.33, grain=(0.12, 0.0014))
    # the plastic lets some light through: on the back one sees the circuit board with its row of
    # solder points, and the pins that hold the halves together
    kit.material("blue-board", like="blue", colour="#465a94")
    cards.inks(kit, blue_light="#4c5cc4", tin="#a9b2cc", etched="#aab2dc")
    back = cards.Print(kit, (24, 0), 0.0, "back")
    back.shape([ol.polygon([(0.95, 8.25), (23.0, 8.25), (23.0, 13.6), (20.8, 13.9), (20.6, 14.7),
                            (1.0, 14.6)], [0.1, 0.1, 0.4, 0.3, 0.9, 0.1], 6)], "blue-board")
    for row, count in ((11.9, 14), (12.9, 13)):
        for index in range(count):
            back.shape([ol.circle(5.65 + 1.03 * index, row, 0.32, 20)], "tin", 2)
    for x, y in ((5.6, 19.1), (20.2, 20.1), (3.9, 27.9), (18.6, 29.6)):
        back.shape([ol.circle(x, y, 0.72, 32), ol.circle(x, y, 0.60, 32)], "blue-light", 1)
    back.text("BE0000000000G", 5.1, 27.6, 1.35, 14.0, "etched", "RobotoCondensed_Regular.ttf", 2)
    back.text("MADE IN CHINA", 6.9, 29.25, 1.2, 10.6, "etched", "RobotoCondensed_Regular.ttf", 2)
    relief = cards.Print(kit, (24, 0), 0.0, "back", 0.05)
    relief.sandisk(4.8, 22.4, (0.70, 0.46), "blue", None, 0)
    floor = cards.sd_card(kit, "blue", (1.0, 3.35, 20.5, 25.75), (3.9, 17.3, 30.55),
                          more=[*back.things, *relief.things], nick=(8.8, 15.2))
    cards.inks(kit, paper="#1d4a7c", red="#cf1f20", sky="#38a9dc", white_print="#f5f4ec")
    label = cards.Label(kit, (2.12, 3.5), (19.25, 25.45), floor, 1.45, 0.08)
    label.shape([ol.rect(-1, -1, 22, 6.2)], "red")
    wave = ol.spline([(-1, 7.45), (0, 6.95), (1.5, 6.6), (3.5, 6.5), (5.6, 7.0), (8, 8.3), (10.5, 10.0),
                      (13, 11.3), (15.7, 11.85), (17.6, 11.8), (19.3, 11.45), (20.5, 11.0)], False, 10)
    label.shape([[*wave, (20.5, 5.2), (-1, 5.2)]], "sky")
    label.sandisk(1.6, 3.85, (0.585, 0.455), "white-print", "red")
    label.shape([[(1.05, 9.7), (2.05, 9.7), (1.55, 10.55)]], "white-print")
    label.text("2.0", 1.6, 19.5, 5.7, 9.35, "white-print", BOLD, weight=0.27)
    label.text("GB", 11.35, 19.45, 2.5, 4.55, "white-print", BOLD, weight=0.11)
    label.sd_logo(1.6, 24.55, 2.95, "white-print")
    label.text("TM", 10.1, 24.5, 0.5, None, "white-print", "helvetica-bold")
    label.done()
    # part number left out, like all numbers on the models
    kit.material("tag", like="white", colour="#f1ead6", roughness=0.62, grain=(0.10, 0.0018))
    kit.material("ribbon", like="ink", colour="#2a2724", roughness=0.7)
    tag = cards.Label(kit, (4.82, 8.85), (12.75, 11.45), label.level(4), 1.3, 0.10, "tag")
    for string, left, base in (("OMAP-L137", 0.4, 4.45), ("SD CARD", 1.15, 6.8), ("000000-00A", 0.3, 9.15)):
        tag.mono(string, left, base, 1.62, 1.1, "ribbon")
    tag.done("sticker")
    kit.clip("sticker-off", {"sticker": [(0, {"scale": 1}), (0.05, {"scale": 0})]}, step=True)
