"""Memory cards: the housings of SD and CompactFlash cards, and what their labels share.

SD: the housing follows the mechanical drawing in the SD Memory Card Specification 1.01.
CompactFlash: the housing follows figures 3, 8 and 9 of the CF+ and CompactFlash
Specification 4.1.  Metal plates, labels and print were measured on photographs.

Device coordinates are those of kit.py, seen with the label upright.  A CompactFlash card is
built in (a, b): a along the row of pins (0 to 42.8), b from the rear edge to the pins (0 to
36.4).  `CF` turns that into (x, y): pins at the top, at the bottom or at the right.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

import drawing
import finish
import outline as ol

STEP = 0.012            # one layer of print above the other
PRINT = {"metallic": 0.0, "roughness": 0.24, "peel": (0.9, 0.0008), "wear": 0.05}
SERIF = "STIXGeneralBol.otf"


def inks(kit, **colours):
    """Glossy printing inks: name = colour."""
    for name, colour in colours.items():
        kit.material(name.replace("_", "-"), like="white", colour=colour, **PRINT)


def drawing_of(kit):
    """The flat drawing that grows along with the model."""
    if not hasattr(kit, "drawing"):
        kit.drawing = drawing.Drawing(kit)
    return kit.drawing


# ---------------------------------------------------------------------- print


class Print:
    """Print straight on a card, in mm from a point: x to the right and y down as you read it.
    side: "front" or "back"; depth: raised letters."""

    def __init__(self, kit, at, level, side="front", depth=0.0):
        self.kit, self.at, self.top, self.side = kit, np.array(at, float), level, side
        self.sign, self.depth, self.outline = (1 if side == "front" else -1), depth, None
        self.things, self.count = [], 0
        self.group, self.limit = "print", ""
        self.flat = drawing_of(kit)

    def spot(self, points):
        """Device places of points on the print."""
        return np.asarray(points, float) * (self.sign, 1) + self.at

    def level(self, layer):
        return self.top + self.sign * STEP * layer

    def shape(self, outlines, material, layer=1, clip=True):
        """Filled even-odd; cut off at the edge of the label."""
        self.count += 1
        name = f"print-{self.count}"
        moved = [self.spot(shape) for shape in outlines]
        if self.depth:
            self.flat.relief(self.side, self.group, moved, self.flat.colour(material))
        else:
            self.flat.fill(self.side, self.group, moved, self.flat.colour(material, self.at),
                           self.limit if clip else "")
        if clip and self.outline is not None and len(moved) == 1:
            low, high = self.outline.min(0) + 0.03, self.outline.max(0) - 0.03
            if (moved[0].min(0) < low).any() or (moved[0].max(0) > high).any():
                solid = self.kit.prism(name, moved[0], "z", self.top - 0.02, self.level(layer),
                                       material)
                border = self.kit.prism("border", ol.offset(ol.positive(self.outline), -0.03), "z",
                                        self.top - 1, self.top + 1)
                self.kit.common(solid, border)
                self.things.append(solid)
                return
        self.things.append(self.kit.ink(name, [moved], self.side, self.level(layer), material,
                                        self.depth))

    def text(self, string, left, base, height, width=None, material="white", font="helvetica",
             layer=2, **more):
        """One line: left end and baseline, height of a capital, width it is set to."""
        self.count += 1
        at = self.spot((left, base))
        self.things.append(self.kit.text(f"text-{self.count}", string, self.side, at, height,
                                         self.level(layer), material, font,
                                         **{"align": "left", "width": width, "detail": 6,
                                            "depth": self.depth, **more}))
        shape = self.things[-1]
        flat, _ = self.kit.flat(self.kit.points(shape), "z")
        draw = self.flat.relief if self.depth else self.flat.fill
        draw(self.side, self.group, drawing.borders(shape.data, flat), self.flat.colour(material))

    def sandisk(self, left, base, scale, material="white", field=None, layer=2, thick=0.0):
        """The word SanDisk, and with `field` (the colour behind it) the sign after it.  Drawn at
        the size of the 256 MB card: S begins at 0, capitals are 6 mm high.  scale: across and
        upright; the maker stretched the word on most cards."""
        scale = np.array(scale, float) * (1, 1)
        def spot(points):
            return np.asarray(points, float) * scale + (left, base)
        for letter, start, end, height in (("S", 0.0, 2.85, 5.75), ("a", 3.15, 5.72, 6.35),
                                           ("n", 5.62, 9.15, 6.45), ("i", 12.05, 13.60, 6.10),
                                           ("s", 13.68, 15.95, 6.35), ("k", 15.95, 19.45, 5.95)):
            self.text(letter, left + start * scale[0], base, height * scale[1], (end - start) * scale[0],
                      material, SERIF, layer, weight=thick)
        outer = ol.spline([(8.68, -5.96), (9.72, -6.21), (11.15, -5.51), (12.05, -4.27),
                           (12.18, -3.23), (11.67, -1.42), (10.62, -0.25), (9.55, 0.0)], False, 8)
        inner = ol.spline([(9.35, -0.35), (10.37, -1.42), (10.95, -2.97), (10.62, -4.79),
                           (9.72, -5.62), (8.68, -5.88)], False, 8)
        crescent = np.vstack([outer, [(7.75, 0.0), (7.75, -0.18)], inner])
        self.shape([spot(crescent)], material, layer + 1, False)
        if not field:
            return
        sign = spot([(20.85, -6.07), (25.64, -6.07), (24.72, -0.95), (24.68, -0.80), (19.60, -0.70)])
        self.shape([sign], material, layer, False)

        def pixels(points):                     # places read from the enlarged photograph
            return spot(np.asarray(points, float) / 101.2 + (19.22, -7.07))
        for ray in ([(268, 130), (190, 235), (128, 335), (103, 480), (165, 400), (232, 262)],
                    [(412, 150), (325, 258), (165, 400), (103, 480), (78, 606), (255, 476),
                     (342, 325)],
                    [(590, 180), (430, 312), (255, 476), (78, 606), (345, 592), (468, 382)],
                    [(530, 492), (430, 548), (330, 590), (326, 606), (474, 606)]):
            self.shape([pixels(ray)], field, layer + 1, False)
        self.shape([pixels([(612, 215), (735, 215), (640, 730), (130, 730), (152, 632), (560, 624)])],
                   material, layer, False)
        self.shape(ol.stroke(spot([(25.70, -6.2), (24.74, -0.74), (19.5, -0.62)]), 0.17 * scale[1]), field,
                   layer + 2, False)
        self.registered(left + 26.6 * scale[0], base - 6.1 * scale[1], 0.55 * scale[1], material, layer)

    def registered(self, x, y, radius, material="white", layer=2):
        self.shape([ol.circle(x, y, radius, 32), ol.circle(x, y, radius * 0.8, 32)], material, layer,
                   False)
        self.text("R", x, y + radius * 0.45, radius * 0.9, None, material, "helvetica-bold", layer,
                  align="centre")

    def sd_logo(self, left, base, height, material="white", layer=2):
        """The two letters of the SD logo, with the speed lines."""
        ess = [(455, 120), (440, 158), (330, 158), (270, 160), (249, 170), (258, 185), (300, 199),
               (360, 215), (398, 238), (409, 270), (395, 308), (362, 332), (310, 340), (98, 340),
               (122, 275), (268, 275), (296, 270), (290, 253), (240, 232), (190, 210), (169, 180),
               (178, 148), (205, 127), (255, 120)]
        dee = [(755, 162), (782, 182), (795, 215), (780, 253), (735, 288), (670, 316), (600, 333),
               (520, 340), (432, 340), (455, 252), (500, 252), (560, 240), (597, 216), (616, 193)]
        for points in (ess, [(510, 122), (607, 122), (570, 160), (493, 160)],
                       [(598, 180), (682, 133), (698, 141), (612, 183)], dee):
            points = np.array(points, float)
            if len(points) > 4:                 # rounds, the straight ends stay straight
                points = _soft(points)
            self.shape([(points - (98, 340)) * height / 220 + (left, base)], material, layer, False)


class Label(Print):
    """A sticker on the front and its print, in mm from its own top left corner."""

    def __init__(self, kit, at, size, level, radius=1.0, thick=0.09, material="paper"):
        super().__init__(kit, at, level + thick)
        self.outline = ol.rect(*at, *size, radius, 10)
        self.things = [kit.prism("label", self.outline, "z", level - 0.03, self.top, material,
                                 round_high=0.03)]
        self.group = "sticker" if material == "tag" else "label"
        self.limit = f'clip-path="url(#{self.flat.clip(self.group + "-edge", self.outline)})"'
        colour = self.flat.colour(material, at)
        edge = finish.of(kit.material(material))["colour"]
        self.flat.fill("front", self.group, [self.outline], colour,
                       f'stroke="{drawing.tone(edge, 0.6)}" stroke-width="0.6"')

    def mono(self, string, left, base, height, pitch, material, font="RobotoSlab_Regular.ttf", **more):
        """Typewriter lettering: every letter in the middle of a step of the same width."""
        for index, letter in enumerate(string):
            if letter != " ":
                wide = {"-": 0.62, "1": 0.62, "I": 0.62}.get(letter, 0.80) * pitch
                self.text(letter, left + (index + 0.5) * pitch, base, height, wide, material, font, 1,
                          align="centre", **more)

    def done(self, name="label", **more):
        """The part.  Its origin is the corner of the label: ramps count from there."""
        return self.kit.part(name, self.things, pivot=(*self.at, self.top), **more)


def _soft(points, limit=38, steps=6):
    """Curve through the points, except at sharp corners and along straight lines."""
    count, result = len(points), []
    way = np.roll(points, -1, 0) - points
    turn = [abs(np.degrees(np.arctan2(way[i - 1][0] * way[i][1] - way[i - 1][1] * way[i][0],
                                      way[i - 1] @ way[i]))) for i in range(count)]
    corner = [i for i in range(count) if turn[i] > limit]
    for start, end in zip(corner, corner[1:] + [corner[0] + count]):
        run = points[[i % count for i in range(start, end + 1)]]
        if len(run) > 2:
            run = ol.spline(run, False, steps)
        result.append(run[:-1])
    return np.vstack(result)


def write_drawings(kit, about, filename):
    """The SVG files beside the model, see DRAWINGS in the modules of the cards."""
    source = {"sd": "SD Memory Card Specification 1.01",
              "cf": "CF+ and CompactFlash Specification 4.1"}[about["slot"]]
    for side in about["sides"].split():
        text = (f"{side.capitalize()} view, drawn from the outlines of the 3D model. Housing after the "
                f"{source}; label and print measured on photographs. Legends are outlines. {about['note']}")
        name = filename.stem + ("-back" if side == "back" else "") + ".svg"
        kit.drawing.write(filename.with_name(name), side,
                          about["title"] + (", back" if side == "back" else ""), text, about["slot"])
        print(f"  {filename.with_name(name)}")


# ------------------------------------------------------------------------- SD

SD_SIZE = (24.0, 32.0, 2.1)
# contacts, from the middle of the card as seen from the back: place, width, first and last y
PADS = [(-9.375, 1.7, 3.7, 7.6), *((-6.875 + 2.5 * n, 1.9, 1.15, 5.6) for n in range(6)),
        (7.85, 1.75, 1.15, 5.6), (9.6, 1.45, 1.15, 5.6)]
WINDOWS = [(-10.35, 1.95, 8.0), *((-7.875 + 2.5 * n, 2.0, 5.95) for n in range(6)), (6.9, 3.5, 5.95)]
# the same for cards with a second row (UHS-II)
PADS_TWO = [(-9.375, 1.65, 3.9, 7.5), *((-6.875 + 2.5 * n, 1.85, 1.55, 5.5) for n in (0, 1, 4, 5)),
            *((-6.875 + 2.5 * n, 1.85, 1.35, 5.5) for n in (2, 3)),
            (8.05, 1.4, 1.5, 5.5), (9.75, 1.2, 1.5, 5.5)]
# The published drawing of this row (Physical Layer Specification 6.00, figure 3-13) has no
# sizes: the order comes from there, the places were measured on a photographed card.
PADS_TWO += [(-6.75, 1.85, 7.1, 10.0), (-4.84, 0.93, 7.45, 9.6), (-3.82, 0.93, 7.45, 9.6),
             (-2.0, 1.65, 7.1, 10.0), (0.75, 1.9, 7.1, 10.8), (2.62, 0.93, 7.45, 9.6),
             (3.64, 0.93, 7.45, 9.6), (5.45, 1.7, 7.1, 10.0)]
WINDOWS_TWO = [(-10.35, 1.85, 13.2), (-8.05, 7.0, 11.3), (-0.4, 7.0, 11.3), (7.05, 3.5, 6.2),
               (7.05, 1.8, 11.3)]


def sd_card(kit, plastic, recess, grip, slider="#9a9a96", pads=None, windows=None, more=(),
            nick=None):
    """Housing, contacts and lock.  recess: (x, y, width, height) of the hollow for the label;
    more: print on the back; nick: (left, right) of a hollow in the lower edge; returns the level of the floor of the hollow."""
    pads, windows = pads or PADS, windows or WINDOWS
    kit.material("contact", like="gold", colour="#f0bb4a", metallic=0.55, roughness=0.34,
                 brushed=("y", 0.05, 0.0009))
    kit.material("solder-mask", like="black", colour="#0b1512", roughness=0.30, edge=None)
    wide = ol.polygon([(0, 0), (20, 0), (24, 4), (24, 32), (0, 32)], [1.0, 0.5, 0.5, 1.0, 1.0], 8)
    slim = ol.polygon([(0.75, 0.02), (20, 0.02), (23.25, 3.27), (23.25, 31.98), (0.75, 31.98)],
                      [0.5, 0.5, 0.5, 0.5, 0.5], 8)
    body = kit.prism("housing", wide, "z", 0.7, 2.1, plastic, round_low=0.12, round_high=0.22,
                     steps=5)
    kit.union(body, kit.prism("back", slim, "z", 0.0, 1.2, plastic, round_low=0.28, steps=5))
    drawing_of(kit).sd(wide, slim, plastic, recess, grip, slider, pads, windows, nick)
    # notch on the right, room for the slider on the left
    kit.cut(body, kit.prism("notch", ol.rect(23.25, 10, 5, 1.5, 0.12), "z", -1, 5, plastic))
    kit.cut(body, kit.prism("slot", ol.rect(-4, 7.8, 4.75, 6.7, 0.12), "z", -1, 5, plastic))
    kit.cut(body, kit.prism("rail", ol.rect(0.2, 8.0, 1.6, 6.3, 0.1), "z", 1.1, 1.6, "dark"))
    if nick:
        kit.cut(body, kit.prism("nick", ol.polygon([(nick[0] - 0.4, 33), (nick[0], 31.65), (nick[1], 31.65),
                                                    (nick[1] + 0.4, 33)]), "z", -1, 1.0, plastic))
    # windows of the contacts, open towards the end; the last two share one
    for start, width, last in windows:
        left = 12 - start - width
        if start == windows[0][0]:                                  # a wall stays along the corner
            shape = [(left, left - 18.9), (left + width, left + width - 18.9), (left + width, last), (left, last)]
        else:
            shape = ol.rect(left, -2, width, last + 2, 0.08)
        kit.cut(body, kit.prism("window", shape, "z", -1, 0.7, plastic))
    # the circuit board shows in the windows, just above the lip at the end
    boards = [kit.prism("board", ol.rect(12.03 - start - width, 0.95, width - 0.06, last - 0.98),
                        "z", 0.685, 0.75, "solder-mask") for start, width, last in windows]
    kit.cut(boards[0], kit.prism("corner", [(17, -1.88), (28, 9.12), (28, -1.88)], "z", 0, 2))
    gold = []
    for place, width, first, last in pads:
        shape = ol.rect(12 - place - width / 2, first, width, last - first, 0.12)
        if place == pads[0][0]:                                     # cut like the corner
            right = 12 - place + width / 2
            shape = ol.polygon([(right - width, first), (right - 0.55, first), (right, first + 0.55),
                                (right, last), (right - width, last)], 0.08)
        gold.append(kit.prism("pad", shape, "z", 0.655, 0.75, "contact", round_low=0.012))
    floor = 2.1 - 0.13
    kit.opening(body, ol.rect(*recess, 1.5, 10), "front", floor=floor, lip=0.05)
    left, right, y = grip                       # ridge for the finger nail
    kit.cut(body, kit.prism("groove", ol.pill((left + right) / 2, y - 0.75, right - left, 0.62),
                            "z", 2.0, 4, plastic, round_low=0.09))
    ridge = kit.prism("ridge", ol.pill((left + right) / 2, y, right - left, 0.72), "z", 1.9, 2.22,
                      plastic, round_high=0.12)
    kit.part("card", [body, ridge, *more])
    kit.part("contacts", [*boards, *gold])
    kit.material("slider", like="ivory", colour=slider, roughness=0.5)
    lock = kit.prism("lock", ol.rect(0.05, 7.9, 0.9, 2.95, 0.15), "z", 0.75, 2.02, "slider",
                     round_low=0.08, round_high=0.08)
    kit.union(lock, kit.prism("foot", ol.rect(0.6, 8.1, 1.1, 2.5, 0.05), "z", 1.15, 1.55, "slider"))
    for y in (8.75, 9.35, 9.95):
        kit.cut(lock, kit.prism("rib", ol.rect(-1, y, 1.13, 0.22, 0.05), "z", 0, 3, "slider"))
    kit.part("lock", lock)
    kit.hold("lock-on", {"lock": {"slide": (0, 3.6, 0)}}, 0.3)
    return floor


# --------------------------------------------------------------- CompactFlash


class CF:
    """Housing of a CompactFlash card.  pins: "top", "bottom" or "right"; at: device (x, y) of the
    corner with the smallest x and y."""

    WIDTH, LENGTH, THICK = 42.8, 36.4, 3.3

    def __init__(self, kit, pins="right", at=(0.0, 0.0), plate="#c3b8a6", lip=True):
        """lip: the edge to pull the card by, on the back; the card then lies 0.63 higher."""
        self.lip, self.base = lip, 0.63 if lip else 0.0
        self.top = self.base + self.THICK + 0.02
        self.kit, self.pins, self.at = kit, pins, np.array(at, float)
        kit.material("shell", like="black", colour="#1a1a1c", roughness=0.42,
                     grain=(0.10, 0.0028), edge=0.10)
        kit.material("plate", like="steel", colour=plate, roughness=0.36, grain=(0.10, 0.0010),
                     brushed=("y" if pins == "right" else "x", 0.05, 0.0006), edge=0.06, wear=0.03)

    def place(self, points):
        """(a, b) to device (x, y)."""
        points = np.asarray(points, float)
        if self.pins == "bottom":
            return points + self.at
        if self.pins == "top":
            return (self.WIDTH, self.LENGTH) - points + self.at
        return np.stack([points[:, 1], self.WIDTH - points[:, 0]], axis=1) + self.at

    def solid(self, name, shape, low, high, material="shell", **more):
        return self.kit.prism(name, self.place(shape), "z", low + self.base, high + self.base, material,
                              **more)

    def box(self, name, a, b, z, material="shell", **more):
        return self.solid(name, ol.rect(a[0], b[0], a[1] - a[0], b[1] - b[0], more.pop("radius", 0.0)),
                          *z, material, **more)

    def housing(self, plate, back=None, clips=None):
        """plate: outline (a, b) of the metal on the front, back: the same for the back."""
        kit = self.kit
        body = self.box("housing", (0, self.WIDTH), (0, self.LENGTH), (0, self.THICK), radius=0.5,
                        round_low=0.12, round_high=0.12)
        # guide grooves, open at the pins; the wide one keeps the card from going in wrong
        end, stop = self.LENGTH + 2, self.LENGTH - 25.78
        kit.cut(body, self.box("groove", (-2, 1.01), (stop, end), (1.155, 2.145)))
        kit.cut(body, self.box("groove", (self.WIDTH - 1.01, self.WIDTH + 2), (stop, end), (0.85, 2.45)))
        for side in ((-2, 1.01), (self.WIDTH - 1.01, self.WIDTH + 2)):    # and open to the back
            kit.cut(body, self.box("notch", side, (self.LENGTH - 15, self.LENGTH - 12), (-2, 1.5)))
        if self.lip:
            kit.union(body, self.box("lip", (0.57, self.WIDTH - 0.57), (0, 0.76), (-0.63, 0.4), radius=0.2,
                                     round_low=0.12))
        metal = []
        for side, shape in (("front", plate), ("back", plate if back is None else back)):
            top = side == "front"
            level = self.THICK if top else 0.0
            sign = 1 if top else -1
            kit.cut(body, self.solid("bed", ol.offset(ol.positive(shape), 0.07),
                                     *sorted((level - sign * 0.3, level + sign * 2))))
            sheet = self.solid("sheet", shape, *sorted((level - sign * 0.35, level + sign * 0.02)),
                               "plate", **{"round_high" if top else "round_low": 0.07})
            metal.append(sheet)
        for side in clips or ():                # metal that is folded round the edge
            low, high = ((-0.3, 1.2) if side == "low" else (self.WIDTH - 1.2, self.WIDTH + 0.3))
            fold = self.box("fold", (low, high), clips[side], (0.0, self.THICK + 0.05), "plate",
                            radius=0.2, round_low=0.16, round_high=0.16)
            kit.cut(body, self.box("gap", (low - 1, high) if side == "low" else (low, high + 1),
                                   (clips[side][0] - 0.06, clips[side][1] + 0.06), (-1, 5)))
            strap = (0.2, 2.0) if side == "low" else (self.WIDTH - 2.0, self.WIDTH - 0.2)
            kit.union(fold, self.box("strap", strap, (clips[side][0] + 0.01, clips[side][1] - 0.01),
                                     (self.THICK - 0.3, self.THICK + 0.04), "plate"))
            metal.append(fold)
        drawing_of(kit).cf(self, plate, (5.1, self.WIDTH - 5.1))
        self.pin_holes(body)
        return [body, *metal]

    def pin_holes(self, body):
        """Two rows of 25 holes with a lead-in, and the sleeves in them."""
        kit, axis = self.kit, "x" if self.pins == "right" else "y"
        edge = self.place([(0, self.LENGTH)])[0][0 if axis == "x" else 1]
        out = -1 if self.pins == "top" else 1

        def deep(profile):
            """(radius, mm below the edge) to levels."""
            return [(radius, edge - out * depth) for radius, depth in profile]
        # the socket is a piece of its own between the ends of the frame
        for a in (5.1, self.WIDTH - 5.1):
            for low, high in ((-1, 0.18), (self.THICK - 0.18, 5)):
                kit.cut(body, self.box("joint", (a - 0.06, a + 0.06), (34.9, 40), (low, high)))
            kit.cut(body, self.box("joint", (a - 0.06, a + 0.06), (36.2, 40), (-1, 5)))
        kit.material("sleeve", like="steel", colour="#e6e1d6", metallic=0.6, roughness=0.3)
        sleeves = []
        for row in (self.base + 1.65 - 0.635, self.base + 1.65 + 0.635):
            for index in range(25):
                a = self.WIDTH / 2 + (index - 12) * 1.27
                where = self.place([(a, 0)])[0]
                centre = (where[0], row) if axis == "y" else (where[1], row)
                kit.cut(body, kit.revolve("hole", deep([(0.34, 6), (0.34, 0.55), (0.50, 0.12),
                                                        (0.53, 0.0), (0.53, -1)]), axis,
                                          centre, "shell", 16))
                sleeves.append(kit.revolve("sleeve", deep([(0.335, 5.9), (0.335, 0.6), (0.24, 0.6),
                                                          (0.24, 4.5)]), axis,
                                           centre, "sleeve", 12))
        kit.part("contacts", sleeves, detail=0.35)


def plate(rear=0.75, front=34.35, side=2.03, radius=1.6, wing=0.0, wings=(3.0, 19.0), tongue=0.0,
          tongues=(4.2, 38.6)):
    """Outline (a, b) of the metal: a round rectangle; with wings at the long sides and a tongue
    towards the pins as punched metal has them."""
    low, high = side, CF.WIDTH - side
    if not wing and not tongue:
        return ol.rect(low, rear, high - low, front - rear, radius, 10)
    points = [(low, rear), (high, rear)]
    radii = [radius, radius]
    if wing:
        points += [(high, wings[0]), (high + wing, wings[0] + wing), (high + wing, wings[1]),
                   (high, wings[1] + wing)]
        radii += [0.1] * 4
    points.append((high, front))
    radii.append(radius)
    if tongue:
        points += [(tongues[1], front), (tongues[1], front + tongue), (tongues[0], front + tongue),
                   (tongues[0], front)]
        radii += [0.1] * 4
    points.append((low, front))
    radii.append(radius)
    if wing:
        points += [(low, wings[1] + wing), (low - wing, wings[1]), (low - wing, wings[0] + wing),
                   (low, wings[0])]
        radii += [0.1] * 4
    return ol.polygon(points, radii, 8)
