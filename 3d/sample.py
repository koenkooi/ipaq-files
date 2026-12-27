"""A made-up small handheld that uses every function of the kit once.

It proves the chain (kit, GLB, pictures, photo comparison) and is the example to
copy for a real device.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

import outline as ol

NAME = "sample"
SIZE = (60.0, 90.0, 14.0)
OUTPUT = "sample/sample.glb"        # below the output directory
REQUIRED = ("screen", "body", "window", "slider", "button-home", "led-power", "led-power-lit", "stylus",
            "button-record", "battery-door", "cover")
VIEWS = {"open": {"from": (35, 20), "clips": {"slider-open": 1, "stylus-out": 0.4,
                                              "led-power-blink": 0}},
         "back-open": {"from": (215, 25), "clips": {"battery-door-open": 1,
                                                    "cover-open": {"amount": 0.6}}},
         "corner": {"from": (35, 25), "at": (50, 8, 12), "width": 30},
         "button": {"from": (-30, 30), "at": (22, 74, 13), "width": 34},
         "stripes": {"from": (-30, 35), "light": "stripes"}}


def build(kit):
    width, height, depth = SIZE
    shape = ol.rect(0, 0, width, height, [7, 7, 11, 11], segments=14)

    # shell: the curve reaches 5 mm into the front at the long sides and 2 mm at the lower
    # end; it runs past the upper end, which is then cut off with a crisp lip
    longer = ol.resample(ol.rect(0, -9, width, height + 9, [7, 7, 11, 11], segments=24), 500)
    front = ol.rect(5, -4, width - 10, height + 2, [5, 5, 9, 9], segments=24)
    back = ol.rect(4, -5, width - 8, height + 1, [5, 5, 9, 9], segments=24)
    body = kit.shell("shell", longer, 7, front=(front, depth, 2.35), back=(back, 0.0, 2.35),
                     bow=lambda x, y: 0.5 * ((x - width / 2) / (width / 2)) ** 2)
    end = ol.arc((-2, 1.2), (width + 2, 1.2), -1.2, 40)
    kit.trim(body, "top", end, lambda z, x: 0.4 * abs(z / depth * 2 - 1) ** 2.5)
    grip = kit.panel(body, ol.rect(56, 3.5, 26, 7, 2.5), "right", "grip", width - 2.5,
                     material="rubber")
    kit.shift(grip, dx=0.1)

    # an older way, still good for small parts: a prism with a radius that varies
    def rounder_sides(points):
        """Long sides rounder than the ends."""
        end = np.clip((np.abs(points[:, 1] / height - 0.5) * 2 - 0.7) / 0.3, 0, 1)
        return 1.0 - 0.6 * end * end * (3 - 2 * end)

    foot = kit.prism("foot", ol.rect(20, 3, 20, 5, 2), "z", -0.2, 2, "rubber", round_low=(0.5, 0.5),
                     scale=rounder_sides)

    def crown(points):                                     # slightly arched foot
        points[:, 2] -= 0.1 * (1 - ((points[:, 0] - width / 2) / 10) ** 2) * (points[:, 2] < 1)
        return points
    kit.warp(foot, crown)

    # recess of the display, tray of the slider, holes in the top end
    kit.opening(body, ol.rect(8, 8, 44, 56, 1.0), "front", floor=depth - 2.2, lip=0.25,
                floor_material="black")
    kit.pocket(body, ol.rect(6.5, 68, 47, 30, 0.5), "front", depth - 3.0, "black")
    kit.pocket(body, ol.pill(30, 7, 26, 3), "top", 12)
    kit.pocket(body, ol.circle(12, 7, 1.75, 24), "top", 10)
    kit.pocket(body, ol.circle(55, 9, 1.9, 24), "top", 71)  # stylus silo
    label = kit.drape(kit.text("label", "SAMPLE 00000000", "back", (30, 40), 2.0, 0), body, "back")
    maker = kit.drape(kit.text("maker", "sample", "front", (30, 6), 2.2, depth, "ink",
                               "sans-bold"), body, "front")
    side = kit.drape(kit.text("side", "LEFT", "left", (45, 7), 2.5, 0), body, "left")
    top = kit.drape(kit.text("top", "TOP", "top", (47, 7), 2.0, 0), body, "top")
    right = kit.drape(kit.text("right", "RIGHT", "right", (45, 7), 2.5, 0), body, "right")
    bottom = kit.drape(kit.text("bottom", "BOTTOM", "bottom", (30, 5), 2.0, 0), body, "bottom")
    # a parting line all round, a side button, a door with a turning hinge
    kit.cut(body, kit.tube("parting", ol.offset(shape, 0.3), 1.0, "z", 6.0, 6.15))
    record = kit.button("record", ol.pill(30, 7, 9, 4), "left", 1.5, -0.6, "silver-dark",
                        target=body, round_top=0.4)
    kit.pocket(body, ol.rect(15, 50, 30, 25, 2), "back", 3.0, "black")
    door = kit.prism("door", ol.rect(15.1, 50.1, 29.8, 24.8, 1.9), "z", 0, 2.8, "pebble")
    lip = kit.prism("lip", ol.rect(25, 74, 10, 2.5, 0.3), "z", 1.0, 1.8, "silver")
    kit.union(door, lip)
    kit.seam(door, ol.arc((22, 60), (38, 60), 4), "back", 0, 0.4, 0.3, closed=False)
    kit.pocket(body, ol.rect(24.8, 74, 10.4, 2.8, 0.3), "back", 2.0, "black")
    latch = kit.split(door, kit.prism("tool", ol.rect(26, 52, 8, 5, 1), "z", -1, 4), "latch")
    kit.recolour(latch, "black")
    screw = kit.screw("screw", (10, 80), "back", 0, 1.4, target=body)
    lens = ol.pill(52, 6, 1.6, 4)
    kit.pocket(body, ol.offset(lens, 0.1), "front", depth - 2.5)
    kit.part("body", [body, label, maker, side, top, right, bottom, screw, grip, foot])
    kit.part("button-record", record)
    kit.press("button-record", 0.5, "left")
    kit.part("battery-door", [door, latch], pivot=(30, 75, 0.5))
    kit.hold("battery-door-open", {"battery-door": {"turn": ("x", -100)}})
    kit.led("led-power", lens, "front", depth - 2, depth - 0.3, "#ffb000")

    kit.display(11, 11, 38, 50.667, depth - 2.1)
    kit.part("window", kit.prism("window", ol.rect(8.1, 8.1, 43.8, 55.8, 0.9), "z", depth - 1.7,
                                 depth - 1.2, "film"))

    slider = kit.prism("slider", ol.rect(6.8, 68.3, 46.4, 21.4, [0.5, 0.5, 8, 8]), "z", depth - 2.8,
                       depth - 0.2, "silver-dark", round_high=0.4)
    kit.dish(slider, (30, 79), 6.2, 0.7, "front")
    kit.pocket(slider, ol.circle(30, 79, 4.1, 64), "front", depth - 1.6, "dark")
    home = kit.cap("home", ol.circle(30, 79, 4, 64), "front", depth - 1.6, depth + 0.6, "chrome",
                   edge=0.5, crown=-0.35, rim=0.6)
    ridge = kit.cage("ridge", [(x, y, z) for z in (depth - 0.6, depth + 0.7) for x, y in
                               ((10, 77), (16, 77), (16, 81), (10, 81))],
                     [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6),
                      (3, 0, 4, 7)], "rubber")
    house = [ol.polygon([(0, 2), (2, 0), (4, 2), (4, 4), (0, 4)]), ol.rect(1.4, 2.4, 1.2, 1.6)]
    icon = kit.ink("icon", ol.place([house], (30, 79), 2.6), "front", depth + 0.6)
    kit.drape(icon, home, "front")
    relief = kit.text("relief", "relief", "front", (15, 85), 1.8, depth - 0.2, "silver-dark",
                      depth=0.2)
    kit.part("slider", [slider, relief, ridge])
    kit.part("button-home", [home, icon], parent="slider")
    kit.press("button-home", 0.6)
    kit.tilt("button-home", (4, 4), 0.6)
    kit.hold("slider-open", {"slider": {"slide": (0, 15, 0)}})

    stylus = kit.revolve("stylus", [(0, 70), (0.6, 68), (1.6, 62), (1.6, 4), (1.75, 3),
                                    (1.75, 0.2), (1.3, -0.3)], "y", (55, 9), "black", 24)
    kit.part("stylus", stylus)
    kit.hold("stylus-out", {"stylus": {"slide": (0, -75, 0)}})

    # clear flip cover: hidden at rest (scale 0), its clip shows it and turns it
    cover = kit.prism("cover", ol.rect(1, 1, width - 2, 62, 6), "z", depth + 0.6, depth + 2,
                      "cover", round_high=0.5)
    kit.part("cover", cover, pivot=(30, 1, depth), scale=0.0)
    kit.hold("cover-open", {"cover": {"scale": 1, "turn": ("x", -170)}})
