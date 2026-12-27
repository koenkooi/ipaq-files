"""Flat SVG drawings of the cards, from the same outlines as the 3D models.

`cards.py` hands every piece of print to `Drawing` while it builds the model; the housing is
drawn here, with the sizes that the model uses.  Ten units are one millimetre, like in the
other accessory drawings.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import re
from collections import Counter
from xml.sax.saxutils import escape

import numpy as np

import finish
import outline as ol

MARGIN = 6


def number(value):
    return f"{value:.2f}".rstrip("0").rstrip(".").replace("-0", "0" if value > -0.005 else "-0")


def tone(colour, factor):
    """A lighter (factor above 1) or darker colour."""
    parts = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    if factor > 1:
        parts = [value + (255 - value) * (factor - 1) for value in parts]
    else:
        parts = [value * factor for value in parts]
    return "#" + "".join(f"{round(min(255, value)):02x}" for value in parts)


def borders(mesh, points):
    """Outlines (a, b) of a sheet of faces, seen from the front; side walls do not count."""
    spots, index = {}, []
    for a, b in np.round(points, 5):
        index.append(spots.setdefault((a, b), len(spots)))
    count = Counter()
    for face in mesh.polygons:
        corners = [index[i] for i in face.vertices]
        if abs(ol.area(points[list(face.vertices)])) < 1e-7:
            continue
        for start, end in zip(corners, corners[1:] + corners[:1]):
            if start != end:
                count[(start, end)] += 1
    follow = {}
    for (start, end), times in count.items():
        if (end, start) not in count:
            follow.setdefault(start, []).append(end)
    places, loops = list(spots), []
    while follow:
        start = next(iter(follow))
        loop, spot = [], start
        while spot in follow:
            loop.append(places[spot])
            after = follow[spot].pop()
            if not follow[spot]:
                del follow[spot]
            spot = after
        if len(loop) > 2:
            loops.append(np.array(loop))
    return loops


class Drawing:
    """The front and the back of one card."""

    def __init__(self, kit):
        self.kit, self.defs = kit, {}
        self.sheets = {"front": {}, "back": {}}         # side -> group -> elements

    def add(self, side, group, element):
        self.sheets[side].setdefault(group, []).append(element)

    def colour(self, material, along=None):
        """Fill for a finish: its colour, or a gradient when it has a ramp from `along`."""
        recipe = finish.of(self.kit.material(material))
        if not recipe.get("ramp"):
            return recipe["colour"]
        axis, stops = recipe["ramp"]
        first, last = (stops[i][0] for i in (0, -1))
        ends = [np.array(along, float) * 10 + 10 * at * np.eye(2)["xy".index(axis)] for at in (first, last)]
        inner = "".join(f'<stop offset="{number((at - first) / (last - first))}" stop-color="{shade}"/>'
                        for at, shade in stops)
        return self.gradient(f"ink-{material}", ends[0], ends[1], inner)

    def gradient(self, name, start, end, stops):
        if not isinstance(stops, str):
            stops = "".join(f'<stop offset="{number(at)}" stop-color="{shade}"/>' for at, shade in stops)
        self.defs[name] = (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" '
                           f'x1="{number(start[0])}" y1="{number(start[1])}" x2="{number(end[0])}" '
                           f'y2="{number(end[1])}">{stops}</linearGradient>')
        return f"url(#{name})"

    def clip(self, name, shape):
        self.defs[name] = f'<clipPath id="{name}"><path d="{self.path("front", [shape])}"/></clipPath>'
        return name

    def path(self, side, outlines):
        """Path data; the back is seen from behind."""
        text = []
        for shape in outlines:
            shape = np.asarray(shape, float) * 10
            if side == "back":
                shape = shape * (-1, 1) + (self.kit.size[0] * 10, 0)
            kept = [shape[0]]
            for index in range(1, len(shape)):          # leave out points on a straight line
                a, b = kept[-1], shape[(index + 1) % len(shape)]
                way, here = b - a, shape[index] - a
                if abs(way[0] * here[1] - way[1] * here[0]) > 0.012 * max(np.hypot(*way), 1e-6):
                    kept.append(shape[index])
            text.append("M" + "L".join(f"{number(x)} {number(y)}" for x, y in kept) + "Z")
        return "".join(text)

    def relief(self, side, group, outlines, colour):
        """Raised letters in the colour of the housing: light and dark edges."""
        for move, shade in ((-0.05, tone(colour, 1.45)), (0.05, tone(colour, 0.6)), (0.0, tone(colour, 1.1))):
            shift = (-move if side == "back" else move, move)
            self.fill(side, group, [np.asarray(shape, float) + shift for shape in outlines], shade)

    def fill(self, side, group, outlines, colour, extra=""):
        self.add(side, group, f'<path d="{self.path(side, outlines)}" fill="{colour}" '
                              f'fill-rule="evenodd"{" " + extra if extra else ""}/>')

    # ------------------------------------------------------------------ SD

    def sd(self, wide, slim, plastic, recess, grip, slider, pads, windows, nick):
        base = finish.of(self.kit.material(plastic))["colour"]
        dark = tone(base, 0.55)
        body = self.gradient("housing", (0, 0), (240, 320), [
            (0, tone(base, 1.22)), (0.25, base), (0.7, tone(base, 0.88)), (1, tone(base, 1.08))])
        room = [(-1, 7.8), (0.75, 7.8), (0.75, 14.5), (-1, 14.5)]
        notch = [(23.25, 10), (25, 10), (25, 11.5), (23.25, 11.5)]
        shape = _without(wide, room, notch)
        for side in ("front", "back"):
            self.fill(side, "card-body", [shape], body, f'stroke="{dark}" stroke-width="1.4"')
        edge = self.clip("card-edge", shape)
        rim = f'fill-opacity="0" stroke-linejoin="round" clip-path="url(#{edge})"'
        self.fill("front", "card-body", [ol.offset(ol.positive(wide), -0.28)], "#000",
                  f'{rim} stroke="{tone(base, 1.35)}" stroke-width="0.9" stroke-opacity=".75"')
        hollow = ol.rect(*recess, 1.5, 8)
        self.fill("front", "card-body", [hollow], tone(base, 0.8),
                  f'stroke="{tone(base, 1.4)}" stroke-width="0.8"')
        left, right, y = grip
        self.fill("front", "card-body", [ol.pill((left + right) / 2, y - 0.75, right - left, 0.62)], dark)
        ridge = ol.pill((left + right) / 2, y, right - left, 0.72)
        self.fill("front", "card-body", [ridge], tone(base, 1.18), f'stroke="{dark}" stroke-width="0.5"')
        # the back: a step along the edges, the windows, the contacts
        self.fill("back", "card-body", [slim], body,
                  f'stroke="{tone(base, 1.45)}" stroke-width="1" stroke-linejoin="round"')
        if nick:
            low, high = nick
            self.fill("back", "card-body", [[(low - 0.4, 32), (low, 31.65), (high, 31.65), (high + 0.4, 32)]], dark)
        for index, (start, width, last) in enumerate(windows):
            x = 12 - start - width
            hole = [(x, 0.95), (x + width, 0.95), (x + width, last), (x, last)]
            open_end = [(x, 0.1), (x + width, 0.1), (x + width, 0.95), (x, 0.95)]
            if index == 0:
                hole[:2], open_end = [(x, x - 18.9), (x + width, x + width - 18.9)], None
            if open_end:
                self.fill("back", "contacts", [open_end], tone(base, 0.72))
            self.fill("back", "contacts", [hole], "#0d1714", f'stroke="{dark}" stroke-width="0.7"')
        gold = self.gradient("gold", (0, 10), (240, 110), [
            (0, "#c98f35"), (0.3, "#f3cb70"), (0.55, "#dba545"), (0.8, "#f6d78a"), (1, "#c88e36")])
        for index, (place, width, first, last) in enumerate(pads):
            x = 12 - place - width / 2
            pad = ol.rect(x, first, width, last - first, 0.12, 3)
            if index == 0:
                pad = ol.polygon([(x, first), (x + width - 0.55, first), (x + width, first + 0.55),
                                  (x + width, last), (x, last)], 0.08, 3)
            name = index and index if index < 9 else index + 1
            self.fill("back", "contacts", [pad], gold, f'id="contact-{name or 9}"')
        knob = ol.rect(0.05, 7.9, 0.9, 2.95, 0.15, 3)
        for side in ("front", "back"):
            self.fill(side, "lock", [ol.rect(0.0, 7.8, 0.75, 6.7)], dark, 'fill-opacity=".55"')
            self.fill(side, "lock", [knob], slider, f'stroke="{tone(slider, 0.55)}" stroke-width="0.6"')
            for y in (8.75, 9.35, 9.95):
                self.fill(side, "lock", [ol.rect(0.05, y, 0.7, 0.2)], tone(slider, 0.6))

    # --------------------------------------------------------- CompactFlash

    def cf(self, card, plate, joints):
        w, h = card.WIDTH, card.LENGTH
        shell = self.gradient("housing", (0, 0), (300, 420), [
            (0, "#3d3d41"), (0.2, "#242428"), (0.75, "#17171a"), (1, "#333338")])
        self.fill("front", "card-body", [card.place(ol.rect(0, 0, w, h, 0.5, 5))], shell,
                  'stroke="#0b0b0d" stroke-width="1.2"')
        self.fill("front", "card-body", [card.place(ol.rect(0.3, 0.3, w - 0.6, h - 0.6, 0.4, 5))], "#000",
                  'fill-opacity="0" stroke="#5a5a60" stroke-width="0.7" stroke-opacity=".7"')
        for a in joints:
            self.fill("front", "connector", [card.place(ol.rect(a - 0.06, h - 1.5, 0.12, 1.5))], "#050506")
        self.fill("front", "connector", [card.place(ol.rect(joints[0], h - 0.35, joints[1] - joints[0], 0.35))],
                  "#0a0a0c")
        for index in range(25):
            a = w / 2 + (index - 12) * 1.27
            self.fill("front", "connector", [card.place(ol.rect(a - 0.42, h - 0.26, 0.84, 0.26))], "#4a4a50")
        base = finish.of(self.kit.material("plate"))["colour"]
        metal = self.gradient("metal", (0, 0), (w * 10, h * 3), [
            (0, tone(base, 0.9)), (0.12, tone(base, 1.5)), (0.35, base), (0.6, tone(base, 1.3)),
            (0.85, tone(base, 0.92)), (1, tone(base, 1.45))])
        self.fill("front", "card-body", [card.place(plate)], metal,
                  f'stroke="{tone(base, 0.5)}" stroke-width="0.9" stroke-linejoin="round"')

    # ---------------------------------------------------------------- file

    def write(self, filename, side, title, text, slot, extra=""):
        width, height = (round(value * 10 + 2 * MARGIN, 1) for value in self.kit.size[:2])
        name, groups = self.kit.name + ("-back" if side == "back" else ""), []
        for group in ("card-body", "contacts", "connector", "lock", "label", "print", "sticker"):
            if self.sheets[side].get(group):
                inside = "\n".join(self.sheets[side][group])
                groups.append(f'<g id="{group}">\n{inside}\n</g>')
        content = "\n".join(groups)
        used = [text for key, text in self.defs.items() if f"url(#{key})" in content]
        filename.parent.mkdir(parents=True, exist_ok=True)
        filename.write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- SPDX-FileCopyrightText: 2026 Koen Kooi -->
<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<svg xmlns="http://www.w3.org/2000/svg" width="{number(width * .75)}" height="{number(height * .75)}" viewBox="0 0 {number(width)} {number(height)}" id="{name}" data-accessory="{self.kit.name}" data-requires="slot:{slot}" data-provides="" data-view="{side}" data-units-per-mm="10"{extra} role="img" aria-labelledby="title description">
<title id="title">{escape(title)}</title>
<desc id="description">{escape(text)}</desc>
<defs>
{chr(10).join(used)}
</defs>
<g transform="translate({MARGIN} {MARGIN})">
{content}
</g>
</svg>
''', encoding="utf-8")
        assert len(re.findall(r'\bid="([^"]+)"', content)) == len(set(re.findall(r'\bid="([^"]+)"', content)))


def _without(shape, *boxes):
    """A card outline with rectangular bites at the left and the right edge."""
    room, notch = (np.array(box, float) for box in boxes)
    shape = np.asarray(shape, float)
    top = shape[np.argsort(np.arctan2(shape[:, 1] - 16, shape[:, 0] - 12))]
    right = [(24, notch[0][1]), notch[0], notch[3], (24, notch[2][1])]
    left = [(0, room[2][1]), room[2], room[1], (0, room[0][1])]
    result = []
    for point in top:
        result.append(tuple(point))
    turn = [np.arctan2(p[1] - 16, p[0] - 12) for p in result]
    # both bites lie above the middle: put them where their angle belongs
    at = next(i for i, t in enumerate(turn) if t > np.arctan2(11.5 - 16, 12))
    result[at:at] = right
    return np.array(left + result, float)
