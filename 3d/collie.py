"""Sharp Zaurus SL-5500 (Collie) with the German keyboard.

The device is built like the real one: a silver back shell, a black frame that carries the
keyboard, a silver housing round the display, and a slider with the controls that travels on two
silver rails.  Sizes are in mm, device coordinates as in kit.py.  Heights marked "estimate" are
not visible in any photograph.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

import outline as ol
from kit import READING

NAME = "sl-5500"
SIZE = (74.0, 138.0, 18.0)              # published, slider closed, without the flip cover
OUTPUT = "sl-5500/sl-5500.glb"
REQUIRED = (
    "body", "body-inside", "slider-inside", "screen", "window", "led-mail",
    "led-mail-lit", "led-charge", "led-charge-lit",
    "slider", "button-home", "button-calendar", "button-contacts", "button-menu", "button-mail",
    "button-cancel", "button-ok", "button-cursor", "button-select", "stylus", "battery-door",
    "battery", "battery-switch", "io-cover", "cover",
    "key-q", "key-w", "key-e", "key-r", "key-t", "key-z", "key-u", "key-i", "key-o", "key-p",
    "key-a", "key-s", "key-d", "key-f", "key-g", "key-h", "key-j", "key-k", "key-l",
    "key-y", "key-x", "key-c", "key-v", "key-b", "key-n", "key-m",
    "key-backspace", "key-shift-left", "key-shift-right", "key-comma-semicolon", "key-fn",
    "key-tab", "key-slash", "key-space", "key-quote", "key-period", "key-enter")
VIEWS = {
    "open": {"table": (-26, 42), "clips": {"slider-open": 1}},
    "cover": {"table": (-34, 34), "clips": {"slider-open": 1, "cover-open": 1}},
    "back-open": {"table": (28, 48), "face": "down", "clips": {"slider-open": 1, "battery-door-open": 1,
                                               "stylus-out": 0.35}},
    "cover-closed": {"table": (-20, 48), "clips": {"cover-open": 0.004}},
    "right-side": {"from": (66, 6), "at": (74, 78, 8), "width": 78, "clips": {"slider-open": 1}},
    "keyboard": {"from": (-12, 28), "at": (37, 108, 13), "width": 76, "clips": {"slider-open": 1}},
    "buttons": {"from": (-14, 24), "at": (37, 113, 16), "width": 66},
    "top-end": {"from": (150, 45), "at": (37, 0, 6), "width": 80},
    "connector": {"from": (18, -62), "at": (37, 137, 4), "width": 66, "clips": {"io-cover-open": 1}},
    "back-print": {"from": (172, 14), "at": (30, 62, 0), "width": 62},
}

DRAWING = ol.Drawing(Path(__file__).parent / "../sl-5500/sl-5500-framed-template.svg",
                     704 / 74, (48, 67))
MID = 37.0                              # middle line
TRAVEL = 33.1                           # of the slider
BED = 12.4                              # keyboard, estimate
BASE = 13.3                             # lower edge of the two front shells
FACE = 17.4                             # front of the display housing


def lip(x):
    """Lower edge of the display housing: y at x."""
    return 91.0 + 4.4 * ((np.asarray(x, float) - MID) / MID) ** 2


def smooth(value, low, high):
    t = np.clip((np.asarray(value, float) - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def least(a, b, k):
    """Smaller of two heights with a soft change-over of about k mm."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def bezier(points, count):
    t = np.linspace(0, 1, count)[:, None]
    a, b, c = (np.asarray(p, float) for p in points)
    return (1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c


def dense(shape, step=1.0):
    """Outline with extra points on its long lines."""
    shape = np.asarray(shape, float)
    result = []
    for a, b in zip(shape, np.roll(shape, -1, axis=0)):
        count = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        result.extend(a + (b - a) * i / count for i in range(count))
    return np.array(result)


def along(line, step):
    """Open line with extra points."""
    line = np.asarray(line, float)
    result = []
    for a, b in zip(line[:-1], line[1:]):
        count = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        result.extend(a + (b - a) * i / count for i in range(count))
    return np.array([*result, line[-1]])


def along_line(ends, count):
    return np.linspace(np.asarray(ends[0], float), np.asarray(ends[1], float), count)


# ------------------------------------------------------------------ shapes of our own


def rings(kit, name, stack, axis, materials):
    """Solid through a stack of outlines.  materials: [(first ring, name), ...]."""
    thing = kit.loft(name, stack, axis, materials[0][1])
    count = len(stack[0][0])
    index = np.zeros(len(thing.data.polygons), np.int32)
    for slot, (first, material) in enumerate(materials):
        if slot:
            thing.data.materials.append(kit.material(material))
        index[first * count:(len(stack) - 1) * count] = slot
        if first == 0:
            index[-2] = slot
    index[-1] = len(materials) - 1
    thing.data.polygons.foreach_set("material_index", index)
    return thing


def hole(kit, target, shape, side, level, floor, edge=0.3, wall="silver", inside="dark",
         depth=None, surface=None, step=1.0):
    """Cut a recess whose upper edge is rounded with radius `edge`.

    level    of the surface around it, or 0 when `surface` gives it
    floor    level of the bottom
    depth    mm of wall in the colour `wall`; below it everything is `inside`
    surface  function (points) -> level, for curved faces"""
    axis = {"front": "z", "back": "z", "left": "x", "right": "x", "top": "y", "bottom": "y"}[side]
    sign = 1 if side in ("front", "right", "bottom") else -1
    shape = dense(ol.positive(shape), step)

    def at(outline, height):
        base = level if surface is None else surface(outline)
        return base + sign * height
    start = math.radians(14)
    stack = []
    high = ol.offset(shape, edge * (1 - math.sin(start)) + (0.05 + 0.03 * edge) / math.tan(start))
    stack.append((high, at(high, 0.0) + sign * 12.0))
    stack.append((high, at(high, 0.05)))
    for turn in np.linspace(start, math.pi / 2, 5):
        ring = ol.offset(shape, edge * (1 - math.sin(turn)))
        stack.append((ring, at(ring, -edge * (1 - math.cos(turn)))))
    change = len(stack)
    depth = max(0.5, edge + 0.3) if depth is None else depth
    if abs(np.mean(at(shape, 0)) - floor) > depth + 0.05:
        stack.append((shape, at(shape, -depth)))
        change = len(stack) - 1
    stack.append((shape, np.full(len(shape), float(floor))))
    colours = [(0, wall), (change, inside)] if inside != wall else [(0, wall)]
    return kit.cut(target, rings(kit, "hole", stack, axis, colours))


def pebble(kit, name, shape, side, base, profile, material, surface=None, inner=(0.93, 0.82, 0.66, 0.5, 0.33, 0.17)):
    """Key or button: an outline with a freely shaped top.

    profile  [(inset, height), ...] from the wall to the flat or dished middle; the last height is
             the one in the centre
    surface  function (points) -> level that is added to the heights"""
    axis = {"front": "z", "back": "z", "left": "x", "right": "x", "top": "y", "bottom": "y"}[side]
    sign = 1 if side in ("front", "right", "bottom") else -1
    shape = ol.positive(shape)
    lift = (lambda s: 0.0) if surface is None else surface
    stack = [(shape, np.full(len(shape), float(base)))]
    for inset, height in profile[:-1]:
        ring = ol.offset(shape, -inset) if inset else shape
        stack.append((ring, lift(ring) + sign * height))
    last, edge = ring, profile[-2][1]
    middle = (last.min(0) + last.max(0)) / 2
    for scale in (*inner, 0.06):
        ring = middle + (last - middle) * scale
        height = profile[-1][1] + (edge - profile[-1][1]) * scale ** 2
        stack.append((ring, lift(ring) + sign * height))
    return kit.loft(name, stack, axis, material)


def sheet(kit, name, x, y, z, material):
    """Closed solid under a net of points (rows, columns) whose border lies in one plane."""
    rows, columns = x.shape
    points = np.stack([x, y, z], axis=-1).reshape(-1, 3)
    faces = [(r * columns + c, r * columns + c + 1, (r + 1) * columns + c + 1, (r + 1) * columns + c)
             for r in range(rows - 1) for c in range(columns - 1)]
    border = [c for c in range(columns)] \
        + [r * columns + columns - 1 for r in range(1, rows)] \
        + [(rows - 1) * columns + c for c in range(columns - 2, -1, -1)] \
        + [r * columns for r in range(rows - 2, 0, -1)]
    faces.append(border[::-1])
    return kit._object(name, points, faces, material)


def bar(kit, name, low, high, material, edge=0.0):
    """Box between two corners, its edges along z rounded a little."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    radius = min(edge, (x1 - x0) * 0.49, (y1 - y0) * 0.49)
    return kit.prism(name, ol.rect(x0, y0, x1 - x0, y1 - y0, radius, 3), "z", z0, z1, material,
                     round_low=0, round_high=0)


def pins(kit, name, start, step, count, size, material="gold"):
    """Row of small contacts, one object each."""
    result = []
    for index in range(count):
        low = np.asarray(start, float) + np.asarray(step, float) * index
        result.append(bar(kit, f"{name}-{index}", low, low + np.asarray(size, float), material))
    return result


def common(kit, target, tool):
    """Keep only what lies inside the tool as well."""
    kit._boolean(target, tool, "INTERSECT")
    kit.remove(tool)


def _contains(loop, point):
    """Is the point inside the closed outline?"""
    x, y = loop[:, 0], loop[:, 1]
    after_x, after_y = np.roll(x, -1), np.roll(y, -1)
    over = (y > point[1]) != (after_y > point[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        cut = x + (point[1] - y) * (after_x - x) / (after_y - y)
    return int((over & (point[0] < cut)).sum()) % 2


def fill(kit, name, glyphs, side, level, material="ink", merge=False):
    """Flat print from lists of outlines, filled even-odd; any outline may lie in any other.
    merge: the glyphs may overlap and become one shape."""
    axis, sign = {"front": ("z", 1), "back": ("z", -1), "left": ("x", -1), "right": ("x", 1),
                  "top": ("y", -1), "bottom": ("y", 1)}[side]
    points, faces = [], []
    for group in ([glyphs] if merge else [[glyph] for glyph in glyphs]):
        group = [[dense(ol.clean(shape), 0.8) for shape in glyph] for glyph in group]
        loops = [loop for glyph in group for loop in glyph]
        flat = [Vector(p) for loop in loops for p in loop]
        edges, start = [], 0
        for loop in loops:
            edges += [(start + i, start + (i + 1) % len(loop)) for i in range(len(loop))]
            start += len(loop)
        found, _, triangles, *_ = delaunay_2d_cdt(flat, edges, [], 1, 1e-5)
        base = len(points)
        points.extend(kit.lift(np.array([tuple(v) for v in found]), level, axis))
        for triangle in triangles:
            middle = sum((Vector(found[i]) for i in triangle), Vector((0, 0))) / 3
            if any(sum(_contains(loop, middle) for loop in glyph) % 2 for glyph in group):
                faces.append(kit._outwards([base + i for i in triangle], points, side))
    return kit._object(name, np.array(points), faces, material, sheet=True)


# Letters of the maker's mark, traced from a photo of the front, in 1/94 mm.  Each outline is a list
# of runs; a run of more than two points is a smooth curve, runs meet in corners.
SHARP = (
    [[[(418, 147), (405, 186)],
      [(405, 186), (345, 172), (285, 164), (240, 167), (221, 181), (230, 196), (260, 207), (320, 220),
       (385, 237), (420, 258), (430, 285), (420, 312), (388, 332), (330, 342), (270, 342), (200, 332),
       (135, 312)], [(135, 312), (150, 272)],
      [(150, 272), (215, 293), (275, 304), (325, 304), (346, 293), (340, 277), (310, 266), (250, 254),
       (190, 240), (150, 220), (134, 192), (145, 162), (180, 142), (235, 132), (300, 131), (360, 136),
       (418, 147)]]],
    [[[(450, 137), (518, 137)], [(518, 212), (664, 212)], [(664, 137), (733, 137)],
      [(733, 337), (664, 337)], [(664, 249), (518, 249)], [(518, 337), (450, 337)]]],
    [[[(868, 137), (965, 137)], [(1072, 337), (985, 337)], [(957, 288), (834, 288)],
      [(800, 337), (750, 337)]], [[(893, 186), (893, 186)], [(935, 249), (850, 249)]]],
    [[[(1088, 137), (1180, 132), (1260, 133), (1320, 142), (1355, 162), (1367, 190), (1355, 217),
       (1320, 238), (1272, 249)], [(1272, 249), (1368, 337)], [(1270, 337), (1168, 249)],
      [(1168, 249), (1180, 238), (1240, 231), (1290, 217), (1306, 194), (1290, 172), (1245, 162),
       (1155, 161)], [(1155, 337), (1088, 337)]]],
    [[[(1390, 137), (1480, 131), (1560, 133), (1625, 146), (1660, 171), (1668, 200), (1650, 232),
       (1600, 256), (1530, 269), (1458, 270)], [(1458, 337), (1390, 337)]],
     [[(1458, 162), (1530, 162), (1580, 173), (1598, 198), (1583, 222), (1540, 236), (1458, 240)]]])


def traced(outline):
    """Closed outline from its runs."""
    return np.vstack([ol.spline(np.array(run, float), False, 5) if len(run) > 2 else np.array(run, float)
                      for run in outline])


def sharp(centre, width, side="front"):
    """The maker's mark round a centre."""
    size = np.array([width / 1534 * (-1 if side == "back" else 1), 2.32 / 211 * width / 16.25])
    return [[(traced(o) - (901.5, 237)) * size + centre for o in glyph] for glyph in SHARP]


def words(kit, name, string, side, at, height, level, material="ink", font="helvetica", align="centre",
          turn=0.0, depth=0.0, width=None, spacing=1.0, weight=0.0, fine=0.0):
    """Like Kit.text, with two more things: `weight` mm are added on each side of a stroke, and no
    edge is longer than `fine` mm, so that the words can bend with a curved face."""
    def shape(body, size):
        curve = bpy.data.curves.new("text", "FONT")
        curve.body, curve.font, curve.size = body, kit.font(font), size
        curve.space_character, curve.resolution_u = spacing, 2
        curve.offset = weight * size / height * 0.7
        curve.extrude = depth / 2
        curve.fill_mode = "FRONT" if depth else "BOTH"
        thing = bpy.data.objects.new("text", curve)
        bpy.context.scene.collection.objects.link(thing)
        mesh = bpy.data.meshes.new_from_object(
            thing.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(thing)
        bpy.data.curves.remove(curve)
        work = bmesh.new()
        work.from_mesh(mesh)
        for _ in range(7 if fine else 0):
            long = [edge for edge in work.edges if edge.calc_length() > fine * size / height * 0.7]
            if not long:
                break
            bmesh.ops.subdivide_edges(work, edges=long, cuts=1)
            bmesh.ops.triangulate(work, faces=work.faces[:])
        points = np.array([v.co for v in work.verts]).reshape(-1, 3)
        faces = [tuple(v.index for v in face.verts) for face in work.faces]
        work.free()
        bpy.data.meshes.remove(mesh)
        return points, faces
    axis, sign = {"front": ("z", 1), "back": ("z", -1), "left": ("x", -1), "right": ("x", 1),
                  "top": ("y", -1), "bottom": ("y", 1)}[side]
    capital, _ = shape("H", 10.0)
    points, faces = shape(string, 10.0 * height / np.ptp(capital[:, 1]))
    low, high = points[:, 0].min(), points[:, 0].max()
    if width:
        points[:, 0] = low + (points[:, 0] - low) * width / (high - low)
        high = low + width
    points[:, 0] -= {"left": low, "centre": (low + high) / 2, "right": high}[align]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    u, v = points[:, 0] * c - points[:, 1] * s, points[:, 0] * s + points[:, 1] * c
    right, up = (np.array(direction, float) for direction in READING[side])
    flat = np.asarray(at, float) + u[:, None] * right + v[:, None] * up
    return kit._object(name, kit.lift(flat, level + sign * (points[:, 2] + depth / 2), axis), faces,
                       material, sheet=True)


def screw(kit, target, centre, side, level, radius, sunk=0.35, wall="silver", surface=None,
          material="steel", gap=0.14):
    """Pan head screw in a countersunk hole, with a cross."""
    sign = 1 if side in ("front", "right", "bottom") else -1
    axis = {"front": "z", "back": "z", "left": "x", "right": "x", "top": "y", "bottom": "y"}[side]
    if surface is not None:
        level = float(np.asarray(surface(np.array([centre], float))).ravel()[0])
    hole(kit, target, ol.circle(*centre, radius + gap, 40), side, level,
         level - sign * (sunk + 0.9), 0.12 if gap > 0.1 else 0.05, wall, "dark", depth=min(sunk + 0.1, 0.6)
         if sunk > 0.3 else 0.35)
    top = level - sign * sunk
    profile = [(radius, top - sign * 0.8), (radius, top - sign * 0.22),
               (radius * 0.93, top - sign * 0.09), (radius * 0.78, top - sign * 0.02),
               (radius * 0.5, top), (0.0, top)]
    head = kit.revolve("screw", profile, axis, centre, material, 40)
    arm, half = radius * 0.60, radius * 0.15
    cross = ol.polygon([(-half, -arm), (half, -arm), (half, -half), (arm, -half), (arm, half),
                        (half, half), (half, arm), (-half, arm), (-half, half), (-arm, half),
                        (-arm, -half), (-half, -half)], 0.04, 2)
    cross = ol.move(cross, *centre, turn=23)
    small = np.asarray(centre) + (cross - np.asarray(centre)) * 0.55
    kit.cut(head, kit.loft("cross", [(cross, top + sign * 1), (cross, top + sign * 0.01),
                                     (small, top - sign * 0.5)], axis, material))
    return head


# --------------------------------------------------------------------- back shell


def back_shell(kit):
    """Silver back with its profiled sides.  Both sides change their section on the way down: the
    upper part ends in a pointed tongue at y 102, below it runs a plain bevel.  The left side has a
    fine crease; the right side a channel between two raised lips, and a hollow near the back."""
    plan = dense(ol.rect(0, 0.6, 74, 137.1, [1.6, 1.6, 3.4, 3.4], 12), 1.8)
    # finer where the profile of the side changes
    plan = np.vstack([dense(np.vstack([a, b]), 0.29)[:max(1, int(math.ceil(abs(b[1] - a[1]) / 0.29)))]
                      if 68 < a[1] < 105 and abs(a[0] - b[0]) < 1e-6 else a[None]
                      for a, b in zip(plan, np.roll(plan, -1, axis=0))])
    x, y = plan.T
    left = x < MID
    drop = smooth(y, 69.5, 84.5)                          # the step for the rail

    def curve(points, level, wall=()):
        """Inset as a function of the height: a curve near the back and the wall above it."""
        line = np.vstack([bezier(points, 40)[::-1], *wall])
        return np.interp(level, line[:, 1], line[:, 0])

    # height and inset of each ring, first the left side, then the right side
    crease = 7.6 - 3.35 * drop
    rings_left = [(10.7, 0.35), (10.55, 0.2), (10.3, 0.2)]
    rings_left += [(10.3 + (crease + 0.2 - 10.3) * part, 0.2) for part in (0.25, 0.5, 0.75)]
    for shift, deep in ((0.2, 0), (0.15, 0), (0.09, 0.1), (0.05, 0.5), (0.02, 0.9), (0, 1), (-0.03, 0.9),
                        (-0.07, 0.5), (-0.12, 0.1), (-0.17, 0), (-0.22, 0)):
        rings_left.append((crease + shift, 0.2 + 0.2 * deep))
    # near the back the rings keep their distance from the side and change their height: the upper
    # part is a shoulder that rolls over, the lower part a bevel, and the tongue between them ends
    # in one smooth curve from the edge of the back to its tip
    start = np.linspace(0, 1, 27)
    places = 0.36 + 5.84 * start ** 1.3
    shoulder = np.vstack([bezier([(0.36, 3.3), (0.95, 0.3), (4.0, 0.22)], 40), [(6.2, 0.0)]])
    bevel = bezier([(0.36, 3.6), (2.1, 2.0), (6.2, 0.0)], 40)
    tongue = np.array([(0.2, 103.5), (1.2, 103.0), (2.4, 101.8), (3.5, 100.0), (4.6, 96.6), (5.45, 92.8),
                       (5.87, 89.5), (6.2, 84.0)])
    near_back = []
    for place in places:
        end = np.interp(place, *tongue.T)
        soft = 1.5 * np.interp(place, [0.2, 1.8, 3.0, 4.0, 5.0, 6.0], [1.1, 1.3, 1.8, 3.3, 4.6, 12.0])
        way = smooth(y, end - soft, end + soft)
        near_back.append((np.interp(place, *shoulder.T) * (1 - way) + np.interp(place, *bevel.T) * way,
                          np.full(len(y), place)))
    first = near_back[0][0]
    for part in np.linspace(0, 1, 9)[1:-1]:
        rings_left.append((crease - 0.22 + (first - crease + 0.22) * part, 0.2 + 0.16 * part ** 1.3))
    rings_left += near_back

    late = smooth(y, 93, 102)
    channel = 7.45 - 2.95 * drop - 1.2 * late
    small = 1 - 0.25 * drop - 0.45 * late                 # size of the lines
    fade = 1 - smooth(y, 95, 102.5)
    hollow = 1.55 + 0.3 * drop + 0.9 * smooth(y, 88, 102)
    ruled = [(10.7, 0), (10.55, 0), (10.3, 0)]
    ruled += [(10.3 + (channel + 0.95 * small - 10.3) * part, 0) for part in (0.25, 0.5, 0.75)]
    for shift, out in ((0.95, 0), (0.72, 0.18), (0.50, 0.28), (0.34, 0.22), (0.2, -0.13), (0, -0.17),
                       (-0.2, -0.13), (-0.34, 0.22), (-0.50, 0.28), (-0.72, 0.18), (-0.95, 0)):
        ruled.append((channel + shift * small, out * fade))
    high, deep = channel - 0.95 * small, hollow + 0.6 * small
    ruled += [(high + (deep - high) * part, 0) for part in np.linspace(0, 1, 9)[1:-1]]
    for shift, out in ((0.6, 0), (0.38, 0.45), (0.18, 0.85), (0, 1), (-0.18, 0.85), (-0.38, 0.45), (-0.6, 0)):
        ruled.append((hollow + shift * small, -0.34 * out * fade))
    last = hollow - 0.6 * small
    count = len(rings_left) - len(ruled)
    ruled += [(last * (1 - part) ** 1.8, 0) for part in np.linspace(0, 1, count + 1)[1:]]
    round_ = np.array([(0.55, 3.6), (2.4, 1.3), (6.7, 0.0)])
    bevel = np.array([(0.42, 5.2), (2.4, 2.3), (6.7, 0.0)])
    way = smooth(y, 82, 103)
    rings_right = []
    for index, (z, out) in enumerate(ruled):
        upper = curve(round_, z, [np.array([(0.40, 5.0)])])
        lower = curve(bevel, z, [np.array([(0.40, 6.0)])])
        rim = 0.15 if index == 0 else 0.0
        rings_right.append((z, upper * (1 - way) + lower * way - out + rim))

    stack = []
    for (z_left, in_left), (z_right, in_right) in zip(rings_left, rings_right):
        z = np.where(left, z_left, z_right)
        inset = np.where(left, in_left, in_right)
        # the ends are flat with a small rounded edge at the back
        rise = np.clip(0.8 - z, 0, 0.8)
        over = 0.8 - np.sqrt(np.maximum(0.8 ** 2 - rise ** 2, 0)) + np.clip(z - 10.55, 0, 1)
        near = np.where(left, x, 74 - x)
        moved = inset + near * (MID - inset) / MID
        px = np.where(left, moved, 74 - moved)
        top, bottom = y - 0.6, 137.7 - y
        py = np.where(top < 8, 0.6 + over + top * (8 - over) / 8,
                      np.where(bottom < 8, 137.7 - over - bottom * (8 - over) / 8, y))
        stack.append((np.stack([px, py], axis=1), z))
    return kit.grid(kit.loft("back-shell", stack[::-1], "z", "silver"), 16.0)


def back_details(kit, shell):
    """Openings of the back shell; returns loose parts that belong to the body."""
    extra = []
    # space for the rails and the lower corners of the slider
    step = ol.polygon([(75.6, 20), (75.6, 5.55), (150, 5.55), (150, 20)], [0, 4.7, 0, 0], 14)
    for x0, x1 in ((-5, 2.45), (71.55, 80)):
        kit.cut(shell, kit.prism("rail-space", step, "x", x0, x1, "band"))
    for sign in (1, -1):
        curve = [(MID - sign * (MID - a), b) for a, b in
                 [(-3, 5.55), (0.6, 5.55), (3.0, 5.9), (5.0, 6.9), (6.4, 8.4), (6.95, 10.2),
                  (7.0, 14), (-3, 14)]]
        curve = np.vstack([ol.spline(curve[:7], False, 6), curve[7:]])
        kit.cut(shell, kit.prism("corner-space", curve, "y", 135.55, 145, "black"))
    # the keyboard frame lies in the shell
    kit.cut(shell, kit.prism("frame-space", ol.rect(2.0, 76.4, 70, 80, 0.4), "z", 7.6, 20,
                             "black"))

    # CompactFlash slot, its back wall is lower and has the finger notch
    slot = ol.rect(18.9, 1.5, 44.0, 5.6, 0.25, 3)
    hole(kit, shell, slot, "top", 0.6, 44, 0.12, "silver", "black", depth=0.8)
    notch = np.array([(19.15, -3), (61.75, -3), (61.75, 2.2), (53.6, 2.2)]
                     + [tuple(p) for p in ol.spline(
                         [(52.6, 2.3), (51.2, 3.6), (50.2, 6.2), (47.4, 9.9), (43.9, 11.8),
                          (40.4, 12.3), (36.9, 11.8), (33.6, 9.9), (31.0, 6.2), (29.9, 3.6),
                          (28.4, 2.3)], False, 5)] + [(27.4, 2.2), (19.15, 2.2)])
    hole(kit, shell, notch, "back", 0.0, 1.9, 0.28, "silver", "silver")
    guides = [bar(kit, "cf-guide", (18.9, 3.2, 3.0), (20.3, 43.5, 5.2), "black", 0.2),
              bar(kit, "cf-guide", (61.5, 3.2, 3.0), (62.9, 43.5, 5.2), "black", 0.2),
              bar(kit, "cf-floor", (20.4, 1.2, 6.75), (61.4, 43.8, 7.0), "black", 0.2)]
    extra += guides
    extra += pins(kit, "cf-pin", (22.3, 39.6, 3.5), (1.27 * 2, 0, 0), 15, (0.42, 2.9, 0.42))
    extra += pins(kit, "cf-pin-b", (22.9, 39.6, 4.8), (1.27 * 2, 0, 0), 15, (0.42, 2.9, 0.42))

    # headphone jack: golden collar in a silver ring
    hole(kit, shell, ol.circle(8.6, 3.85, 3.32, 64), "top", 0.6, 15, 0.1, "silver", "black")
    extra.append(_ring(kit, "jack-collar", (8.6, 3.85),
                       [(3.22, 6), (3.22, 0.62), (3.08, 0.44), (2.78, 0.44), (2.5, 0.72),
                        (2.38, 1.2), (2.38, 6)], "jack"))
    extra.append(_ring(kit, "jack-sleeve", (8.6, 3.85),
                       [(2.4, 14), (2.4, 1.6), (2.2, 1.35), (1.85, 1.35), (1.78, 1.6), (1.78, 14)],
                       "black"))
    # strap eyelet at the top: a square hole in the back, one in the end, a slit between them
    hole(kit, shell, ol.rect(13.75, 3.2, 2.95, 4.0, 0.25, 3), "back", 0.0, 5.7, 0.15, "silver",
         "dark", depth=1.2)
    hole(kit, shell, ol.rect(13.95, 2.15, 2.35, 3.5, 0.2, 3), "top", 0.6, 7.0, 0.12, "silver",
         "dark", depth=1.0)
    hole(kit, shell, ol.rect(13.95, -2, 2.35, 3.45, 0.15, 3), "back", 0.0, 2.4, 0.12, "silver",
         "silver")
    # silo of the stylus: an open channel in the corner, then a bore
    kit.cut(shell, kit.prism("silo", ol.circle(69.4, 4.55, 2.95, 48), "y", -5, 13.0, "dark"))
    kit.cut(shell, kit.prism("bore", ol.circle(69.4, 4.55, 1.95, 40), "y", 12.5, 88.5, "dark"))
    mouth = ol.polygon([(-5, -5), (10.7, -5), (10.7, 3.6), (-5, 3.6)], [0, 0, 2.4, 0], 10)
    hole(kit, shell, mouth, "right", 73.4, 70.0, 0.25, "silver", "silver", depth=6)
    kit.cut(shell, kit.prism("silo-head", ol.circle(69.4, 4.55, 3.15, 48), "y", -5, 3.0, "silver"))

    # left side: infrared window, SD slot
    window = ol.polygon([(24.1, 8.45), (24.15, 5.2), (25.4, 3.65), (33.0, 3.65), (34.5, 4.9),
                         (34.55, 8.45)], [0.5, 1.2, 0.8, 1.4, 1.2, 0.5], 6)
    hole(kit, shell, window, "left", 0.3, 1.2, 0.1, "silver", "black-gloss", depth=0.4)
    extra.append(pebble(kit, "infrared", ol.offset(window, -0.07), "left", 1.3,
                        [(0, -0.42), (0.1, -0.33), (0.25, -0.31), (0, -0.29)], "black-gloss"))
    slot = ol.rect(45.4, 1.85, 25.4, 3.15, 0.2, 3)
    hole(kit, shell, slot, "left", 0.45, 17, 0.12, "silver", "black", depth=0.9)
    # half-round notch for a finger, cut through the edge of the back
    along_ = np.linspace(-9, 9, 25)
    bowl = [(ol.circle(-1.4, -1.6, 4.7 * math.sqrt(1 - (t / 10.5) ** 2), 48), 58.1 + t) for t in along_]
    kit.cut(shell, kit.loft("finger", bowl, "y", "silver"))
    # slanted lower lip of the slot, it ends in a point on both sides
    lip_ = [(np.array([(-2, 2.02), (0.5 + 0.75 * a, 2.02), (0.35, 2.0 - 0.95 * a), (-2, 2.0 - 0.95 * a)]), at)
            for at, a in ((43.2, 0.03), (45.5, 1), (70.7, 1), (73.0, 0.03))]
    kit.cut(shell, kit.loft("slot-lip", lip_, "y", "silver"))
    extra.append(bar(kit, "sd-door", (1.6, 45.8, 2.1), (2.0, 70.4, 4.8), "black", 0.1))
    extra.append(bar(kit, "sd-spring", (1.45, 57.4, 2.3), (1.7, 59.0, 4.6), "steel", 0.1))

    # a fine step runs along the crease of the back and ends where the slanted part begins
    stack = []
    for y, deep in ((-1, 1), (78, 1), (82, 0.85), (85, 0.5), (87.5, 0.02)):
        stack.append((np.array([(6.5, -1), (6.5, -0.02), (6.12, 0.30 * deep - 0.02),
                                (5.45, 0.18 * deep - 0.02), (5.45, -1)]), y))
    kit.cut(shell, kit.loft("step", stack, "y", "silver"))
    # back: screws, ring, nut and hole
    for centre in ((64.5, 6.5), (9.2, 7.0), (62.6, 124.7)):
        extra.append(screw(kit, shell, centre, "back", 0.0, 1.1 if centre[1] < 20 else 0.92, 1.05,
                           material="screw-dark"))
    hole(kit, shell, ol.circle(64.5, 16.4, 1.2, 40), "back", 0.0, 0.22, 0.08, "silver", "silver")
    extra.append(kit.dome("ring-dot", (64.5, 16.4), 0.42, "back", 0.3, 0.06, "dark", 0.05, 24, 3))
    hole(kit, shell, ol.circle(42.9, 44.3, 1.32, 40), "back", 0.0, 4.2, 0.22, "silver", "dark",
         depth=0.7)
    extra.append(_ring(kit, "nut", (42.9, 44.3), [(1.3, 3.5), (1.3, 0.7), (1.2, 0.6), (0.95, 0.6),
                                                   (0.85, 0.75), (0.85, 3.5)], "screw-dark", "z"))
    extra.append(screw(kit, shell, (62.8, 90.0), "back", 0.0, 1.55, 2.2, material="screw-dark"))
    # side and end screws
    extra.append(screw(kit, shell, (39.9, 7.15), "left", 0.33, 1.05, 0.25))
    extra.append(screw(kit, shell, (66.3, 8.2), "top", 0.6, 1.15, 0.15))
    extra.append(screw(kit, shell, (4.3, 9.0), "top", 0.6, 1.15, 0.15))

    # the join between back cover and end plate, a fine curved line on the top end
    curve = ol.spline([(0.0, 6.7), (1.2, 6.2), (2.5, 4.6), (3.6, 2.6), (4.6, 1.0), (5.6, -0.5)],
                      False, 6)
    kit.cut(shell, kit.line("join", curve, 0.13, "y", -1, 0.85, "dark"))
    return extra


def _ring(kit, name, centre, profile, material, axis="y"):
    """Body of revolution with a hole: the profile is closed."""
    count = 64
    turn = np.arange(count) * 2 * math.pi / count
    points, faces = [], []
    for radius, level in profile:
        points.extend(kit.lift(np.stack([centre[0] + radius * np.cos(turn),
                                         centre[1] + radius * np.sin(turn)], axis=1), level, axis))
    rows = len(profile)
    for r in range(rows):
        a, b = r * count, (r + 1) % rows * count
        faces += [(a + i, a + (i + 1) % count, b + (i + 1) % count, b + i) for i in range(count)]
    return kit._object(name, np.array(points), faces, material)


def battery(kit, shell):
    """Door in the back shell, the bay behind it and the battery.  Places in the bay come from
    the author's photos (1 mm), depths are estimates."""
    def zone(gap, lip, sign):
        """Space of the door; its edge on the flat back is rounded with radius `lip`."""
        shape = dense(ol.rect(-5, 84.6 + gap, 64.4 - gap, 42.3 - 2 * gap, [0, 0.9, 0.9, 0], 5), 3)
        stack = [(ol.offset(shape, sign * lip), -2.0)]
        for turn in np.linspace(0, math.pi / 2, 5):
            stack.append((ol.offset(shape, sign * lip * (1 - math.sin(turn))), lip * (1 - math.cos(turn))))
        return kit.loft("zone", [*stack, (shape, 5.2 - gap)], "z", "silver")
    door = kit.copy(shell, "door")
    common(kit, door, zone(0.2, 0.2, -1))
    kit.cut(shell, zone(0.0, 0.2, 1))
    kit.repaint(shell, "dark", lambda x, y, z: (z > 0.9) & (x < 59.5) & (x > 1.6) & (y > 84.59) & (y < 126.91)
                & (z < 5.3))
    inner = ol.polygon([(1.75, 6), (1.75, 4.6), (3.0, 3.1), (6.9, 1.3), (57.6, 1.3), (57.6, 6)],
                       [0, 0.5, 1.5, 2.0, 0.3, 0], 5)
    kit.cut(door, kit.prism("inner", inner, "y", 80, 125.4, "silver-dark"))
    # thumb recess with an arrow of ribs
    centre = (50.7, 106.0)
    # its wall runs into the face and into the floor without an edge
    wall = [(6.0 - 1.35 * t, 0.44 * float(smooth(t, 0, 1)) - 0.004) for t in np.linspace(0, 1, 15)]
    dish = kit.revolve("thumb", [(6.0, -4), *wall, (0, 0.44)], "z", centre, "silver", 96)
    kit.cut(door, dish)
    ribs = []
    for x0, x1, long, short in ((52.23, 51.49, 4.05, 3.65), (51.17, 50.42, 2.97, 2.5),
                                (50.10, 49.39, 1.90, 1.5)):
        rib = [(x1, centre[1] - short), (x0, centre[1] - long), (x0, centre[1] + long),
               (x1, centre[1] + short)]
        ribs.append(kit.prism("rib", ol.polygon(rib, 0.1, 3), "z", 0.27, 0.75, "silver",
                              round_low=0.07, steps=2))
    tip = [(47.93, centre[1]), (49.05, centre[1] - 0.95), (49.05, centre[1] + 0.95)]
    ribs.append(kit.prism("rib", ol.polygon(tip, 0.1, 3), "z", 0.27, 0.75, "silver",
                          round_low=0.07, steps=2))
    hole(kit, door, ol.circle(9.3, 124.1, 0.78, 32), "back", 0.0, 3.0, 0.1, "silver", "dark", depth=0.9)
    kit.part("battery-door", [door, *ribs], detail=0.8)

    # bay
    bay = [bar(kit, "bay-frame", (3.2, 84.75, 4.4), (59.2, 126.75, 5.35), "black")]
    kit.cut(bay[0], kit.prism("well", ol.rect(6.9, 86.2, 51.9, 35.6, 0.6), "z", 0, 9, "black"))
    kit.cut(shell, kit.prism("well", ol.rect(6.9, 86.2, 51.9, 35.6, 0.6), "z", 0, 7.2, "black"))
    bay.append(bar(kit, "bay-label", (9.0, 88.6, 7.0), (54.2, 120.6, 7.12), "black-gloss", 0.4))
    bay.append(bar(kit, "bay-board", (55.0, 97.6, 6.2), (58.7, 117.6, 7.1), "board", 0.2))
    for y in (102.5, 108.4, 114.3):
        contact = bar(kit, "contact", (55.6, y - 0.95, 5.2), (58.0, y + 0.95, 6.25), "jack", 0.2)
        bay.append(contact)
        bay.append(bar(kit, "contact-foot", (54.7, y - 0.5, 5.9), (55.7, y + 0.5, 6.3), "jack", 0.1))
    # clips and ribs of the frame
    for x0, x1 in ((12, 17), (22, 33), (38, 44), (50, 55)):
        bay.append(bar(kit, "clip", (x0, 84.9, 2.6), (x1, 85.7, 4.6), "steel", 0.2))
    for y0, y1 in ((94, 98), (103, 112), (115, 118)):
        bay.append(bar(kit, "side-clip", (3.6, y0, 3.7), (4.6, y1, 4.5), "black", 0.2))
    kit.cut(bay[0], [kit.prism("latch", ol.rect(4.9, 101.5, 0.9, 12, 0.3), "z", 0, 5.0, "dark"),
                     kit.prism("hole", ol.circle(38.5, 124.2, 1.0, 24), "z", 0, 5.1, "dark"),
                     kit.prism("hole", ol.circle(29.6, 124.2, 1.0, 24), "z", 0, 5.1, "dark"),
                     kit.prism("reset", ol.rect(23.0, 122.7, 4.0, 3.0, 0.3), "z", 0, 4.9, "dark")])
    bay.append(bar(kit, "reset-button", (23.7, 123.4, 4.2), (26.3, 125.0, 5.0), "black-gloss", 0.4))
    bay.append(bar(kit, "plate", (16.6, 122.6, 4.15), (19.6, 126.2, 4.5), "steel", 0.2))
    bay.append(bar(kit, "tab", (6.2, 124.6, 2.4), (8.6, 126.4, 4.5), "steel", 0.2))
    for centre in ((5.6, 121.2), (5.8, 90.4)):
        bay.append(screw(kit, bay[0], centre, "back", 4.4, 1.05, -0.25, "black"))
    # white print on the label: how the battery goes in
    white, level = "ink-light", 6.97
    bay.append(fill(kit, "bay-arrow", [[np.array([(51.6, 92.6), (55.0, 94.7), (51.6, 96.8)])],
                                       [ol.rect(17.5, 114.75, 36.8, 0.2)]], "back", level, white))
    bay += [_mark(kit, (53.0, y), 1.5, sign, level, white)
            for y, sign in ((101.4, "minus"), (112.6, "plus"))]
    for y, string, x, wide in ((90.2, "NOTE: INSERT THE BATTERY", 50.1, 22.0),
                               (92.4, "CORRECTLY, REFERRING TO", 50.1, 21.2),
                               (94.6, "THE MARKS", 50.1, 9.6),
                               (97.8, "NOTA: INSERTE LA BATER\u00cdA", 50.1, 21.8),
                               (100.0, "CORRECTAMENTE DE ACUERDO", 50.1, 24.8),
                               (102.2, "CON LOS S\u00cdMBOLOS", 50.1, 16.0),
                               (105.3, "REMARQUE: INS\u00c9REZ LA BATTERIE", 50.1, 29.0),
                               (107.5, "EN VOUS REPORTANT AUX REP\u00c8RES", 50.1, 28.8),
                               (110.6, "HINWEIS: LEGEN SIE DIE BATTERIE", 50.1, 29.4),
                               (112.8, "BEZUG AUF DIE MARKIERUNGEN", 50.1, 25.6),
                               (116.4, "IN U.S.A. AND CANADA ONLY", 53.9, 22.2),
                               (118.2, "LITHIUM-ION BATTERY.", 53.9, 17.6),
                               (120.0, "MUST BE DISPOSED OF PROPERLY.", 53.9, 27.8)):
        bay.append(words(kit, "bay-text", string, "back", (x, y + 0.6), 1.25, level, white,
                         "helvetica", "left", width=wide))
    # ribbon that lifts the battery out
    bay.append(bar(kit, "ribbon", (11.4, 87.0, 6.82), (19.2, 121.6, 6.94), "ribbon"))

    block = kit.prism("battery", dense(ol.rect(7.9, 86.7, 47.0, 34.6, 1.0, 5), 4), "z", 1.65, 6.9,
                      "black", round_low=0.5, round_high=0.4)
    label = kit.prism("battery-label", ol.rect(9.0, 87.6, 44.6, 32.8, 0.6), "z", 1.60, 1.75,
                      "black-gloss")
    dim, level = "ink-dim", 1.57
    marks = [fill(kit, "sharp", sharp((41.8, 92.6), 11.5, "back"), "back", level, dim, merge=True),
             fill(kit, "arrow", [[np.array([(49.4, 92.7), (52.3, 94.5), (49.4, 96.3)])]], "back", level,
                  "ink-light"),
             _mark(kit, (51.4, 101.4), 1.0, "minus", level, "ink-light"),
             _mark(kit, (51.4, 113.6), 1.0, "plus", level, "ink-light")]
    for y, string, x, wide, size, font in (
            (92.6, "RECHARGEABLE LITHIUM-ION BATTERY", 33.0, 22.0, 1.1, "helvetica"),
            (94.8, "EA-BL06  3.7V  950mAh", 33.0, 15.0, 1.1, "helvetica"),
            (99.2, "CAUTION: DO NOT DISPOSE OF BATTERY IN FIRE,", 45.0, 30.0, 0.9, "helvetica"),
            (100.9, "DO NOT IMMERSE IN WATER, DO NOT SHORT-CIRCUIT", 45.0, 30.0, 0.9, "helvetica"),
            (102.6, "TERMINALS OR DISASSEMBLE. CHARGE ONLY WITH", 45.0, 29.0, 0.9, "helvetica"),
            (104.3, "THE SPECIFIED EQUIPMENT.", 45.0, 17.0, 0.9, "helvetica"),
            (118.6, "SHARP CORPORATION", 45.0, 13.0, 1.1, "helvetica-bold"),
            (118.6, "MADE IN JAPAN", 29.5, 10.0, 1.1, "helvetica")):
        marks.append(words(kit, "label", string, "back", (x, y + size / 2), size, level, dim, font,
                           "left", width=wide))
    terminals = [bar(kit, "terminal", (54.7, y - 1.0, 3.2), (54.98, y + 1.0, 5.4), "gold")
                 for y in (102.5, 108.4, 114.3)]
    kit.part("battery", [block, label, *marks, *terminals], detail=0.5)
    return bay


def _mark(kit, centre, radius, sign, level, material):
    """Circle with a plus or a minus."""
    x, y = centre
    glyphs = [[ol.circle(x, y, radius, 32), ol.circle(x, y, radius - 0.22, 32)],
              [ol.rect(x - radius * 0.55, y - 0.14, radius * 1.1, 0.28)]]
    if sign == "plus":
        glyphs += [[ol.rect(x - 0.14, y + 0.15, 0.28, radius * 0.5)],
                   [ol.rect(x - 0.14, y - 0.15 - radius * 0.5, 0.28, radius * 0.5)]]
    return fill(kit, "mark", glyphs, "back", level, material)


def lower_end(kit, shell):
    """Power jack, door and connector, battery switch."""
    extra = []
    face = 137.7
    hole(kit, shell, ol.circle(60.0, 3.95, 2.3, 56), "bottom", face, 127, 0.2, "silver", "black",
         depth=0.7)
    extra.append(kit.revolve("dc-pin", [(0.62, 126.8), (0.62, 135.6), (0.5, 135.9), (0, 136.0)], "y",
                             (60.0, 3.95), "steel", 24))
    # bay of the connector
    bay = ol.rect(18.2, 0.95, 34.5, 6.4, 0.25, 3)
    hole(kit, shell, bay, "bottom", face, 132.2, 0.1, "silver", "ivory", depth=0.9)
    metal = kit.prism("connector", ol.rect(23.0, 2.3, 24.0, 4.1, 0.9, 5), "y", 131.9, 136.0, "steel",
                      round_high=0.15)
    kit.cut(metal, kit.prism("mouth", ol.rect(23.35, 2.65, 23.3, 3.4, 0.6, 5), "y", 132.4, 140,
                             "black"))
    tongue = kit.prism("tongue", ol.rect(25.2, 3.85, 19.6, 0.95, 0.2, 3), "y", 132.3, 135.4, "black",
                       round_high=0.15)
    extra += [metal, tongue]
    for index in range(32):
        x = 25.75 + index * 0.6
        for z in (3.74, 4.72):
            extra.append(kit.prism("contact", ol.rect(x, z, 0.3, 0.19), "y", 132.4, 135.2, "gold"))
    for x in (19.2, 49.9):
        extra.append(bar(kit, "guide", (x, 132.0, 2.0), (x + 2.0, 135.6, 6.6), "ivory", 0.2))
    # its door
    door = kit.prism("io-door", dense(ol.rect(18.32, 1.07, 34.26, 6.16, 0.3, 3), 2), "y", 136.75,
                     137.62, "silver", round_high=0.18)
    kit.cut(door, kit.prism("nail", ol.rect(29.5, 6.95, 12, 1.0, 0.2, 3), "y", 137.2, 140, "silver",
                            round_low=0.1))
    raised = words(kit, "io-text", "SHARP I/O PORT", "bottom", (35.45, 3.2), 1.7, 137.60, "silver",
                     "helvetica-bold", width=20.5, depth=0.12, spacing=1.1)
    hinge = [kit.prism("hinge", ol.rect(x, 1.3, 1.2, 1.5, 0.3), "y", 135.9, 136.85, "silver")
             for x in (21, 48.6)]
    kit.part("io-cover", [door, raised, *hinge], pivot=(35.45, 137.0, 1.3), detail=0.8)

    # strap slot, open to the end and to the back
    hole(kit, shell, ol.rect(13.35, 2.45, 2.4, 3.0, 0.2, 3), "bottom", face, 129.9, 0.12, "silver",
         "dark", depth=1.0)
    hole(kit, shell, ol.rect(13.35, 129.6, 2.4, 2.9, 0.2, 3), "back", 0.0, 4.4, 0.12, "silver",
         "dark", depth=1.0)
    hole(kit, shell, ol.rect(13.35, 134.3, 2.4, 8, 0.2, 3), "back", 0.0, 1.5, 0.12, "silver",
         "silver")
    # battery switch: a frame stands in the recess, the switch moves in its window
    hole(kit, shell, ol.rect(6.7, 127.3, 5.85, 6.65, 0.55, 4), "back", 0.0, 1.5, 0.2, "silver",
         "silver")
    edge = kit.prism("switch-frame", ol.rect(7.8, 128.1, 3.6, 5.4, 0.35, 4), "z", 0.35, 1.7,
                     "silver", round_low=0.15)
    kit.cut(edge, kit.prism("window", ol.rect(8.15, 128.75, 2.97, 4.05, 0.2, 3), "z", -1, 1.45,
                            "screw-dark"))
    extra.append(edge)
    knob = kit.prism("switch", ol.rect(8.21, 128.81, 2.85, 1.5, 0.15, 3), "z", 0.72, 1.4,
                     "screw-dark", round_low=0.12)
    kit.part("battery-switch", knob, detail=0.6)
    kit.hold("battery-switch-open", {"battery-switch": {"slide": (0, 2.4, 0)}}, 0.3)
    return extra


BACK_TEXT = (                           # y of the middle, height of a capital, width, text
    (53.0, 1.44, 30.3, "BATTERY : LITHIUM-ION (EA-BL06)"),
    (55.2, 1.44, None, "3.7V        (DC), 2.5W(BATTERY)"),
    (57.4, 1.44, None, "5.0V        (DC), 6.2W(AC adapter)"),
    (59.6, 1.40, 34.7, "For use with AC adapter EA-70(DC5V, 2A)"),
    (67.0, 1.38, 24.2, "FOR HOME OR OFFICE USE"),
    (74.1, 1.36, 34.9, "Licensed under U.S. Patent No. 4,558,302"),
    (78.8, 1.42, 34.8, "MADE IN JAPAN / HERGESTELLT IN JAPAN"))
# SD logo, arrow and card, traced from the photo of the back in 1/70 mm
SD = (
    [[(455, 120), (440, 158)],
     [(440, 158), (330, 157), (270, 159), (249, 170), (258, 185), (300, 199), (360, 215), (398, 238),
      (409, 270), (395, 308), (362, 332), (310, 340)], [(310, 340), (98, 338)], [(122, 275), (268, 275)],
     [(268, 275), (296, 270), (290, 253), (240, 232), (190, 210), (169, 180), (178, 148), (205, 127),
      (255, 119)]],
    [[(510, 122), (607, 122)], [(570, 160), (493, 160)]],
    [[(598, 180), (682, 133)], [(698, 141), (612, 183)]],
    [[(755, 162), (782, 182), (795, 215), (780, 253), (735, 288), (670, 316), (600, 332), (520, 339)],
     [(520, 339), (432, 339)], [(455, 252), (500, 252)],
     [(500, 252), (560, 240), (597, 216), (616, 193)]],
    [[(183, 550), (287, 500)], [(287, 603), (287, 603)]])


def back_print(kit):
    """Everything printed on the back.  The serial number is a neutral one."""
    ink, level = [], -0.02

    def line(string, x, y, height, width, align="left", weight=0.028, font="helvetica", spacing=1.0,
             level=level):
        ink.append(words(kit, "print", string, "back", (x, y + height / 2), height, level, "ink", font,
                         align, width=width, weight=weight, spacing=spacing))
    for y, height, width, string in BACK_TEXT:
        if string[:4] in ("3.7V", "5.0V"):
            first, rest = string.split("        ")
            line(first, 54.5, y, height, 3.8)
            line(rest, 47.5, y, height, 18.9 if first == "3.7V" else 19.9)
            ink.append(fill(kit, "dc", [[ol.rect(48.35, y - 0.34, 1.95, 0.16)]]
                            + [[ol.rect(48.35 + 0.72 * i, y + 0.12, 0.51, 0.16)] for i in range(3)],
                            "back", level))
        else:
            line(string, 54.5, y, height, width)
    line("SL-5500G", 37.3, 50.1, 2.2, 14.2, "centre", 0.025)
    line("SHARP CORPORATION", 54.4, 76.45, 1.4, 22.3, "left", 0.0, "helvetica-bold")
    line("Tested To Comply", 47.5, 62.05, 1.4, 17.2, spacing=1.1)
    line("With FCC Standards", 47.5, 64.5, 1.4, 17.3)

    # FCC mark: an F whose arms run into the outer one of two open rings
    def broken(centre, radius, width, opening):
        a = np.radians(np.linspace(opening, 360 - opening, 48))
        arc = np.stack([centre[0] - radius * np.cos(a), centre[1] + radius * np.sin(a)], axis=1)
        return ol.stroke(arc, width)
    letter = np.array([(54.45, 61.48), (54.45, 65.38), (53.78, 65.38), (53.78, 63.76), (52.0, 63.76),
                       (52.0, 63.14), (53.78, 63.14), (53.78, 62.10), (51.3, 62.10), (51.3, 61.48)])
    marks = [[letter], broken((50.4, 63.42), 1.66, 0.58, 42), broken((50.4, 63.42), 0.80, 0.42, 42)]
    ink.append(fill(kit, "fcc-mark", marks, "back", level, merge=True))
    ce = [broken((24.6, 64.5), 2.15, 0.62, 80), broken((20.4, 64.5), 2.15, 0.62, 80),
          [ol.rect(20.0, 64.2, 2.35, 0.6)]]
    ink.append(fill(kit, "ce", ce, "back", level, merge=True))
    # the serial number is on a clear sticker of its own
    label = ol.rect(30.75, 68.3, 23.35, 4.55, 0.55, 6)
    ink.append(kit.prism("sticker", label, "z", -0.055, 0.02, "sticker", round_low=0.02))
    ink.append(fill(kit, "sticker-edge", [[ol.offset(label, 0.05), ol.offset(label, -0.03)]], "back",
                    -0.062, "sticker-edge"))
    line("00000000", 42.5, 70.6, 2.75, 20.8, "centre", -0.01, spacing=1.28, level=-0.07)
    shapes = [[(traced(o) - (571, 550)) / 70.2 * [-1, 1] + (11.5, 59.6)] for o in SD]
    ink.append(fill(kit, "sd", shapes, "back", level))
    card = ol.polygon([(13.45, 58.22), (9.55, 58.22), (9.55, 60.98), (12.3, 60.98), (13.45, 59.95)], 0)
    ink.append(fill(kit, "sd-card", [[card, ol.offset(ol.positive(card), -0.27)]], "back", level))
    # battery switch
    for y, string in ((129.6, "NORMAL OPERATION"), (132.3, "REPLACE BATTERY")):
        line(string, 20.5, y, 1.52, 17.7, "right")
        ink.append(fill(kit, "dash", [[ol.rect(16.35, y - 0.08, 3.2, 0.17)]], "back", level))
    return ink


def end_print(kit):
    """Raised and printed words on the ends and the left side."""
    level = 0.58
    things = [words(kit, "compactflash", "CompactFlash", "top", (28.9, 8.15), 1.55, level, "silver-dark",
                       "helvetica", width=15.8, depth=0.05)]
    caret = ol.stroke([(38.9, 8.35), (41.0, 9.75), (43.1, 8.35)], 0.3)
    things.append(kit.ink("cf-caret", [caret], "top", level, "silver-dark", 0.05))
    a = np.radians(np.linspace(-35, 215, 30))
    bow = np.stack([15.2 + 1.25 * np.cos(a), 8.55 + 1.25 * np.sin(a)], axis=1)
    things.append(kit.ink("headphone", [ol.stroke(bow, 0.2),
                                        [ol.rect(13.75, 7.4, 0.5, 1.0, 0.2)],
                                        [ol.rect(16.15, 7.4, 0.5, 1.0, 0.2)]], "top", level,
                          "silver-dark", 0.05))
    things.append(words(kit, "sd-text", "SD Card", "left", (64.6, 8.35), 1.35, 0.19, "silver-dark",
                           "helvetica", width=8.6, depth=0.05))
    things[-1] = _side_text(kit, things[-1], (64.6, 8.95))
    caret = ol.stroke([(55.6, 8.35), (57.1, 9.75), (58.6, 8.35)], 0.26)
    things.append(kit.ink("sd-caret", [caret], "left", 0.19, "silver-dark", 0.05))
    # direct current sign
    end = 137.72
    things.append(fill(kit, "dc-sign", [[ol.rect(64.3, 4.35, 3.6, 0.17)]]
                          + [[ol.rect(64.3 + 1.3 * i, 3.55, 1.0, 0.17)] for i in range(3)],
                          "bottom", end))
    return things


def _side_text(kit, thing, centre):
    """Words on the long side are read with the front up, not with the top end up."""
    points = kit.points(thing)
    y, z = points[:, 1].copy(), points[:, 2].copy()
    cy, cz = (y.min() + y.max()) / 2, (z.min() + z.max()) / 2
    if np.ptp(y) < np.ptp(z):
        points[:, 1], points[:, 2] = centre[0] + (z - cz), centre[1] - (y - cy)
        kit.move_points(thing, points)
    return thing


# -------------------------------------------------------------------- black frame


def frame(kit):
    """Black middle part: the band between the shells and the bed of the keyboard."""
    count = 41
    xs = np.linspace(73.55, 0.45, count)
    band = np.vstack([ol.rect(0.45, 1.0, 73.1, 60, [1.4, 1.4, 0, 0], 8)[:18],
                      np.stack([xs, lip(xs) - 0.55], axis=1)])
    upper = kit.prism("band", dense(band, 2.0), "z", 10.72, 13.25, "band", round_high=0.12)
    # two fine ridges along the sides
    for z in (11.35, 12.55):
        kit.cut(upper, kit.tube("ridge", ol.rect(0.42, 0.97, 73.16, 140, 1.4, 8), 0.16, "z", z,
                                z + 0.12, "black"))
    for x0, x1 in ((-2, 2.45), (71.55, 76)):
        kit.cut(upper, kit.prism("rail-space", ol.rect(x0, 75.45, x1 - x0, 40), "z", 10, 11.32,
                                 "black"))
    bed = ol.rect(2.5, 76.5, 69.0, 60.2, [0.3, 0.3, 0.5, 0.5], 4)
    bed = kit.prism("bed", dense(bed, 4), "z", 7.7, BED, "bed", round_high=0.2)
    for sign in (1, -1):
        corner = ol.rect(-3 if sign > 0 else 67.0, 135.4, 10.0, 6)
        kit.cut(bed, kit.prism("corner-space", corner, "z", 0, 20, "black"))
    kit.cut(bed, kit.prism("lip-space", ol.rect(-3, 135.4, 80, 6), "z", 12.0, 20, "black"))
    # rounded bar at the lower end, between the corners of the slider
    t = np.linspace(-1, 1, 15)
    stack = [(np.array([[7.1, 135.0], [66.9, 135.0], [66.9, 136.55 + 0.75 * (1 - abs(v) ** 2.6)],
                        [7.1, 136.55 + 0.75 * (1 - abs(v) ** 2.6)]]), 9.82 + 2.12 * v) for v in t]
    stack = [(dense(s, 100), z) for s, z in stack]
    front = kit.loft("bar", stack, "z", "rubber")

    stop = kit.prism("catch", ol.polygon([(34.95, 91.35), (37.65, 91.35), (37.4, 92.0), (37.05, 93.2), (35.6, 93.2),
                                          (35.25, 92.0)], [0.15, 0.15, 0.2, 0.4, 0.4, 0.2], 4), "z", BED - 0.1,
                     13.33, "silver-dark", round_high=0.08)
    kit.cut(stop, kit.prism("catch-hole", ol.polygon([(35.7, 90.9), (36.9, 90.9), (36.72, 92.3),
                                                      (36.3, 92.95), (35.88, 92.3)], 0.12, 3), "z", 12.7, 20, "dark"))
    return [upper, bed, front, stop]


# --------------------------------------------------------------- display housing


def housing(kit):
    """Silver front round the display."""
    xs = np.linspace(73.95, 0.05, 61)
    corner = ol.rect(0.05, 0.0, 73.9, 60, [2.1, 2.1, 0, 0], 12)[:26]
    # lower corners: the arc meets the side with a small radius
    lower = np.stack([xs, lip(xs)], axis=1)
    radius = 1.3
    turn = np.linspace(0, math.pi / 2, 8)
    keep = lower[(lower[:, 0] < 73.95 - radius) & (lower[:, 0] > 0.05 + radius)]
    right = np.stack([73.95 - radius + radius * np.cos(turn),
                      lip(73.95 - radius) - radius * 0.86 + radius * np.sin(turn)], axis=1)
    left = np.stack([0.05 + radius - radius * np.sin(turn),
                     lip(0.05 + radius) - radius * 0.86 + radius * np.cos(turn)], axis=1)
    plan = dense(np.vstack([corner, right, keep, left]), 1.0)
    normal = ol.normals(plan)
    normal = normal[0] if isinstance(normal, tuple) else normal
    normal = np.asarray(normal, float)[:, :2]
    down = np.clip(normal[:, 1], 0, 1) ** 2               # 1 on the lower edge
    up = np.clip(-normal[:, 1], 0, 1) ** 2
    along = 1.35 + 0.25 * up + 0.55 * down                # height of the rounding
    side = (plan[:, 0] - MID) / (MID - 0.05)
    above = np.clip(1 - plan[:, 1] / 25, 0, 1)
    below = np.clip((plan[:, 1] - 60) / (lip(plan[:, 0]) - 60), 0, 1)

    def drawn_in(sides, top, bottom):
        """Outline with each side moved inwards by its own amount."""
        return np.stack([plan[:, 0] - side * sides, plan[:, 1] + above * top - below * bottom], axis=1)
    stack = [(plan, np.full(len(plan), BASE)), (plan, np.full(len(plan), BASE + 0.15))]
    foot = BASE + 0.15
    for part in np.linspace(0, 1, 5)[1:]:
        lean = part ** 1.3
        stack.append((drawn_in(0.55 * lean, 0.55 * lean, 0.30 * lean),
                      foot + (FACE - along - foot) * part))
    # the lower edge is a steep slope of its own with a narrow rounding at the face
    slope = np.vstack([along_line([(0.30, 1.9), (1.0, 0.62)], 8),
                       bezier([(1.0, 0.62), (1.32, 0.04), (1.95, 0.0)], 12)[1:]])
    for turn, (inward, under) in zip(np.linspace(0, math.pi / 2, 20)[1:], slope[1:]):
        way = 1 - math.cos(turn)
        stack.append((drawn_in(0.55 + 1.15 * way, 0.55 + 1.4 * way, inward),
                      FACE - (1 - down) * along * (1 - math.sin(turn)) - down * under))
    shell = kit.loft("housing", stack, "z", "silver")

    kit.grid(shell, 6.0)
    # shallow step round the window, then the window itself.  The step is a slope that a texture
    # can show: a steep one is thinner than a pixel and comes out as dots
    step = dense(ol.positive(ol.rect(5.12, 5.95, 62.98, 77.25, 1.5, 6)), 1.0)
    slope = [(0.22, 9.0), (0.22, 0.04), (0.10, -0.06), (-0.08, -0.17), (-0.17, -0.22)]
    kit.cut(shell, rings(kit, "step", [(ol.offset(step, wide), FACE + high) for wide, high in slope],
                         "z", [(0, "silver")]))
    hole(kit, shell, ol.rect(6.6, 7.5, 59.6, 74.2, 0.55, 5), "front", FACE - 0.22, 13.55, 0.62,
         "silver", "black", depth=1.2)
    # hinge bosses of the flip cover
    extra = [kit.prism("boss", ol.circle(2.6, 13.9 + 0.9, 1.55, 40), "x", x0, x1, "silver",
                       round_low=low, round_high=high)
             for x0, x1, low, high in ((-0.18, 1.5, 0.12, 0), (72.5, 74.18, 0, 0.12))]
    # display: black tray, panel with its grey border
    panel = kit.prism("panel", ol.rect(6.65, 7.55, 59.5, 74.1, 0.5), "z", 13.6, 14.05, "panel")
    extra.append(panel)
    return shell, extra


def light(kit, shell, name, tip, turn, lit):
    """Light in the lower lip: its lens follows the rounding of the housing."""
    shape = ol.move(ol.pill(tip[0], tip[1] + 3.2, 1.55, 6.4, 8), turn=turn)
    top = shape[np.argmin(shape[:, 1])]
    shape = shape + (np.asarray(tip) - top)
    lens = kit.copy(shell, name)
    common(kit, lens, kit.prism("tool", shape, "z", BASE + 0.9, 30, "silver"))
    kit.references.pop(lens.name, None)
    points = kit.points(lens)
    points[:, 2] -= 0.16 * smooth(points[:, 2], 14.4, 16.5)
    points[:, 1] -= 0.12 * smooth(points[:, 1], lip(tip[0]) - 1.6, lip(tip[0]) - 0.3)
    kit.move_points(lens, points)
    kit.recolour(lens, "lens")
    kit.cut(shell, kit.prism("slot", ol.offset(ol.positive(shape), 0.07), "z", BASE + 0.8, 30, "dark"))
    glow = kit.copy(lens, name + "-lit")
    points = kit.points(glow)
    middle = points.mean(0)
    kit.move_points(glow, middle + (points - middle) * 1.012 + np.array([0, 0, 0.02]))
    kit.recolour(glow, name + "-lit")
    kit.part(name, lens)
    kit.part(name + "-lit", glow, scale=0.0)
    kit.clip(name + "-blink", {name + "-lit": [(0, {"scale": 1}), (0.5, {"scale": 0}),
                                               (1.0, {"scale": 0})]}, step=True)


def housing_print(kit):
    level = FACE + 0.02
    ink = [fill(kit, "sharp", sharp((36.8, 86.1), 16.25), "front", level, "ink")]

    def lines(strokes, middle, centre, width):
        """Strokes traced from a photo in 1/46.5 mm."""
        return [ol.stroke((np.array(line, float) - middle) / 46.5 + centre, width) for line in strokes]
    box = [(502, 209), (622, 186), (632, 261), (515, 282)]
    mail = [box[:2], box[1:3], box[2:], [box[3], box[0]], [(502, 209), (566, 246), (622, 186)],
            [(515, 282), (550, 238)], [(632, 261), (584, 228)]]
    ink.append(fill(kit, "mail-icon", lines(mail, (567, 234), (11.3, 88.5), 0.13), "front", level, merge=True))
    case = [(815, 166), (931, 149), (938, 209), (823, 226)]
    charge = [case[:2], case[1:3], case[2:], [case[3], case[0]], [(815, 184), (799, 187), (803, 214), (820, 212)],
              [(735, 207), (762, 203)]]
    ink.append(fill(kit, "charge-icon", [*lines(charge, (840, 188), (17.6, 87.6), 0.13), [
        (np.array([(757, 187), (781, 201), (761, 221)]) - (840, 188)) / 46.5 + (17.6, 87.6)]],
                    "front", level, merge=True))
    return ink


# ---------------------------------------------------------------------------- slider

_P1 = np.polyfit([95, 104, 113, 121.7, 128, 133, 136], [18.3, 18.5, 18.38, 18.05, 17.35, 16.3, 15.45],
                 4)
TOP = 0.32                              # gap between housing and slider


def slider_face(x, y):
    """Height of the slider's front at (x, y): lettering band, slope behind it, crowned face,
    slanted lower end."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    side = np.abs(x - MID) / MID
    d = (y - lip(x) - TOP) / (1 + 0.09 * side ** 2)
    band = 14.9 - 0.5 * side ** 2 + (2.65 + 0.3 * side ** 2) * (
        1 - np.clip(1 - np.clip(d, -1, 6) / 6.0, 0, 2) ** 1.7)
    slope = 17.40 - 0.2 * side ** 2 + (d - 5.7) * 0.52
    front = np.where(d < 5.7, band, slope)
    face = np.polyval(_P1, y) - 0.32 * side ** 2.2
    end = BASE + (135.95 + 0.35 * (1 - side ** 2) - y) * 1.12
    return least(least(front, face, 0.35), end, 0.7)


def on_slider(shape):
    return slider_face(shape[:, 0], shape[:, 1])


def slider_shell(kit):
    """Net of rows that follow the lettering band at the top and the straight end below."""
    last, corner = 135.95, 3.6
    # inset of the side columns; the first four are the wall, the rest its rounding
    turns = np.linspace(0, math.pi / 2, 10)[1:]
    insets = np.concatenate([[0.0, 0.03, 0.30, 0.62], 0.62 + 1.75 * (1 - np.cos(turns))])
    columns = 73

    def row(place, edge_y, share=1.0):
        over = max(0.0, edge_y - (last - corner))
        half = 36.85 - (corner - math.sqrt(max(0.0, corner ** 2 - over ** 2)))
        inner = np.linspace(-1, 1, columns)[1:-1] * (half - insets[-1])
        x = MID + np.concatenate([-half + insets, inner, (half - insets)[::-1]])
        y = place(x)
        tall = np.maximum(slider_face(x, y) - BASE, 0) if share else np.zeros(len(x))
        radius = np.minimum(1.2, tall * 0.7)
        z = tall.copy()
        for k in range(len(insets)):
            for i in (k, len(x) - 1 - k):
                wall = tall[i] - radius[i]
                z[i] = [0.0, min(0.12, wall), wall * 0.5, wall][k] if k < 4 else \
                    wall + radius[i] * math.sin(turns[k - 4])
        return x, y, BASE + z * share

    rows = [row(lambda x, d=d: lip(x) + TOP + d, 95.0, share)
            for d, share in ((0.0, 0.0), (0.02, 0.5), (0.10, 0.74), (0.24, 0.90), (0.45, 0.975))]
    steps = np.concatenate([[0.75], np.arange(1.1, 9.8, 0.4)])
    rows += [row(lambda x, d=d: lip(x) + TOP + d, 95.0) for d in steps]
    for part in np.concatenate([np.linspace(0, 0.70, 24)[1:], np.linspace(0.70, 0.985, 30)[1:],
                                [0.992, 0.997, 1.0]]):
        def place(x, part=part):
            first = lip(x) + TOP + steps[-1]
            return first + (last - first) * part
        rows.append(row(place, float(place(0.0)), 0.0 if part >= 1 else 1.0))
    x, y, z = (np.array([r[i] for r in rows]) for i in range(3))
    y = y + 0.35 * (1 - ((x - MID) / MID) ** 2) * smooth(y, 126, last)
    return sheet(kit, "slider", x, y, z, "silver")


def slider(kit):
    """The sliding part: front with buttons, rails, side strips and the plate below."""
    shell = slider_shell(kit)
    # the plate under the shell
    inside = ol.rect(2.6, 80, 68.8, 55.0, [0, 0, 2.0, 2.0], 6)
    xs = np.linspace(71.4, 2.6, 31)
    inside = np.vstack([np.stack([xs, lip(xs) + TOP + 0.9], axis=1)[::-1],
                        ol.arc((71.4, 129.5), (67.6, 133.6), -1.1, 8),
                        ol.arc((6.4, 133.6), (2.6, 129.5), -1.1, 8)])
    kit.cut(shell, kit.prism("under", inside, "z", 0, 14.2, "black"))
    # black groove between the band and the face, with its slanted end on the sides
    xs = np.linspace(-1.5, 75.5, 78)
    line = lip(xs) + TOP + 5.62 * (1 + 0.09 * ((xs - MID) / MID) ** 2)
    kit.cut(shell, kit.line("groove", np.stack([xs, line], axis=1), 0.34, "z", 16.7, 30, "dark"))
    for line, deep in (([(96.8, 12.8), (99.3, 15.0)], 0.8), ([(99.2, 14.9), (101.0, 16.5)], 1.3),
                       ([(100.9, 16.4), (101.45, 16.95)], 1.55)):
        for x0, x1 in ((-1, deep), (74 - deep, 75)):
            kit.cut(shell, kit.line("groove-end", line, 0.32, "x", x0, x1, "dark"))
    parts, print_ = [], []

    def button(name, shape, height, profile, material="silver", edge=0.42, gap=0.24, floor=15.6,
               surface=on_slider, press=0.5):
        hole(kit, shell, ol.offset(ol.positive(shape), gap), "front", 0, floor, edge, "silver", "dark",
             depth=edge + 0.12, surface=on_slider, step=0.7)
        thing = pebble(kit, name, shape, "front", 0, [(a, b + height) for a, b in profile], material,
                       surface)
        points = kit.points(thing)
        low = points[:, 2] < 5
        points[low, 2] = floor + 0.1
        kit.move_points(thing, points)
        return thing

    keyed = [(0, -0.55), (0.0, -0.40), (0.05, -0.22), (0.15, -0.08), (0.32, 0.0), (0.46, 0.0),
             (0, -0.10)]
    for name, centre in (("calendar", (9.7, 107.4)), ("contacts", (20.3, 105.5)),
                         ("menu", (53.55, 105.6)), ("mail", (64.0, 107.5))):
        cap = button(name, ol.circle(*centre, 3.36, 72), 0.34, keyed)
        parts.append((name, [cap, kit.drape(icon(kit, name, centre), cap, "front", 0.02)]))
    # Home: its lower edge follows the ring
    a = np.concatenate([[-1], np.linspace(-0.76, 0.76, 13), [1]])
    below = np.stack([36.85 - 6.65 * a, 105.55 + 1.62 * a ** 2], axis=1)
    home = ol.polygon(np.vstack([[(30.15, 98.85), (43.55, 98.85)], below]),
                      [0.55, 0.55, 0.65] + [0] * 13 + [0.65], 6)

    cap = button("home", home, 0.30, keyed)
    parts.append(("home", [cap, kit.drape(icon(kit, "home", (36.88, 102.4)), cap, "front", 0.02)]))
    # Cancel and OK
    for name, sign, drop, string, at, wide in (("cancel", 1, 0.0, "Cancel", (16.9, 119.6), 7.05),
                                               ("ok", -1, 0.12, "OK", (57.0, 119.3), 3.95)):
        shape = _wedge() * [sign, 1] + [0 if sign > 0 else 73.87, drop]
        shape = ol.offset(ol.positive(dense(shape, 0.4)), -0.12)
        # the shell is hollowed a little round the tip
        tip = (9.95 if sign > 0 else 63.92, 117.45 + drop)
        level, wide_, deep = float(slider_face(*tip)), 1.75, 0.36
        round_ = (wide_ ** 2 + deep ** 2) / (2 * deep)
        turn = np.linspace(math.asin(min(1, 1.35 * wide_ / round_)), 0, 9)
        kit.cut(shell, kit.revolve("scoop", [(1.35 * wide_, level + 5)] + [
            (round_ * math.sin(t), level - deep + round_ * (1 - math.cos(t))) for t in turn], "z", tip,
            "silver", 72))
        cap = button(name, shape, 0.34, keyed, edge=0.55)
        label = words(kit, "label", string, "front", at, 2.08, 20, "ink", "helvetica", width=wide, weight=0.02,
                      fine=0.5)
        parts.append((name, [cap, kit.drape(label, cap, "front", 0.02)]))
    # ring and dome
    centre = (36.8, 117.9)
    rise = float(slider_face(*centre))
    hole(kit, shell, ol.circle(*centre, 11.05, 128), "front", 0, 15.0, 0.45, "silver", "black",
         depth=0.65, surface=on_slider, step=0.7)
    top = rise + 0.35
    ring = _ring(kit, "ring", centre,
                 [(10.05, 15.3), (10.05, top - 0.75), (10.0, top - 0.5), (9.86, top - 0.25),
                  (9.64, top - 0.08), (9.32, top), (8.6, top - 0.02), (7.6, top - 0.08),
                  (6.6, top - 0.17), (6.12, top - 0.22), (6.0, top - 0.27), (5.85, top - 0.40),
                  (5.5, top - 0.78), (5.1, top - 1.12), (4.8, top - 1.3), (4.75, 15.3)],
                 "nav", "z")
    index = np.zeros(len(ring.data.polygons), np.int32)
    ring.data.materials.append(kit.material("chrome"))
    index[np.r_[64:64 * 4, 64 * 9:64 * 15]] = 1
    ring.data.polygons.foreach_set("material_index", index)
    dots = [kit.dome("dot", (centre[0] + 8.1 * math.cos(a), centre[1] + 8.1 * math.sin(a)), 0.38,
                     "front", top - 0.2, top + 0.17, "chrome", 0.1, 24, 5)
            for a in np.radians([0, 90, 180, 270])]
    parts.append(("cursor", [ring, *dots]))
    dome = kit.dome("dome", centre, 4.6, "front", 15.4, top + 0.24, "chrome", top - 1.05 - 15.4, 96,
                    20)
    parts.append(("select", [dome]))

    # words
    letters = "Personal Mobile Tool"
    for index, letter in enumerate(letters):
        if letter == " ":
            continue
        x = 15.9 + 2.215 * index
        slope = math.degrees(math.atan(8.8 * (x - MID) / MID ** 2))
        glyph = words(kit, "letter", letter, "front", (x, float(lip(x)) + TOP + 3.4), 1.62, 25, "silver",
                         "round", turn=-slope, depth=0.22, weight=0.02, fine=0.5)
        print_.append(kit.drape(glyph, shell, "front", -0.02))
    print_.append(kit.drape(words(kit, "on-off", "On/Off", "front", (10.2, 125.4), 1.6, 25, "ink", "helvetica",
                                     width=7.6, spacing=1.1, weight=0.02, fine=0.5), shell, "front", 0.02))
    print_.append(kit.drape(icon(kit, "bulb", (57.03, 110.78)), shell, "front", 0.02))

    under = slider_underside(kit)
    outside = [t for t in under if t.data.materials[0].name == "silver"]
    kit.part("slider", [shell, *print_, *outside], detail=1.2)
    kit.part("slider-inside", [t for t in under if t not in outside], parent="slider", detail=0.6)
    travel = {"cursor": 0.7, "select": 0.9}
    for name, things in parts:
        kit.part("button-" + name, things, parent="slider", detail=1.6)
        kit.press("button-" + name, travel.get(name, 0.9))
    kit.tilt("button-cursor", (10, 10), along=["button-select"])
    kit.hold("slider-open", {"slider": {"slide": (0, TRAVEL, 0)}})


def _wedge():
    """Middle of the gap round Cancel, from a photo: three corners, sides bowed outwards.
    OK is its mirror image."""
    tip, upper, lower = (np.array(c) for c in ((8.35, 117.35), (22.02, 113.95), (23.0, 124.5)))
    points, radii = [], []
    for a, b, bow, radius in ((tip, upper, 0.85, 1.0), (upper, lower, -0.16, 0.95),
                              (lower, tip, 0.42, 1.05)):
        points.append(a)
        radii.append(radius)
        out = np.array([(b - a)[1], -(b - a)[0]]) / np.linalg.norm(b - a)
        for t in np.linspace(0.24, 0.76, 10):
            points.append(a + (b - a) * t + out * 4 * t * (1 - t) * bow)
            radii.append(0)
    return ol.polygon(points, radii, 10)


# The marks on the buttons, drawn with a brush: strokes whose width changes on the way.
# (points, width at the start, width at the end) in 1/65 mm, traced from a photo; first the middle.
ICONS = {
    "calendar": ((258, 292), [
        ([(158, 215), (166, 193), (262, 196), (364, 198)], 9, 15),
        ([(362, 195), (354, 290), (338, 364)], 17, 14), ([(342, 362), (240, 358), (145, 361)], 17, 15),
        ([(402, 230), (393, 330), (376, 410)], 15, 11), ([(380, 407), (280, 403), (183, 406)], 13, 12),
        ([(302, 238), (296, 290), (284, 347)], 15, 13),
        ([(150, 232), (128, 222), (112, 243), (128, 262), (148, 268), (152, 250)], 8, 8),
        ([(150, 268), (124, 272), (108, 295), (126, 315), (142, 296), (146, 268)], 8, 8)]),
    "contacts": ((240, 312), [
        ([(232, 322), (200, 285), (190, 245), (205, 208), (236, 192), (266, 208), (278, 245),
          (268, 285), (240, 324)], 7, 15),
        ([(117, 402), (127, 367), (158, 343), (196, 350), (240, 375), (285, 345), (322, 332),
          (345, 344)], 8, 19), ([(335, 334), (362, 368), (384, 408)], 20, 34)]),
    "home": ((355, 258), [
        ([(182, 250), (270, 192), (358, 138)], 7, 19), ([(350, 138), (430, 200), (512, 262)], 19, 27),
        ([(522, 266), (480, 278), (446, 288)], 10, 24), ([(418, 139), (448, 140)], 12, 15),
        ([(441, 136), (450, 215)], 17, 26), ([(240, 296), (240, 335), (246, 378)], 18, 23),
        ([(238, 373), (340, 377), (460, 374)], 16, 20), ([(455, 278), (452, 378)], 25, 30),
        ([(345, 232), (385, 232), (397, 244), (397, 300), (385, 313), (306, 313), (294, 300),
          (294, 244), (306, 232), (346, 232)], 17, 17)]),
    "menu": ((158, 957), [
        ([(41, 859), (160, 855), (291, 852)], 38, 38), ([(54, 898), (52, 1000), (64, 1098)], 13, 21),
        ([(58, 1096), (140, 1098), (216, 1092)], 16, 11), ([(221, 924), (219, 1010), (214, 1096)], 9, 13),
        ([(88, 938), (174, 937)], 18, 15), ([(88, 987), (174, 986)], 18, 15),
        ([(88, 1036), (174, 1034)], 18, 15), ([(271, 919), (270, 1026)], 22, 26),
        ([(271, 1018), (273, 1084)], 52, 4)]),
    "mail": ((858, 948), [
        ([(738, 880), (860, 891), (998, 871)], 14, 17), ([(745, 876), (751, 950), (747, 1018)], 15, 8),
        ([(768, 893), (815, 930), (864, 962), (905, 925), (945, 884)], 12, 21),
        ([(992, 872), (995, 950), (984, 1040)], 24, 30), ([(990, 1031), (890, 1024), (793, 1041)], 19, 10)]),
    "bulb": ((1745.6, 928), [
        ([(1724, 1020), (1716, 985), (1690, 950), (1687, 910), (1712, 880), (1749, 870), (1786, 880),
          (1811, 910), (1808, 950), (1784, 985), (1778, 1020)], 13, 13),
        ([(1720, 1008), (1722, 1046), (1782, 1046), (1784, 1008)], 15, 15),
        ([(1691, 827), (1706, 862)], 5, 17), ([(1748, 811), (1748, 848)], 5, 17),
        ([(1806, 825), (1792, 861)], 5, 17), ([(1648, 879), (1676, 895)], 5, 17),
        ([(1848, 868), (1821, 889)], 5, 17)])}


def icon(kit, name, centre):
    """One of the brushed marks, flat above the front; drape it afterwards."""
    middle, strokes = ICONS[name]
    glyphs = []
    for points, start, end in strokes:
        line = (np.asarray(points, float) - middle) / 65 + centre
        if len(line) > 3:
            line = ol.spline(line, False, 5)
        line = along(line, 0.3)
        way = np.gradient(line, axis=0)
        way /= np.linalg.norm(way, axis=1)[:, None]
        across = np.stack([-way[:, 1], way[:, 0]], axis=1)
        half = np.linspace(start, end, len(line))[:, None] / 112
        glyphs += [[np.array([a, b, c, d])] for a, b, c, d in zip(
            (line - across * half)[:-1], (line - across * half)[1:], (line + across * half)[1:],
            (line + across * half)[:-1])]
    return fill(kit, "icon", glyphs, "front", 25)


def slider_underside(kit):
    """Rails, black side strips and the plate below the slider.  Heights are estimates."""
    things = []
    for sign in (-1, 1):
        # rail: seen from the side a long plate with one round corner, seen from above it bends
        # round the lower corner of the device
        outer = ol.rect(0.12, 60, 73.76, 78.0, [0, 0, 3.7, 3.7], 14)
        inner = ol.rect(2.25, 50, 69.5, 86.1, [0, 0, 1.8, 1.8], 10)
        rail = kit.prism("rail", dense(outer, 2), "z", 5.72, 11.2, "silver", round_low=0.25,
                         round_high=0.12, steps=3)
        kit.cut(rail, kit.prism("inner", inner, "z", 0, 20, "black"))
        side = ol.polygon([(75.78, 40), (75.78, 5.72), (160, 5.72), (160, 40)], [0, 4.5, 0, 0], 14)
        keep = kit.prism("keep", side, "x", -5 if sign < 0 else 40, 34 if sign < 0 else 80, "silver")
        common(kit, rail, keep)
        x0, x1 = (6.72, 60) if sign < 0 else (10, 67.28)
        curve = np.array([(0.3, 5.3), (3.0, 6.05), (4.9, 7.0), (6.2, 8.5), (6.7, 10.2), (6.72, 12)])
        if sign > 0:
            curve[:, 0] = 74 - curve[:, 0]
        away = np.vstack([ol.spline(curve, False, 6), [(MID, 12), (MID, 2),
                                                       (-2 if sign < 0 else 76, 2),
                                                       (-2 if sign < 0 else 76, 5.3)]])
        kit.cut(rail, kit.prism("curve", away, "y", 134.0, 145, "silver"))
        del x0, x1
        x = 0.12 if sign < 0 else 73.88
        for y in (82.7, 110.2):
            things.append(screw(kit, rail, (y, 8.75), "left" if sign < 0 else "right", x, 1.22, 0.02,
                                material="screw-bronze", gap=0.03))
        things.append(rail)
    # black strip between the rails and the shell, all round, with short ribs near the end
    outer = np.vstack([ol.rect(0.42, 90, 73.16, 47.75, [0, 0, 3.7, 3.7], 14)])
    y = outer[:, 1]
    at_top = y < 92
    outer[at_top, 1] = 95.6
    strip = kit.prism("strip", dense(outer, 2), "z", 11.26, 13.36, "band", round_low=0.2,
                      round_high=0.2, steps=3)
    inner = np.vstack([ol.rect(2.35, 60, 69.3, 74.9, [0, 0, 1.6, 1.6], 8)])
    kit.cut(strip, kit.prism("inner", inner, "z", 0, 20, "black"))
    kit.cut(strip, kit.prism("bar-space", ol.rect(6.95, 130, 60.1, 20), "z", 0, 12.02, "black"))
    for x0, x1 in ((-1, 0.60), (73.40, 75)):
        kit.cut(strip, [kit.prism("slot", ol.rect(109.7 + 3.65 * i, 11.75, 0.95, 1.8, 0.15, 3), "x", x0, x1,
                                  "band") for i in range(6)])
    things.append(strip)
    # plate, its front edge follows the lettering band
    xs = np.linspace(71.7, 2.3, 31)
    plate = np.vstack([np.stack([xs, lip(xs) + TOP + 0.35], axis=1)[::-1],
                       [(71.7, 130.5), (69.0, 133.7), (5.0, 133.7), (2.3, 130.5)]])
    plate = kit.prism("plate", dense(plate, 3), "z", 13.42, 14.15, "black-gloss", round_low=0.1)
    kit.cut(plate, kit.prism("channel", ol.rect(11.5, 98, 51, 26, 1.5), "z", 0, 13.62, "black-gloss"))
    for x, y in ((42.8, 131.3), (6.9, 115.8), (65.3, 113.2)):
        kit.cut(plate, kit.prism("sink", ol.circle(x, y, 2.5, 40), "z", 0, 13.75, "black"))
        things.append(kit.revolve("plate-screw", [(2.0, 13.8), (2.0, 13.52), (1.8, 13.42), (0, 13.4)],
                                  "z", (x, y), "black", 32))
        things.append(fill(kit, "plate-cross", [[ol.rect(x - 1.0, y - 0.16, 2.0, 0.32)],
                                              [ol.rect(x - 0.16, y - 1.0, 0.32, 0.84)],
                                              [ol.rect(x - 0.16, y + 0.16, 0.32, 0.84)]], "back", 13.38,
                              "dark"))
    for x0, y0 in ((15.7, 129.4), (48.1, 127.4)):
        for i in range(4):
            slot = ol.rect(x0 + 1.83 * i, y0, 1.25, 3.1, 0.15, 3)
            kit.cut(plate, kit.prism("slot", slot, "z", 0, 14.0, "dark"))
            things.append(bar(kit, "spring", (x0 + 0.2 + 1.83 * i, y0 + 0.2, 13.85),
                              (x0 + 1.05 + 1.83 * i, y0 + 2.9, 14.05), "gold", 0.1))
    for x in (9.5, 62.0):
        kit.cut(plate, kit.prism("square", ol.rect(x - 1.5, 131.0, 3.0, 2.4, 0.2), "z", 0, 13.9,
                                 "black"))
    things.append(plate)
    return things


# ---------------------------------------------------------------------------- keyboard

KEYS = {                                # name: (x, y, cap, legend)
    "q": (7.68, 99.93), "w": (14.15, 98.68), "e": (20.66, 97.77), "r": (27.06, 97.19),
    "t": (33.51, 96.89), "z": (39.97, 96.87), "u": (46.41, 97.13), "i": (52.83, 97.76),
    "o": (59.30, 98.71), "p": (65.73, 99.91),
    "a": (8.42, 106.07), "s": (14.82, 104.93), "d": (21.26, 104.04), "f": (27.75, 103.50),
    "g": (34.19, 103.25), "h": (40.64, 103.23), "j": (47.07, 103.59), "k": (53.53, 104.23),
    "l": (59.98, 105.17), "backspace": (66.42, 106.43),
    "shift-left": (7.69, 112.61), "y": (14.18, 111.44), "x": (20.59, 110.54), "c": (27.04, 109.95),
    "v": (33.47, 109.64), "b": (39.95, 109.66), "n": (46.42, 109.92), "m": (52.81, 110.54),
    "comma-semicolon": (59.26, 111.47), "shift-right": (65.70, 112.73),
    "fn": (9.06, 118.46), "tab": (16.68, 117.63), "slash": (24.62, 116.55), "space": (37.05, 116.07),
    "quote": (49.42, 116.66), "period": (57.28, 117.63), "enter": (65.27, 119.12)}
BLUE = ("fn", "tab", "slash", "quote", "period", "enter")
LEGENDS = (                             # text, x, y of the middle, height, width, colour
    ("1", 5.6, 96.9, 1.65, 0.8, "gold"), ("2", 12.3, 95.2, 1.65, 1.6, "gold"), ("3", 18.9, 94.2, 1.65, 1.6, "gold"),
    ("\u20ac", 22.4, 93.9, 1.65, 1.75, "green"), ("4", 25.3, 93.6, 1.65, 1.65, "gold"),
    ("5", 32.0, 93.1, 1.65, 1.6, "gold"), ("6", 38.5, 93.0, 1.65, 1.6, "gold"), ("7", 45.5, 93.2, 1.65, 1.6, "gold"),
    ("8", 52.0, 93.8, 1.65, 1.6, "gold"), ("9", 58.4, 94.8, 1.65, 1.6, "gold"),
    ("\u00df", 61.9, 95.1, 1.65, 1.45, "green"), ("0", 64.9, 95.7, 1.65, 1.6, "gold"),
    ("!", 6.0, 103.0, 1.65, None, "gold"), ("@", 12.1, 101.7, 1.5, 2.0, "gold"),
    ("#", 18.8, 100.8, 1.65, 1.6, "gold"), ("$", 25.4, 100.1, 1.65, 1.6, "gold"),
    ("%", 31.8, 99.8, 1.65, 2.1, "gold"), ("\u2013", 38.4, 99.8, 1.65, 1.7, "gold"),
    ("&", 45.1, 100.1, 1.6, 1.6, "gold"), ("*", 52.2, 100.8, 2.6, 1.5, "gold"),
    ("(", 58.4, 101.3, 1.5, None, "gold"), ("\u00dc", 62.6, 101.6, 1.45, 1.35, "green"),
    ("Del", 68.2, 102.5, 1.4, 3.2, "gold"),
    ("Cut", 19.9, 107.0, 1.35, 3.6, "gold"), ("Copy", 26.5, 106.2, 1.35, 5.4, "gold"),
    ("Paste", 33.4, 105.95, 1.35, 5.8, "gold"), ("\u2013", 39.1, 106.2, 1.65, 1.7, "gold"),
    ("+", 45.2, 106.3, 1.9, 1.75, "gold"), ("=", 52.1, 106.95, 1.9, 1.7, "gold"),
    ("\u00d6", 55.6, 107.4, 1.45, 1.6, "green"), (")", 58.2, 107.9, 1.5, None, "gold"),
    ("\u00c4", 62.1, 108.0, 1.45, 1.5, "green"),
    ("Caps", 16.1, 114.35, 1.35, 5.5, "gold"), ("Num", 24.4, 113.4, 1.35, 4.7, "gold"),
    ("Symbol", 37.0, 112.75, 1.35, 7.8, "gold"), ("~", 47.9, 113.4, 2.2, 2.0, "gold"),
    ("<", 55.9, 114.0, 1.9, 1.8, "gold"), (">", 63.4, 115.2, 1.9, 1.8, "gold"))
# Print with shapes of its own, mm from the middle of the key: slanted quote marks, square dots
STROKES = {
    "quote": [[(-1.45, -0.72), (-1.05, -0.72), (-0.72, 0.18), (-1.0, 0.18)],
              [(0.42, -0.66), (0.86, -0.66), (1.22, 0.24), (0.92, 0.24)],
              [(1.08, -0.66), (1.52, -0.66), (1.88, 0.24), (1.58, 0.24)]],
    "period": [[(-1.5, 0.2), (-0.78, 0.2), (-0.78, 0.92), (-1.5, 0.92)],
               [(0.78, 0.2), (1.5, 0.2), (1.5, 0.92), (0.78, 0.92)],
               [(0.78, -0.9), (1.5, -0.9), (1.5, -0.18), (0.78, -0.18)]]}


def tilt(x, y):
    """Direction of a key row at x, degrees clockwise."""
    return math.degrees(math.atan(8.4 * (x - MID) / MID ** 2)) * (1.0 if y < 114 else 0.95)


def keyboard(kit, bed):
    print_ = []
    for name, (x, y) in KEYS.items():
        wide = 14.9 if name == "space" else 6.9 if name in BLUE else 4.25
        high = 3.7 if name in BLUE else 3.9 if name == "space" else 4.1
        radius = 1.85 if name in BLUE else 1.75 if name == "space" else 1.62
        turn = tilt(x, y)
        shape = ol.pill(x, y, wide, high, 14) if name in BLUE else \
            ol.rect(x - wide / 2, y - high / 2, wide, high, radius, 8)
        shape = ol.move(dense(shape, 0.8), turn=turn)
        kit.cut(bed, kit.prism("key-hole", ol.offset(ol.positive(shape), 0.13), "z", BED - 0.7, 20,
                               "dark"))
        colour = "key-blue" if name in BLUE else "key"
        cap = pebble(kit, name, shape, "front", BED - 0.6,
                     [(0.0, BED + 0.22), (0.05, BED + 0.42), (0.17, BED + 0.60), (0.36, BED + 0.72),
                      (0.62, BED + 0.79), (0, BED + 0.83)], colour)
        ink = "key-print-light" if name in BLUE else "key-print"
        things = [cap]
        label = {"shift-right": "Gr", "comma-semicolon": ", ;", "fn": "Fn", "tab": "Tab", "slash": "/ ?",
                 "space": "Space"}.get(name, name.upper())
        shift = 0.0
        if name in ("shift-left", "backspace", "enter"):
            colours = {"shift-left": ("#333638",), "backspace": ("#303335",),
                       "enter": ("#f3f5ff",)}[name]
            glyphs = ol.place(DRAWING.ink("key-" + name, colours), (x, y),
                              {"shift-left": 2.0, "backspace": 1.35, "enter": 1.75}[name])
            mark = fill(kit, "mark", glyphs, "front", 20, ink)
            points = kit.points(mark)
            points[:, :2] = _turned(points[:, :2], (x, y), turn)
            kit.move_points(mark, points)
        elif name in STROKES:
            glyphs = [[_turned(np.array(points) + (x, y), (x, y), turn)] for points in STROKES[name]]
            mark = fill(kit, "mark", glyphs, "front", 20, ink)
        else:
            size, wide_ = {"space": (1.55, 6.6), "fn": (2.0, 3.1), "tab": (1.9, 4.1), "slash": (2.1, 3.1),
                           "comma-semicolon": (2.35, 2.3), "shift-right": (2.0, 2.85)}.get(
                               name, (2.42, None))
            shift = -0.22 if name == "q" else 0.0           # room for its tail
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            drop = size / 2 + shift
            mark = words(kit, "mark", label, "front", (x - s * drop, y + c * drop), size, 20, ink,
                         "helvetica-bold" if name == "comma-semicolon" else "helvetica", turn=-turn,
                         weight=0.02 if name == "comma-semicolon" else 0.075, fine=0.24, width=wide_)
        kit.drape(mark, cap, "front", 0.028)
        things.append(mark)
        kit.part("key-" + name, things)
        kit.press("key-" + name, 0.95)      # silicone: level with the bed
        if name in ("fn", "shift-right"):
            ring = ol.move(ol.pill(x, y, wide + 0.84, high + 0.84, 16) if name == "fn" else
                           ol.rect(x - wide / 2 - 0.42, y - high / 2 - 0.42, wide + 0.84,
                                   high + 0.84, radius + 0.42, 8), turn=turn)
            print_.append(fill(kit, "ring", [[ring, ol.offset(ol.positive(ring), -0.2)]], "front",
                                  BED + 0.02, "key-gold" if name == "fn" else "key-green"))
    for string, x, y, size, wide, colour in LEGENDS:
        turn = tilt(x, y)
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        drop = size / 2
        print_.append(words(kit, "legend", string, "front", (x - s * drop, y + c * drop), size, BED + 0.02,
                            "key-" + colour, "helvetica", turn=-turn, weight=-0.005, width=wide))
    return print_


def _turned(points, centre, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return (points - centre) @ np.array([[c, s], [-s, c]]) + centre


# ------------------------------------------------------------------- loose parts


def stylus(kit):
    """Black pen in the corner silo; its head has a flat hook."""
    centre = (69.4, 4.55)
    pen = kit.revolve("pen", [(0, 86.3), (0.35, 86.1), (0.62, 85.3), (1.35, 81.5), (1.62, 80.0),
                              (1.75, 78.0), (1.75, 12.0), (2.0, 10.8), (2.55, 10.0), (2.72, 9.6),
                              (2.72, 0.35), (2.6, 0.02), (2.3, -0.2), (0, -0.28)], "y", centre,
                      "black", 48)
    # flat hook: its outline is drawn in the plane through the pen and the corner of the device
    a = math.radians(-36)
    hook = ol.polygon([(-0.5, 0.0), (4.6, 0.0), (4.6, 4.7), (3.75, 5.5), (3.75, 9.9), (2.45, 9.9),
                       (2.45, 2.0), (-0.5, 1.2)], [0.45, 3.0, 0.5, 0.5, 0.62, 0.62, 0.5, 0.45], 8)
    hook = kit.prism("hook", ol.positive(dense(hook, 0.6)), "z", -1.05, 1.05, "black",
                     round_low=0.3, round_high=0.3)
    points = kit.points(hook)
    out, along_, side = points[:, 0].copy(), points[:, 1].copy(), points[:, 2].copy()
    kit.move_points(hook, np.stack([centre[0] + out * math.cos(a) - side * math.sin(a), along_,
                                    centre[1] + out * math.sin(a) + side * math.cos(a)], axis=1))
    kit.part("stylus", [pen, hook], detail=0.6)
    kit.hold("stylus-out", {"stylus": {"slide": (0, -88, 0)}})


def bright_edges(kit, thing, axis):
    """The narrow sides of a clear sheet gather light and look white."""
    normals = np.empty(len(thing.data.polygons) * 3, np.float32)
    thing.data.polygons.foreach_get("normal", normals)
    normals = np.abs(normals.reshape(-1, 3))[:, {"x": 0, "z": 1}[axis]]
    kit.repaint(thing, "clear-edge", lambda x, y, z: normals < 0.8)


def rolled(kit, thing, start, radius, top):
    """Bend the end of a flat sheet down round the upper end of the device.  It lies in the
    x-y plane with its upper face at `top`; above y = `start` it follows a quarter circle."""
    mesh = bmesh.new()
    mesh.from_mesh(thing.data)
    for y in np.linspace(start - 1.35 * radius, start, 11)[1:]:
        spot = kit.world(np.array([0, y, 0]))
        bmesh.ops.bisect_plane(mesh, geom=mesh.verts[:] + mesh.edges[:] + mesh.faces[:], dist=1e-4,
                               plane_co=spot, plane_no=kit.world(np.array([0, y + 1, 0])) - spot)
    mesh.to_mesh(thing.data)
    mesh.free()
    thing.data.update()

    def bend(points):
        x, y, z = points.T
        turn, reach = np.maximum(start - y, 0) / radius, radius - (top - z)
        return np.stack([x, np.where(turn > 0, start - reach * np.sin(turn), y),
                         np.where(turn > 0, top - radius + reach * np.cos(turn), z)], axis=1)
    kit.warp(thing, bend)


def cover(kit):
    """Flip cover: a frosted sheet with clear arms and a clear rim.  Hidden at rest.
    The shape of the hinge follows three photos of the open cover: the sheet passes 4 mm from
    the pin, its end is rolled round the housing, and the arms are as long as 20 mm."""
    low, high = FACE + 0.35, FACE + 1.4
    pin_y, pin_z, round_ = 2.5, 14.6, 3.0
    start, radius = 2.6, 3.2                              # of the rolled end
    far = start - radius * math.radians(75)
    xs = np.linspace(70.6, 3.4, 37)
    end = lip(xs) - 0.7                                   # just short of the lip of the housing
    corner = float(lip(74.6)) - 0.7
    outer = ol.polygon(np.vstack([[(-0.6, far), (74.6, far), (74.6, corner)],
                                  np.stack([xs, end], axis=1), [(-0.6, corner)]]),
                       [1.4, 1.4, 1.7] + [0] * 37 + [1.7], 10)
    outer = dense(outer, 1.5)
    rim = kit.prism("rim", outer, "z", low, high, "clear-plastic", round_high=0.45, round_low=0.2)
    inside = ol.offset(ol.positive(outer), -0.85)
    kit.cut(rim, kit.prism("inside", inside, "z", 0, 40, "clear-plastic"))
    pane = kit.prism("sheet", ol.offset(ol.positive(outer), -0.83), "z", low + 0.1, high - 0.05,
                     "frosted")
    # two clear feet near the lower corners rest on the housing
    feet = []
    for x in (4.2, 69.8):
        kit.cut(pane, kit.prism("foot-hole", ol.circle(x, 87.5, 2.3, 56), "z", 0, 40, "frosted"))
        feet.append(kit.revolve("foot", [(0, FACE + 0.08), (1.7, FACE + 0.08), (2.0, FACE + 0.25), (2.0, low),
                                         (2.28, low + 0.12), (2.28, high - 0.12), (2.1, high + 0.02),
                                         (0, high + 0.05)], "z", (x, 87.5), "clear-plastic", 56))
    arms = []
    turns = np.radians(np.linspace(98, 270, 24))
    knuckle = np.stack([pin_y + round_ * np.cos(turns), pin_z + round_ * np.sin(turns)], axis=1)
    side = np.vstack([knuckle, ol.spline([(6.5, 11.45), (11.0, 11.4), (14.0, 11.8), (17.5, 13.5), (20.3, 15.4),
                                          (22.2, 16.9), (23.0, 17.9)], False, 5),
                      [(22.8, high - 0.1), (11.0, high - 0.1)]])
    for sign in (-1, 1):
        x0, x1 = (-1.95, -0.5) if sign < 0 else (74.5, 75.95)
        arm = kit.prism("arm", ol.positive(dense(side, 1.0)), "x", x0, x1, "clear-plastic",
                        round_low=0.25, round_high=0.25, steps=3)
        kit.cut(arm, kit.prism("window", ol.rect(6.6, 12.9, 5.4, 4.2, 1.0, 6), "x",
                               x0 - 1 if sign < 0 else x1 - 0.45, x0 + 0.45 if sign < 0 else x1 + 1,
                               "clear-plastic"))
        pin = kit.prism("pin", ol.circle(pin_y, pin_z, 1.35, 32), "x", min(x0, x1) + 0.2 - (0.55 if sign < 0
                        else 0), max(x0, x1) + (0.0 if sign < 0 else 0.35), "clear-plastic",
                        round_low=0.15, round_high=0.15)
        web = bar(kit, "web", (min(x0, x1) + 0.9 if sign < 0 else 74.0, 5.0, low),
                  (0.0 if sign < 0 else 75.0, 21.0, high - 0.2), "clear-plastic", 0.3)
        nib = bar(kit, "nib", (-1.3 if sign < 0 else 74.3, 76.0, 16.8),
                  (-0.3 if sign < 0 else 75.3, 84.5, high - 0.05), "clear-plastic", 0.3)
        arms += [arm, pin, web, nib]
    for thing, axis in [(rim, "z"), *((a, "x") for a in arms), *((f, "z") for f in feet)]:
        bright_edges(kit, thing, axis)
    rolled(kit, rim, start, radius, high)
    rolled(kit, pane, start, radius, high)
    kit.part("cover", [pane, rim, *arms, *feet], pivot=(37, pin_y, pin_z), scale=0.0)
    kit.hold("cover-open", {"cover": {"scale": 1, "turn": ("x", -135)}})


# -------------------------------------------------------------------------- all


def materials(kit):
    """Colours that only this device has."""
    kit.material("panel", "#080908", 0.0, 0.10)           # border of the display
    kit.material("lens", "#1d1e1d", 0.0, 0.10)
    kit.material("silver", like="silver", colour="#c6c8c9", metallic=0.72, roughness=0.40, wear=0.02,
                 grain=(0.12, 0.0012))
    kit.material("ink", like="ink", colour="#141416", specular=0.25)
    kit.material("silver-dark", like="silver-dark", flakes=(0.075, 0.05, 0.05))
    kit.material("screw-dark", like="steel", colour="#55524d")
    kit.material("screw-bronze", like="steel", colour="#77705f", roughness=0.45)
    kit.material("band", like="black", colour="#060607", roughness=0.6, specular=0.12)
    kit.material("sticker", like="silver", colour="#bab8ab", metallic=0.6, roughness=0.24)
    kit.material("sticker-edge", like="ink", colour="#8b897b")
    kit.material("jack", like="gold", colour="#cdbd92")
    kit.material("ink-dim", like="ink", colour="#54565a")
    kit.material("clear-plastic", like="clear-plastic", colour="#dfe4e6", alpha=0.25, layers=1.6)
    kit.material("clear-edge", "#f2f5f5", 0.0, 0.18, alpha=0.72)
    kit.material("frosted")
    kit.material("ribbon", "#232427", 0.0, 0.30)
    kit.material("nav", like="steel", colour="#a0a2a3", roughness=0.33, edge=0.08,
                 wear=0.02)      # even satin: flakes look like zinc when baked
    kit.material("key", "#c4c2b6", 0.0, 0.36)
    kit.material("key-blue", "#3f3068", 0.0, 0.33)
    kit.material("key-print", "#08080c", 0.0, 0.55)
    kit.material("bed", like="rubber", colour="#080809", specular=0.2)
    kit.material("key-print-light", "#e8e8ea", 0.0, 0.5)
    kit.material("key-gold", "#d8c04e", 0.0, 0.5)
    kit.material("key-green", "#4a9d88", 0.0, 0.5)
    kit.material("led-mail-lit", "#000000", 0.0, 0.4, emit="#38d24a")
    kit.material("led-charge-lit", "#000000", 0.0, 0.4, emit="#ffa21a")


def build(kit):
    materials(kit)
    shell = back_shell(kit)
    body = back_details(kit, shell)
    inside = battery(kit, shell) + lower_end(kit, shell)
    body += back_print(kit)
    body += end_print(kit)
    black = frame(kit)
    body += keyboard(kit, black[1])
    front, extra = housing(kit)
    light(kit, front, "led-mail", (11.7, 90.3), -8.5, "#38d24a")
    light(kit, front, "led-charge", (17.9, 89.3), -6.5, "#ffa21a")
    body += [shell, front, *extra, *housing_print(kit)]
    kit.part("body", body)
    # black and hidden things need less room in the textures
    kit.part("body-inside", [*inside, *black], detail=0.55)
    kit.display(8.7, 9.3, 53.3, 71.07, 14.1, off="#2f332b", roughness=0.12)
    # the touch panel fills the opening and lies well above the picture
    kit.part("window", kit.prism("window", ol.rect(6.68, 7.58, 59.44, 74.04, 0.5), "z", 15.4, 15.6,
                                 "film"))
    slider(kit)
    stylus(kit)
    cover(kit)
    kit.hold("battery-door-open", {"battery-door": {"slide": (-6, 0, -34)}})
    kit.hold("battery-out", {"battery": {"slide": (0, 0, -20)}})
    kit.hold("io-cover-open", {"io-cover": {"turn": ("x", -100)}})
