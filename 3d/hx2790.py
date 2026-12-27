"""HP iPAQ hx2790 (hx2700 series)."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

import outline as ol

NAME = "hx2700"
SIZE = (76.6, 119.4, 16.3)              # published
OUTPUT = "hx2700/hx2700.glb"
REQUIRED = (
    "body", "screen", "window", "led-radio", "led-radio-lit", "led-charge", "led-charge-lit",
    "button-power", "button-calendar", "button-contacts", "button-mail", "button-itask",
    "button-select", "direction-pad", "button-record", "stylus", "cf-insert", "sd-insert",
    "battery-door", "battery-latch", "battery", "cover", "face", "back")
VIEWS = {
    "low": {"from": (-26, 30), "at": (38, 103, 14), "width": 70, "stop": 16},
    "pad": {"from": (16, 24), "at": (39, 111, 15), "width": 34, "stop": 22},
    "top-close": {"from": (-24, 42), "at": (27, 8, 12), "width": 62, "stop": 16},
    "top-end": {"side": "top", "at": (38.3, 0, 8), "width": 82},
    "latch": {"from": (160, -28), "at": (38, 112, 3), "width": 50, "stop": 16},
    "stylus-corner": {"from": (100, 14), "at": (74, 13, 6), "width": 34, "stop": 22},
    "record": {"from": (-84, 12), "at": (1, 32, 8), "width": 36, "stop": 22},
    "bottom-end": {"side": "bottom", "at": (38.3, 119, 8), "width": 82},
    "cover-closed": {"table": (-28, 42), "clips": {"cover-open": 0.0}, "stop": 32},
    "cover-open": {"table": (-28, 42), "clips": {"cover-open": 0.79}, "stop": 32},
    "slots-open": {"table": (-24, 48),
                   "clips": {"cf-insert-out": 0.6, "sd-insert-out": 0.7, "stylus-out": 0.45,
                             "led-radio-blink": 0.0, "led-charge-blink": 0.0}, "stop": 32},
    "battery-open": {"table": (6, 66), "face": "down", "clips": {"battery-out": 1.0}, "stop": 32},
}


# Outline of the body at its widest level (z about 8 to 13): y, half width.  Traced from
# a front and a back photo of the same body (hx2750) and corrected with the large front photo
# of the hx2110.
HALF_WIDTH = [
    (0, 0), (0.25, 18), (0.5, 26.5), (1, 29.4), (1.5, 31.4), (2, 32.7), (3, 34.18), (4, 34.95),
    (6, 35.95), (8, 36.55), (10, 36.75), (15, 37.05), (20, 37.25), (30, 37.65), (40, 37.95),
    (50, 38.05), (60, 38.05), (70, 37.85), (80, 37.55), (90, 37.15), (100, 36.75), (106, 36.35),
    (110, 35.75), (112, 34.75), (114, 32.88), (115, 31.08), (116, 27.68), (117, 22.88),
    (118, 16.88), (119, 8.88), (119.4, 0)]

MIDDLE = 38.6                            # axis of the face, as measured
KEYS = 38.95                             # axis of the key bar, as measured
WINDOW = (11.16, 13.68, 66.38, 88.1)     # opening for the glass
FLOOR = 13.2                             # bottom of the recess below face plate and keys
TRACK = 5.55                             # half width of the fingerprint strip
GAP = 0.13                               # air between neighbouring parts


# --------------------------------------------------------------------- surfaces


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def front(p):
    """Height of the face at points (x, y): slightly crowned, with a broad arched swell
    below the window and a slope towards the lower end."""
    x, y = np.asarray(p, float).T
    side = (x - MIDDLE) / 34
    height = 16.05 - 0.34 * side ** 2
    crest = 94.5 + 6.0 * side ** 2
    away = y - crest
    height += 0.36 * np.clip(1 - 0.75 * side ** 2, 0, 1) \
        * np.exp(-0.5 * (away / np.where(away < 0, 3.6, 7.0)) ** 2)
    height -= 0.6 * np.clip((y - 104) / 15, 0, 2) ** 2
    height -= 0.35 * np.clip((9 - y) / 9, 0, 2) ** 2
    return height


def least(a, b, k=0.05):
    """Smaller of two heights with a soft inner corner."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def bend(t, width):
    """max(t, 0) with a rounded corner."""
    return np.where(t < -width, 0, np.where(t > width, t, (t + width) ** 2 / (4 * width)))


def track(p):
    """Track of the fingerprint reader: a flat strip between two slopes, slightly dished."""
    x, y = np.asarray(p, float).T
    away = bend(np.abs(x - KEYS) - TRACK, 0.2)
    return 15.50 + 0.40 * ((y - 99.2) / 7.2) ** 2 + 0.62 * away + 0.03 * away ** 2


SLOPE = 1.0                               # of the frame round the glass


def frame(x, y, away=0.0):
    return 15.28 + 1.45 * smooth((np.asarray(y) - 87.2) / 11) + SLOPE * away


def plate_top(p):
    """Face plate: the face, the sloping frame round the glass that runs out below it, and the
    track of the fingerprint reader."""
    p = np.asarray(p, float)
    x, y = p.T
    x0, y0, x1, _ = WINDOW
    away = np.maximum(np.maximum(x0 - 0.08 - x, x - x1 - 0.08), np.maximum(y0 - 0.08 - y, 0))
    height = least(front(p), frame(x, y, away), 0.17)
    return np.where(y > 86, least(height, track(p), 0.12), height)


def creases():
    """Lines on the face plate where its surfaces meet: rows of points for the triangles."""
    x0, y0, x1, _ = WINDOW
    x0, y0, x1 = x0 - 0.08, y0 - 0.08, x1 + 0.08

    def level(x, y):
        return front(np.array([(x, y)]))[0]

    def zero(function, low, high):
        for _ in range(40):
            middle = (low + high) / 2
            low, high = (middle, high) if (function(middle) > 0) == (function(low) > 0) else (low, middle)
        return low

    lines = []
    # frame: how far from the glass it reaches the face
    end = [zero(lambda y: level(x, y) - frame(x, y), 88.2, 97) for x in (x0, x1)]
    rows = {}
    for sign, x, last in ((-1, x0, end[0]), (1, x1, end[1])):
        corner = zero(lambda d: level(x + sign * d, y0 - d) - frame(0, y0, d), 0, 3)
        side = [(x + sign * corner, y0 - corner)]
        for y in np.arange(y0, last - 0.15, 0.45):
            side.append((x + sign * zero(lambda d: level(x + sign * d, y) - frame(0, y, d), 0, 3), y))
        side.append((x, last))
        rows[sign] = np.array(side)
        for step in (-0.17, 0, 0.17):
            moved = rows[sign] + [sign * step, 0]
            moved[0, 1] -= step
            lines.append(moved[:-1] if step else moved)
    top = []
    for x in np.linspace(rows[-1][0, 0], rows[1][0, 0], 110):
        reach = zero(lambda d: level(x, y0 - d) - frame(0, y0, d), 0, 3)
        top.append((x, y0 - reach))
    top = np.array(top)
    for step in (-0.17, 0, 0.17):
        moved = top - [0, step]
        moved[0, 0] -= step
        moved[-1, 0] += step
        lines.append(moved)
    low = [(x, zero(lambda y: level(x, y) - frame(x, y), 88.2, 97)) for x in np.linspace(x0, x1, 90)]
    lines.append(np.array(low))

    # track: outer edge of its two slopes, and the fold at its foot
    def ground(x, y):
        return min(level(x, y), float(frame(x, y)))

    def reach(sign, y):
        def gap(a):
            x = KEYS + sign * (TRACK + a)
            return ground(x, y) - float(track([(x, y)])[0])
        return zero(gap, -0.2, 6) if gap(-0.2) > 0.02 else None

    for sign in (-1, 1):
        edge = [(KEYS + sign * (TRACK + a), y) for y in np.arange(89.5, 108, 0.3)
                for a in [reach(sign, y)] if a is not None]
        edge = np.array(edge)
        for step in (-0.16, 0, 0.16):
            lines.append(edge + [sign * step, 0])
        for step in (-0.2, 0, 0.2):
            lines.append(np.stack([np.full(len(edge), KEYS + sign * (TRACK + step)), edge[:, 1]],
                                  axis=1)[1:])
    ends = []
    for x in np.linspace(KEYS - TRACK + 0.25, KEYS + TRACK - 0.25, 26):
        ends.append((x, zero(lambda y: ground(x, y) - float(track([(x, y)])[0]), 88.6, 96)))
    lines.append(np.array(ends))
    return lines


def fine_plate(p):
    """Where the face plate needs small triangles: 0.25 mm, 0.5 mm or the coarse step."""
    x, y = np.asarray(p, float).T
    x0, y0, x1, _ = WINDOW
    band = ((np.abs(x - x0 + 0.35) < 0.75) | (np.abs(x - x1 - 0.35) < 0.75)) & (y > y0 - 1.1) & (y < 95)
    band |= (np.abs(y - y0 + 0.35) < 0.75) & (x > x0 - 1.1) & (x < x1 + 1.1)
    reach = np.abs(x - KEYS)
    band |= (y > 87.5) & (y < 95.5) & (x > x0 - 1) & (x < x1 + 1)
    band |= (y > 87) & (reach > TRACK - 0.5) & (reach < TRACK + 2.8)
    return np.where(band, 0.26, np.where(y > 87, 0.6, 1.1))


def back(p):
    """Height of the back plate: nearly flat, falling off to the long sides."""
    x, y = np.asarray(p, float).T
    return 0.32 * np.abs((x - 38.4) / 33) ** 2.6


# --------------------------------------------------------------------- outlines


def face_outline():
    """Edge of the metallic face: plate and key bar together."""
    right = [(38.6, 2.95), (45, 3.05), (50, 3.25), (55, 3.55), (60, 3.98), (64, 4.45), (67, 4.95),
             (69, 5.65), (70.6, 6.9), (71.55, 8.6), (71.95, 11), (72.2, 15), (72.5, 20), (72.95, 30),
             (73.2, 40), (73.25, 50), (73.15, 60), (72.9, 70), (72.6, 80), (72.2, 90), (71.8, 100),
             (71.6, 105.4), (71.45, 108.2), (70.9, 110.6), (69.7, 112.6), (67.9, 113.9),
             (65.5, 114.7), (61, 115.65), (55, 116.5), (47, 117.25), (38.95, 117.5)]
    right = np.array(right)
    axis = np.interp(right[:, 1], [3, 14, 88, 106], [38.65, 38.7, 38.75, 38.95])
    left = np.stack([2 * axis - right[:, 0], right[:, 1]], axis=1)[1:-1][::-1]
    return ol.spline(np.vstack([right, left]), count=8)


def key_line(p):
    """Upper edge of the key bar: y at x."""
    return 107.95 - 2.5 * np.abs((np.asarray(p, float) - KEYS) / 32.7) ** 2.0


def back_outline():
    right = [(38.4, 1.95), (52, 2.0), (58, 2.45), (64, 3.05), (67.5, 3.55), (69.5, 4.3), (70.5, 5.9),
             (70.85, 9), (71.2, 15), (71.6, 25), (72.0, 42), (71.95, 55), (71.6, 70), (71.0, 81),
             (70.4, 93), (69.6, 105), (69.1, 108.4), (68.0, 110.4), (66, 111.6), (62, 112.7),
             (56, 114.0), (48, 115.2), (38.4, 115.9)]
    right = np.array(right)
    left = np.stack([2 * 38.4 - right[:, 0], right[:, 1]], axis=1)[1:-1][::-1]
    return ol.spline(np.vstack([right, left]), count=8)


def soften(values, count):
    """Running mean round a closed row of numbers."""
    values = np.asarray(values, float)
    kernel = np.hanning(2 * count + 3)[1:-1]
    kernel /= kernel.sum()
    return np.convolve(np.concatenate([values[-count:], values, values[:count]]), kernel, "valid")


def body_outline(count=640):
    shape = ol.resample(ol.from_widths(HALF_WIDTH, SIZE[0] / 2, 8), count, start=(38.3, 0))
    return ol.positive(np.stack([soften(shape[:, 0], 5), soften(shape[:, 1], 5)], axis=1))


def facing(inner, outer):
    """For every point of the outer outline the point of the inner one straight inwards."""
    direction, _ = ol.normals(outer)
    direction = np.stack([soften(direction[:, k], 9) for k in (0, 1)], axis=1)
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    first, second = inner, np.roll(inner, -1, axis=0)
    side = second - first
    reach = []
    for point, way in zip(outer, -direction):
        cross = way[0] * side[:, 1] - way[1] * side[:, 0]
        cross = np.where(np.abs(cross) < 1e-12, 1e-12, cross)
        gap = first - point
        t = (gap[:, 0] * side[:, 1] - gap[:, 1] * side[:, 0]) / cross
        u = (gap[:, 0] * way[1] - gap[:, 1] * way[0]) / cross
        good = (t > 0) & (u >= -1e-9) & (u <= 1 + 1e-9)
        reach.append(t[good].min())
    return outer - direction * np.array(reach)[:, None], direction


# ----------------------------------------------------------------------- solids


def inside(shape, points):
    a, b = np.asarray(shape, float).T
    a2, b2 = np.roll(a, -1), np.roll(b, -1)
    result = np.zeros(len(points), bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        slope = (a2 - a) / (b2 - b)
        for first in range(0, len(points), 2000):
            x, y = np.asarray(points[first:first + 2000]).T[:, :, None]
            crossing = (b > y) != (b2 > y)
            result[first:first + 2000] = (crossing & (x < a + (y - b) * slope)).sum(1) % 2
    return result


def lattice(low, high, step):
    rows = np.arange(low[1] + step / 2, high[1], step * 0.866)
    spots = []
    for k, y in enumerate(rows):
        across = np.arange(low[0] + step * (0.25 + 0.5 * (k % 2)), high[0], step)
        spots.append(np.stack([across, np.full(len(across), y)], axis=1))
    return np.vstack(spots) if spots else np.zeros((0, 2))


def fill(ring, step, chains=()):
    """Triangles that fill an outline, with extra points inside: (points, faces); the
    first points are those of the ring.  step: size of the triangles, or a function
    (points) -> size with a few steps.  chains: lines that must become edges."""
    low, high = ring.min(0), ring.max(0)
    if callable(step):
        sizes = sorted(set(np.round(step(lattice(low, high, 0.4)), 3)))
        spots = np.vstack([grid[np.abs(step(grid) - size) < 1e-3]
                           for size in sizes for grid in [lattice(low, high, size)]])
        size = step(spots)
    else:
        spots = lattice(low, high, step)
        size = np.full(len(spots), float(step))
    if len(spots):
        keep = inside(ring, spots)
        spots, size = spots[keep], size[keep]
    fixed, edges = [ring], []
    count = total = len(ring)
    for chain in chains:
        far = np.array([np.min(((ring - p) ** 2).sum(1)) for p in chain])
        good = inside(ring, chain) & (far > 0.12 ** 2)
        number = np.cumsum(good) - 1 + total
        edges += [(int(number[k]),
                   int(number[k + 1])) for k in range(len(chain) - 1) if good[k] and good[k + 1]]
        fixed.append(chain[good])
        total += int(good.sum())
    fixed = np.vstack(fixed)
    if len(spots):
        far = np.array([np.min(((fixed - p) ** 2).sum(1)) for p in spots])
        spots = spots[far > (0.55 * size) ** 2]
    points = np.vstack([fixed, spots])
    found = delaunay_2d_cdt([Vector(p) for p in points], edges, [list(range(count))], 1, 1e-6)
    result = np.array([tuple(p) for p in found[0]])
    result[[k for k, o in enumerate(found[3]) if o]] = \
        points[[min(o) for o in found[3] if o]]
    place, extra = {}, []
    for index, source in enumerate(found[3]):
        first = min(source) if source else count
        if first < count:
            place[index] = first
        else:
            place[index] = count + len(extra)
            extra.append(result[index])
    if sorted(p for p in place.values() if p < count) != list(range(count)):
        raise ValueError("outline crosses itself")
    faces = [tuple(place[i] for i in face) for face in found[2]]
    return np.vstack([ring, np.array(extra).reshape(-1, 2)]), faces


def solid(kit, name, rings, materials, axis="z", low_cap=None, high_cap=None, step=1.2,
          chains=()):
    """Loft through (outline, level) rings.  materials: one name, or a list with one per
    span (len(rings) - 1) plus the low and the high cap at the end.  low_cap, high_cap:
    function (points) -> level for a curved cap that is filled with triangles."""
    shapes = [np.asarray(shape, float) for shape, _ in rings]
    count = len(shapes[0])
    points = [kit.lift(shape, level, axis) for shape, (_, level) in zip(shapes, rings)]
    faces, paint = [], []
    spans = len(rings) - 1
    names = [materials] * (spans + 2) if isinstance(materials, str) else list(materials)
    for ring in range(spans):
        for i in range(count):
            j, a = (i + 1) % count, ring * count
            faces.append((a + i, a + j, a + count + j, a + count + i))
            paint.append(names[ring])
    total = count * len(rings)
    for function, ring, turn, colour in ((low_cap, 0, True, names[-2]),
                                         (high_cap, spans, False, names[-1])):
        base = ring * count
        if function is None:
            face = tuple(range(base, base + count))
            faces.append(face[::-1] if turn else face)
            paint.append(colour)
            continue
        extra, triangles = fill(shapes[ring], step, chains)
        extra = extra[count:]
        points.append(kit.lift(extra, function(extra), axis) if len(extra) else np.zeros((0, 3)))
        for face in triangles:
            face = tuple(base + i if i < count else total + i - count for i in face)
            faces.append(face[::-1] if turn else face)
            paint.append(colour)
        total += len(extra)
    order = sorted(set(paint))
    thing = kit._object(name, np.vstack(points), faces, order[0])
    for other in order[1:]:
        thing.data.materials.append(kit.material(other))
    thing.data.polygons.foreach_set("material_index", [order.index(p) for p in paint])
    return thing


def height(function, shape):
    return function(shape) if callable(function) else np.full(len(shape), float(function))


def slab(kit, name, shape, top, base, material, r=0.2, edge=None, steps=4, side="front", step=1.2,
         r_base=0.0, curved=True, draft=0.0, chains=()):
    """Part with a rounded edge whose upper face follows a surface.  top, base: level or
    function of the points; edge: material of the rounding."""
    sign = 1 if side in ("front", "right", "bottom") else -1
    axis = {"front": "z", "back": "z", "left": "x", "right": "x", "top": "y", "bottom": "y"}[side]
    shape = ol.positive(shape)
    rings, paint = [], []
    low = ol.offset(shape, draft) if draft else shape
    for k in range(steps if r_base else 1):
        turn = math.pi / 2 * k / steps if r_base else 0
        inset = r_base * (1 - math.sin(turn)) if r_base else 0
        lift = r_base * (1 - math.cos(turn)) if r_base else 0
        ring = ol.offset(low, -inset) if inset else low
        rings.append((ring, height(base, ring) + sign * lift))
    if r_base:
        rings.append((low, height(base, low) + sign * r_base))
    flat = len(rings)
    for k in range(steps + 1):
        turn = math.pi / 2 * k / steps
        ring = ol.offset(shape, -r * (1 - math.cos(turn))) if k else shape
        rings.append((ring, height(top, ring) - sign * r * (1 - math.sin(turn))))
    paint = [material] * flat + [edge or material] * steps + [material, material]
    if sign < 0:                          # levels must rise
        rings = rings[::-1]
        paint = paint[:-2][::-1] + [material, material]
    function = top if callable(top) and curved else None
    return solid(kit, name, rings, paint, axis,
                 low_cap=function if sign < 0 else None, high_cap=function if sign > 0 else None,
                 step=step, chains=chains)


def recess(kit, target, shape, top, floor, wall, side="front", flare=0.12, rim=None, bottom=None,
           steps=3, step=1.2, taper=0.0, corner=0.0):
    """Cut a hole whose mouth is rounded and follows the surface `top`.  rim, wall, bottom:
    materials of the rounding, the walls and the floor; taper: how much smaller the floor is;
    corner: radius between wall and floor."""
    sign = 1 if side in ("front", "right", "bottom") else -1
    axis = {"front": "z", "back": "z", "left": "x", "right": "x", "top": "y", "bottom": "y"}[side]
    shape = ol.positive(shape)
    deep = ol.offset(shape, -taper) if taper else shape
    rings, paint = [], []
    if corner:
        for k in range(4):
            turn = math.pi / 2 * k / 4
            ring = ol.offset(deep, -corner * (1 - math.sin(turn)))
            rings.append((ring, height(floor, ring) + sign * corner * (1 - math.cos(turn))))
            paint.append(bottom or wall)
        rings.append((deep, height(floor, deep) + sign * corner))
    else:
        rings.append((deep, height(floor, deep)))
    for k in range(steps + 1):
        turn = math.pi / 2 * k / steps * 0.97
        ring = ol.offset(shape, flare * (1 - math.cos(turn))) if k else shape
        rings.append((ring, height(top, ring) - sign * flare * (1 - math.sin(turn))))
        paint.append(rim or wall if k else wall)
    ring = rings[-1][0]
    rings.append((ring, rings[-1][1] + sign * 8))
    paint.append(rim or wall)
    colours = paint + [bottom or wall, bottom or wall]
    if sign < 0:
        rings, colours = rings[::-1], paint[::-1] + [bottom or wall, bottom or wall]
    curved = floor if callable(floor) else None
    tool = solid(kit, "tool", rings, colours, axis, low_cap=curved if sign > 0 else None,
                 high_cap=curved if sign < 0 else None, step=step)
    return kit.cut(target, tool)


# ------------------------------------------------------------------------ body


def shell(kit):
    """The black body: flanks, both ends and the rims round face and back plate."""
    wide = body_outline()
    face, direction = facing(ol.offset(face_outline(), GAP), wide)
    plate, _ = facing(ol.offset(back_outline(), GAP), wide)
    top = smooth((-direction[:, 1] - 0.72) / 0.22)
    top = soften(top, 4)
    rings = []
    # from the floor of the back recess outwards over the back rim to the widest level
    rim = back(plate) + 0.12
    r = 0.12
    rings += [(plate, 1.75), (plate, rim + r)]
    inward = plate - wide
    unit = inward / np.linalg.norm(inward, axis=1, keepdims=True)
    side_table = [(0, 1), (0.012, 0.93), (0.045, 0.82), (0.10, 0.69), (0.19, 0.555), (0.29, 0.43),
                  (0.40, 0.31), (0.52, 0.205), (0.65, 0.115), (0.78, 0.05), (0.9, 0.012), (1, 0)]
    end_table = [(0, 1), (0.012, 0.76), (0.045, 0.52), (0.10, 0.31), (0.19, 0.14), (0.29, 0.055),
                 (0.40, 0.02), (0.52, 0.0), (0.65, 0.0), (0.78, 0), (0.9, 0), (1, 0)]
    where = np.array([0, 0.004, 0.012, 0.026, 0.045, 0.07, 0.1, 0.14, 0.19, 0.24, 0.29, 0.345, 0.4,
                      0.46, 0.52, 0.585, 0.65, 0.715, 0.78, 0.84, 0.9, 0.95, 1.0])

    def curve(table, at):
        a, b = np.array(table).T
        # smooth monotone interpolation
        slope = np.gradient(b, a)
        k = np.clip(np.searchsorted(a, at) - 1, 0, len(a) - 2)
        h = a[k + 1] - a[k]
        t = (at - a[k]) / h
        return (1 + 2 * t) * (1 - t) ** 2 * b[k] + t * (1 - t) ** 2 * h * slope[k] \
            + t * t * (3 - 2 * t) * b[k + 1] + t * t * (t - 1) * h * slope[k + 1]

    middle = 10.6 + 1.6 * top
    for index, w in enumerate(where):
        part = curve(side_table, w) * (1 - top) + curve(end_table, w) * top
        ring = wide + inward * np.clip(part, 0, 1)[:, None]
        level = rim + (middle - rim) * w
        if index == 0:
            ring = ring - unit * r
        rings.append((ring, level))
    # widest level to the rim of the face
    inward = face - wide
    unit = inward / np.linalg.norm(inward, axis=1, keepdims=True)
    rim = front(face) - 0.22
    k, n = 0.86, 2.15
    for turn in np.linspace(0, 1, 17)[1:]:
        u = 1 - math.cos(turn * math.pi / 2)
        u = 0.15 * turn + 0.85 * u if turn < 1 else 1.0
        h = (1 - (1 - u * k) ** n) ** (1 / n) / (1 - (1 - k) ** n) ** (1 / n)
        ring = wide + inward * u
        if turn == 1:
            ring = ring - unit * r
        rings.append((ring, middle + (rim - middle) * h))
    rings += [(face, rim - r), (face, FLOOR)]
    spans = len(rings) - 1
    paint = ["hx-inside"] + ["hx-rubber"] * (spans - 2) + ["hx-inside", "hx-inside", "hx-inside"]
    body = solid(kit, "shell", rings, paint)
    return body


SEAMS = {"top": ((7.3, 1.9), (9.7, 5.3)), "bottom": ((6.7, 119.4), (9.7, 114.2))}


def regions(kit, body):
    """Seams between the rubber flanks and the two hard ends, and the colours of these."""
    centre = np.array([SIZE[0] / 2, SIZE[1] / 2, 8.2])
    core = kit.warp(kit.copy(body, "core"),              # the body, 0.2 mm smaller all round
                    lambda p: centre + (p - centre) * (1 - 0.2 / centre))
    fillers = []
    for (x0, y0), (x1, y1) in SEAMS.values():
        way = np.array([x1 - x0, y1 - y0]) / math.hypot(x1 - x0, y1 - y0)
        for mirror in (False, True):
            line = np.array([(x0, y0) - 3 * way, (x1, y1) + (0.6 if y0 < 60 else 3.0) * way])
            if mirror:
                line[:, 0] = 2 * 38.4 - line[:, 0]
            kit.cut(body, kit.line("seam", line, 0.15, "z", -2, 20, "hx-gap"))
            if y0 > 60:                                   # closes the seam at its bottom
                fillers.append(kit.common(kit.line("filler", line, 0.13, "z", -2, 20, "hx-gap"), core,
                                          keep=True))
    kit.remove(core)
    middle = np.array([kit.device(np.array(p.center)) for p in body.data.polygons])
    names = [m.name for m in body.data.materials]
    for name in ("hx-gloss", "hx-bumper"):
        body.data.materials.append(kit.material(name))
        names.append(name)
    x = np.where(middle[:, 0] > 38.4, 2 * 38.4 - middle[:, 0], middle[:, 0])
    for polygon, a, b in zip(body.data.polygons, x, middle[:, 1]):
        if names[polygon.material_index] != "hx-rubber":
            continue
        end = "top" if b < 60 else "bottom"
        (x0, y0), (x1, y1) = SEAMS[end]
        if a > x0 + (b - y0) * (x1 - x0) / (y1 - y0) and (b < 10 or b > 105):
            polygon.material_index = names.index("hx-gloss" if end == "top" else "hx-bumper")
    kit.references.pop(body.name, None)
    return body, fillers


# ------------------------------------------------------------------------ face


PAD = [(29.75, 106.3), (48.2, 106.3), (46.75, 118.3), (31.2, 118.3)]

PAD_GAP = 0.28


def pad_outline(grow=0.0):
    shape = ol.polygon(PAD, [1.5, 1.5, 3.0, 3.0], 8)
    return ol.offset(ol.resample(shape, 160), grow)


def dense(points, step=0.8):
    """Open line with extra points."""
    points = np.asarray(points, float)
    result = [points[0]]
    for a, b in zip(points, points[1:]):
        count = max(1, int(np.linalg.norm(b - a) / step))
        result += [a + (b - a) * (k + 1) / count for k in range(count)]
    return np.array(result)


def plate_outline():
    """Face plate: the face above the key bar, with the notch of the direction pad."""
    whole = ol.positive(face_outline())
    limit = key_line(whole[:, 0]) - GAP
    keep = whole[:, 1] < limit
    start = int(np.argmax(keep & ~np.roll(keep, 1)))
    keep, whole = np.roll(keep, -start), np.roll(whole, -start, axis=0)
    upper = whole[keep]                              # one run, from one corner to the other
    def corner(inside, outside):
        """Where the edge of the face crosses the line above the keys."""
        a, b = (p[1] - key_line(p[0]) + GAP for p in (inside, outside))
        return inside + (outside - inside) * a / (a - b)

    upper = np.vstack([corner(upper[0], whole[-1]), upper, corner(upper[-1], whole[len(upper)])])
    first, last = upper[-1], upper[0]
    xs = np.linspace(first[0], last[0], 90)
    line = np.stack([xs, key_line(xs) - GAP], axis=1)
    pad = pad_outline(PAD_GAP)
    above = pad[pad[:, 1] < key_line(pad[:, 0]) - GAP]
    above = above[np.argsort(np.arctan2(above[:, 1] - 112, above[:, 0] - KEYS))]
    if (first[0] > last[0]) == (above[0, 0] < above[-1, 0]):
        above = above[::-1]
    low, high = sorted((above[0, 0], above[-1, 0]))
    one = line[(line[:, 0] - (above[0, 0])) * (first[0] - last[0]) > 0.05]
    two = line[(line[:, 0] - (above[-1, 0])) * (first[0] - last[0]) < -0.05]
    return ol.clean(np.vstack([upper, one[1:], above, two[:-1]]), 0.02)


def lens(a, b, width, height, count=18):
    """Pointed slot like the openings of the speaker."""
    t = np.linspace(-1, 1, count + 1)
    curve = height / 2 * (1 - np.abs(t) ** 2.2) + 0.03
    upper = np.stack([a + t * width / 2, b - curve], axis=1)
    return ol.clean(np.vstack([upper, np.stack([upper[::-1, 0], 2 * b - upper[::-1, 1]], axis=1)]), 0.01)


def mesh_sheet(kit, name, a, b, width, height, level, pitch=0.42, bar=0.16):
    """Perforated sheet behind an opening: crossing bars."""
    things = []
    for k, x in enumerate(np.arange(a - width / 2, a + width / 2, pitch)):
        things.append(kit.prism(name, ol.rect(x, b - height / 2, bar, height), "z", level - 0.2,
                                level, "hx-mesh"))
    for y in np.arange(b - height / 2, b + height / 2, pitch):
        things.append(kit.prism(name, ol.rect(a - width / 2, y, width, bar), "z", level - 0.2,
                                level - 0.01, "hx-mesh"))
    return things


def wordmark(middle, base, capital):
    """`iPAQ` in plain geometric capitals: strokes, bowls and a round Q."""
    w = 0.17                                          # stem, in capital heights
    def bar(points):
        return ol.stroke(np.array(points, float), w)
    glyphs = [[ol.rect(0.0, -0.70, w, 0.70)], [ol.rect(-0.005, -0.97, w + 0.01, w)]]
    x = 0.36
    outer = np.vstack([[(x, 0), (x, -1), (x + 0.30, -1)],
                       np.stack([x + 0.30 + 0.29 * np.sin(np.linspace(0, np.pi, 18)),
                                 -0.71 - 0.29 * np.cos(np.linspace(0, np.pi, 18))], 1),
                       [(x + w, -0.42), (x + w, 0)]])
    inner = np.vstack([[(x + w, -0.565), (x + w, -0.855), (x + 0.29, -0.855)],
                       np.stack([x + 0.29 + 0.145 * np.sin(np.linspace(0, np.pi, 14)),
                                 -0.71 - 0.145 * np.cos(np.linspace(0, np.pi, 14))], 1)])
    glyphs.append([outer, inner])
    x = 0.98
    glyphs.append([np.array([(x, 0), (x + 0.35, -1), (x + 0.49, -1), (x + 0.84, 0), (x + 0.655, 0),
                             (x + 0.585, -0.21), (x + 0.255, -0.21), (x + 0.185, 0)]),
                   np.array([(x + 0.305, -0.35), (x + 0.535, -0.35), (x + 0.42, -0.70)])])
    x = 2.42
    glyphs.append([ol.circle(x, -0.5, 0.515, 56), ol.circle(x, -0.5, 0.355, 48)])
    glyphs.append([np.array([(x + 0.06, -0.31), (x + 0.25, -0.31), (x + 0.62, 0.10), (x + 0.42, 0.10)])])
    flat = np.vstack([s for g in glyphs for s in g])
    centre = (flat[:, 0].min() + flat[:, 0].max()) / 2
    return [[(s - [centre, 0]) * capital + [middle, base] for s in g] for g in glyphs]


def spread(shape, step=0.4):
    """Outline with extra points on its long edges, for print on curved faces."""
    shape = np.asarray(shape, float)
    return dense(np.vstack([shape, shape[:1]]), step)[:-1]


def face(kit):
    """Face plate with window, track, openings, plate and print."""
    plate = slab(kit, "plate", corners(plate_outline(), 0.2), plate_top, FLOOR + 0.05, "hx-face",
                 r=0.16, step=fine_plate, chains=creases())
    x0, y0, x1, y1 = WINDOW
    recess(kit, plate, ol.rect(x0, y0, x1 - x0, y1 - y0, 0.25, 4), plate_top, FLOOR - 1, "hx-gap",
           flare=0.05, rim="hx-face")
    # sensor of the fingerprint reader
    middle = 99.35
    level = float(track([(KEYS, middle)])[0])
    kit.pocket(plate, ol.rect(KEYS - 5.5, middle - 0.72, 11.0, 1.44, 0.08, 2), "front", level - 0.35,
               "hx-gap")
    sensor = kit.prism("sensor", ol.rect(KEYS - 5.47, middle - 0.69, 10.94, 1.38, 0.06, 2), "z",
                       level - 0.4, level - 0.05, "hx-sensor", round_high=0.06)
    things = [plate, sensor]
    # speaker and microphone
    for y in (100.62, 102.38, 104.18):
        recess(kit, plate, lens(62.07, y, 11.5, 0.92), front, 14.2, "hx-face", flare=0.16,
               bottom="hx-gap")
        things += mesh_sheet(kit, "mesh", 62.07, y, 11.3, 1.0, 14.75)
    for y, width in ((100.72, 1.85), (101.83, 3.6), (102.95, 1.85)):
        recess(kit, plate, lens(15.93, y, width, 0.72, 12), front, 14.2, "hx-face", flare=0.14,
               bottom="hx-gap")
        things += mesh_sheet(kit, "mesh", 15.93, y, width, 0.8, 14.75)
    # lights: long slits that run over the upper edge
    for x in (18.92, 21.92):
        recess(kit, plate, ol.pill(x, 4.0, 1.28, 7.9), front, 13.6, "hx-gap", flare=0.1, rim="hx-face")
    # HP plate
    spot = (MIDDLE, 7.75)
    rim = ol.resample(ol.rect(spot[0] - 4.42, spot[1] - 2.78, 8.84, 5.56, 0.62, 5), 120)
    recess(kit, plate, ol.offset(rim, 0.07), front, 14.6, "hx-gap", flare=0.09, rim="hx-face")
    things += badge(kit, rim, spot)
    # power button
    kit.cut(plate, kit.prism("notch", ol.offset(POWER_SHAPE, 0.35), "z", 5, 25, "hx-gap"))
    dish = solid(kit, "dish", [(ol.offset(POWER_SHAPE, d), front(ol.offset(POWER_SHAPE, d)) + h)
                               for d, h in ((0.35, -0.5), (0.48, -0.22), (0.72, -0.05), (0.9, 0.02),
                                            (0.91, 6))], "hx-face")
    kit.cut(plate, dish)
    word = kit.ink("ipaq", [[spread(s, 0.3) for s in g] for g in wordmark(15.1, 93.72, 2.58)], "front",
                   20, "hx-print")
    things.append(kit.drape(word, plate, "front", 0.015))
    return things


POWER_SHAPE = ol.resample(ol.polygon([(54.75, 2.2), (62.85, 2.2), (62.2, 8.25), (55.4, 8.25)],
                                     [0.1, 0.1, 1.35, 1.35], 8), 110)


def badge(kit, rim, spot):
    """Chrome HP plate: black disc, raised letters that run over the edge of the disc."""
    top = lambda p: front(p) + 0.10
    plate = slab(kit, "badge", rim, top, 14.65, "hx-badge", r=0.12, step=0.9)
    disc = ol.circle(spot[0], spot[1] + 0.02, 2.55, 72)
    glyphs = hp_letters((spot[0] + 0.02, spot[1] + 0.05), 1.0)
    recess(kit, plate, disc, top, lambda p: front(p) - 0.12, "hx-disc", flare=0.05, rim="hx-badge",
           step=0.9)
    cut_h, cut_p, letters = glyphs
    for shape in (cut_h, cut_p):
        kit.pocket(plate, shape, "front", front(np.array([spot]))[0] - 0.12, "hx-disc")
    raised = [slab(kit, "letter", shape, top, 15.0, "hx-badge", r=0.07, steps=3, step=0.8)
              for shape in letters]
    return [plate, *raised]


def hp_letters(spot, size):
    """The slanted letters h and p: (slot beside the h, slot beside the p, solid parts)."""
    slant = 0.335
    def lean(points):
        points = np.array(points, float)
        return np.stack([spot[0] + size * (points[:, 0] - slant * points[:, 1]),
                         spot[1] + size * points[:, 1]], axis=1)
    w = 0.56
    # letter bodies: x-height from -0.62 to 1.0, ascender to -2.75, descender to 2.75
    h_stem = [(-1.42, -2.72), (-1.42 + w, -2.72), (-1.42 + w, 1.02), (-1.42, 1.02)]
    arch = [(-1.42 + w - 0.05, -0.70), (-0.12, -0.70), (0.02, -0.62), (0.10, -0.42), (0.10, 1.02),
            (0.10 - w, 1.02), (0.10 - w, -0.22), (-1.42 + w - 0.05, -0.22)]
    p_stem = [(0.42, -0.70), (0.42 + w, -0.70), (0.42 + w, 2.72), (0.42, 2.72)]
    bowl = [(0.42 + w - 0.05, -0.70), (1.66, -0.70), (1.84, -0.62), (1.94, -0.42), (1.94, 0.74),
            (1.84, 0.94), (1.66, 1.02), (0.42 + w - 0.05, 1.02), (0.42 + w - 0.05, 0.56),
            (1.94 - w, 0.56), (1.94 - w, -0.24), (0.42 + w - 0.05, -0.24)]
    gap = 0.17
    slot_h = lean([(-1.42 - gap, -3.3), (-1.42 + w + gap, -3.3), (-1.42 + w + gap, -1.5),
                   (-1.42 - gap, -1.5)])
    slot_p = lean([(0.42 - gap, 1.5), (0.42 + w + gap, 1.5), (0.42 + w + gap, 3.3), (0.42 - gap, 3.3)])
    letters = [ol.polygon(lean(p), 0.09, 3) for p in (h_stem, arch, p_stem, bowl)]
    return ol.positive(slot_h), ol.positive(slot_p), letters


# ------------------------------------------------------------------------ keys


CONTACTS = [(16.45, 106.75), (16.7, 108.3), (17.15, 109.7), (17.9, 110.75), (19.0, 111.45),
            (21.0, 111.95), (25.0, 112.55), (29.0, 113.05), (31.5, 113.3)]


def bar_line():
    """The line between the outer and the inner keys on the left side."""
    return ol.spline(np.array(CONTACTS), closed=False, count=8)


def key_shapes():
    """Outlines of the four keys as {name: outline}, left ones first."""
    whole = ol.positive(face_outline())
    pad = pad_outline(PAD_GAP)
    line = bar_line()

    def pad_left(y):
        rows = pad[pad[:, 0] < KEYS]
        rows = rows[np.argsort(rows[:, 1])]
        return np.interp(y, rows[:, 1], rows[:, 0])

    def pad_run(low, high):
        ys = np.linspace(low, high, 14)
        return np.stack([pad_left(ys), ys], axis=1)

    half = GAP / 2
    # inner key: between the upper edge of the bar, the line and the pad
    normal = np.gradient(line, axis=0)
    normal = np.stack([normal[:, 1], -normal[:, 0]], 1) / np.linalg.norm(normal, axis=1)[:, None]
    inner, outer = line + normal * half, line - normal * half
    inner = inner[inner[:, 0] < pad_left(inner[:, 1])]
    outer = outer[outer[:, 0] < pad_left(outer[:, 1])]
    xs = np.linspace(pad_left(107.8), inner[0, 0], 26)
    top = np.stack([xs, key_line(xs) + 0.02], axis=1)
    inner = inner[inner[:, 1] > key_line(inner[:, 0]) + 0.05]
    contacts = np.vstack([top[1:-1], inner, pad_run(inner[-1, 1], 107.85)])
    # outer key: from the upper edge down round the corner to the pad
    left = whole[(whole[:, 0] < KEYS)]
    left = left[np.argsort(-np.unwrap(np.arctan2(left[:, 1] - 60, left[:, 0] - KEYS) % (2 * np.pi)))]
    below = left[:, 1] > key_line(left[:, 0]) + 0.02
    near = int(np.argmax(below))
    a, b = (left[k, 1] - key_line(left[k, 0]) - 0.02 for k in (near - 1, near))
    left = np.vstack([left[near - 1] + (left[near] - left[near - 1]) * (0.002 - a) / (b - a), left[below]])
    left = left[left[:, 0] < pad_left(np.minimum(left[:, 1], 116.0))]
    left = left[np.argsort(np.arctan2(left[:, 1] - 104, left[:, 0] - 26))[::-1]]
    outer = outer[outer[:, 1] > key_line(outer[:, 0]) + 0.05]
    xs = np.linspace(outer[0, 0], left[0, 0], 18)
    top = np.stack([xs, key_line(xs) + 0.02], axis=1)
    calendar = np.vstack([top[:-1], left, pad_run(left[-1, 1], outer[-1, 1]), outer[::-1]])
    shapes = {}
    for name, shape in (("calendar", calendar), ("contacts", contacts)):
        shape = ol.clean(shape, 0.03)
        shapes[name] = shape
        shapes[{"calendar": "itask", "contacts": "mail"}[name]] = ol.flip(shape, a=KEYS)
    return shapes


def corners(shape, radius=0.35, step=0.5, limit=24):
    """Finely drawn outline with its sharp corners rounded."""
    shape = ol.positive(ol.clean(shape, 0.03))
    before = shape - np.roll(shape, 1, axis=0)
    after = np.roll(before, -1, axis=0)
    bend = np.arctan2(before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0], (before * after).sum(1))
    sharp = np.flatnonzero(np.abs(bend) > math.radians(limit))
    result = []
    for k, index in enumerate(sharp):
        following = sharp[(k + 1) % len(sharp)]
        count = (following - index) % len(shape)
        run = shape[(index + np.arange(count + 1)) % len(shape)]
        length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))])
        cuts = [radius * math.tan(abs(bend[q]) / 2) for q in (index, following)]
        at = np.linspace(cuts[0], length[-1] - cuts[1],
                         max(2, int((length[-1] - sum(cuts)) / step) + 1))
        line = np.stack([np.interp(at, length, run[:, a]) for a in (0, 1)], axis=1)
        result.append((shape[index], line))
    points = []
    for k, (corner, line) in enumerate(result):
        start = result[k - 1][1][-1]
        weight = math.cos(abs(bend[sharp[k]]) / 2)
        t = np.linspace(0, 1, 9)[1:-1, None]
        low, mid, high = (1 - t) ** 2, 2 * weight * t * (1 - t), t * t
        points.append((low * start + mid * corner + high * line[0]) / (low + mid + high))
        points.append(line)
    return ol.clean(np.vstack(points), 0.01)


ICONS = {"calendar": ((10.75, 109.0), 2.85), "contacts": ((24.7, 110.0), 2.75),
         "mail": ((53.6, 110.0), 2.55), "itask": ((66.85, 109.05), 3.28)}


def icon(name):
    """The printed symbol of a key, y down; size and place come later."""
    if name == "calendar":                      # four by three days, one of them dark
        cell_w, cell_h, line = 0.81, 0.77, 0.16
        own = [[ol.rect(k * cell_w - line / 2, 0, line, 3 * cell_h)] for k in range(5)]
        own += [[ol.rect(-line / 2, k * cell_h - line / 2, 4 * cell_w + line, line)] for k in range(1, 4)]
        own.append([ol.rect(-line / 2, -0.46, 4 * cell_w + line, 0.52)])
        own.append([ol.rect(2 * cell_w, cell_h, cell_w, cell_h)])
    if name == "contacts":                      # open address book with a portrait
        line = 0.17
        own = [[ol.rect(0, 0, 3.35, 2.75), ol.rect(line, line, 1.13, 2.75 - 2 * line)[::-1],
                ol.rect(1.3 + line, line, 3.35 - 1.3 - 2 * line, 2.75 - 2 * line)[::-1]],
               [ol.rect(0.38, 0.44, 0.68, 0.88)]]
        own += [[ol.rect(1.70, 0.50 + 0.46 * k, 1.18 if k % 2 == 0 else 0.98, 0.155)] for k in range(4)]
    if name == "mail":                          # envelope
        line, wide, high = 0.19, 3.55, 2.55
        own = [[ol.rect(0, 0, wide, high), ol.rect(line, line, wide - 2 * line, high - 2 * line)[::-1]],
               ol.stroke([(0.10, 0.12), (wide / 2, 1.66), (wide - 0.10, 0.12)], line),
               ol.stroke([(0.10, high - 0.12), (1.18, 1.18)], line),
               ol.stroke([(wide - 0.10, high - 0.12), (wide - 1.18, 1.18)], line)]
    if name == "itask":                         # a crescent that ends in an arrow head
        own = [[ol.spline([(0.42, -1.02), (0.1, -1.1), (-0.35, -0.85), (-0.95, -0.28), (-1.30, 0.45),
                           (-1.20, 1.08),
                           (-0.80, 1.52), (-0.30, 1.66), (0.35, 1.46), (-0.20, 1.40), (-0.56, 1.12),
                           (-0.74, 0.60),
                           (-0.64, 0.0), (-0.28, -0.50), (0.22, -0.84), (0.55, -0.92)], count=5)],
               [np.array([(1.33, -1.62), (0.70, -0.50), (0.46, -1.02), (0.0, -1.40)])]]
    return own


def keys(kit):
    top = lambda p: front(p) + 0.05
    for name, shape in key_shapes().items():
        key = slab(kit, name, corners(shape, 0.27), top, FLOOR + 0.1, "hx-key", r=0.2, edge="hx-key-edge",
                   steps=4, step=1.0)
        spot, size = ICONS[name]
        sign = ol.place(icon(name), spot, size)
        mark = kit.ink("icon", [[spread(s, 0.5) for s in g] for g in sign], "front", 20, "hx-ink")
        kit.drape(mark, key, "front", 0.015)
        part = "button-" + name
        kit.part(part, key, detail=1.7)
        kit.part("icon-" + name, mark, parent=part)
        kit.press(part, 0.8)


def pad(kit):
    """Direction pad: polished frame round a dished satin plate, with the select key."""
    shape = pad_outline()
    centre = np.array([39.0, 112.35])
    inner = ol.resample(ol.polygon([(32.55, 108.3), (45.4, 108.3), (44.5, 115.8), (33.5, 115.8)],
                                   [2.0, 2.0, 2.5, 2.5], 8), 160)
    inner = ol.matched(inner, shape, centre)
    select = ol.resample(ol.rect(36.0, 110.45, 5.95, 3.95, 0.95, 7), 112)
    hole = ol.matched(ol.offset(select, 0.12), shape, centre)
    rings = [(shape, np.full(len(shape), FLOOR + 0.1)), (shape, front(shape) + 0.28)]
    paint = ["hx-chrome"]
    crest, foot = 0.95, 0.12
    for k in range(1, 11):                         # outer shoulder
        turn = math.pi / 2 * k / 10
        ring = shape + (inner - shape) * 0.22 * (1 - math.cos(turn))
        rings.append((ring, front(ring) + 0.28 + (crest - 0.28) * math.sin(turn)))
        paint.append("hx-chrome")
    for t in np.linspace(0, 1, 17)[1:]:            # soft hollow that runs out in the plate
        ring = shape + (inner - shape) * (0.22 + 0.78 * t)
        hollow = (1 - t) ** 2.1 - 0.05 * math.exp(-t / 0.06) * t / 0.06
        rings.append((ring, front(ring) + foot + (crest - foot) * hollow))
        paint.append("hx-chrome")
    for k in range(1, 9):                          # satin dish
        t = k / 8
        ring = inner + (hole - inner) * t
        rings.append((ring, front(ring) + foot - 0.30 * (1 - (1 - t) ** 2.0)))
        paint.append("hx-pad")
    bottom = lambda p: front(p) + foot - 0.30
    top = solid(kit, "pad", rings, [*paint, "hx-chrome", "hx-pad"], high_cap=bottom, step=0.7)
    recess(kit, top, ol.offset(select, 0.26), bottom, FLOOR, "hx-gap", flare=0.1, rim="hx-pad")
    kit.part("direction-pad", top, detail=1.5)
    kit.press("direction-pad", 0.7)
    mid = select.mean(0)
    dish = lambda p: front(np.array([mid]))[0] + 0.62 - 0.30 * (np.abs(p[:, 1] - mid[1]) / 1.9) ** 2 \
        - 0.10 * (np.abs(p[:, 0] - mid[0]) / 2.9) ** 2.6
    key = slab(kit, "select", select, dish, FLOOR + 0.1, "hx-mirror", r=0.3, edge="hx-chrome", steps=6,
               step=0.3)
    kit.part("button-select", key)
    kit.press("button-select", 0.8)
    kit.tilt("direction-pad", (9, 6), along=["button-select"])


def power(kit):
    """Power button: a flat silver tab whose upper edge follows the edge of the plate."""
    top = lambda p: front(p) + 0.06 - 0.35 * np.clip((4.2 - p[:, 1]) / 1.2, 0, 2) ** 2
    edge = ol.positive(face_outline())
    edge = edge[edge[:, 1] < 6]
    edge = edge[np.argsort(edge[:, 0])]
    rim = [(x, np.interp(x, *edge.T) + 0.02) for x in (54.72, 56.5, 58.5, 60.5, 62.9)]
    shape = ol.polygon([*rim, (62.2, 8.25), (55.4, 8.25)], [0.25, 0, 0, 0, 0.25, 1.35, 1.35], 8)
    key = slab(kit, "power", shape, top, FLOOR + 0.1, "hx-button", r=0.17, edge="hx-key-edge", step=0.8)
    # on the author's unit the ring is filled: a dark disc with a stem
    spot = np.array([58.6, 6.35])
    sign = [[ol.circle(*spot, 0.95, 48), ol.circle(*spot, 0.72, 48)[::-1]],
            [ol.rect(spot[0] - 0.14, spot[1] - 1.42, 0.28, 0.56)]]
    disc = kit.drape(kit.ink("icon", [[ol.circle(*spot, 0.73, 48)]], "front", 20, "hx-disc-ink"), key,
                     "front", 0.013)
    mark = kit.drape(kit.ink("icon", sign, "front", 20, "hx-ink"), key, "front", 0.015)
    kit.part("button-power", key, detail=1.7)
    kit.part("icon-power", [disc, mark], parent="button-power")
    kit.press("button-power", 0.8)


# name: (standard finish of the kit it starts from, changes)
MATERIALS = {
    "hx-face": ("slate", {"colour": "#45484c", "metallic": 0.15, "roughness": 0.45,
                          "flakes": (0.085, 0.13, 0.13),
                          "speckle": (0.10, "#8f9193", "#414346", 0.10)}),
    "hx-rubber": ("rubber", {"colour": "#121315", "roughness": 0.36}),
    "hx-gloss": ("black-gloss", {"peel": ()}),      # its waves are too low for a baked texture
    "hx-gloss-mark": ("black-gloss", {"peel": (), "colour": "#2c2d30", "roughness": 0.18}),
    "hx-bumper": ("slate", {"colour": "#505153", "metallic": 0.55, "roughness": 0.40,
                            "grain": (), "flakes": (0.08, 0.08, 0.12)}),
    "hx-frame": ("slate", {"colour": "#4c4e52", "metallic": 0.6, "roughness": 0.38, "flakes": (), "grain": ()}),
    "hx-key": ("sprinkle", {"colour": "#a4a6aa", "metallic": 0.5, "flakes": (0.09, 0.17, 0.22),
                            "speckle": (0.14, "#d3d5d8", "#8c8f94", 0.45)}),
    "hx-key-edge": ("chrome", {"colour": "#e6e7e9", "metallic": 0.85, "roughness": 0.22}),
    "hx-badge": ("silver", {"colour": "#d4d5d7", "metallic": 0.9, "roughness": 0.20, "flakes": (),
                            "grain": (), "edge": 0.08}),
    "hx-button": ("silver", {"colour": "#cfd1d4", "metallic": 0.9, "roughness": 0.20, "flakes": (),
                             "grain": (), "edge": 0.10}),
    "hx-pad": ("silver", {"colour": "#c9cbce", "metallic": 0.9, "roughness": 0.30, "flakes": (),
                          "peel": (), "grain": (0.10, 0.0005)}),
    "hx-chrome": ("chrome", {"roughness": 0.085}),
    "hx-mirror": ("chrome", {"colour": "#a5a5a9", "roughness": 0.04}),
    "hx-latch": ("chrome", {"colour": "#8f8f93", "roughness": 0.10}),
    "hx-disc": ("black-gloss", {"peel": (), "roughness": 0.16}),
    "hx-gap": ("dark", {}),
    "hx-inside": ("dark", {"colour": "#0b0b0d", "roughness": 0.6}),
    "hx-sensor": ("black", {"colour": "#2a2b2f", "roughness": 0.34}),
    "hx-mesh": ("steel", {"colour": "#3a3b3e", "roughness": 0.45}),
    "hx-print": ("ink-light", {"colour": "#8f959c"}),
    "hx-ink": ("ink", {}),
    "hx-disc-ink": ("ink", {"colour": "#46474a"}),
    "hx-back": ("black", {"colour": "#29282b", "roughness": 0.44, "grain": (0.15, 0.006),
                          "flakes": (0.10, 0.08, 0.10)}),
    "hx-insert": ("black-gloss", {"peel": (), "colour": "#08080a", "roughness": 0.08}),
    "hx-card": ("black", {"colour": "#141416", "roughness": 0.36}),
    "hx-pen": ("black", {"colour": "#17171a", "roughness": 0.36}),
    "hx-print-back": ("ink-light", {"colour": "#8d8f93"}),
    "hx-label": ("ivory", {"colour": "#dcc194", "grain": (0.5, 0.002)}),
    "hx-label-ink": ("ink", {"colour": "#3c3a36"}),
    "hx-label-pale": ("white", {"colour": "#dcdcda"}),
    "hx-label-black": ("ink", {"colour": "#1c1c1e"}),
    "hx-label-red": ("ink", {"colour": "#b3203c"}),
    "hx-label-blue": ("hp-blue", {"colour": "#1f4fa0"}),
    "hx-type": ("black", {"colour": "#2d2e30", "roughness": 0.40}),
    "hx-cover": ("cover", {"colour": "#20272b", "alpha": 0.38}),
    "hx-cover-edge": ("cover", {"colour": "#14191c", "alpha": 0.80}),
    "hx-cover-arm": ("cover", {"colour": "#14191c", "alpha": 0.72, "layers": 0.35}),
    "hx-shell": ("steel", {"colour": "#b4b6b8", "roughness": 0.24}),
    "hx-socket": ("black", {"colour": "#55565a", "roughness": 0.50}),
    "hx-bay": ("black", {"colour": "#38393b"}),
    "hx-pack": ("black", {"colour": "#151517"}),
}


# ---------------------------------------------------------------------- lights


def lights(kit, body, plate):
    """Two light guides that run over the upper edge of the face plate."""
    for name, x, colour in (("led-radio", 18.92, "#2f6bff"), ("led-charge", 21.92, "#ff8a1a")):
        shape = ol.resample(ol.pill(x, 5.56, 1.24, 4.62), 72)
        top = lambda p: front(p) - 0.10 - 0.16 * np.clip(4.4 - p[:, 1], 0, 3) ** 2
        kit.cut(body, kit.prism("slot", ol.offset(shape, 0.05), "z", 14.0, 20, "hx-gap"))
        kit.cut(plate, kit.prism("slot", ol.offset(shape, 0.05), "z", 12.0, 20, "hx-gap"))
        kit.material(name, like="black-gloss", colour="#141417", roughness=0.10)
        kit.material(name + "-lit", colour, 0.0, 0.3, emit=colour)
        LIGHTS.append((name, slab(kit, name, shape, top, 14.05, name, r=0.22, step=0.5),
                       slab(kit, name + "-lit", ol.offset(shape, 0.02), lambda p, top=top: top(p) + 0.02,
                            14.03, name + "-lit", r=0.22, step=0.5)))


LIGHTS = []
LEAN = 0.022                              # of the stylus against the long axis


# ----------------------------------------------------------- surfaces of the body


def surface(kit, target, side):
    """Function (points) -> level of an object seen from one side."""
    from kit import SIDES
    axis, sign = SIDES[side]
    tree = kit._tree(target)

    def level(points):
        points = np.asarray(points, float)
        start = kit.world(kit.lift(points, 1000.0 * sign, axis))
        end = kit.world(kit.lift(points, 0.0, axis))
        found = np.full(len(points), np.nan)
        for index, (a, b) in enumerate(zip(start, end)):
            hit = tree.ray_cast(Vector(a), (Vector(b) - Vector(a)).normalized())[0]
            if hit is not None:
                found[index] = kit.flat(kit.device(np.array([hit])), axis)[1][0]
        missing = np.isnan(found)
        if missing.all():
            raise ValueError(f"nothing of {target.name} there")
        for index in np.flatnonzero(missing):
            near = np.where(missing, np.inf, ((points - points[index]) ** 2).sum(1))
            found[index] = found[int(np.argmin(near))]
        return found
    return level


# ------------------------------------------------------------------------- top


def top_end(kit, body):
    """Glossy end with jack, card slots with their dummy cards, infrared mark and stylus."""
    skin = kit.copy(body, "skin")
    level = surface(kit, skin, "top")
    things = []
    # head of the CompactFlash dummy: a piece of the shell itself, with a gap round it
    head = kit.copy(body, "cf-head")
    tool = kit.prism("tool", ol.rect(17.28, -3, 46.42, 10.52, 0.35, 4), "y", -4, 1.9, "hx-insert")
    kit._boolean(head, tool, "INTERSECT")
    kit.remove(tool)
    kit.recolour(head, "hx-insert")
    recess(kit, head, ol.resample(ol.rect(17.75, 1.95, 45.5, 5.35, 0.3, 4), 240), level,
           lambda p: level(p) + 0.22,
           "hx-insert", side="top", flare=0.1, rim="hx-insert", bottom="hx-insert")
    kit.cut(head, kit.prism("shade", ol.rect(10, 7.08, 60, 3), "y", -5, 1.2, "hx-inside"))
    kit.pocket(body, ol.rect(17.1, -3, 46.8, 10.7, 0.45, 4), "top", 1.97, "hx-inside")
    kit.pocket(body, ol.rect(17.1, 1.8, 46.8, 5.9, 0.3, 3), "top", 18, "hx-inside")
    card = kit.prism("cf-card", ol.rect(17.4, 2.05, 46.2, 5.4, 0.6, 4), "y", 1.85, 37.5, "hx-card",
                     round_high=0.5)
    grips = [kit.prism("rib", ol.rect(24 + 4 * k, 7.3, 2.2, 0.3, 0.1, 2), "y", 6, 36, "hx-card")
             for k in range(9)]
    kit.part("cf-insert", [head, card, *grips], detail=1.1)
    tuck(kit, "cf-insert", (None, "hx-card"))
    kit.hold("cf-insert-out", {"cf-insert": {"slide": (0, -36, 0)}})
    # finger dish, then the slot of the SD card
    t = np.linspace(-1, 1, 60)                     # a true arc, 2.3 mm deep over 21 mm
    bow = np.stack([40.9 + 10.5 * t, 11.2 + 2.3 * (1 - t * t)], axis=1)
    arch = corners(np.vstack([bow, [(51.2, 8.6), (30.6, 8.6)]]), 0.8, 0.5)
    recess(kit, body, arch, level, 3.0, "hx-gloss", side="top", flare=0.30, steps=4, corner=0.35,
           taper=0.1)
    recess(kit, body, ol.resample(ol.rect(27.7, 7.95, 26.3, 3.25, 0.25, 4), 180), level, 14, "hx-gloss",
           side="top", flare=0.08, bottom="hx-inside")
    lip = lambda p: level(p) + 1.1 + 0.05 * (p[:, 1] - 9.3) ** 2
    sd = ol.resample(ol.rect(28.0, 8.15, 25.7, 2.45, 0.5, 5), 180)
    dummy = slab(kit, "sd", sd, lip, 25.0, "hx-insert", r=0.15, side="top", step=1.0)
    for x in (36.8, 43.6):                         # two grooves mark the middle of the grip
        kit.cut(dummy, kit.prism("mark", ol.rect(x, 7, 0.26, 5), "y", -5, 1.9, "hx-inside"))
    kit.cut(dummy, kit.prism("mark", ol.rect(37.06, 10.05, 6.54, 2), "y", -5, 6, "hx-insert"))
    kit.part("sd-insert", dummy, detail=1.1)
    kit.hold("sd-insert-out", {"sd-insert": {"slide": (0, -24, 0)}})
    # headphone jack
    spot = (12.2, 5.1)
    kit.pocket(body, ol.circle(*spot, 3.48, 90), "top", 3.5, "hx-gloss")
    kit.pocket(body, ol.circle(*spot, 1.9, 48), "top", 16, "hx-inside")
    collar = ring_solid(kit, "collar", [(2.52, 15), (2.52, 1.9), (2.68, 1.9), (2.71, 0.95), (2.76, 0.5),
                                        (2.86, 0.25), (3.0, 0.12), (3.1, 0.09), (3.2, 0.13), (3.29, 0.27),
                                        (3.35, 0.52), (3.37, 0.95), (3.38, 3.3), (2.9, 3.4), (2.9, 15)],
                        "y", spot, "hx-gloss", 96)
    barrel = ring_solid(kit, "barrel", [(1.92, 14.9), (1.92, 1.2), (1.97, 0.95), (2.1, 0.82), (2.28, 0.82),
                                        (2.42, 0.93), (2.49, 1.15), (2.5, 14.9)], "y", spot, "hx-pen", 96)
    contact = ring_solid(kit, "contact", [(1.78, 7.2), (1.91, 7.0), (1.91, 9.0), (1.78, 8.8)], "y", spot,
                         "gold", 48)
    things += [collar, barrel, contact]
    # infrared mark: a small lens and four arcs, raised
    lens_spot = (21.2, 14.05)
    arcs = []
    for radius in (1.05, 1.68, 2.31, 2.94):
        turn = np.linspace(-math.radians(42), math.radians(42), 20)
        arcs.append([ol.stroke(np.stack([lens_spot[0] + radius * np.sin(turn),
                                         lens_spot[1] - radius * np.cos(turn)], 1), 0.42)[0]])
    ring_mark = [[ol.circle(*lens_spot, 0.62, 28), ol.circle(*lens_spot, 0.34, 28)]]
    things.append(raise_print(kit, arcs + ring_mark, body, "top", 0.10, "hx-gloss-mark"))
    recess(kit, body, ol.circle(60.6, 14.45, 0.42, 24), level, 3.5, "hx-gloss", side="top", flare=0.1,
           bottom="hx-inside")
    kit.remove(skin)
    return things


def ring_solid(kit, name, profile, axis, centre, material, count=72):
    """Closed ring: the profile [(radius, level), ...] goes all the way round."""
    turn = np.arange(count) * 2 * math.pi / count
    points = np.vstack([kit.lift(np.stack([centre[0] + r * np.cos(turn), centre[1] + r * np.sin(turn)], 1),
                                 level, axis) for r, level in profile])
    faces = []
    for a in range(len(profile)):
        b = (a + 1) % len(profile)
        faces += [(a * count + i, a * count + (i + 1) % count, b * count + (i + 1) % count, b * count + i)
                  for i in range(count)]
    return kit._object(name, points, faces, material)


def raise_print(kit, glyphs, target, side, proud, material, sink=0.3):
    """Raised marks with side walls on a curved surface."""
    thing = kit.ink("relief", [[spread(s, 0.35) for s in g] for g in glyphs], side, 0, material,
                    depth=proud + sink)
    return kit.drape(thing, target, side, -sink)


# ---------------------------------------------------------------------- flanks


def flanks(kit, body):
    """Openings and marks of the rubber sides, record button, stylus."""
    things = []
    skin = kit.copy(body, "skin")
    for side in ("left", "right"):
        level = surface(kit, skin, side)
        sign = -1 if side == "left" else 1
        # hole of the cover's hinge
        deep = 4.0 if side == "left" else SIZE[0] - 4.0
        recess(kit, body, ol.resample(ol.pill(7.0, 7.8, 1.75, 2.7), 60), level, deep, "hx-rubber",
               side=side,
               flare=0.18, bottom="hx-inside")
        # small raised catch
        nib = ol.spline([(21.1, 10.2), (21.6, 9.75), (22.6, 9.6), (24.2, 9.95), (25.3, 10.5),
                         (25.35, 10.95),
                         (24.4, 11.2), (22.6, 11.3), (21.4, 11.1), (21.0, 10.7)], count=6)
        proud = lambda p, level=level, sign=sign: level(p) \
            + sign * (0.05 + 0.33 * smooth((p[:, 1] - 9.3) / 1.3))
        things.append(slab(kit, "nib", ol.resample(nib, 60), proud,
                           lambda p, level=level, sign=sign: level(p) - sign * 0.6, "hx-rubber", r=0.13,
                           side=side, step=0.4))
    # record button in its oval dish
    level = surface(kit, skin, "left")
    middle = (35.45, 8.7)
    rings = []
    for scale, down in ((0.70, 1.15), (0.78, 1.12), (0.86, 0.96), (0.93, 0.62), (0.985, 0.18), (1.0, 0.06),
                        (1.02, 0.0), (1.021, -4)):
        ring = ol.ellipse(*middle, 9.1 * scale - (1 - scale) * 0.3, 4.15 * scale + (1 - scale) * 0.6, 120)
        rings.append((ring, level(ol.ellipse(*middle, 9.1 * min(scale, 1), 4.15 * min(scale, 1),
                                             120)) + down))
    floor = rings[0]
    flat = level(floor[0])
    base = np.polyfit(np.c_[floor[0]][:, 1], flat, 2)
    curved = lambda p: np.polyval(base, p[:, 1]) + 1.15
    kit.cut(body, solid(kit, "dish", rings[::-1], "hx-rubber", "x", high_cap=curved, step=0.9))
    cap_shape = ol.resample(ol.pill(35.95, 8.75, 12.3, 4.75, 14), 110)
    kit.pocket(body, ol.offset(cap_shape, 0.14), "left", 5.0, "hx-inside")
    top = lambda p: np.polyval(base, p[:, 1]) + 0.18 - 0.12 * np.cos((p[:, 0] - 35.95) / 6.2 * math.pi / 2)
    cap = slab(kit, "record", cap_shape, top, 4.9, "hx-rubber", r=0.42, side="left", step=0.6, steps=6)
    # cassette on the cap, raised lines; it reads with the top end up
    lines = []
    y0, z0 = 35.95, 8.75
    lines += [ol.stroke(ol.rect(y0 - 2.2, z0 - 1.55, 4.4, 3.1, 0.1, 2), 0.2, closed=True)]
    lines += [[ol.rect(y0 - 1.6, z0 + 0.55, 3.2, 0.2)], [ol.rect(y0 - 1.6, z0 + 0.95, 0.2, 0.6)],
              [ol.rect(y0 + 1.4, z0 + 0.95, 0.2, 0.6)]]
    lines += [[ol.circle(y0 + d, z0 - 0.35, 0.26, 14)] for d in (-0.95, 0, 0.95)]
    mark = raise_print(kit, lines, cap, "left", 0.10, "hx-rubber", 0.15)
    kit.part("button-record", [cap, mark])
    kit.press("button-record", 0.8, "left")
    kit.remove(skin)
    # stylus: silo, trough in the rear corner of the right side, the pen itself.  It leans
    # a little, along the tapering side.  The head is thicker on one side and ends in a hook.
    ball, grip, shaft = (71.4, 4.0), (71.75, 2.95), (70.3, 3.0)
    lean = lambda p: p - np.outer(LEAN * (p[:, 1] - 3), [1, 0, 0])
    notch = ol.spline([(-3, 6.4), (3, 6.4), (6.6, 6.3), (7.35, 5.7), (7.6, 4.3), (8.2, 3.75), (10, 3.6),
                       (13, 3.4),
                       (16, 3.0), (18.3, 2.4), (19.8, 1.7), (20.35, 1.05), (19.8, 0.45), (18, 0.2),
                       (12, 0.12),
                       (3, 0.1), (-3, 0.1)], count=6)
    notch = ol.positive(ol.resample(notch, 200))
    skin = surface(kit, body, "right")
    wall = np.array([[y, skin(np.array([[y, 1.6]]))[0]] for y in (14.0, 17.0, 20.0)])
    out = lambda y: np.interp(y, wall[:, 0], wall[:, 1])
    floor = lambda p: 71.0 + (out(p[:, 0]) - 0.75 - 71.0) * smooth((p[:, 0] - 7.5) / 9.0) \
        + 0.10 * (p[:, 1] - 1.8) ** 2
    kit.cut(body, solid(kit, "scoop",
                        [(notch, floor(notch)), (ol.offset(notch, 0.02), np.full(len(notch), 90.0))],
                        "hx-rubber", "x", low_cap=floor, step=0.6))
    for name, centre, radius, end in (("ball", ball, 2.78, 7.2), ("grip", grip, 1.95, 10.75),
                                      ("shaft", shaft, 2.2, 34)):
        kit.cut(body, kit.warp(kit.prism("silo-" + name, ol.circle(*centre, radius, 56), "y", -4, end,
                                         "hx-inside"),
                               lean))
    tip = [(0, 100.9), (0.32, 100.75), (0.42, 100.3), (0.75, 97.6), (0.95, 97.3), (1.05, 96.9),
           (1.55, 92.6),
           (1.72, 92.3), (1.82, 92.0), (1.86, 91.4), (1.95, 91.2), (1.98, 90.6), (1.98, 4.0), (1.5, 3.0),
           (0, 3.0)]
    pen = kit.warp(kit.revolve("stylus", tip, "y", shaft, "hx-pen", 56), lean)
    rings = []                                       # from the dome to the hook
    for down, scale in ((0.9, 0.30), (1.0, 0.55), (1.28, 0.77), (1.72, 0.91), (2.3, 0.98), (3.0, 1.0),
                        (4.2, 1.0),
                        (5.0, 1.0), (5.8, 1.0), (6.6, 1.0), (8.0, 1.0), (10.05, 1.0), (10.28, 0.97),
                        (10.4, 0.88)):
        share = smooth((down - 3.6) / 3.2)
        centre = np.array(ball) * (1 - share) + np.array(grip) * share
        rings.append((ol.circle(*centre, (2.62 * (1 - share) + 1.86 * share) * scale, 64),
                      np.full(64, down)))
    head = kit.warp(solid(kit, "head", rings, "hx-pen", "y", step=0.5), lean)
    kit.part("stylus", [pen, head], detail=0.5)
    kit.hold("stylus-out", {"stylus": {"slide": (102 * LEAN, -102, 0)}})
    return things


# ---------------------------------------------------------------------- labels


GEOMETRIC = "DidactGothic_Regular.ttf"    # letters like those on the label in the door
CHINESE = "NotoSansSC_Regular.otf"


class Label:
    """Print on a flat label.  Places are mm from its upper left corner, to the right and
    down, as somebody reads it."""

    def __init__(self, kit, side, corner, level, turn=0):
        from kit import READING, SIDES
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        right, up = (np.array(way, float) for way in READING[side])
        self.right, self.down = c * right + s * up, s * right - c * up
        self.kit, self.side, self.corner, self.turn = kit, side, np.array(corner, float), turn
        self.level, self.sign, self.things = level, SIDES[side][1], []

    def height(self, layer):
        return self.level + self.sign * 0.012 * layer

    def spot(self, right, down):
        return self.corner + right * self.right + down * self.down

    def text(self, string, right, down, capital, ink="hx-label-black", layer=1, turn=0, **options):
        """One line; `down` is its baseline."""
        self.things.append(self.kit.text("text", string, self.side, self.spot(right, down), capital,
                                         self.height(layer), ink, turn=self.turn + turn,
                                         **{"font": "helvetica", "align": "left", "detail": 1,
                                            **options}))

    def marks(self, glyphs, right=0.0, down=0.0, ink="hx-label-black", layer=1, scale=1.0):
        """Shapes drawn around (0, 0), y down."""
        glyphs = [[self.spot(right, down) + np.outer(np.asarray(s, float)[:, 0] * scale, self.right)
                   + np.outer(np.asarray(s, float)[:, 1] * scale, self.down) for s in g] for g in glyphs]
        for k, glyph in enumerate(glyphs):                    # they may overlap: a hair apart
            self.things.append(self.kit.ink("marks", [glyph], self.side,
                                            self.height(layer + 0.06 * (k % 12)), ink))


def bow(radius, first, last, width, centre=(0.0, 0.0), count=24):
    """Drawn arc; degrees clockwise from the right, y down."""
    turn = np.radians(np.linspace(first, last, count))
    return ol.stroke(np.stack([centre[0] + radius * np.cos(turn),
                               centre[1] + radius * np.sin(turn)], 1), width)


def ring_sign(radius, width):
    return [ol.circle(0, 0, radius, 40), ol.circle(0, 0, radius - width, 36)]


def ce_sign(high=5.0):
    r, w = high * 0.45, high * 0.14
    return [bow(r, 90, 270, w), bow(r, 90, 270, w, (2.45 * r, 0)),
            [ol.rect(1.45 * r, -w / 2, 0.80 * r, w)]]


def fcc_sign(high=5.0):
    w, r = high * 0.13, high * 0.435
    return [[ol.rect(-1.75 * r, -high / 2, w, high)], [ol.rect(-1.75 * r, -high / 2, 1.2 * r, w)],
            [ol.rect(-1.75 * r, -w / 2, 0.85 * r, w)], bow(r, 50, 310, w, (0.75 * r, 0), 32),
            bow(r * 0.52, 50, 310, w, (0.80 * r, 0), 24)]


def alert_sign(radius):
    """Exclamation mark in a ring."""
    return [ring_sign(radius, radius * 0.15), [ol.rect(-0.1 * radius, -0.55 * radius, 0.2 * radius,
                                                       0.7 * radius)],
            [ol.circle(0, 0.45 * radius, 0.13 * radius, 14)]]


def warning_sign(size):
    """Triangle with an exclamation mark."""
    outer = np.array([(0, -0.52), (0.58, 0.48), (-0.58, 0.48)]) * size
    return [[ol.polygon(outer, 0.06 * size, 3), (outer - [0, 0.14 * size]) * 0.72 + [0, 0.14 * size]],
            [ol.rect(-0.035 * size, -0.17 * size, 0.07 * size, 0.36 * size)],
            [ol.circle(0, 0.29 * size, 0.045 * size, 12)]]


def turned(glyph, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [np.asarray(shape, float) @ np.array([(c, s), (-s, c)]) for shape in glyph]


def recycling_sign(size):
    """Three arrows that follow each other round a triangle."""
    one = []
    a, w = size * 0.5, size * 0.13
    one.append(ol.stroke([(-0.62 * a, -0.02 * a), (-0.12 * a, -0.84 * a), (0.16 * a, -0.84 * a),
                          (0.34 * a, -0.52 * a)], w))
    one.append([np.array([(0.08 * a, -0.45 * a), (0.68 * a, -0.62 * a), (0.50 * a, -0.08 * a)])])
    return [turned(glyph, 120 * k) for k in range(3) for glyph in one]


def return_sign(size):
    """Four arrows round a square, the sign for returned batteries."""
    a, w = size * 0.5, size * 0.115
    one = [ol.stroke([(-0.30 * a, -0.22 * a), (-0.30 * a, -0.86 * a), (0.42 * a, -0.86 * a)], w),
           [np.array([(0.38 * a, -1.18 * a), (0.98 * a, -0.86 * a), (0.38 * a, -0.54 * a)])]]
    return [turned(glyph, 90 * k) for k in range(4) for glyph in one]


def bin_sign(bar=True):
    """Crossed-out bin, 5 mm wide."""
    def line(points, width=0.2):
        return ol.stroke(np.array(points, float), width)

    signs = [line([(-2.45, -2.6), (2.45, 2.6)], 0.26), line([(2.45, -2.6), (-2.45, 2.6)], 0.26),
             line([(-1.45, -1.55), (1.45, -1.55)], 0.24), line([(-1.15, -1.95), (1.15, -1.95)], 0.24),
             line([(-1.3, -1.5), (-0.95, 1.75)]), line([(1.3, -1.5), (0.95, 1.75)]),
             line([(-0.95, 1.75), (0.75, 1.75)]),
             line([(-0.6, -2.0), (-0.45, -2.3), (0.45, -2.3), (0.6, -2.0)], 0.18),
             ol.stroke(ol.circle(-0.85, 1.85, 0.36, 20), 0.2, closed=True)]
    return signs + ([[ol.rect(-2.05, 3.5, 4.1, 1.05)]] if bar else [])


def logo(label, right, down, wide, high, field, disc, first=1):
    """HP logo as print: a field, a disc in it, the letters in the colour of the field."""
    label.marks([[ol.rect(-wide / 2, -high / 2, wide, high, 0.3, 3)]], right, down, field, first)
    size = 0.42 * high / 2.55
    label.marks([[ol.circle(0, 0, 0.42 * high, 48)]], right, down, disc, first + 1)
    slot_h, slot_p, letters = hp_letters((0.02, 0.03), 1.0)
    label.marks([[s] for s in letters], right, down, field, first + 3, size)


def ul_sign(label, right, down, radius, ink):
    label.marks([ring_sign(radius, radius * 0.1)], right, down, ink)
    label.text("U", right - 0.55 * radius, down + 0.12 * radius, 0.8 * radius, ink, font="helvetica-bold")
    label.text("L", right + 0.08 * radius, down + 0.55 * radius, 0.8 * radius, ink, font="helvetica-bold")
    label.text("c", right - 1.45 * radius, down + 0.75 * radius, 0.55 * radius, ink)
    label.text("us", right + 1.1 * radius, down + 0.75 * radius, 0.55 * radius, ink)


def stripes(right, down, wide, high):
    """Even bars that look like a bar code but carry no number."""
    glyphs, x = [], 0.0
    for thick in [0.12, 0.24, 0.12, 0.36, 0.24, 0.12] * 60:
        if x + thick > wide:
            break
        glyphs.append([ol.rect(right + x, down, thick, high)])
        x += thick + 0.22
    return glyphs


WARNINGS = (
    ("CAUTION", 12.1, "Do not apply external power", ("without battery installed.",)),
    ("PRECAUCIÓN", 17.1, "No conectar alimentación", ("externa sin la batería.",)),
    ("CUIDADO", 12.5, "Não conectar alimentação", ("externa sem instalar a bateria.",)),
    ("ACHTUNG", 13.2, "Schließen Sie das Gerät nicht",
     ("an eine externe Stromversorgung an, ohne", "zuvor den Akku eingesetzt zu haben.")),
    ("ATTENTION", 15.1, "Ne connectez pas l’appareil", ("au secteur si la batterie n’est pas installée.",)),
    ("ATTENZIONE", 16.5, "Non collegare l’alimentazione", ("esterna se non è installata la batteria.",)))


def door_label(kit):
    """Label inside the door: the warning in six languages."""
    x, y, wide, high = 11.7, 44.6, 53.6, 64.6
    sheet = kit.prism("sheet", ol.rect(x, y, wide, high, 0.9, 4), "z", 1.40, 1.52, "hx-label-pale")
    label = Label(kit, "front", (x, y), 1.52)
    label.marks([[ol.rect(21.5, 1.7, 14.2, 4.7)]])
    triangle = np.array([(27.3, 10.1), (30.0, 15.0), (24.6, 15.0)])
    middle = triangle.mean(0)
    label.marks([[triangle, middle + (triangle - middle) * 0.84]])
    down = 19.3
    for word, wide_word, rest, others in WARNINGS:
        label.text(word, 3.4, down, 1.72, font=GEOMETRIC, weight=0.075, width=wide_word)
        label.text(rest, 3.4 + wide_word + 2.0, down, 1.72, font=GEOMETRIC, weight=0.012)
        for line in others:
            down += 2.9
            label.text(line, 3.4, down, 1.72, font=GEOMETRIC, weight=0.012)
        down += 3.95
    label.text("000000-000", 52.2, 62.9, 1.45, font=GEOMETRIC, align="right")
    return [sheet, *label.things]


def battery_label(kit):
    """Label of the battery; its lines run from the top end down.  All type and part numbers
    are zeros."""
    sheet = kit.prism("sheet", ol.rect(17.6, 48.3, 45.7, 57.2, 0.8, 4), "z", 1.88, 2.2, "hx-label-pale")
    label = Label(kit, "back", (14.0, 45.6), 1.88, turn=-90)
    logo(label, 53.2, 6.6, 6.8, 4.7, "hx-label-blue", "hx-label-pale")
    label.text("Insert This Side Up", 30.3, 6.5, 1.15, "hx-label-red", font="helvetica-bold", width=13.9)
    for right, ink, plus in ((21.0, "hx-label-black", False), (9.6, "hx-label-red", True)):
        label.marks([[ol.circle(0, 0, 1.35, 30)]], right, 5.9, ink)
        label.marks([[ol.rect(-0.8, -0.17, 1.6, 0.34)]] + ([[ol.rect(-0.17, -0.8, 0.34, 0.6)],
                                                            [ol.rect(-0.17, 0.2, 0.34, 0.6)]] if plus else []),
                    right, 5.9, "hx-label-pale", 2)
    for line, right, down, size in (
            ("Rechargeable Lithium-Ion Battery", 5.1, 10.1, 1.2), ("Agency Series: 00000-0000-00", 5.1, 12.0, 1.2),
            ("HP part no. 000000-000", 5.1, 13.9, 1.2), ("Rating: 3.7V, 0000mAh", 5.1, 15.8, 1.2),
            ("Use with hp 00000-0000-xx", 35.0, 13.9, 1.2), ("and 00000-0000-xx", 38.7, 15.8, 1.2),
            ("Read instructions in operating guide before using the battery.", 5.1, 19.9, 1.2),
            ("WARNING: To reduce risk of fire or burns, do not disassemble,", 11.4, 23.7, 1.02),
            ("crush, puncture, short external contacts, or dispose of in fire or", 11.4, 25.4, 1.02),
            ("water. Replace only with HP spare.", 11.4, 27.1, 1.02),
            ("LISTED", 51.0, 33.2, 0.85), ("I.T.E. ACCESSORY", 48.4, 34.5, 0.85), ("E000000", 51.0, 35.9, 0.95),
            ("Li-ion", 36.6, 43.2, 1.25)):
        label.text(line, right, down, size, weight=0.012)
    label.marks(warning_sign(5.0), 7.6, 25.1)
    for k, line in enumerate(("注意：为减少着火或燃烧的危险，切勿任意拆解、挤压、",
                              "刺穿、短路电池或投入水、火中。更换电池时，必须使",
                              "用 HP 指定的专用电池。")):
        label.text(line, 5.1, 30.4 + 1.95 * k, 1.12, font=CHINESE)
    label.text("CHINA (中国)", 22.2, 47.4, 1.75, font=CHINESE, weight=0.05)
    label.text("Product of (出品)", 5.1, 47.6, 0.95, font=CHINESE)
    label.text("废电池请回收", 47.4, 46.4, 1.15, font=CHINESE)
    ul_sign(label, 53.4, 28.8, 2.5, "hx-label-black")
    label.marks(ce_sign(6.4), 9.0, 40.6)
    label.marks(bin_sign(False), 27.7, 40.4, scale=1.15)
    label.marks(recycling_sign(7.4), 39.0, 37.6)
    label.marks(return_sign(5.8), 53.0, 40.6)
    return [sheet, *label.things]


def type_label(kit):
    """Type label on the floor of the battery bay, zeros for all numbers of the unit."""
    x, y, wide, high = 62.5, 48.0, 41.7, 56.4
    sheet = kit.prism("note", ol.rect(x - wide, y, wide, high, 0.5, 4), "z", 7.28, 7.5, "hx-type")
    label = Label(kit, "back", (x, y), 7.28)
    ink = "hx-label-pale"
    logo(label, 5.2, 4.2, 7.4, 5.0, ink, "hx-type")
    label.text("i n v e n t", 5.2, 8.0, 0.7, ink, align="centre")
    label.text("®  Hewlett-Packard Company", 9.8, 3.1, 1.0, ink)
    for k, line in enumerate(("Regulatory Model Number: 00000-0000-00", "COMPLIES WITH CANADIAN ICES-003 CLASS B",
                              "IC: 0000-000000  FCC ID: 0000000-0000-00", "INPUT 5V DC  2A", "Product of Korea")):
        label.text(line, 1.6, 10.0 + 1.55 * k, 0.88, ink)
    label.marks(fcc_sign(4.8), 5.2, 21.0, ink)
    label.marks([ring_sign(2.4, 0.42), bow(1.25, 45, 315, 0.42)], 14.2, 21.0, ink)
    label.marks(alert_sign(2.5), 22.4, 21.0, ink)
    ul_sign(label, 32.2, 21.0, 2.3, ink)
    label.text("LISTED", 32.2, 25.0, 0.8, ink, align="centre")
    label.text("I.T.E. 0000", 32.2, 18.0, 0.8, ink, align="centre")
    label.marks(ce_sign(4.8), 3.4, 30.0, ink)
    label.marks(alert_sign(2.5), 14.2, 30.0, ink)
    label.marks([[ol.circle(0, 0, 2.4, 40)]], 21.4, 30.0, ink)
    label.marks([ol.stroke([(-1.2, -0.3), (-0.2, 1.0), (1.3, -1.2)], 0.6)], 21.4, 30.0, "hx-type", 2)
    label.marks([[ol.pill(0, 0, 3.4, 4.9)]], 28.2, 30.0, ink)
    label.marks([ol.stroke([(-0.85, -0.85), (0.85, 0.85), (0.0, 1.7), (0.0, -1.7), (0.85, -0.85),
                            (-0.85, 0.85)], 0.3)], 28.2, 30.0, "hx-type", 2)
    label.marks([[ol.rect(1.0, 35.4, 10.6, 5.2), ol.rect(1.15, 35.55, 10.3, 4.9)],
                 ol.stroke([(2.0, 38), (4.2, 36.6), (6.4, 38), (4.2, 39.4), (2.0, 38)], 0.18)], ink=ink)
    label.text("TA-0000/000", 6.6, 37.6, 0.55, ink)
    label.text("APPROVED", 6.6, 39.2, 0.6, ink)
    label.text("Z000", 13.7, 40.2, 2.0, ink)
    label.marks([[ol.rect(0.9, 41.8, 39.4, 12.4, 0.3, 3)]], ink=ink)
    label.marks(stripes(3.8, 44.9, 26.0, 2.5) + stripes(3.8, 49.7, 26.0, 2.3), layer=2)
    for line, right, down in (("s/n:  00000000", 2.4, 44.4), ("p/n:  000000#000", 2.4, 49.2),
                              ("assy: 000000-000", 2.4, 53.6), ("spa: 000000-000", 20.0, 53.6),
                              ("model#:", 32.6, 46.0), ("hx2790", 32.6, 48.0)):
        label.text(line, right, down, 1.0, layer=2, font="helvetica-bold")
    label.text("000000-000", 1.0, 55.8, 0.9, ink)
    return [sheet, *label.things]


def licence_label(kit):
    """Licence sticker on the back: fine grey lines, broken like words, no readable text."""
    label = ol.resample(ol.rect(26.2, 32.2, 23.2, 9.0, 1.4, 6), 150)
    sheet = slab(kit, "label", label, lambda p: back(p) - 0.07, 0.6, "hx-label", r=0.03, side="back",
                 steps=2, step=2.0)
    glyphs = []
    for down, thick, words in ((1.8, 0.38, (5.4, 5.0, 2.2)), (3.3, 0.38, (2.6, 6.3, 3.8, 3.4)),
                               (5.0, 0.38, (3.4, 2.1, 2.1, 2.1)), (7.2, 0.62, (2.4, 5.6))):
        right = 1.9
        for word in words:
            glyphs.append([spread(ol.rect(49.4 - right - word, 32.2 + down - thick / 2, word, thick, 0.1, 2),
                                  1.0)])
            right += word + 0.75
    text = kit.drape(kit.ink("text", glyphs, "back", 0, "hx-label-ink"), sheet, "back", 0.012)
    return [sheet, text]


# ------------------------------------------------------------------------ back


SEAM_Y = 41.9


def back_shapes():
    """Outlines of the fixed plate (with the notch for the card) and of the door."""
    whole = ol.positive(back_outline())
    top = whole[whole[:, 1] < SEAM_Y - 0.1]
    top = top[np.argsort(np.arctan2(top[:, 1] - SEAM_Y,
                                    top[:, 0] - 38.4))]       # left to right over the top
    turn = np.linspace(0, math.pi, 34)
    notch = np.stack([40.35 - 10.65 * np.cos(turn), 1.9 + 2.85 * np.sin(turn) ** 0.9], axis=1)
    keep = (top[:, 0] < 29.4) | (top[:, 0] > 51.3)
    left, right = top[keep & (top[:, 0] < 40)], top[keep & (top[:, 0] > 40)]
    upper = np.vstack([left, notch[1:-1], right,
                       [(np.interp(SEAM_Y - 0.1, *edge_x(whole, True)), SEAM_Y - 0.11),
                        (np.interp(SEAM_Y - 0.1, *edge_x(whole, False)), SEAM_Y - 0.11)]])
    door = whole[whole[:, 1] > SEAM_Y + 0.15]
    door = door[np.argsort(-np.arctan2(door[:, 1] - SEAM_Y, door[:, 0] - 38.4))]  # left to right below
    door = np.vstack([[(np.interp(SEAM_Y + 0.13, *edge_x(whole, False)), SEAM_Y + 0.13)], door,
                      [(np.interp(SEAM_Y + 0.13, *edge_x(whole, True)), SEAM_Y + 0.13)]])
    return upper, door


def edge_x(whole, right):
    part = whole[(whole[:, 0] > 38.4) == right]
    part = part[np.argsort(part[:, 1])]
    return part[:, 1], part[:, 0]


LATCH_RIDGE = 114.75
LATCH = [(29.75, 111.75), (44.75, 111.75), (47.35, 116.6), (47.35, 118.3), (27.85, 118.3), (27.85, 116.6)]


def back_side(kit, body):
    """Fixed plate, battery door, battery, latch and what is printed there."""
    upper, door = back_shapes()
    plate = slab(kit, "back", corners(upper, 0.3), back, 1.65, "hx-back", r=0.18, side="back", step=2.0)
    things = [plate]
    signs = [[spread(np.asarray(s, float) + [63.3, 35.0], 0.6) for s in g] for g in bin_sign()]
    things.append(kit.drape(kit.ink("bin", signs, "back", 0, "hx-print-back"), plate, "back", 0.012))
    things += licence_label(kit)
    front_of_plate, things = things, []
    # bay below the door
    kit.pocket(body, ol.rect(6.9, 43.6, 62.9, 65.4, [2, 2, 9, 9], 6), "back", 2.6, "hx-bay")
    kit.pocket(body, ol.rect(13.2, 45.0, 53.0, 63.2, 1.2, 4), "back", 7.4, "hx-bay", round_floor=0.3)
    kit.pocket(body, ol.rect(10.2, 53.4, 3.2, 25.2, 0.3, 3), "back", 5.4, "hx-inside")
    for k in range(8):
        things.append(kit.prism("contact", ol.rect(10.7, 54.3 + 3.1 * k, 2.9, 1.0, 0.3, 3), "z", 3.6, 5.5,
                                "gold",
                                round_low=0.25))
    for spot in ((9.3, 46.6), (10.0, 87.0)):
        things.append(kit.screw("screw", spot, "back", 2.6, 1.15, 0.0, body))
    things += type_label(kit)
    for x in (27.9, 52.6):                                    # holes for the catches of the door
        kit.pocket(body, ol.rect(x - 1.4, 110.6, 2.8, 2.6, 0.2, 2), "back", 4.4, "hx-inside")
    pack = kit.prism("battery", ol.rect(14.0, 45.6, 51.4, 62.0, 1.0, 5), "z", 1.95, 7.2, "hx-pack",
                     round_low=0.5,
                     round_high=0.4)
    for k in range(8):                                        # its contacts, opposite those of the bay
        kit.pocket(pack, ol.rect(13.0, 54.2 + 3.1 * k, 2.9, 1.3, 0.1, 2), "back", 2.9, "gold")
    kit.part("battery", [pack, *battery_label(kit)], detail=1.0)
    tuck(kit, "battery", (None, "hx-pack"), ("front", "hx-label-pale"), detail=0.5)
    # door with its hooks
    latch = ol.polygon(LATCH, [1.0, 1.0, 0.5, 0.5, 0.5, 0.5], 5)
    lid = slab(kit, "door", corners(door, 0.3), back, 1.45, "hx-back", r=0.18, side="back", step=2.0)
    kit.cut(lid, kit.prism("notch", ol.offset(latch, 0.16), "z", -3, 6, "hx-back"))
    hooks = [kit.prism("hook", ol.rect(x, 40.4, 4.0, 2.4, 0.4, 3), "z", 1.68, 2.4, "hx-back", round_low=0.1,
                       round_high=0.1) for x in (12.0, 36.4, 60.8)]
    links = [kit.prism("link", ol.rect(x, 42.4, 4.0, 2.4, 0.2, 2), "z", 1.3, 2.38,
                       "hx-back") for x in (12.0, 36.4, 60.8)]
    ribs = [kit.prism("rib", ol.rect(x, 46.0, 1.1, 52.0, 0.3, 3), "z", 1.35, 2.35, "hx-back", round_high=0.2)
            for x in (8.4, 67.4)]
    catches = [kit.prism("catch", ol.rect(x - 1.1, 110.9, 2.2, 1.9, 0.45, 3), "z", 1.35, 3.4, "hx-back",
                         round_high=0.4) for x in (27.9, 52.6)]
    kit.part("battery-door", [lid, *hooks, *links, *ribs, *catches, *door_label(kit)], detail=1.0,
             pivot=(38.4, SEAM_Y, 0.9))
    tuck(kit, "battery-door", ("back", "hx-label-pale"))
    for x in (11.8, 36.2, 60.6):                              # pockets for the hooks
        kit.cut(body, kit.prism("hole", ol.rect(x, 40.2, 4.4, 5, 0.2, 2), "z", 1.60, 2.55, "hx-inside"))
    # latch
    kit.cut(body, kit.prism("notch", ol.offset(latch, 0.14), "z", -3, 3.4, "hx-inside"))
    def ridge(p):
        """Flat plate with a lens-shaped finger dish that ends at a ridge; below it the
        face bends round the end of the device."""
        x, y = np.asarray(p, float).T
        hollow = np.clip(1 - ((x - 37.5) / 6.9) ** 2 - ((LATCH_RIDGE - y) / 2.5) ** 2, 0, 1) ** 1.4
        hollow = hollow * smooth((LATCH_RIDGE + 0.12 - y) / 0.30)
        end = bend(y - LATCH_RIDGE - 0.55, 0.3)
        lift = 0.18 * np.exp(-((y - LATCH_RIDGE - 0.25) / 0.45) ** 2)
        return 0.03 + 0.85 * hollow - lift + 0.42 * end + 0.10 * end ** 2
    edge = [np.stack([np.linspace(28.2, 47.0, 70), np.full(70, LATCH_RIDGE + d)], axis=1)
            for d in (-0.2, -0.05, 0.12, 0.4)]
    key = slab(kit, "latch", ol.resample(latch, 170), ridge, 3.1, "hx-latch", r=0.2, side="back", step=0.24,
               chains=edge)
    kit.part("battery-latch", key)
    # clips: the latch goes down first, then the door swings up and lifts off
    times = [round(0.05 * k, 3) for k in range(33)]

    def swing(first, length, degrees):
        """The door turns up, then its hooks leave the seam."""
        return [(t, {"turn": ("x", degrees * float(smooth((t - first) / length))),
                     "slide": tuple(v * float(smooth((t - first - 0.5 * length) / (0.5 * length)))
                                    for v in (0, -3.0, -5.0))}) for t in times]

    kit.clip("battery-door-open", {
        "battery-latch": ease([(0, (0, 0, 0)), (0.25, (0, 1.5, 0)), (1.6, (0, 1.5, 0))]),
        "battery-door": swing(0.25, 1.2, 112)})
    # everything out: door and battery end up on the table on both sides of the device, with
    # their labels up
    laid = [round(0.06 * k, 3) for k in range(41)]

    def path(stops, t):
        """Soft movement through places at given times."""
        for (t0, a), (t1, b) in zip(stops, stops[1:]):
            if t <= t1:
                return tuple(np.array(a) + (np.array(b) - a) * float(smooth((t - t0) / (t1 - t0))))
        return tuple(stops[-1][1])

    door = [(t, {"turn": ("x", 60 * float(smooth(t / 0.6)) if t > 0 else 0.0),
                 "slide": path([(0, (0, 0, 0)), (0.3, (0, 0, 0)), (0.66, (0, -2.0, -26.0))], t)})
            for t in laid if t <= 0.66]
    door += [(1.08, {"turn": ("y", 180.0), "slide": (-78.0, -1.0, -20.0)}),
             (1.32, {"turn": ("y", 180.0), "slide": (-78.0, 0.0, 14.4)}),
             (2.4, {"turn": ("y", 180.0), "slide": (-78.0, 0.0, 14.4)})]
    kit.clip("battery-out", {
        "battery-latch": ease([(0, (0, 0, 0)), (0.2, (0, 1.5, 0)), (2.4, (0, 1.5, 0))]),
        "battery-door": door,
        "battery": [(t, {"slide": path([(0, (0, 0, 0)), (1.2, (0, 0, 0)), (1.56, (0, 0, -14.0)),
                                        (2.04, (72.0, 0, -14.0)), (2.4, (72.0, 0, 9.05))], t)})
                    for t in laid]})
    return front_of_plate, things


def ease(stops):
    """Keys of a slide that starts and stops softly between the given places."""
    keys = []
    for (t0, a), (t1, b) in zip(stops, stops[1:]):
        for t in np.linspace(0, 1, 7)[(1 if keys else 0):]:
            now = np.array(a) + (np.array(b) - a) * float(smooth(t))
            keys.append((round(t0 + (t1 - t0) * float(t), 4), {"slide": tuple(float(v) for v in now)}))
    return keys


# ---------------------------------------------------------------------- bottom


def bottom_end(kit, body):
    """Lower end, a partial guess: seam, connector in its frame, reset hole."""
    skin = kit.copy(body, "skin")
    level = surface(kit, skin, "bottom")
    things = []
    line = np.stack([np.linspace(4, 73, 60), np.full(60, 7.6)], axis=1)
    groove = kit.line("seam", line, 0.12, "y", 112, 125, "hx-gap")
    limit = kit.prism("limit", ol.offset(body_outline(), -0.55), "z", 5, 10, "hx-gap")
    kit._boolean(groove, limit, "DIFFERENCE")
    kit.remove(limit)
    x0, _ = SEAMS["bottom"][1]
    kit.cut(groove, kit.prism("side", ol.rect(-5, 100, 5 + x0 - 0.75, 30), "z", 0, 20))
    kit.cut(groove, kit.prism("side", ol.rect(2 * 38.4 - x0 + 0.75, 100, 30, 30), "z", 0, 20))
    kit.cut(body, groove)
    # frame of the connector: a flat pad standing out of the sloping end
    frame = ol.resample(ol.rect(27.0, 2.2, 20.7, 5.28, [0.7, 0.7, 0.2, 0.2], 5), 150)
    pad_ = slab(kit, "frame", frame, 118.95, 114.5, "hx-frame", r=0.3, side="bottom")
    hole = ol.polygon([(28.3, 3.95), (45.7, 3.95), (45.7, 6.9), (45.15, 7.45), (28.85, 7.45),
                       (28.3, 6.9)], 0.35, 5)
    kit.pocket(pad_, hole, "bottom", 113.8, "hx-socket")
    kit.pocket(body, ol.offset(hole, 0.2), "bottom", 112.5, "hx-inside")
    kit.pocket(body, ol.offset(hole, -0.25), "bottom", 112.0, "hx-socket")
    lining = kit.tube("shell", ol.offset(ol.positive(hole), -0.17), 0.30, "y", 112.2, 118.80, "hx-shell")
    things += [pad_, lining]
    # grey insulator behind the shell, with the tongue that carries the contacts
    floor = kit.prism("floor", ol.offset(ol.positive(hole), -0.33), "y", 112.1, 114.6, "hx-socket")
    tongue = kit.prism("tongue", ol.rect(30.4, 5.3, 13.2, 0.8, 0.12, 2), "y", 112.3, 117.4, "hx-socket",
                       round_high=0.1)
    pins = [kit.prism("pin", ol.rect(30.85 + 0.6 * k, 5.19, 0.3, 0.14), "y", 113, 117.1,
                      "gold") for k in range(21)]
    things += [floor, tongue, *pins]
    # two hooks for the latches of the plug, in the corners towards the front, and two keys
    for x, way in ((28.75, 1), (45.25, -1)):
        hook = [(x, 7.0), (x, 5.7), (x + way * 0.32, 5.7), (x + way * 0.32, 6.62), (x + way * 1.35, 6.62),
                (x + way * 1.35, 7.0)]
        things.append(kit.prism("hook", ol.polygon(hook, 0.08, 3), "y", 114, 118.55, "hx-shell",
                                round_high=0.06))
    for x in (36.2, 38.9):
        things.append(kit.prism("key", ol.rect(x, 6.62, 0.7, 0.5, 0.08, 2), "y", 114, 118.4, "hx-shell",
                                round_high=0.06))
    recess(kit, body, ol.circle(14.1, 9.5, 0.95, 36), level, 114.5, "hx-bumper", side="bottom", flare=0.15,
           bottom="hx-inside")
    kit.remove(skin)
    return things


# ----------------------------------------------------------------------- build


def cover(kit):
    """Flip cover: clear sheet that leaves the upper strip of the face free, with two arms
    that reach back to the holes in the flanks.  Hidden at rest."""
    y = np.array([14.0, 14.9, 17, 20, 26, 32, 38, 60, 80, 100, 108, 112, 115, 117, 118.4])
    half = np.array([36.8, 38.8, 39.5, 39.5, 39.0, 38.2, 37.8, 37.8, 37.4, 36.4, 35.4, 33.6, 30.2, 25.0,
                     12.0])
    side = np.stack([38.3 + half, y], axis=1)
    rim = np.vstack([[(38.3, 13.4), (60, 13.6)], side, [(38.3, 118.8)]])
    left = np.stack([76.6 - rim[:, 0], rim[:, 1]], axis=1)[1:-1][::-1]
    shape = ol.resample(ol.spline(np.vstack([rim, left]), count=6), 420)
    bulge = lambda p: 18.75 - 0.5 * ((p[:, 0] - 38.3) / 38) ** 2
    sheet = slab(kit, "cover", shape, bulge, lambda p: bulge(p) - 1.25, "hx-cover", r=0.7, r_base=0.35,
                 step=2.5, edge="hx-cover-edge")
    arm = ol.polygon([(3.9, 7.0), (4.6, 4.9), (7.6, 4.3), (10.4, 6.0), (16.0, 11.8), (25.5, 17.0),
                      (25.5, 18.15),
                      (14.6, 18.15), (10.5, 14.5), (4.4, 10.0)],
                      [2.0, 1.6, 1.6, 2.0, 7.0, 0.3, 0.3, 2.5, 6.0, 2.4], 6)
    widths = np.array(HALF_WIDTH[:-1])

    def hug(points):
        """The arms follow the flanks with 0.35 mm of air."""
        reach = 38.3 - np.interp(np.maximum(points[:, 1], 6.0), widths[:, 0], widths[:, 1]) - 0.35
        points[:, 0] += np.where(points[:, 0] < 38, 1, -1) * reach
        return points

    for low, high, pin in ((-1.2, 0.0, (1.0, 3.2)), (76.6, 77.8, (73.4, 75.6))):
        piece = kit.prism("arm", arm, "x", low, high, "hx-cover-arm", round_low=0.15, round_high=0.15,
                          grid=2.0)
        kit.warp(piece, hug)
        kit.union(piece, kit.prism("pin", ol.pill(7.0, 7.8, 1.3, 2.2), "x", *pin, "hx-cover-arm"))
        kit.union(sheet, piece)
    kit.part("cover", sheet, pivot=(38.3, 7.0, 7.8), scale=0.0)
    kit.clip("cover-open", {"cover": [(t, {"scale": 1.0, "turn": ("x", -180 * float(smooth(t / 1.2)))})
                                      for t in np.round(np.linspace(0, 1.2, 25), 3).tolist()]})


def tuck(kit, name, *rules, detail=0.25):
    """Give faces of a part that nobody sees less room in the texture, so that the visible
    ones get more: they move to a node of their own, `name`-hidden.  A rule is (side, material):
    the faces that look to the "front", the "back", "both" or None (any way), of this material
    or None (every one)."""
    whole = kit.parts[name]["object"]
    mesh = whole.data
    corner = np.empty(len(mesh.loops) * 3, np.float32)
    mesh.corner_normals.foreach_get("vector", corner)
    corner = corner.reshape(-1, 3)
    slots = [m.name for m in mesh.materials]
    looks = {"front": lambda y: y < -0.95, "back": lambda y: y > 0.95, "both": lambda y: abs(y) > 0.95,
             None: lambda y: True}
    hidden = np.array([any(looks[side](face.normal.y) and material in (None, slots[face.material_index])
                           for side, material in rules) for face in mesh.polygons])
    results = []
    for title, chosen in ((name, ~hidden), (name + "-hidden", hidden)):
        faces = [face for face, take in zip(mesh.polygons, chosen) if take]
        used = sorted({v for face in faces for v in face.vertices})
        place = {v: k for k, v in enumerate(used)}
        mine = sorted({face.material_index for face in faces})
        part = bpy.data.meshes.new(title)
        part.from_pydata([tuple(mesh.vertices[v].co) for v in used], [],
                         [tuple(place[v] for v in face.vertices) for face in faces])
        for slot in mine:
            part.materials.append(mesh.materials[slot])
        part.polygons.foreach_set("material_index", [mine.index(face.material_index) for face in faces])
        part.polygons.foreach_set("use_smooth", [True] * len(faces))
        part.normals_split_custom_set([tuple(corner[k]) for face in faces for k in face.loop_indices])
        results.append(part)
    whole.data = results[0]
    bpy.data.meshes.remove(mesh)
    results[0].name = name
    other = bpy.data.objects.new(name + "-hidden", results[1])
    bpy.context.scene.collection.objects.link(other)
    other["detail"] = detail
    kit.parts[name + "-hidden"] = {**kit.parts[name], "object": other, "parent": name}


def build(kit):
    LIGHTS.clear()
    for name, (standard, changes) in MATERIALS.items():
        kit.material(name, like=standard, **changes)
    body, fillers = regions(kit, shell(kit))
    front_things = face(kit)
    lights(kit, body, front_things[0])
    things = [body, *fillers, *top_end(kit, body), *bottom_end(kit, body), *flanks(kit, body)]
    back_things, bay_things = back_side(kit, body)
    kit.part("body", things + bay_things, detail=1.1)
    tuck(kit, "body", ("both", "hx-inside"), ("front", "hx-type"), ("front", "hx-label-pale"))
    kit.part("face", front_things, parent="body", detail=1.6)          # its speckle needs the pixels
    tuck(kit, "face", ("back", None))
    kit.part("back", back_things, parent="body", detail=1.1)
    tuck(kit, "back", ("front", None))
    for name, off, lit in LIGHTS:
        kit.part(name, off, detail=1.6)
        kit.part(name + "-lit", lit, scale=0.0)
        kit.clip(name + "-blink",
                 {name + "-lit": [(0, {"scale": 1}), (0.5, {"scale": 0}), (1.0, {"scale": 0})]},
                 step=True)
    keys(kit)
    pad(kit)
    power(kit)
    x0, y0, x1, y1 = WINDOW
    kit.display(38.72 - 26.65, 15.3, 53.3, 71.07, 13.9, off="#141718")
    kit.part("window", kit.prism("window", ol.rect(x0 + 0.05, y0 + 0.05, x1 - x0 - 0.1, y1 - y0 - 0.1, 0.2),
                                 "z", 14.75, 15.2, "film"))
    cover(kit)
