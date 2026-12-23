"""HP iPAQ h2210 (h2200 series)."""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math

import numpy as np

import outline as ol

NAME = "ipaq-h2200"
SIZE = (76.4, 115.4, 15.4)              # published
OUTPUT = "h2200/ipaq-h2200.glb"
REQUIRED = (
    "body", "screen", "window", "led-bluetooth", "led-bluetooth-lit", "led-power", "led-power-lit",
    "button-power", "button-calendar", "button-contacts", "button-mail", "button-itask", "joystick",
    "stylus", "slot-cover", "battery-door", "battery-latch", "battery", "stick-housing")
VIEWS = {                                # pictures besides the eight standard ones
    "front-corner": {"from": (-30, 32), "at": (27, 11, 12), "width": 62},
    "buttons": {"from": (-14, 24), "at": (38.3, 101, 14), "width": 58},
    "top-end": {"from": (16, 58), "at": (40, 5, 9), "width": 80},
    "back-top": {"from": (168, 24), "at": (45, 11, 2), "width": 60},
    "connector": {"from": (188, -48), "at": (38, 110, 4), "width": 56},
    "open-back": {"table": (24, 44), "face": "down", "clips": {"battery-door-open": 1, "battery-out": 1}},
    "battery": {"from": (176, 16), "at": (40, 72, 0), "width": 70, "clips": {"battery-door-open": 1}},
    "stylus-out": {"table": (28, 48), "clips": {"stylus-out": 1, "slot-cover-out": 1}},
}

# Outline of the body at its widest level (z about 7.7): y, half width.  Traced from a
# front and a back photo; the drawing in ../h2200 is up to 2 mm wider at the bottom.
HALF_WIDTH = [
    (-1, 37.3), (3.6, 37.45), (6, 37.6), (10, 37.8), (15, 38), (20, 38.15), (30, 38.2), (40, 38.1),
    (50, 37.8), (60, 37.35), (70, 36.65), (80, 35.95), (90, 35.62), (95, 35.6), (99, 35.6),
    (103, 35.6), (120, 35.6)]
CX, MID = 38.2, 7.7                     # middle line, parting line of the shells
FRONT, SIDE, LOW, POWER = 7.5, 7.4, 5.2, 2.5    # front above MID, roundings, their exponent
GRIP = (3.25, 6.75, 7.55)               # rubber arch: how far it stands out, half its depth, shell
STICK = (38.35, 103.9)

# ---------------------------------------------------------------- shape of the body


def half_width(y):
    """Smooth half width of the body, without the round corners of the ends."""
    a, b = np.array(HALF_WIDTH, float).T
    # cubic Hermite through the table
    slope = np.gradient(b, a)
    y = np.clip(np.asarray(y, float), a[0], a[-1])
    k = np.clip(np.searchsorted(a, y, side="right") - 1, 0, len(a) - 2)
    h = a[k + 1] - a[k]
    t = (y - a[k]) / h
    return ((2 * t**3 - 3 * t**2 + 1) * b[k] + (t**3 - 2 * t**2 + t) * h * slope[k]
            + (3 * t**2 - 2 * t**3) * b[k + 1] + (t**3 - t**2) * h * slope[k + 1])


def top_arch(x):
    """y of the upper end at its most forward level, half way between front and back."""
    a = np.abs(np.asarray(x, float) - CX)
    return 0.20 + 2.02e-3 * a**2


def end_line(x):
    """y of the upper end with its round corners."""
    off = 37.4 - np.abs(x - CX)
    return top_arch(x) + 0.8 * (1 - np.sqrt(np.clip(1 - np.clip(1 - off / 1.1, 0, 1)**2, 0, 1)))


def low_arch(x):
    """y of the lower end, without its round corners."""
    a = np.abs(np.asarray(x, float) - CX)
    return 115.0 - 1.503e-3 * a**2 - 2.965e-6 * a**4


def smooth(value, low=0.0, high=1.0):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def side_curve(edge, y):
    """Height of the long side, 0..1, `edge` mm in from the outline.  Where the rubber is,
    one segment of a circle and then a shoulder up to the face; further down a full round."""
    edge = np.maximum(np.asarray(edge, float), 0)
    out, half, full = GRIP
    radius = (half**2 + out**2) / (2 * out)
    arch = np.sqrt(np.clip(radius**2 - (radius - np.minimum(edge, out)) ** 2, 0, None)) / full
    rest, slope = 1 - half / full, (radius - out) / half / full
    reach = 4.0
    shoulder = half / full + rest * (1 - np.clip(1 - (edge - out) / reach, 0, 1) ** (slope * reach / rest))
    grip = np.where(edge < out, arch, shoulder)
    plain = (1 - np.clip(1 - edge / SIDE, 0, 1) ** POWER) ** (1 / POWER)
    return grip + (plain - grip) * smooth(np.asarray(y, float), 62, 76)


def section(x, y):
    """0 at the parting line to 1 on the flat of the faces."""
    q = np.clip(1 - (low_arch(x) - y) / LOW, 0, 1)
    side = side_curve(half_width(y) - np.abs(x - CX), y)
    return np.clip(side**POWER - q**POWER, 0, 1) ** (1 / POWER)


def crease(y):
    """x of the outer and inner edge of the left slope beside the window."""
    y = np.asarray(y, float)
    outer = 7.5 + np.clip((y - 11.7) / 86.3, 0, 1) * 1.1
    inner = np.where(y < 86.2, 9.6, 9.6 + (outer + 0.12 - 9.6) * np.clip((y - 86.2) / 11.8, 0, 1))
    return outer, inner


def frame_top(x):
    """y of the outer edge of the slope above the window."""
    return 11.75 - 0.5 * np.clip(1 - ((x - 37.5) / 30) ** 2, 0, 1)


def ramp(t, soft=0.06):
    """0 below 0, 1 above 1, straight between, with softly rounded corners."""
    def corner(v):
        return np.where(v <= -soft, 0, np.where(v >= soft, v, (v + soft) ** 2 / (4 * soft)))
    return corner(t) - corner(t - 1)


def sunk(x, y):
    """Depth of the field round and below the window."""
    outer, inner = crease(y)
    far = 74.95                         # the frame is symmetrical about x = 37.475
    slope = np.minimum((x - outer) / (inner - outer), (far - x - outer) / (inner - outer))
    above = (y - frame_top(x)) / (12.95 - frame_top(x))
    depth = np.where(y < 86.2, 0.95 - 0.45 * (y - 12.95) / 73.25,
                     0.50 * np.clip((98 - y) / 11.8, 0, 1) ** 1.8)
    return np.maximum(depth, 0) * ramp(np.minimum(slope, above))


def front(x, y):
    """Front face of the shell, with the sunk field round the window."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    crown = 0.14 * ((x - CX) / 31) ** 2 + 0.10 * ((y - 57) / 57) ** 2
    return MID + (FRONT - crown) * section(x, y) - sunk(x, y)


def back(x, y):
    """Back face of the shell."""
    return MID - MID * section(np.asarray(x, float), np.asarray(y, float))


def grip_edge(y):
    """How far the rubber reaches in from the side, seen from the front.  The table is half
    the depth of the rubber as the photos of both long sides show it."""
    a, b = np.array([(-2, 6.75), (41, 6.75), (47, 6.65), (51, 6.45), (55, 6.2), (59, 5.88), (62, 5.57), (65, 5.2),
                     (69, 4.62), (71, 4.28), (73, 3.88), (75, 3.36), (76.9, 2.7), (78.1, 2.0), (78.8, 1.48),
                     (79.4, 0.8), (79.7, 0)]).T
    y = np.atleast_1d(np.asarray(y, float))
    wanted = np.interp(y, a, b) / GRIP[2]
    edges = np.concatenate([[0], np.geomspace(1e-4, 4.5, 300)])
    levels = side_curve(edges[None, :], y[:, None])
    return np.array([np.interp(w, row, edges) for w, row in zip(wanted, levels)])


def shell(kit):
    """The closed body: one net of lines over the front, one over the back."""
    s = 1 - np.cos(np.linspace(0, math.pi / 2, 15))           # side: from the edge to the crease
    bevel = np.array([-0.10, 0, 0.10, 0.3, 0.5, 0.7, 0.9, 1.0, 1.1])
    field = np.linspace(10.4, 64.6, 46)

    def columns(y):
        """x of all lines at the height y."""
        w = half_width(y)
        outer, inner = crease(y)
        wide = inner - outer
        lo, hi = CX - w, CX + w
        one = [lo + (outer - 0.10 * wide - lo) * v for v in s[:-1]] + \
              [outer + wide * v for v in bevel]
        two = [hi - (hi - (74.95 - outer + 0.10 * wide)) * v for v in s[:-1]] + \
              [74.95 - outer - wide * v for v in bevel]
        a, b = one[-1], two[-1]
        inside = a + (b - a) * (field - 9.75) / (65.2 - 9.75)
        return np.array(one + list(inside) + two[::-1])

    # rows: nominal y in the middle, from the end of the upper rounding to the lower one
    edge = np.array([-0.10, 0, 0.10, 0.3, 0.5, 0.7, 0.9, 1.0, 1.1])
    rows = np.concatenate([np.linspace(2.2, 10.2, 9), [10.7], 11.25 + (12.95 - 11.25) * edge,
                           np.linspace(14.5, 85, 40), [86.1, 86.3], np.linspace(87.2, 94.6, 7),
                           np.linspace(95.6, 108.4, 14), [109.1]])
    fixed_top = np.interp(rows, [0, 2.2, 10.2, 12.95, 200], [1, 0.95, 0.15, 0, 0])
    fixed_low = smooth(rows, 98, 109.8)

    def grid(surface, side):
        xs, ys, zs = [], [], []
        for row, a, b in zip(rows, fixed_top, fixed_low):
            x = columns(np.full(1, row)[0])
            arch = np.where(row < 11, edge_of_end(x, side, True)[0] - end_line(CX) - 0.4 + 0.2, 0)
            y = row + arch * a + (low_arch(x) - 115.0) * b
            if 11.0 < row < 13.2:                       # rows follow the edge above the window
                t = (row - 11.25) / 1.70
                y = frame_top(x) + (12.95 - frame_top(x)) * t
            elif row > 10.3 and row < 11.0:
                y = frame_top(x) - 0.55
            x = columns(y.mean()) if row > 95 else x
            xs.append(x), ys.append(y), zs.append(surface(x, y))
        # lower end: from the flat over the rounding to the parting line
        x = xs[-1]
        p = np.clip(1 - (half_width(112.0) - np.abs(x - CX)) / SIDE, 0, 1)
        limit = (1 - p**POWER) ** (1 / POWER)
        limit[[0, -1]] = 0
        for turn in np.linspace(0, math.pi / 2, 17)[1:]:
            y = low_arch(x) - LOW * (1 - limit * math.sin(turn) ** 0.9)
            z = surface(x, y) if turn < 1.57 else np.full(len(x), MID)
            xs.append(x), ys.append(y), zs.append(z)
        # upper end: small rounding
        x = columns(0.0)
        end, r, level = edge_of_end(x, side, True)
        sign = np.sign(surface(CX, 50.0) - MID)
        for turn in np.linspace(math.pi / 2, 0, 8):
            y = end + r * (1 - math.cos(turn))
            z = MID + sign * (level - r + r * math.sin(turn))
            xs.insert(0, x), ys.insert(0, y), zs.insert(0, z)
        xs, ys, zs = (np.array(v) for v in (xs, ys, zs))
        zs[:, 0] = zs[:, -1] = MID
        return np.stack([xs, ys, zs], axis=2)

    face, rear = grid(front, "front"), grid(back, "back")
    # the end itself: from the first row of the front to that of the back
    strips = []
    for t in np.linspace(0, 1, 22)[1:-1]:
        row = face[0] * (1 - t) + rear[0] * t
        row[:, 1] = end_y(row[:, 0], row[:, 2])
        strips.append(row)
    cap = np.stack([face[0], *strips, rear[0]])
    points, faces = [], []

    def add(net, turned, mitre=False):
        base = sum(len(p) for p in points)
        points.append(net.reshape(-1, 3))
        rows_, count_ = net.shape[:2]
        a = base + np.arange((rows_ - 1) * count_).reshape(rows_ - 1, count_)[:, :-1].ravel()
        quad = np.stack([a, a + 1, a + count_ + 1, a + count_], axis=1)
        quad = (quad[:, ::-1] if turned else quad).tolist()
        if mitre:
            # the slopes round the window meet on a diagonal: cut these cells along it
            for k in 8 + np.flatnonzero((rows > 11.0) & (rows < 13.2))[:-1]:
                for j in (*range(14, 22), *range(count_ - 23, count_ - 15)):
                    p, q, r, t = quad[k * (count_ - 1) + j]
                    cut = [[p, q, r], [p, r, t]] if j < 30 else [[p, q, t], [q, r, t]]
                    quad[k * (count_ - 1) + j] = cut[0]
                    quad.append(cut[1])
        faces.extend(quad)
    add(face, False, True)
    add(rear, True)
    add(cap, True)
    points = np.vstack(points)
    _, first, index = np.unique(np.round(points, 5), axis=0, return_index=True, return_inverse=True)
    index, good = index.ravel().tolist(), []
    for quad in ([index[v] for v in quad] for quad in faces):
        clean = [v for k, v in enumerate(quad) if v != quad[k - 1]]
        if len(set(clean)) == len(clean) > 2:
            good.append(clean)
    return kit._object("shell", points[first], good, "silver")


# ---------------------------------------------------------------- tools


def on_shell(points, side):
    """Outline points of a face laid on the surface."""
    points = np.asarray(points, float)
    level = {"front": front, "back": back}[side](points[:, 0], points[:, 1])
    return np.column_stack([points, level])


def over_end(x, side):
    """Line at one x from the upper end, half way down, over the rounding to the face."""
    sign = 1 if side == "front" else -1
    end, radius, level = (float(v[0]) for v in edge_of_end([x], side))
    turn = np.linspace(0, math.pi / 2, 9)
    heights = [MID + sign * (level - radius) * k for k in (0, 0.3, 0.55, 0.8)]
    rows = [(x, float(end_y(np.array([x]), z)[0]), z) for z in heights]
    return np.array(rows + [(x, end + radius * (1 - math.cos(t)),
                             MID + sign * (level - radius + radius * math.sin(t))) for t in turn])


def even(points, step, closed=False):
    """A line in space with a point about every `step` mm."""
    points = np.asarray(points, float)
    if closed:
        points = np.vstack([points, points[:1]])
    way = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    keep = np.concatenate([[True], np.diff(way) > 1e-9])
    way, points = way[keep], points[keep]
    count = max(3, round(way[-1] / step))
    wanted = np.linspace(0, way[-1], count + 1)
    result = np.stack([np.interp(wanted, way, points[:, k]) for k in range(3)], axis=1)
    return result[:-1] if closed else result


def groove(kit, target, line, closed=False, gap=0.14, depth=0.7, lip=0.13, step=0.6, tree=None):
    """Seam between two shells: a narrow gap with rounded lips along a line in space."""
    line = even(line, step, closed)
    tree = tree or kit._tree(target)
    world = kit.world(line)
    normal = np.array([tree.find_nearest(p)[1] for p in world.tolist()])
    shift = (lambda a, k: np.roll(a, k, 0)) if closed else \
        (lambda a, k: a[np.clip(np.arange(len(a)) - k, 0, len(a) - 1)])
    for _ in range(3):
        normal = 0.5 * normal + 0.25 * (shift(normal, 1) + shift(normal, -1))
        normal /= np.linalg.norm(normal, axis=1)[:, None]
    along = shift(world, -1) - shift(world, 1)
    along /= np.linalg.norm(along, axis=1)[:, None]
    across = np.cross(normal, along)
    across /= np.linalg.norm(across, axis=1)[:, None]
    normal = np.cross(along, across)
    half = [(gap / 2, -depth)]
    for turn in np.radians([0, 25, 48, 68]):
        half.append((gap / 2 + lip * (1 - math.cos(turn)), -lip * (1 - math.sin(turn))))
    half.append((half[-1][0] + 0.55, half[-1][1] + 0.22))
    profile = np.array([(-a, b) for a, b in half[::-1]] + half)
    size, count = len(profile), len(line)
    points = (world[:, None] + across[:, None] * profile[None, :, :1]
              + normal[:, None] * profile[None, :, 1:]).reshape(-1, 3)
    faces, inner = [], []
    for i in range(count if closed else count - 1):
        j = (i + 1) % count
        for k in range(size):
            m = (k + 1) % size
            faces.append((i * size + k, i * size + m, j * size + m, j * size + k))
            inner.append(k in (len(half) - 2, len(half) - 1, len(half)))
    if not closed:
        faces += [tuple(range(size))[::-1], tuple(range((count - 1) * size, count * size))]
        inner += [True, True]
    tool = kit._object("groove", kit.device(points), faces, "silver")
    tool.data.materials.append(kit.material("dark"))
    tool.data.polygons.foreach_set("material_index", [int(v) for v in inner])
    return kit.cut(target, tool)


def outline_of(rows, a, half=True):
    """Closed outline from [(b, half width), ...] round the line a, straight between."""
    rows = np.array(rows, float)
    return np.vstack([np.column_stack([a - rows[:, 1], rows[:, 0]]),
                      np.column_stack([a + rows[::-1, 1], rows[::-1, 0]])])


def hp_letters(centre, scale, mirror=1):
    """The slanted letters of the badge, from the drawing of the hx2700 in this repository."""
    strokes = ("M-4.37,-28.6 L1.3,-28.6 L-10.5,10.27 L-15.64,10.27 Z",
               "M-1.49,-4.89 L3.64,-4.89 L-1.21,10.27 L-6.34,10.27 Z",
               "M3.89,-4.89 L9.03,-4.89 L-1.7,28.6 L-6.84,28.6 Z",
               "M13.18,-4.89 L18.32,-4.89 L13.47,10.27 L8.33,10.27 Z",
               "M-6.92,-2.45 Q1.13,-7.83 2.84,-3.91 L-2.33,-0.73 Q-2.48,-3.42 -8.17,1.47 Z",
               "M7.75,-2.45 Q15.8,-7.83 17.52,-3.91 L12.34,-0.73 Q11.21,-3.42 6.5,1.47 Z",
               "M4.15,8.8 Q7.09,11.74 9.76,7.34 L13.45,8.8 Q7.38,15.16 3.06,12.23 Z")
    return [np.asarray(ol.path(d)[0][0]) * [mirror * scale, scale] + centre for d in strokes]


def bar(kit, name, a, b, width, height, corner, axis, low, high, material, edge=0.0, end="low",
        **more):
    """Rectangular piece; one end has an edge of radius `edge`, a little less than `corner`."""
    edge = min(edge, 0.85 * corner)
    return kit.prism(name, ol.rect(a, b, width, height, corner), axis, low, high, material,
                     **{"round_" + end: edge}, **more)


# ---------------------------------------------------------------- parts of the device

SILO = (68.8, 3.9)                                          # stylus: x, z
# x, y, radius of the hole, of the dish and its depth, radius of the cap
BUTTONS = {"calendar": (14.6, 104.15, 2.75, 3.85, 0.62, 2.5),
           "contacts": (21.4, 99.3, 2.75, 3.85, 0.62, 2.5),
           "mail": (55.2, 99.3, 2.75, 3.85, 0.62, 2.5), "itask": (62.0, 104.3, 2.75, 3.85, 0.62, 2.5),
           "power": (59.1, 6.1, 2.42, 3.35, 0.55, 2.18)}
HOUSING = [(92.60, 6.0), (92.87, 6.75), (93.27, 7.35), (93.8, 7.86), (94.7, 8.53), (95.9, 9.25), (98.0, 10.20),
           (100.1, 10.90), (102.2, 11.37), (104.3, 11.72), (106.4, 12.03), (108.5, 12.27), (110.6, 12.45),
           (112.7, 12.55), (116.5, 12.55)]


def dished_button(kit, body, name):
    """Chrome cap with a black ring round it, in a shallow dish of the shell."""
    x, y, hole, dish, depth, cap = BUTTONS[name]
    around = ol.positive(ol.circle(0, 0, 1.0, 72))
    outer = around * (dish + 0.25) + (x, y)
    level = kit.levels(body, outer, "front")
    middle = float(level.mean())
    rings = [(around * (dish + 0.1) + (x, y), level + 5)]
    for t in np.linspace(0.12, 1, 12):
        r = dish + 0.25 - (dish + 0.25 - hole) * t
        drop = depth * (1 - math.cos(math.pi * min(1, t) ** 1.0)) / 2
        rings.append((around * r + (x, y), level * (1 - t) + middle * t - drop))
    rings.append((around * hole + (x, y), np.full(72, 13.0)))
    tool = kit.loft("dish", rings[::-1], "z", "silver")
    tool.data.materials.append(kit.material("black"))
    for face in tool.data.polygons:                         # the wall and the floor of the hole
        if face.index < 72 or len(face.vertices) > 4 and face.index % 2 == 0:
            face.material_index = 1
    kit.cut(body, tool)
    top = middle + 0.30
    ball = [(cap, 13.2), (cap, top - 0.72), (cap - 0.05, top - 0.60), (cap - 0.17, top - 0.50)]
    ball += [((cap - 0.17) * math.cos(t), top - 0.50 + 0.50 * math.sin(t))
             for t in np.linspace(0.12, math.pi / 2, 12)]
    ball[-1] = (0.0, top)
    return kit.revolve(name, ball, "z", (x, y), "chrome", 64), (x, y)


def housing_seam():
    """Line in space just outside the chrome housing: over the face, then round the lower
    end to the parting line."""
    rows = np.array(HOUSING[:-2])
    half = np.vstack([[(0.0, 92.36), (2.5, 92.37), (4.0, 92.39), (5.1, 92.43)], rows[:, ::-1]])
    half = ol.resample(ol.spline(half, closed=False, count=8), 60, closed=False) + (0.06, 0)
    sides = []
    for sign in (1, -1):
        x = STICK[0] + sign * (HOUSING[-1][1] + 0.06)
        end = float(low_arch(x))
        turn = np.linspace(0, math.pi / 2, 14)[1:]
        level = np.cos(turn) ** (2 / POWER)
        level[-1] = 0.012
        y = end - LOW * (1 - (1 - level**POWER) ** (1 / POWER))
        top = float(front(x, 109.0)) - MID
        face = on_shell(np.vstack([half[1:] * (sign, 1) + (STICK[0], 0)]), "front")
        face = face[face[:, 1] < end - LOW - 0.2]
        sides.append(np.vstack([face, np.column_stack([np.full(len(y), x), y, MID + top * level])]))
    return np.vstack([sides[1][::-1], on_shell([(STICK[0], 92.36)], "front"), sides[0]])


def stick_housing(kit):
    """Chrome cover of the stick.  It is level with the shell at its sides, bulges in the
    middle, and folds over the lower end down to the parting line."""
    middle, wide = STICK[0], HOUSING[-1][1]
    half = np.vstack([[(0.0, 92.42), (2.5, 92.43), (4.0, 92.45), (5.1, 92.49)], np.array(HOUSING)[:-1, ::-1]])
    half = ol.spline(half, closed=False, count=8)
    start, turn, last = 104.0, 110.0, 120.4                 # straight, from where it bends, its end
    half = np.vstack([ol.resample(half, 110, closed=False),
                      np.column_stack([np.full(26, wide), np.linspace(113, last, 26)])])
    contour = np.vstack([half[::-1] * (-1, 1), half[1:]]) + (middle, 0)
    side = ol.resample(contour[1:-1], 2600, closed=False)    # without the lower end
    foot_line = np.column_stack([np.linspace(wide, -wide, 64)[1:-1] + middle, np.full(62, last)])
    plate = kit.prism("housing", np.vstack([contour, foot_line]), "z", -1, 1, "chrome", round_high=0.16, steps=4, grid=0.40)

    # the bend, spread evenly along its length: 0..1 -> part of LOW below its start, level
    fine = np.linspace(0, math.pi / 2, 600)

    def bend(share, power):
        away, level = np.sin(fine) ** (2 / power), np.cos(fine) ** (2 / power)
        way = np.concatenate([[0], np.cumsum(np.hypot(np.diff(away) * LOW, np.diff(level) * FRONT))])
        return np.interp(share * way[-1], way, away), np.interp(share * way[-1], way, level)

    def surface(x, b, edge):
        crown = 1 - np.clip(np.abs(x - middle) / wide, 0, 1) ** 2
        end = low_arch(x) + 0.02 + 0.32 * crown
        first = end - LOW
        y = np.where(b < start, b, start + (b - start) * (first - start) / (turn - start))
        rise = np.sin(np.clip((np.minimum(y, 109.4) - 91.6) / 17.0, 0, 1) * math.pi / 2) ** 0.9
        lip = 0.45 * (1 - np.clip(1 - edge / 2.2, 0, 1) ** 2) * (1 - smooth(b, 103, 111))
        level = front(x, np.minimum(y, 109.0)) + 0.05 + 1.15 * crown * rise + lip
        share = np.clip((b - turn) / (last - turn), 0, 1)
        away, part = bend(share, 2.7)
        foot = -0.06                                        # past the parting line, cut off below
        return np.where(b < turn, y, first + LOW * away), MID + (level - MID) * (foot + (1 - foot) * part)

    points = kit.points(plate)
    x, b, height = points.T
    edge = np.array([np.sqrt(((side - p) ** 2).sum(1).min()) for p in points[:, :2]])
    y, z = surface(x, b, edge)
    y1, z1 = surface(x, b - 0.02, edge)
    y2, z2 = surface(x, b + 0.02, edge)
    along = np.stack([y2 - y1, z2 - z1])
    along /= np.maximum(np.linalg.norm(along, axis=0), 1e-9)
    drop = np.where(height > 0, 1 - height, 0)              # the rounded rim lies lower
    top = np.column_stack([x, y + along[1] * drop, z - along[0] * drop])
    under = np.column_stack([x, np.minimum(y, low_arch(x) - 0.15), np.full(len(x), MID - 1.2)])
    kit.move_points(plate, np.where((height > 0)[:, None], top, under))
    kit.cut(plate, kit.prism("t", ol.rect(middle - 20, 80, 40, 50, 0), "z", MID - 9, MID + 0.05, "chrome"))
    return plate


def stick(kit):
    """Chrome knob: one rolled ring round a smooth hollow for the thumb."""
    profile = [(5.0, 13.3), (5.7, 13.5), (5.98, 14.2), (6.02, 15.7)]
    profile += [(5.22 + 0.80 * math.cos(t), 15.98 + 0.90 * math.sin(t))
                for t in np.radians(np.linspace(4, 116, 18))]
    dish, deep = 4.75, 0.95
    ball = (dish**2 + deep**2) / (2 * deep)
    limit = math.asin(dish / ball)
    profile += [(ball * math.sin(t), 16.70 - deep + ball * (1 - math.cos(t))) for t in np.linspace(limit, 0.012, 22)]
    return kit.revolve("stick", profile, "z", STICK, "chrome", 160)


def slot_panel(kit, body):
    """Upper end: glossy panel, card slots, guides."""
    x0, x1 = 15.3, 61.6
    bow = [(x, 13.22 - 0.95 * ((x - 38.45) / 19.6) ** 2) for x in np.linspace(19.2, 57.7, 8)]
    side = [(x0, 3.0), (15.36, 6.0), (15.62, 8.6), (16.2, 10.6), (17.3, 11.75)]
    line = ol.spline([(x0, 0.95), *side, *bow,
                      *[(x0 + x1 - x, z) for x, z in side[::-1]], (x1, 0.95)], closed=False, count=6)
    rim = ol.clean(np.asarray(line))
    kit.opening(body, rim, "top", floor=6.2, lip=0.20, corner=0, material="silver", floor_material="dark")
    # the wide card slot, open to the back behind the textured plate, and the small one
    kit.cut(body, kit.prism("t", ol.rect(15.5, 0.98, 45.9, 4.85), "y", 3.5, 40, "dark"))
    kit.cut(body, kit.prism("t", ol.rect(26.3, 6.0, 25.0, 3.0), "y", 3, 36, "dark"))
    split = 5.95
    inner = ol.positive(ol.offset(ol.positive(rim), -0.08))
    panel = kit.prism("panel", inner, "y", 0, 6.0, "panel", grid=1.2)
    kit.cut(panel, kit.prism("t", ol.rect(5, -3, 70, 3 + split, 0), "y", -5, 20, "panel"))
    kit.warp(panel, lambda p: np.column_stack([
        p[:, 0], p[:, 1] + np.clip(1 - p[:, 1] / 6.0, 0, 1) * (end_y(p[:, 0], p[:, 2]) + 0.32), p[:, 2]]))
    kit.opening(panel, ol.rect(26.6, 6.32, 24.4, 2.45, 0.25), "top", floor=30, lip=0.16, corner=0,
                material="panel")
    extra = [panel]
    for x, inward in ((15.42, 1), (59.88, -1)):             # guides beside the wide card
        post = kit.prism("guide", ol.rect(x, 1.05, 1.6, 4.75, 0.2), "y", 2.9, 32, "guide", round_low=0.15)
        kit.cut(post, kit.prism("t", ol.rect(x + 0.62 * inward, 1.7, 1.6, 3.0), "y", -1, 33, "guide"))
        extra.append(post)
    things = [(18.6, 4.75, 7.4, 1.05, 4.6, "socket")]
    for x, z, wide, high, y, material in things:            # parts of the card socket
        extra.append(kit.prism("socket", ol.rect(x, z, wide, high, 0.15), "y", y, 34, material, round_low=0.12))
    for k in range(9):
        extra.append(kit.prism("pin", ol.rect(28.4 + k * 2.4, 6.55, 1.2, 0.16), "y", 22, 26, "contact"))
    extra.append(bar(kit, "lever", 27.0, 6.5, 1.4, 2.0, 0.2, "y", 4.6, 20, "guide", 0.15))
    return extra


def dummy_card(kit):
    """Plastic card that keeps dust out of the wide slot."""
    card = kit.prism("card", ol.rect(17.15, 0.80, 42.55, 3.45, 0.30), "y", 0, 40, "card", round_low=0.20,
                     grid=1.0)
    kit.warp(card, lambda p: np.column_stack([
        p[:, 0], p[:, 1] + np.clip(1 - p[:, 1] / 9.0, 0, 1) * (end_y(p[:, 0], p[:, 2]) - 0.65), p[:, 2]]))
    kit.opening(card, ol.rect(18.3, 2.48, 40.3, 0.12, 0.05), "top", depth=0.30, lip=0.05, corner=0, steps=3)
    words = [kit.text("words", word, "top", (x, 1.10), 1.04, 0.4, "ink-light", "helvetica", "right", width=wide, weight=0.02)
             for word, x, wide in (("00000000", 33.6, 6.8), ("MADE IN CHINA", 21.0, 11.65))]
    return [card, *(kit.drape(word, card, "top", 0.015) for word in words)]


def jack(kit, body):
    """Raised collar of the headphone jack, and the three slits of the microphone."""
    centre, count = (8.9, 4.2), 72
    y = float(end_y(np.array([centre[0]]), centre[1])[0])
    turn = np.arange(count) * 2 * math.pi / count

    def ring(name, profile, material):
        """Tube with a free profile (radius, y)."""
        points = np.vstack([np.column_stack([centre[0] + r * np.cos(turn), np.full(count, level),
                                             centre[1] + r * np.sin(turn)]) for r, level in profile])
        size = len(profile)
        faces = [(i * count + j, i * count + (j + 1) % count, (i + 1) % size * count + (j + 1) % count,
                  (i + 1) % size * count + j) for i in range(size) for j in range(count)]
        return kit._object(name, points, faces, material)
    # a foot that runs out into the shell, then the rolled edge
    profile = [(3.95, y + 3.0), (3.95, y + 0.40), (3.70, y + 0.05), (3.52, y - 0.22), (3.44, y - 0.55),
               (3.40, y - 0.95)]
    profile += [(3.05 + 0.35 * math.cos(t), y - 1.05 - 0.36 * math.sin(t))
                for t in np.radians(np.linspace(8, 172, 11))]
    profile += [(2.68, y - 0.85), (2.60, y - 0.3), (2.55, y + 0.6), (2.55, y + 3.0)]
    collar = ring("collar", profile, "silver")
    kit.pocket(body, ol.circle(*centre, 2.6, 48), "top", 16, "gap")
    kit.union(body, collar)
    barrel = ring("barrel", [(2.53, y + 0.75), (2.53, 15.8), (1.78, 15.8), (1.78, y + 1.6), (1.90, y + 1.05),
                             (2.15, y + 0.80), (2.35, y + 0.70)], "gap")
    spring = kit.prism("spring", ol.rect(7.4, 5.55, 3.0, 0.3, 0.1), "y", y + 9.5, 15, "contact")
    for shift, length in ((-1.05, 1.75), (0, 3.1), (1.05, 1.75)):      # lens-shaped slits
        low, high = (9.4 + shift, 12.0 - length / 2), (9.4 + shift, 12.0 + length / 2)
        a, b = ol.arc(low, high, 0.21, 16), ol.arc(high, low, 0.21, 16)
        kit.opening(body, ol.clean(np.vstack([a, b[1:-1]])), "top", depth=1.6, lip=0.13, corner=0,
                    material="silver", floor_material="dark", steps=4)
    return [barrel, spring]


def screw(kit, body, centre, rib=None):
    """Screw with a star recess at the bottom of a deep well with a rounded lip; beside it
    a short raised rib."""
    kit.opening(body, ol.circle(*centre, 1.95, 48), "back", floor=0.34, lip=0.18, corner=0)
    kit.cut(body, kit.prism("t", ol.circle(*centre, 1.99, 48), "z", 0.30, 1.9, "dark"))
    head = kit.revolve("screw", [(1.62, 1.95), (1.62, 0.92), (1.57, 0.80), (1.46, 0.70), (1.2, 0.61), (0.8, 0.54), (0.0, 0.48)][::-1],
                       "z", centre, "screw", 48)
    turn = np.arange(36) * 2 * math.pi / 36
    star = np.column_stack([np.cos(turn), np.sin(turn)]) * (0.80 + 0.15 * np.cos(6 * turn))[:, None]
    kit.pocket(head, star + centre, "back", 1.55, "well")
    things = [head]
    if rib:
        ridge = kit.dome("rib", (0, 0), 1.0, "back", 0.4, -0.32, "silver", edge=0.0, count=40, steps=8)
        kit.warp(ridge, lambda p: np.column_stack([rib[0] + p[:, 0] * 0.36, rib[1] + p[:, 1] * 1.25, p[:, 2]]))
        things.append(ridge)
    return things


def door_outline(grow=0.0):
    """Battery door seen from the front: slightly bowed all round."""
    shape = ol.positive(ol.polygon([(18.2, 44.5), (64.4, 44.5), (65.6, 100.6), (17.6, 100.6)], 2.4, 10))
    shape = np.vstack([a + (b - a) * t for a, b in zip(shape, np.roll(shape, -1, 0))
                       for t in (np.linspace(0, 1, 25)[:-1, None] if np.linalg.norm(b - a) > 5
                                 else np.zeros((1, 1)))])
    x, y = shape.T
    end = smooth(np.abs(y - 72.5), 20, 28)
    y = y + np.sign(y - 72.5) * end * 1.2 * (1 - ((x - 41.5) / 23.5) ** 2)
    x = x + np.sign(x - 41.5) * smooth(np.abs(x - 41.5), 20, 23) * 0.35 * (1 - ((y - 72.5) / 29) ** 2)
    shape = np.column_stack([x, y])
    return ol.offset(shape, grow) if grow else shape


def card_plate():
    """Lower edge of the textured plate on the back, over the wide card slot."""
    side = [(15.15, 2.0), (15.15, 7.5), (15.6, 9.6), (16.5, 11.2), (18.0, 12.1), (20.0, 12.55),
            (26, 13.35), (32, 13.85), (38.1, 14.0)]
    side = side + [(76.2 - x, y) for x, y in side[-2::-1]]
    return np.asarray(ol.spline(side, closed=False, count=6))


def back_details(kit, body):
    things = []
    # textured plate over the wide card slot, with the notch to grip the card
    line = card_plate()
    ends = [over_end(x, "back") for x in (15.15, 61.05)]
    line = line[line[:, 1] > ends[0][-1, 1] + 0.3]
    groove(kit, body, np.vstack([ends[0][5:], on_shell(line, "back"), ends[1][:4:-1]]), gap=0.12, depth=0.6, step=0.35)
    notch = [(25.0, -3), (25.6, 0.35), (27.8, 0.98), (29.4, 1.55), (30.9, 2.45), (32.2, 3.6), (33.6, 4.75), (35.6, 5.35),
             (37.6, 5.5)]
    notch = notch + [(75.2 - x, y) for x, y in notch[-2::-1]]
    kit.opening(body, ol.spline(notch[1:-1], closed=False, count=6).tolist() + [notch[-1], notch[0]],
                "back", floor=1.6, lip=0.28, corner=0, material="silver", keep_level=True)
    # HP mark: sunk field with a raised disc
    x, y = 38.1, 9.75
    kit.opening(body, ol.rect(x - 3.4, y - 2.1, 6.8, 4.2, 0.35), "back", depth=0.28, lip=0.07, corner=0.05)
    disc = kit.prism("disc", ol.circle(x, y, 1.86, 72), "z", 0.06, 0.6, "silver", round_low=0.07)
    kit.cut(disc, [kit.prism("t", s, "z", -1, 0.24, "silver")
                   for s in hp_letters((x, y), 1.86 / 24.46, -1)])
    things.append(disc)
    # raised ribs, oblong slots with something dark and shiny inside
    for x, y in ((63.6, 7.3), (12.5, 7.4)):
        rib = kit.dome("rib", (0, 0), 1.0, "back", 0.6, -0.55, "silver", edge=0.0, count=48, steps=10)
        kit.warp(rib, lambda p, x=x, y=y: np.column_stack([x + p[:, 0] * 0.62, y + p[:, 1] * 1.5, p[:, 2]]))
        things.append(rib)
    for x, y in ((63.9, 22.4), (12.3, 22.5)):
        kit.opening(body, ol.pill(x, y, 2.3, 4.7, 12), "back", floor=5.5, lip=0.20, corner=0, material="black")
        hook = bar(kit, "hook", x - 0.25, y - 1.9, 1.2, 3.8, 0.3, "z", 2.2, 5.6, "black-gloss", 0.25)
        things.append(hook)
    # Windows plate: a raised frame, the flag and three words
    frame = ol.rect(29.4, 18.8, 17.3, 7.5, 0.9, 8)
    ring = kit.tube("frame", ol.offset(frame, -0.2), 0.36, "z", -0.25, 0.3, "silver")
    things.append(ring)
    wave = lambda x, y: y + 0.30 * math.sin((x - 41.2) * 1.15)          # noqa: E731
    for k, (a, b) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
        x0, y0 = 45.4 - a * 2.75, 20.2 + b * 2.45
        top = [(x0 - 2.55 * t, y0) for t in np.linspace(0, 1, 9)]
        low = [(x, y0 + 2.25) for x, _ in top[::-1]]
        lean = [(x + (y - 22.5) * 0.22, wave(x, y)) for x, y in top + low]
        things.append(kit.prism(f"pane{k}", lean, "z", -0.25, 0.3, "silver", round_low=0.09))
    for k, word in enumerate(("Microsoft\u00ae", "Windows\u00ae", "Powered")):
        things.append(kit.text("word", word, "back", (38.6, 21.3 + k * 1.9), 1.15, 0.02, "silver", "helvetica",
                               align="left", depth=0.27, weight=0.02))
    things.append(kit.text("tm", "TM", "back", (40.0, 25.2), 0.55, 0.02, "silver", "helvetica", depth=0.14))
    # speaker, reset, screws
    for x, count in ((14.7, 5), (13.1, 4), (11.7, 5), (10.0, 4), (8.3, 5)):
        start = 50.35 if count == 5 else 51.25
        for k in range(count):
            kit.opening(body, ol.circle(x, start + k * 1.86, 0.56, 20), "back", depth=1.9, lip=0.13, corner=0,
                        material="dark", steps=4)
    kit.opening(body, ol.circle(60.4, 105.9, 0.95, 32), "back", depth=2.6, lip=0.16, corner=0, material="black")
    things.append(kit.revolve("reset", [(0.0, 1.7), (0.35, 1.75), (0.45, 1.9), (0.45, 4.5)], "z",
                              (60.4, 105.9), "ivory", 24))
    things += screw(kit, body, (68.8, 101.1), (65.9, 103.5)) + screw(kit, body, (8.1, 101.1), (10.9, 103.5))
    return things


def battery_bay(kit, body):
    """Door with its latch, the bay below it and the battery."""
    shape = door_outline()
    kit.opening(body, ol.offset(shape, 0.06), "back", floor=1.9, lip=0.13, corner=0.25)
    door = kit.prism("door", ol.offset(shape, -0.07), "z", 0.0, 1.05, "silver", round_low=0.14)
    tabs = [kit.prism("tab", ol.rect(16.2, y, 2.6, 5.0, 0.4), "z", 1.1, 1.75, "silver")
            for y in (60.5, 85.0)]
    skirt = kit.tube("skirt", ol.offset(shape, -1.6), 0.9, "z", 1.0, 1.65, "silver")
    for y in (60.5, 85.0):
        kit.cut(body, kit.prism("t", ol.rect(15.9, y - 0.2, 3.5, 5.4, 0.4), "z", 1.05, 1.95, "dark"))
    # latch: a bright slide in a scooped hollow at the edge of the door
    hollow = ol.spline([(65.0, 63.6), (66.9, 64.4), (67.9, 66.6), (68.3, 72.2), (67.9, 77.8), (66.9, 80.0),
                        (65.0, 80.8), (62.2, 80.6), (61.9, 72.2), (62.2, 63.8)], count=8)
    kit.opening(body, hollow, "back", depth=1.25, lip=0.35, corner=0.6)
    kit.cut(door, kit.prism("t", ol.offset(ol.positive(hollow), 0.12), "z", -2, 3, "silver"))
    kit.cut(skirt, kit.prism("t", ol.offset(ol.positive(hollow), 0.4), "z", -2, 3, "silver"))
    slide = ol.polygon([(62.2, 64.3), (65.0, 64.3), (66.45, 68.0), (66.45, 76.4), (65.0, 80.1), (62.2, 80.1)],
                       [0.7, 1.2, 6, 6, 1.2, 0.7], 10)
    latch = kit.prism("latch", slide, "z", -0.25, 1.35, "chrome", round_low=(0.55, 0.45), steps=6, grid=0.8)
    kit.warp(latch, lambda p: p - np.column_stack([np.zeros((len(p), 2)), np.where(
        p[:, 2] < 0.6, 0.35 * (1 - ((p[:, 1] - 72.2) / 8.2) ** 2), 0)]))
    for points in ([(63.2, 69.6), (65.2, 72.2), (63.2, 74.8)], [(63.2, 69.6), (63.2, 74.8)]):
        kit.cut(latch, kit.prism("t", ol.stroke(points, 0.32)[0], "z", -2, -0.36, "chrome"))
    # the bay
    floor = 6.4
    kit.opening(body, ol.rect(21.9, 46.0, 37.1, 52.0, 0.6), "back", floor=floor, lip=0.25, corner=0.2,
                material="black", keep_level=True)
    things = []
    for a, b in ((61.0, 46.9), (19.9, 47.4), (20.0, 85.8), (61.4, 97.6), (44.2, 45.05)):
        things.append(kit.revolve("bay-screw", [(0.0, 1.25), (1.0, 1.3), (1.3, 1.45), (1.35, 2.2)], "z",
                                  (a, b), "steel", 32))
        kit.pocket(things[-1], ol.pill(a, b, 1.5, 0.3, 4), "back", 1.6, "steel")
        kit.pocket(things[-1], ol.pill(a, b, 0.3, 1.5, 4), "back", 1.6, "steel")
    for a, b, w, h in ((59.9, 58.5, 2.2, 3.6), (59.9, 82.5, 2.2, 3.6), (18.8, 60.8, 2.0, 4.0), (18.8, 92.6, 2.0, 4.0)):
        kit.opening(body, ol.rect(a, b, w, h, 0.2), "back", floor=5, lip=0.08, corner=0, material="dark",
                    keep_level=True)
    for y in (70.7, 73.7, 76.8, 79.9):                      # contacts
        pin = bar(kit, "contact", 21.0, y - 0.35, 3.8, 0.7, 0.3, "z", 2.4, 3.0, "gold", 0.25)
        kit.cut(body, kit.prism("t", ol.rect(20.6, y - 0.55, 1.6, 1.1, 0.1), "z", 1.8, 3.6, "dark"))
        things.append(pin)
    # type label below the battery: glossy black above, paper white below
    label = kit.prism("label", ol.rect(23.4, 59.2, 35.0, 25.4, 0.4), "z", floor - 0.08, floor + 0.2, "black-gloss")
    pale = kit.prism("pale", ol.rect(23.6, 84.6, 34.8, 12.6, 0.3), "z", floor - 0.08, floor + 0.2, "white")
    cover = kit.prism("cover", ol.rect(23.0, 47.2, 35.6, 11.6, 0.3), "z", floor - 0.15, floor + 0.2, "black-gloss")
    raised = kit.prism("raised", ol.rect(24.2, 50.4, 30.0, 8.0, 0.2), "z", floor - 0.35, floor, "black-gloss")
    things += [label, pale, cover, raised, *bay_label(kit, floor - 0.105)]
    for a, b, w, h in ((59.75, 48.8, 3.9, 5.4), (59.75, 88.4, 3.9, 6.0), (18.4, 50.6, 3.0, 8.6), (18.6, 66.6, 2.4, 3.8)):
        things.append(kit.prism("step", ol.rect(a, b, w, h, 0.3), "z", 1.62, 2.2, "silver", round_low=0.10))
    battery = kit.prism("battery", ol.rect(22.4, 46.5, 36.1, 51.0, 1.2), "z", 1.35, 6.2, "black-satin",
                        round_low=0.5, round_high=0.5)
    sticker = kit.prism("sticker", ol.rect(24.0, 49.8, 29.8, 44.6, 0.7), "z", 1.28, 1.6, "white")
    strip = kit.prism("strip", ol.rect(30.6, 47.0, 27.6, 6.6, [3.2, 0.2, 0.2, 3.2]), "z", 1.12, 1.30, "black")
    marks = battery_label(kit, 1.265)
    for y in (60.3, 90.1):                                  # lugs over the contact side
        marks.append(kit.prism("lug", ol.rect(20.1, y - 1.4, 2.8, 2.8, [1.2, 0.1, 0.1, 1.2]), "z", 1.36, 1.86, "black"))
    foam = kit.prism("foam", ol.rect(46.0, 64.0, 2.4, 8.5), "z", 1.0, 1.55, "dark")
    skirt = [skirt, foam]
    for a, b in ((22.0, 48.2), (61.6, 48.2), (22.0, 97.0), (61.0, 97.0)):
        skirt.append(kit.revolve("rivet", [(0.0, 1.45), (0.7, 1.4), (1.0, 1.25), (1.0, 0.9)], "z", (a, b), "steel", 24))
    return things, [door, *skirt, *tabs], latch, [battery, sticker, strip, *marks]


def connector(kit, body):
    """Frame of the connector at the lower end; it stands out of the rounded shell, but not
    past the stick housing.  Inside a sheet metal shell with two latch hooks."""
    end = 114.85
    collar = kit.prism("collar", ol.polygon([(28.95, 1.3), (47.35, 1.3), (48.5, 7.70), (27.8, 7.70)],
                                            [0.9, 0.9, 0.45, 0.45], 8), "y", 106, end, "silver",
                       round_high=0.35)
    kit.opening(collar, ol.rect(30.1, 2.85, 16.1, 4.75, 0.2), "bottom", floor=end - 0.9, lip=0.14, corner=0)
    mouth = ol.polygon([(30.55, 3.25), (45.75, 3.25), (45.75, 5.5), (45.05, 6.1), (31.25, 6.1), (30.55, 5.5)], 0.2)
    kit.cut(body, kit.prism("t", ol.offset(ol.positive(mouth), 0.35), "y", 107, 130, "dark"))
    kit.cut(collar, kit.prism("t", ol.offset(ol.positive(mouth), 0.32), "y", 100, 130, "dark"))
    sleeve = kit.prism("sleeve", ol.offset(ol.positive(mouth), 0.30), "y", 107.2, end - 0.45, "steel",
                       round_high=0.10)
    kit.cut(sleeve, kit.prism("t", mouth, "y", 107.6, 130, "dark"))
    hooks = [kit.prism("hook", ol.polygon([(a, 4.95), (a + 1.3 * turn, 5.62), (a + 1.3 * turn, 6.04), (a, 6.04)][::turn],
                                          0.12), "y", 109, end - 0.6, "steel", round_high=0.10)
             for a, turn in ((30.62, 1), (45.68, -1))]
    tongue = bar(kit, "tongue", 32.0, 4.1, 12.3, 0.85, 0.2, "y", 107.3, end - 2.4, "gap", 0.15, "high")
    pins = [kit.prism("pin", ol.rect(32.5 + k * 0.95, 4.93, 0.45, 0.12), "y", 108, end - 3.4, "gold")
            for k in range(12)]
    lip = bar(kit, "bar", 30.25, 6.52, 15.8, 1.0, 0.12, "y", 112, end - 0.2, "steel", 0.10, "high")
    return [collar, sleeve, *hooks, tongue, lip, *pins]


def stylus(kit):
    """Pen: a cap with a tongue in line with the back shell, a round shaft, a plastic tip."""
    x, z = SILO
    y = float(end_y(np.array([x]), z)[0]) + 0.05
    rings = []
    for shrink, level in ((0.36, -0.20), (0.22, -0.13), (0.12, -0.03), (0.05, 0.12),
                          (0.0, 0.32)):
        shape = keyhole(*tongue(0))
        rings.append(((x, 2.7) + (shape - (x, 2.7)) * (1 - shrink), y + level))
    for way in np.concatenate([np.linspace(0.9, 8.9, 14), [9.5, 10.0, 10.4, 10.7, 10.9]]):
        rings.append((keyhole(*tongue(way)), y + way))
    cap = kit.loft("cap", rings, "y", "pen")
    rod = [(0.0, y + 11.5), (1.95, y + 11.5), (1.95, y + 13.2), (1.78, y + 15), (1.78, y + 84.0),
           (1.55, y + 84.5), (1.55, y + 87.5), (1.35, y + 87.8), (1.35, y + 89.8), (1.05, y + 90.3),
           (0.62, y + 93.6), (0.4, y + 94.6), (0.0, y + 95.0)]
    return [cap, kit.revolve("pen", rod, "y", (x, z), "pen", 40)]


def stylus_groove(kit, body):
    """Open channel in the back shell, wide at the end and running out to a point."""
    x, z = SILO
    end = float(end_y(np.array([x]), 1.0)[0])
    across = np.linspace(-1, 1, 45)
    rings = []
    for y in np.concatenate([[-3.0], np.linspace(end - 0.5, 23.3, 32)]):
        t = np.clip(1 - (y - end) / (23.4 - end), 0.0, 1.0)
        depth, half = 0.03 + 2.4 * t ** 1.2, 0.10 + 3.0 * t ** 0.55
        hollow = depth * (1 - smooth(np.abs(across) ** 1.25)) - 0.012      # runs out into the shell
        rings.append((np.vstack([np.column_stack([x + half * across, hollow]),
                                 [(x + half + 0.3, -3.0), (x - half - 0.3, -3.0)]]), y))
    kit.cut(body, kit.loft("channel", rings, "y", "silver"))
    rings = []
    for way in np.concatenate([[-5.0], np.linspace(0, 8.9, 14), [9.5, 10.0, 10.4, 10.7, 11.0]]):
        half, _ = tongue(max(way, 0))
        rings.append((keyhole(half, -3.0, 0.11), end + way))
    kit.cut(body, kit.loft("hole", rings, "y", "dark"))
    kit.cut(body, kit.prism("t", ol.circle(x, z, 2.1, 32), "y", 10, 100, "dark"))


def end_drop(x, side):
    """How much lower the edge of the end is than its middle: the end is a flat dome, and
    the edge to the front sinks towards the corners."""
    a = np.abs(np.asarray(x, float) - CX)
    if side == "front":
        return 0.30 + 1.45 * np.clip((a - 20) / 17.4, 0, 1) ** 2.0
    return 0.30 + 1.10 * np.clip((a - 20) / 17.4, 0, 1) ** 2.0


def end_y(x, z):
    """y of the upper end at any point of it."""
    t = np.clip((14.3 - np.asarray(z, float)) / 13.6, 0, 1)
    return end_line(np.asarray(x, float)) \
        + end_drop(x, "front") * np.maximum(0, 1 - 2 * t) ** 2.2 \
        + end_drop(x, "back") * np.maximum(0, 2 * t - 1) ** 2.2


def keyhole(half, low, grow=0.0):
    """Section of the stylus cap: a round head with a neck to the back, always 71 points."""
    x, z = SILO
    radius, half = 2.2 + grow, half + grow
    start = math.asin(min(0.95, half / radius)) + 0.22
    turn = np.linspace(start, 2 * math.pi - start, 45)
    head = np.column_stack([x + radius * np.sin(turn), z - radius * np.cos(turn)])
    top = z - radius * math.cos(start - 0.22) - 0.20
    low = low - grow
    r = min(0.55, half * 0.8)
    neck = [(half + 0.04, top + 0.1), (half, top - 0.15), (half, low + r + (top - low - r) * 0.5), (half, low + r)]
    neck += [(half - r * (1 - math.cos(t)), low + r * (1 - math.sin(t))) for t in np.radians((22, 45, 68, 90))]
    neck = np.array(neck + [(half * 0.18, low - 0.03)])
    left = np.column_stack([x - neck[:, 0], neck[:, 1]])                # from the head to the back
    right = np.column_stack([x + neck[::-1, 0], neck[::-1, 1]])
    return np.vstack([head, left, right])


def tongue(y):
    """Half width and lowest level of the neck, `y` mm from the end."""
    t = np.clip(y / 10.9, 0, 1)
    return 0.16 + 1.80 * (1 - t ** 2.3) ** 0.66, -0.20 + 0.80 * t ** 1.15


def icon_of(name):
    """Print on a button, round (0, 0); each glyph is an outline and its holes."""
    def frame(x, y, w, h, line):
        return ol.rect(x + line, y + line, w - 2 * line, h - 2 * line, 0.05)
    if name == "calendar":
        cells = [ol.rect(-1.17 + c * 0.482, -0.52 + r * 0.44, 0.34, 0.29) for c in range(5) for r in range(4)
                 if (c, r) not in ((0, 0), (4, 3))]
        return [[ol.rect(-1.32, -1.12, 2.64, 2.42, 0.1), *cells],
                [ol.rect(-0.85, -1.32, 0.26, 0.3)], [ol.rect(0.59, -1.32, 0.26, 0.3)]]
    if name == "contacts":
        lines = [[ol.rect(0.15, -0.72 + k * 0.36, 0.86, 0.15)] for k in range(5)]
        return [[ol.rect(-1.38, -1.08, 2.76, 2.16, 0.12), ol.rect(-1.2, -0.9, 0.95, 1.80, 0.04),
                 ol.rect(-0.07, -0.9, 1.27, 1.80, 0.04)],
                [ol.rect(-1.0, -0.68, 0.52, 0.62)], *lines, [ol.rect(-0.45, 1.05, 0.62, 0.22, 0.08)]]
    if name == "mail":
        w, h = 1.38, 0.95
        glyphs = [[ol.rect(-w, -h, 2 * w, 2 * h, 0.08), frame(-w, -h, 2 * w, 2 * h, 0.19)]]
        for points in ([(-w + 0.1, -h + 0.1), (0, 0.32), (w - 0.1, -h + 0.1)], [(-w + 0.1, h - 0.1), (-0.42, 0.02)],
                       [(w - 0.1, h - 0.1), (0.42, 0.02)]):
            glyphs.append([ol.stroke(points, 0.19)[0]])
        return glyphs
    if name == "itask":
        line = ol.spline([(0.05, 0.05), (-0.32, 0.28), (-0.40, 0.72), (-0.12, 1.12), (0.32, 1.0), (0.46, 0.52),
                          (0.12, 0.08), (-0.30, 0.04)], closed=False, count=6)
        sweep = ol.spline([(-0.12, 1.18), (-0.62, 0.95), (-0.78, 0.35), (-0.55, -0.25), (0.0, -0.72), (0.55, -0.95)],
                          closed=False, count=6)
        return [[ol.stroke(line, 0.22)[0]], [ol.stroke(sweep, 0.36)[0]],
                [np.array([(0.18, -1.32), (1.32, -1.36), (0.95, -0.32)])]]
    ring = [(0.92 * math.sin(t), 0.10 - 0.92 * math.cos(t)) for t in np.linspace(0.6, 2 * math.pi - 0.6, 40)]
    return [[ol.stroke(ring, 0.32)[0]], [ol.rect(-0.16, -1.2, 0.32, 1.25)]]


def ring_stroke(a, b, wide, high, start, end, width):
    """Bent bar inside a box (middle, width, height); degrees anticlockwise from the right, b up."""
    turn = np.radians(np.linspace(start, end, 40))
    return ol.stroke(np.column_stack([a + (wide - width) / 2 * np.cos(turn), b + (high - width) / 2 * np.sin(turn)]),
                     width)[0]


def letter(name):
    """Letters of the two names on the front, traced from a photo; capitals are 1 high, b goes
    up.  Two layers of glyphs, because the pieces of a letter overlap; and the width."""
    s = 0.165
    if name == "i":
        return [[np.array([(0, 0.57), (0, 0.67), (0.30, 0.67), (0.30, 0), (0.135, 0), (0.135, 0.57)])],
                [ol.circle(0.215, 0.90, 0.10, 24)]], [], 0.30
    if name == "P":
        turn = np.radians(np.linspace(90, -90, 24))

        def bowl(r, x):
            return np.column_stack([x + r * 1.06 * np.cos(turn), 0.70 + r * np.sin(turn)])
        return [[np.vstack([[(0, 0), (0, 1)], bowl(0.30, 0.35), [(s, 0.40), (s, 0)]]),
                 np.vstack([[(s, 0.86)], bowl(0.16, 0.34), [(s, 0.54)]])]], [], 0.668
    if name == "A":
        w, k = 0.80, (0.40 - 0.185) / 0.80
        return [[np.array([(0, 0), (0.30, 1), (0.50, 1), (w, 0), (w - 0.18, 0), (w - 0.18 - 0.24 * k, 0.24),
                           (0.18 + 0.24 * k, 0.24), (0.18, 0)]),
                 np.array([(0.18 + 0.38 * k, 0.38), (0.40, 0.83), (w - 0.18 - 0.38 * k, 0.38)])]], [], w
    if name == "Q":
        tail = ol.spline([(0.36, 0.05), (0.52, -0.06), (0.68, -0.15), (0.90, -0.13)], closed=False, count=6)
        return [[ol.ellipse(0.46, 0.5, 0.46, 0.52, 64), ol.ellipse(0.46, 0.5, 0.46 - s, 0.52 - 0.14, 64)]], \
            [[ol.stroke(tail, 0.13)[0]]], 0.92
    if name == "C":
        return [[ring_stroke(0.43, 0.5, 0.86, 1.04, 48, 312, s)]], [], 0.80
    if name == "o":
        return [[ol.ellipse(0.365, 0.37, 0.365, 0.385, 56), ol.ellipse(0.365, 0.37, 0.365 - s, 0.385 - 0.135, 56)]], [], 0.73
    if name == "c":
        return [[ring_stroke(0.355, 0.37, 0.71, 0.77, 45, 315, 0.155)]], [], 0.645
    if name == "k":
        return [[ol.rect(0, 0, s, 1.04)]], \
            [[np.array([(0.10, 0.28), (0.44, 0.74), (0.64, 0.74), (0.24, 0.24)])],
             [np.array([(0.235, 0.42), (0.35, 0.52), (0.69, 0), (0.50, 0)])]], 0.68
    if name == "e":
        return [[ring_stroke(0.35, 0.37, 0.70, 0.77, 0, 318, 0.15)]], \
            [[ol.rect(0.10, 0.325, 0.60, 0.115)]], 0.70
    if name == "t":
        stem = [(0.215, 0.95), (0.215, 0.22), (0.24, 0.115), (0.33, 0.065), (0.43, 0.075)]
        return [[ol.stroke(stem, 0.15)[0]]], [[ol.rect(0, 0.625, 0.42, 0.115)]], 0.42
    return [], [], 0.40                                     # space


def lettering(word, x, y, high, wide):
    """A name on the front: two layers of glyphs in device mm, from x, baseline y."""
    gaps = {"iP": 0.20, "PA": 0.0, "AQ": 0.06, "Po": 0.02, "oc": 0.08, "ck": 0.09, "ke": 0.03, "et": 0.05, "PC": 0.07}
    layers, at = ([], []), 0.0
    for k, name in enumerate(word):
        *both, width = letter(name)
        for layer, glyphs in zip(layers, both):
            layer += [[np.asarray(shape) + (at, 0) for shape in glyph] for glyph in glyphs]
        at += width + gaps.get(word[k:k + 2], 0.0)
    return [[[np.column_stack([x + shape[:, 0] * wide / at, y - shape[:, 1] * high]) for shape in glyph]
             for glyph in layer] for layer in layers if layer]


ROUND = {"front": 0.85, "back": 0.7}              # radius of the edge round the upper end


def edge_of_end(x, side, whole=False):
    """y where the rounding from the upper end to the front or back begins, its radius, and
    the height of the face there.  whole: `x` reaches from one side of the body to the other."""
    x = np.asarray(x, float)
    face, sign = (front, 1) if side == "front" else (back, -1)
    end = end_line(x)
    for _ in range(3):
        level = np.abs(face(x, end + ROUND[side]) - MID)
        if whole:
            level[[0, -1]] = 0
        radius = np.minimum(ROUND[side], level * 0.95)
        end = end_y(x, MID + sign * (level - radius))
    return end, radius, level


def arc_stroke(a, b, radius, start, end, width):
    """Bent bar round (a, b); degrees, clockwise from three o'clock, y down."""
    turn = np.radians(np.linspace(start, end, 25))
    return ol.stroke(np.column_stack([a + radius * np.cos(turn), b + radius * np.sin(turn)]), width)[0]


def ce_mark(a, b, high):
    """The letters CE; (a, b) is the upper left corner."""
    r, w = high / 2, high * 0.14
    c = arc_stroke(a + r, b + r, r - w / 2, 100, 260, w)
    e = arc_stroke(a + r * 2.62, b + r, r - w / 2, 100, 260, w)
    return [[c], [e], [ol.rect(a + r * 1.62 + w * 0.98, b + r - w / 2, r * 0.72, w)]]


def battery_label(kit, level):
    """Print of the battery label, without any number.  Drawn in the pixels of a photo of
    the battery (17.06 for 1 mm); on the battery it is turned a quarter."""
    def place(points):
        points = np.asarray(points, float)
        return np.column_stack([22.4 + (points[:, 1] - 45) / 17.06, 46.5 + (points[:, 0] - 15) / 17.06])

    def words(string, u, v, height, width, material="ink", font="helvetica"):
        return kit.text("words", string, "back", place([(u, v)])[0], height / 17.06, level, material, font, "left",
                        -90, width=width / 17.06, detail=1, weight=0.012)

    def shapes(name, glyphs, material, up=0.0):
        return kit.ink(name, [[place(shape) for shape in glyph] for glyph in glyphs], "back", level - up, material)
    kit.material("label-red", like="ink", colour="#b3122b")
    small, things = 12, []
    for text in (
            ("Insert This Side-up", 103, 107, 15, 195, "label-red", "helvetica-bold"),
            ("Rechargeable Lithium-Ion battery", 98, 150, small, 332),
            ("Use with HP iPAQ Pocket PC", 98, 177, small, 268), ("Rating: 3.7 V  900 mAh", 98, 204, small, 224),
            ("Read instructions in operating guide before using the battery.", 98, 258, small, 595),
            ("WARNING", 203, 292, 15, 146, "ink", "helvetica-bold"),
            (": To reduce risk of fire or burns, do not", 356, 292, small, 375),
            ("disassemble, crush, puncture, short external contacts, or", 203, 319, small, 557),
            ("dispose of in fire or water. Replace only with HP spare.", 203, 346, small, 536),
            ("Li-Ion", 605, 563, 13, 65), ("LISTED", 712, 514, 12, 72, "ink", "helvetica-bold"),
            ("ACCESSORY", 684, 540, 12, 132, "ink", "helvetica-bold"), ("ITE", 734, 405, 12, 34),
            ("C", 692, 474, 12, 13, "ink", "helvetica-bold"), ("US", 790, 474, 12, 27, "ink", "helvetica-bold"),
            ("UL", 726, 462, 22, 42, "ink", "helvetica-bold")):
        things.append(words(*text))
    black = [[ol.circle(443, 102, 20), ol.rect(431, 98, 24, 7)], *ce_mark(435, 460, 100),
             [ol.circle(748, 452, 37), ol.circle(748, 452, 32)],
             [ol.polygon([(150, 296), (187, 368), (113, 368)], 3), ol.polygon([(150, 306), (178, 362), (122, 362)], 2)],
             [ol.rect(147, 322, 6, 24)], [ol.circle(150, 354, 3.6, 16)]]
    for k in range(3):                                      # chasing arrows
        t = np.radians(np.array([0, 58]) + 120 * k + 30)
        ends = np.column_stack([637 + 33 * np.cos(t), 500 + 33 * np.sin(t)])
        black += [[ol.stroke(ends, 11)[0]]]
        along = (ends[1] - ends[0]) / np.linalg.norm(ends[1] - ends[0])
        side = np.array([-along[1], along[0]])
        black += [[np.array([ends[1] - side * 13, ends[1] + along * 15, ends[1] + side * 13])]]
    things.append(shapes("marks", black, "ink"))
    grey = [[ol.rect(103, 392 + 28 * k, w, 9)] for k, w in enumerate((390, 478, 180))]
    things.append(shapes("grey", [*grey, [ol.rect(108, 548, 235, 10)]], "ink-light"))
    plus = [(-3.5, -12), (3.5, -12), (3.5, -3.5), (12, -3.5), (12, 3.5), (3.5, 3.5), (3.5, 12), (-3.5, 12),
            (-3.5, 3.5), (-12, 3.5), (-12, -3.5), (-3.5, -3.5)]
    things.append(shapes("plus", [[ol.circle(599, 106, 21), np.array(plus) + (599, 106)]], "label-red"))
    kit.material("label-blue", like="ink", colour="#1f3a93")
    things.append(shapes("plate", [[ol.rect(701, 142, 106, 68, 6), ol.circle(754, 176, 29)]], "label-blue"))
    things.append(shapes("letters", [[s] for s in hp_letters((754, 176), 29 / 24.46)], "label-blue", 0.01))
    return things


def bay_label(kit, level):
    """Print of the type label in the battery bay, in the pixels of a photo (23.6 for 1 mm).
    Numbers of the approvals and of the unit are left out or are zeros."""
    def place(points):
        points = np.asarray(points, float)
        return np.column_stack([58.6 - (points[:, 0] - 275) / 23.7, 46.0 + (points[:, 1] - 140) / 23.4])
    things = []
    for text in (
            ("Agency Series       iPAQ H2200 series", 424, 500, 21, 640), ("INPUT :  5V DC         2A", 424, 536, 21, 352),
            ("C", 404, 678, 78, 48, "ink-light", "sans-condensed"), ("SK", 462, 704, 60, 74, "ink-light", "sans-condensed"),
            ("B", 604, 672, 58, 48, "ink-light", "helvetica-bold"), ("Bluetooth", 785, 662, 50, 254, "ink-light", "sans-condensed"),
            ("TM", 1043, 612, 18, 36, "ink-light", "helvetica-bold"), ("0000", 465, 855, 100, 236, "ink-light", "sans-condensed"),
            ("INSTYTUT ŁĄCZNOŚCI", 312, 940, 22, 356, "ink-light", "helvetica-bold"), ("Product of Taiwan", 496, 1031, 20, 253),
            ("P/N:000000-000", 316, 1130, 28, 346, "ink"), ("SPS:000000-000", 722, 1118, 28, 338, "ink"),
            ("Product # 000000", 320, 1222, 28, 392, "ink"), ("S/N:00000000", 322, 1308, 28, 330, "ink")):
        string, u, v, height, width, *more = text
        material, font = (more + ["ink-light", "helvetica"][len(more):])[:2]
        things.append(kit.text("words", string, "back", place([(u, v)])[0], height / 23.4, level, material, font,
                               "left", width=width / 23.7, detail=1))
    shield = ol.polygon([(562, 590), (690, 590), (652, 706), (600, 706)], 20, 8)
    light = [[ol.rect(290, 470, 125, 78, 8), ol.circle(352, 509, 35)], *[[s] for s in hp_letters((352, 509), 35 / 24.46)],
             [arc_stroke(338, 652, 44, 60, 300, 11)], [ol.circle(352, 662, 27), ol.circle(352, 662, 17)],
             [shield, ol.offset(ol.positive(shield), -4)], *ce_mark(297, 755, 110),
             [ol.circle(768, 798, 57), ol.circle(768, 798, 45)], [ol.rect(761, 764, 14, 44)], [ol.circle(768, 824, 8, 16)],
             [ol.rect(297, 897, 386, 104), ol.rect(300, 900, 380, 98)], [ol.rect(350, 962, 284, 10)],
             [arc_stroke(905, 792, 46, 40, 320, 5)], [arc_stroke(1030, 788, 47, 60, 300, 9)],
             [ol.stroke([(872, 826), (872, 776)], 9)[0]], [arc_stroke(882, 790, 11, -110, 110, 8)],
             [ol.stroke([(912, 782), (948, 782)], 8)[0]], [ol.stroke([(930, 782), (930, 812)], 9)[0]],
             [ol.stroke([(1048, 768), (1078, 768), (1050, 812), (1080, 812)], 10)[0]],
             [ol.circle(885, 520, 15), ol.circle(885, 520, 9)], [ol.circle(885, 520, 5, 16)],
             [ol.rect(840, 517, 30, 4)], [ol.rect(900, 517, 38, 4)], [ol.rect(670, 520, 54, 3)], [ol.rect(670, 527, 54, 3)]]
    oval = np.column_stack([742 + 29 * np.cos(np.linspace(0, 2 * math.pi, 41)[:-1]),
                            640 + 43 * np.sin(np.linspace(0, 2 * math.pi, 41)[:-1])])
    light.append([oval])
    rune = [(724, 656), (758, 624), (742, 606), (742, 674), (758, 656), (724, 624)]
    dark = [[ol.stroke([a, b], 5)[0]] for a, b in zip(rune, rune[1:])]
    for top, end in ((1140, 800), (1234, 1040)):            # an even pattern, not a real bar code
        dark += [[ol.rect(u, top, 4 + 3 * (k % 3), 36)] for k, u in enumerate(range(320, end, 14))]
    for name, glyphs, material, up in (("light", light, "ink-light", 0.01), ("dark", dark, "ink", 0.02)):
        things.append(kit.ink(name, [[place(shape) for shape in glyph] for glyph in glyphs], "back", level - up,
                              material))
    return things


def build(kit):
    # an even satin paint: no clouds from handling, the photos show none
    kit.material("silver", like="silver", wear=0.0, flakes=(), peel=(0.55, 0.0010))
    kit.material("lens", "#4a4650", 0.0, 0.22)
    kit.material("hp-blue", like="hp-blue", colour="#22427a", metallic=0.25)
    kit.material("rubber", like="rubber", colour="#0f0f11", roughness=0.47, specular=0.3)
    kit.material("panel", like="black-gloss", colour="#050506", roughness=0.06, peel=(3.0, 0.0002), wear=0.0, specular=0.3)
    kit.material("guide", like="steel", colour="#5c5c59", roughness=0.42, metallic=0.5)
    kit.material("contact", like="steel", colour="#17130b", roughness=0.6)
    kit.material("socket", like="ivory", colour="#bab293")
    kit.material("gap", like="black", colour="#0a0a0b", roughness=0.55, grain=(), specular=0.25)
    kit.material("well", like="steel", colour="#55534d", roughness=0.35)
    kit.material("pen", like="black", colour="#101113", roughness=0.36, grain=(0.25, 0.0012), specular=0.35)
    kit.material("pebble", like="pebble", pebble=(0.23, 0.045), roughness=0.36, wear=0.0, flakes=())
    kit.material("screw", like="steel", colour="#dededb", roughness=0.27)
    kit.material("ink", like="ink", colour="#101012")
    kit.material("black-satin", like="black", colour="#0e0e10", roughness=0.30)
    kit.material("card", like="black", colour="#0c0c0d", roughness=0.25, grain=(0.16, 0.0006), specular=0.3)
    body = shell(kit)
    base = kit._tree(body)
    # --- seams between the shells and round the rubber grips
    tip = 79.7
    ys = np.concatenate([np.linspace(3.4, 60, 40), np.linspace(61, 77.5, 24), [78.6, 79.3]])
    for mirror in (1, -1):
        def place(y, side, mirror=mirror):
            x = CX - mirror * (half_width(y) - grip_edge(y))
            return on_shell(np.column_stack([x, y]), side)
        x = CX - mirror * (float(half_width(3.0)) - 3.12)
        one, two = over_end(x, "front"), over_end(x, "back")
        line = np.vstack([one, place(ys[ys > one[-1, 1] + 0.3], "front"), place(np.array([tip]), "front"),
                          place(ys[ys > two[-1, 1] + 0.3][::-1], "back"), two[:0:-1]])
        groove(kit, body, line, closed=True, gap=0.10, depth=0.45, lip=0.12, step=0.31, tree=base)
    left = CX - 35.6
    ys = np.linspace(tip - 0.1, float(low_arch(left)) - LOW, 30)
    turn = left + SIDE * np.linspace(0, 1, 24)[1:-1] ** 2.4       # denser where the corner is steep
    lower = np.concatenate([turn, np.linspace(left + SIDE, 2 * CX - left - SIDE, 50), 2 * CX - turn[::-1]])
    edge = np.clip(1 - (35.6 - np.abs(lower - CX)) / SIDE, 0, 1)
    lower = np.column_stack([lower, low_arch(lower) - LOW * (1 - (1 - edge**POWER) ** (1 / POWER))])
    path = np.vstack([np.column_stack([CX - half_width(ys), ys]), lower,
                      np.column_stack([CX + half_width(ys), ys])[::-1]])
    groove(kit, body, np.column_stack([path, np.full(len(path), MID)]), gap=0.10, depth=0.6, lip=0.10,
           tree=base)
    for a, b in ((3.95, 15.1), (61.1, 66.9), (70.7, 72.45)):
        x = np.linspace(a, b, 14)
        groove(kit, body, on_shell(np.column_stack([x, end_y(x, 0.7) + 1.05]), "back"), gap=0.08, depth=0.4,
               lip=0.08, step=0.4, tree=base)

    # --- front: window, buttons, lights, stick
    buttons = {name: dished_button(kit, body, name) for name in BUTTONS}
    window = ol.rect(9.65, 12.95, 55.65, 73.25, 0.5)
    glass = 14.12
    kit.opening(body, window, "front", floor=12.6, lip=0.14, corner=0, material="silver",
                floor_material="black")
    level = float(front(38.0, 86.6))                        # bright bevel along its lower edge
    kit.cut(body, kit.prism("t", [(86.0, level - 0.40), (86.62, level + 0.22), (86.62, level + 3), (86.0, level + 3)],
                            "x", 9.72, 65.23, "silver"))
    lenses = {}
    for name, x in (("led-bluetooth", 16.3), ("led-power", 19.0)):
        slot = ol.pill(x, 6.25, 1.16, 5.35, 14)
        kit.opening(body, slot, "front", floor=13.2, lip=0.14, corner=0, material="black")
        lenses[name] = ol.offset(ol.positive(slot), -0.05)
    hull = outline_of([(92.32, 4.0), (92.36, 5.1)] + [(y - (0.09 if y < 93.5 else 0), w + 0.12) for y, w in HOUSING[:-1]]
                      + [(130, HOUSING[-1][1] + 0.12)], STICK[0])
    groove(kit, body, housing_seam(), gap=0.10, depth=0.6, lip=0.12, step=0.5, tree=base)
    kit.cut(body, kit.prism("t", hull, "z", MID + 0.02, 30, "dark"))
    chrome = stick_housing(kit)
    kit.opening(chrome, ol.circle(*STICK, 7.52, 128), "front", floor=14.0, lip=0.20, corner=0, material="gap",
                steps=7)

    # --- ends and back
    upper = slot_panel(kit, body)
    upper += jack(kit, body)
    stylus_groove(kit, body)
    rear = back_details(kit, body)
    bay, door, latch, battery = battery_bay(kit, body)
    lower = connector(kit, body)

    def rubber(x, y, z):
        """Inside the line of the grip, measured along the surface: the lips of the groove
        belong to the side they are on."""
        row = np.clip(y, 3.0, tip)
        edge, limit = half_width(row) - np.abs(x - CX), grip_edge(row)
        way = 0.02
        rise = np.where(z > MID, 7.4, MID) * (side_curve(limit + way, row) - side_curve(limit, row)) / way
        height = np.where(z > MID, 7.4, MID) * side_curve(limit, row)
        along = (edge - limit) + (np.abs(z - MID) - height) * rise
        return (y < tip) & np.where(y < 5.0, edge < limit, (along < 0) & (edge < limit + 0.3))

    def plate(x, y, z):
        return (z < 0.12) & (np.abs(x - 38.1) < 22.95) & (y < np.interp(x, *card_plate().T))
    kit.repaint(body, "rubber", rubber, "silver")
    kit.repaint(body, "pebble", plate, "silver")

    # --- print
    printed = []
    x, y = 38.6, 5.7
    plate = ol.rect(x - 3.8, y - 2.3, 7.6, 4.6, 0.4, 6)
    scale = 1.98 / 24.46
    for k, (name, glyphs, colour) in enumerate((
            ("plate", [[plate]], "hp-blue"), ("disc", [[ol.circle(x, y, 1.98, 72)]], "badge-silver"),
            ("hp", [[s] for s in hp_letters((x, y), scale)], "hp-blue"))):
        if colour == "badge-silver":
            kit.material(colour, like="silver", colour="#c6c8ca")
        printed.append(kit.drape(kit.ink(name, glyphs, "front", 15, colour), body, "front", 0.02 + 0.02 * k))
    for name, x0, base_line, high, wide in (("iPAQ", 11.45, 91.55, 2.42, 7.5), ("Pocket PC", 50.6, 91.2, 2.08, 13.1)):
        for k, layer in enumerate(lettering(name, x0, base_line, high, wide)):
            printed.append(kit.drape(kit.grid(kit.ink("name", layer, "front", 15, "ink"), 0.6), body, "front",
                                     0.02 + 0.004 * k))
    kit.part("body", [body, *printed, *upper, *rear, *bay, *lower])
    kit.part("stick-housing", chrome, detail=1.6)

    kit.display(10.2, 14.05, 53.3, 71.07, 12.95)
    # black border of the window, printed on its underside
    border = kit.prism("border", ol.offset(ol.positive(window), -0.12), "z", 13.05, 13.2, "black-gloss")
    kit.cut(border, kit.prism("t", ol.rect(10.2, 14.05, 53.3, 71.07), "z", 10, 16, "black-gloss"))
    kit.part("window-border", border)
    kit.part("window", kit.prism("window", ol.offset(ol.positive(window), -0.09), "z", 13.35, glass, "film",
                                 round_high=0.08))

    for name, (thing, centre) in buttons.items():
        glyphs = [[np.asarray(shape) + centre for shape in glyph] for glyph in icon_of(name)]
        icon = kit.grid(kit.ink("icon", glyphs, "front", 16, "dark"), 0.3)
        kit.part("button-" + name, [thing, kit.drape(icon, thing, "front", 0.015)], detail=2.2)
        kit.press("button-" + name, 0.8)
    kit.part("joystick", stick(kit), detail=3)
    kit.press("joystick", 0.9)
    kit.tilt("joystick", (6, 6), 1.2)
    kit.led("led-bluetooth", lenses["led-bluetooth"], "front", 13.25, 14.92, "#2f6bff", off="#2b2725")
    kit.led("led-power", lenses["led-power"], "front", 13.25, 14.92, "#ffa21a", off="#2b2725")

    kit.part("stylus", stylus(kit), detail=0.5)
    kit.hold("stylus-out", {"stylus": {"slide": (0, -97, 0)}})
    kit.part("slot-cover", dummy_card(kit), detail=0.7)
    kit.hold("slot-cover-out", {"slot-cover": {"slide": (0, -45, 0)}})
    kit.part("battery", battery, detail=0.8)
    kit.hold("battery-out", {"battery": {"slide": (0, 0, -42)}})
    kit.part("battery-door", door, pivot=(17.5, 72.5, 1.2))
    kit.part("battery-latch", latch)
    kit.hold("battery-door-open", {"battery-door": {"turn": ("y", -105), "slide": (-3, 0, -2.5)},
                                   "battery-latch": {"slide": (1.2, 0, 0)}})
