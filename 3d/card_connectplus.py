"""SanDisk ConnectPlus: CompactFlash card with Wi-Fi and 128 MB of memory."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

import cards
import outline as ol

NAME = "sandisk-connectplus"
SIZE = (45.0, 59.6, 5.3)
OUTPUT = "accesoires/sandisk-connectplus/sandisk-connectplus.glb"
REQUIRED = ("card", "cap", "label", "contacts", "led-link", "led-link-lit")
VIEWS = {"flat": {"table": (-24, 48)}, "flat-back": {"table": (24, 48), "face": "down"},
         "close": {"from": (-30, 35), "at": (12, 27, 3.3), "width": 30},
         "cap": {"from": (28, 32), "at": (32, 14, 4.5), "width": 34},
         "pins": {"table": (28, 20), "at": (30, 59, 1.6), "width": 24}}
NARROW, BOLD, THIN = "RobotoCondensed_Bold.ttf", "Muli_Regular.ttf", "DidactGothic_Regular.ttf"


def cap_outline(grow=0.0, top=0.0):
    """Outline of the cap: the far end is slightly arched."""
    arch = ol.arc((0, 1.9), (45, 1.9), -1.9, 60)
    points = np.vstack([arch, [(45, 22.9), (0, 22.9)]])
    radii = [2.6] + [0.0] * (len(arch) - 2) + [2.6, 1.7, 1.7]
    shape = ol.polygon(arch[[0, -1]].tolist() + [(45, 22.9), (0, 22.9)], 0)
    del shape, radii
    outline = [p for p in points]
    # round the four corners by hand: polygon() needs longer edges than the arch has
    solid = ol.polygon([outline[3], *outline[4:57:3], outline[57], (45, 4.4), (45, 21.2), (43.3, 22.9),
                        (1.7, 22.9), (0, 21.2), (0, 4.4)],
                       [0.8] + [0.0] * 18 + [0.8, 1.6, 1.0, 1.0, 1.0, 1.0, 1.6], 6)
    return ol.offset(ol.positive(solid), grow) if grow else solid


def build(kit):
    card = cards.CF(kit, "bottom", (1.1, 23.2), lip=False)
    metal = cards.plate(rear=0.0, front=35.55, side=0.72, radius=0.25, tongue=0.45, tongues=(4.0, 38.8))
    clips = {"low": (8.1, 12.6), "high": (8.1, 12.6)}
    kit.part("card", card.housing(metal, clips=clips))

    # cap over the aerial: dark lower half, silver upper half with sloping sides
    kit.material("cap-silver", like="silver", colour="#c9c8c5", metallic=0.55, roughness=0.42,
                 flakes=(0.07, 0.05, 0.05), grain=(0.10, 0.0012))
    outline = ol.resample(cap_outline(), 400)
    lower = kit.prism("lower", ol.offset(ol.positive(outline), -0.12), "z", 0.0, 1.75, "shell",
                      round_low=0.5, steps=5)
    face = ol.resample(ol.polygon([(2.6, 2.9), (12, 2.1), (22.5, 1.85), (33, 2.1), (42.4, 2.9),
                                   (42.9, 20.4), (2.1, 20.4)], [1.6, 0, 0, 0, 1.6, 1.2, 1.2], 8), 400)
    upper = kit.shell("upper", outline, 2.3, (face, 5.3, 2.5), (ol.offset(ol.positive(outline), -0.1),
                                                             1.85, 4), "cap-silver", steps=16, cell=2.0)
    centre = np.array((15.5, 12.35))
    lens = ol.pill(*centre, 2.5, 1.05)
    kit.opening(upper, ol.offset(ol.positive(lens), 0.28), "front", depth=0.35, lip=0.12,
                floor_material="dark")
    arch = ol.arc((5.6, 4.75), (39.4, 4.75), -0.95, 30)
    frame = ol.polygon([(5.0, 4.8), *arch, (40.0, 4.8), (39.8, 14.4), (5.2, 14.4)],
                       [0.3] + [0.0] * len(arch) + [0.3, 0.5, 0.5], 6)
    kit.seam(upper, ol.resample(frame, 400), "front", 5.3, 0.11, 0.045)
    cards.inks(kit, red_print="#bd1622", white_print="#f3f3ea", leaf="#136a4c")
    logo = cards.Print(kit, (0, 0), 5.3)
    logo.sandisk(8.0, 10.75, (1.02, 0.67), "red-print", "cap-silver", 1)
    kit.part("cap", [lower, upper, *(kit.drape(thing, upper, "front", 0.034 if "cap-silver" in
                                     thing.data.materials[0].name else 0.012) for thing in logo.things)])
    kit.led("led-link", lens, "front", 4.8, 5.18, "#5cff5a", off="#20231f")

    kit.material("paper", like="white", colour="#7fa890", **cards.PRINT)
    kit.material("rainbow", like="white", colour="#e8c24a", **cards.PRINT,
                 ramp=("x", [(0, "#d92b33"), (5.5, "#dc3a33"), (10.5, "#ea8a3a"), (15.5, "#f2cf46"),
                             (20.5, "#c3cc4c"), (25.5, "#58ab57"), (30.0, "#2f8f8c"),
                             (34.0, "#2c69ae"), (37.8, "#28499a")]))
    label = cards.Label(kit, (3.6, 24.15), (37.8, 32.8), card.top, 1.0)
    wave = ol.spline([(-1.5, 5.6), (0, 4.8), (3.1, 3.2), (7.5, 2.5), (12.1, 3.0), (17.4, 4.2),
                      (23.2, 5.35), (28.9, 6.05), (33.0, 5.8), (37.8, 4.35), (39.5, 3.7)], False, 10)
    label.shape([[*wave, (39.5, -1), (-1.5, -1)]], "rainbow")
    label.text("Connect", 5.45, 11.4, 3.15, 16.6, "white-print", THIN, weight=0.05)
    for y in (9.85, 10.45):                     # speed lines through the letters
        label.shape([ol.rect(8.0, y, 14.4, 0.15)], "paper", 3)
        label.shape([ol.rect(21.2, y - 0.3, 2.2, 0.14)], "white-print", 3)
    label.text("Plus", 23.9, 11.2, 3.3, 8.9, "white-print", "KaushanScript_Regular.ttf", 4, turn=7)
    label.shape([ol.rect(5.45, 11.85, 27.0, 0.17)], "white-print")
    label.text("Low Power", 5.55, 14.7, 1.75, 11.8, "white-print", THIN, weight=0.02)
    label.text("Wi-Fi Card", 18.05, 14.7, 1.8, 14.4, "white-print", BOLD, weight=0.08)
    label.shape([ol.rect(9.85, 18.35, 18.55, 6.5, 0.85, 8)], "leaf", 1)
    label.shape([ol.rect(10.2, 18.7, 17.85, 5.8, 0.6, 8), ol.rect(10.33, 18.83, 17.59, 5.54, 0.48, 8)],
                "white-print", 2)
    label.text("128MB", 13.1, 22.05, 2.6, 12.1, "white-print", "helvetica-bold", weight=0.06)
    label.text("memory", 14.85, 24.05, 1.42, 8.75, "white-print", NARROW)
    label.text("CompactFlash", 10.1, 28.2, 1.88, 16.9, "white-print", NARROW)
    label.registered(27.75, 26.75, 0.38, "white-print")
    label.text("802.11b", 13.45, 31.05, 2.15, 11.9, "white-print", NARROW, weight=0.03)
    label.done()
