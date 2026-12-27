"""Flat outlines in mm, and outlines taken from the repository's SVG drawings.

An outline is a closed list of (a, b) points as a numpy array of shape (n, 2);
the last point is not repeated.  The functions do not care which two device axes
a and b are: x and y on the front and back, x and z on the ends, y and z on the
sides.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math
import re
import xml.etree.ElementTree as ET

import numpy as np


def area(shape):
    a, b = np.asarray(shape, float).T
    return 0.5 * float(np.dot(a, np.roll(b, -1)) - np.dot(b, np.roll(a, -1)))


def clean(shape, tolerance=1e-4):
    """Drop repeated points, also a repeated first point at the end."""
    points = np.asarray(shape, float)
    keep = np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1) > tolerance
    return points[keep]


def positive(shape):
    """Same outline, running so that `area` is positive."""
    points = clean(shape)
    return points if area(points) > 0 else points[::-1]


def circle(a, b, radius, count=48):
    return ellipse(a, b, radius, radius, count)


def ellipse(a, b, radius_a, radius_b, count=48):
    turn = np.arange(count) * 2 * math.pi / count
    return np.stack([a + radius_a * np.cos(turn), b + radius_b * np.sin(turn)], axis=1)


def polygon(points, radii=0.0, segments=6):
    """A polygon with every corner rounded by its own true arc."""
    points = np.asarray(points, float)
    if np.isscalar(radii):
        radii = [radii] * len(points)
    result = []
    for index, corner in enumerate(points):
        radius = radii[index]
        before = points[index - 1] - corner
        after = points[(index + 1) % len(points)] - corner
        length_before, length_after = np.linalg.norm(before), np.linalg.norm(after)
        before, after = before / length_before, after / length_after
        half = math.acos(max(-1.0, min(1.0, float(before @ after)))) / 2
        if radius <= 0 or half > math.pi / 2 - 1e-3:
            result.append(corner)
            continue
        reach = min(radius / math.tan(half), 0.499 * length_before, 0.499 * length_after)
        radius = reach * math.tan(half)
        bisector = before + after
        centre = corner + bisector / np.linalg.norm(bisector) * radius / math.sin(half)
        start, end = corner + before * reach - centre, corner + after * reach - centre
        first = math.atan2(start[1], start[0])
        sweep = (math.atan2(end[1], end[0]) - first + math.pi) % (2 * math.pi) - math.pi
        for step in range(segments + 1):
            turn = first + sweep * step / segments
            result.append(centre + radius * np.array([math.cos(turn), math.sin(turn)]))
    return clean(result)


def rect(a, b, width, height, radius=0.0, segments=6):
    """Rectangle from its corner with the smallest a and b.  `radius` may be four
    values: (a, b), (a+w, b), (a+w, b+h), (a, b+h) corners."""
    return polygon([(a, b), (a + width, b), (a + width, b + height), (a, b + height)],
                   radius, segments)


def pill(a, b, width, height, segments=10):
    """Rectangle with fully round short ends, given by its centre."""
    radius, turn = min(width, height) / 2, np.linspace(0, math.pi, 2 * segments + 1)
    reach = max(width, height) / 2 - radius
    end = np.stack([radius * np.cos(turn), radius * np.sin(turn) + reach], axis=1)
    if reach < 1e-6:
        return circle(a, b, radius, 4 * segments)
    points = np.vstack([end, -end])
    return (points if height > width else points[:, ::-1]) + [a, b]


def arc(p0, p1, bulge, count=24):
    """Open arc from p0 to p1.  `bulge` is the height of the middle above the
    chord, positive towards the left of the direction p0 to p1 (a right, b up)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    if abs(bulge) < 1e-9:
        return np.linspace(p0, p1, count + 1)
    chord = np.linalg.norm(p1 - p0)
    along = (p1 - p0) / chord
    normal = np.array([-along[1], along[0]])
    radius = (chord * chord / 4 + bulge * bulge) / (2 * abs(bulge))
    side = math.copysign(1, bulge)
    half = math.asin(min(1.0, chord / 2 / radius))
    if abs(bulge) > radius:
        half = math.pi - half
    centre = (p0 + p1) / 2 + normal * (bulge - side * radius)
    turns = np.linspace(-half, half, count + 1)
    return np.array([centre + radius * (along * math.sin(t) + normal * side * math.cos(t))
                     for t in turns])


def spline(points, closed=True, count=8):
    """Catmull-Rom curve through the points, `count` steps per span."""
    points = np.asarray(points, float)
    if not closed:
        points = np.vstack([2 * points[0] - points[1], points, 2 * points[-1] - points[-2]])
    total = len(points) if closed else len(points) - 3
    result = []
    for index in range(total):
        if closed:
            p0, p1, p2, p3 = (points[(index + k - 1) % len(points)] for k in range(4))
        else:
            p0, p1, p2, p3 = points[index:index + 4]
        for step in range(count):
            t = step / count
            result.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    if not closed:
        result.append(points[-2])
    return np.array(result)


def mirror(half, a):
    """Complete an open half outline (top to bottom) at the axis `a`."""
    half = np.asarray(half, float)
    other = half[::-1] * [-1, 1] + [2 * a, 0]
    return clean(np.vstack([half, other]))


def from_widths(table, a, count=5):
    """Smooth symmetrical outline from [(b, half width), ...], top to bottom; the first
    and the last half width are 0.  `a` is the middle line."""
    return mirror(spline([(a - half, b) for b, half in table], closed=False, count=count), a)


def flip(shape, a=None, b=None):
    """Mirrored copy at the line first axis = a and/or second axis = b."""
    points = np.asarray(shape, float).copy()
    if a is not None:
        points[:, 0] = 2 * a - points[:, 0]
    if b is not None:
        points[:, 1] = 2 * b - points[:, 1]
    return points


def move(shape, da=0.0, db=0.0, scale=1.0, turn=0.0):
    """Scale and turn (degrees) around the middle of the bounding box, then shift."""
    points = np.asarray(shape, float)
    middle = (points.min(0) + points.max(0)) / 2
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    scale = np.asarray(scale, float) * np.ones(2)
    return ((points - middle) * scale) @ np.array([[c, s], [-s, c]]) + middle + [da, db]


def resample(shape, count, closed=True, start=None):
    """`count` points at equal distances along the outline; starts at the point
    nearest to `start` so that several outlines can be lofted together."""
    points = np.asarray(shape, float)
    if closed:
        if start is not None:
            index = int(np.argmin(np.linalg.norm(points - start, axis=1)))
            points = np.roll(points, -index, axis=0)
        points = np.vstack([points, points[:1]])
    lengths = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    wanted = np.linspace(0, lengths[-1], count + 1)[:-1] if closed \
        else np.linspace(0, lengths[-1], count)
    return np.stack([np.interp(wanted, lengths, points[:, k]) for k in (0, 1)], axis=1)


def normals(shape):
    """Outward normal and mitre length factor at every point."""
    points = np.asarray(shape, float)
    side = math.copysign(1, area(points))
    before = points - np.roll(points, 1, axis=0)
    after = np.roll(before, -1, axis=0)
    before = before / np.linalg.norm(before, axis=1, keepdims=True)
    after = after / np.linalg.norm(after, axis=1, keepdims=True)
    first = np.stack([before[:, 1], -before[:, 0]], axis=1) * side
    second = np.stack([after[:, 1], -after[:, 0]], axis=1) * side
    middle = first + second
    middle /= np.maximum(np.linalg.norm(middle, axis=1, keepdims=True), 1e-9)
    mitre = 1 / np.maximum((middle * first).sum(1), 0.25)
    return middle, mitre


def offset(shape, distance, check=True):
    """Outline moved outwards (negative: inwards), point by point, so it lofts to
    the original.  Raises when an inset is larger than a corner radius allows."""
    points = np.asarray(shape, float)
    direction, mitre = normals(points)
    distance = np.asarray(distance, float) * np.ones(len(points))
    moved = points + direction * (mitre * distance)[:, None]
    if check:
        old = np.roll(points, -1, axis=0) - points
        new = np.roll(moved, -1, axis=0) - moved
        folded = (old * new).sum(1) < -1e-9
        if folded.any():
            a, b = points[int(np.argmax(folded))]
            raise ValueError(f"offset {distance.min():g}..{distance.max():g} mm folds the outline "
                             f"near ({a:.1f}, {b:.1f}); use a larger corner radius there")
    return moved


def matched(inner, outer, centre=None):
    """The inner outline with one point for every point of the outer one, on the same
    ray from the centre, so that the two can be lofted.  Both must be star-shaped seen
    from the centre (every rounded rectangle is)."""
    inner, outer = np.asarray(inner, float), np.asarray(outer, float)
    centre = (outer.min(0) + outer.max(0)) / 2 if centre is None else np.asarray(centre, float)
    first, second = inner - centre, np.roll(inner, -1, axis=0) - centre
    result = []
    for direction in outer - centre:
        # direction * t = first + (second - first) * u
        side = second - first
        cross = direction[0] * side[:, 1] - direction[1] * side[:, 0]
        cross = np.where(np.abs(cross) < 1e-12, 1e-12, cross)
        t = (first[:, 0] * side[:, 1] - first[:, 1] * side[:, 0]) / cross
        u = (first[:, 0] * direction[1] - first[:, 1] * direction[0]) / cross
        good = (t > 0) & (u >= -1e-9) & (u <= 1 + 1e-9)
        result.append(centre + direction * t[good].min())
    return np.array(result)


def fit(shape, a=None, b=None):
    """Stretch an outline to exact limits: a=(low, high), b=(low, high)."""
    points = np.asarray(shape, float).copy()
    for axis, limits in enumerate((a, b)):
        if limits is not None:
            low, high = points[:, axis].min(), points[:, axis].max()
            points[:, axis] = limits[0] + (points[:, axis] - low) * (limits[1] - limits[0]) \
                / (high - low)
    return points


def stroke(points, width, closed=False):
    """Outline(s) of a drawn line of the given width: one outline when open, the
    outer and the inner one when closed (use both with even-odd filling)."""
    points = np.asarray(points, float)
    keep = np.concatenate([[True], np.linalg.norm(np.diff(points, axis=0), axis=1) > 1e-5])
    points = points[keep]
    if closed and np.linalg.norm(points[0] - points[-1]) < 1e-5:
        points = points[:-1]
    if closed:
        return [offset(points, width / 2, False), offset(points, -width / 2, False)]
    tangent = np.diff(points, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    first = np.vstack([tangent[:1], tangent])
    second = np.vstack([tangent, tangent[-1:]])
    middle = first + second
    middle /= np.maximum(np.linalg.norm(middle, axis=1, keepdims=True), 1e-9)
    side = np.stack([-middle[:, 1], middle[:, 0]], axis=1)
    half = width / 2 / np.maximum((middle * first).sum(1), 0.5)[:, None]
    return [np.vstack([points + side * half, (points - side * half)[::-1]])]


# --------------------------------------------------------------------------
# SVG drawings of this repository

_TOKEN = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def _matrix(text):
    result = np.eye(3)
    for name, values in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        v = [float(x) for x in re.split(r"[\s,]+", values.strip())]
        step = np.eye(3)
        if name == "translate":
            step[0, 2], step[1, 2] = v[0], v[1] if len(v) > 1 else 0
        elif name == "scale":
            step[0, 0], step[1, 1] = v[0], v[1] if len(v) > 1 else v[0]
        elif name == "rotate":
            c, s = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            step[:2, :2] = [[c, -s], [s, c]]
            if len(v) == 3:
                shift, back = np.eye(3), np.eye(3)
                shift[:2, 2], back[:2, 2] = v[1:], [-v[1], -v[2]]
                step = shift @ step @ back
        elif name == "matrix":
            step[:2] = [[v[0], v[2], v[4]], [v[1], v[3], v[5]]]
        elif name == "skewX":
            step[0, 1] = math.tan(math.radians(v[0]))
        elif name == "skewY":
            step[1, 0] = math.tan(math.radians(v[0]))
        result = result @ step
    return result


def _svg_arc(p0, rx, ry, turn, large, sweep, p1, steps):
    if rx == 0 or ry == 0:
        return [p1]
    phi = math.radians(turn)
    c, s = math.cos(phi), math.sin(phi)
    d = (p0 - p1) / 2
    x, y = c * d[0] + s * d[1], -s * d[0] + c * d[1]
    rx, ry = abs(rx), abs(ry)
    grow = (x / rx) ** 2 + (y / ry) ** 2
    if grow > 1:
        rx, ry = rx * math.sqrt(grow), ry * math.sqrt(grow)
    top = max(0.0, (rx * ry) ** 2 - (rx * y) ** 2 - (ry * x) ** 2)
    factor = math.sqrt(top / ((rx * y) ** 2 + (ry * x) ** 2)) * (-1 if large == sweep else 1)
    cx, cy = factor * rx * y / ry, -factor * ry * x / rx
    first = math.atan2((y - cy) / ry, (x - cx) / rx)
    span = math.atan2((-y - cy) / ry, (-x - cx) / rx) - first
    if sweep and span < 0:
        span += 2 * math.pi
    if not sweep and span > 0:
        span -= 2 * math.pi
    middle = (p0 + p1) / 2
    result = []
    count = max(2, int(abs(span) / (math.pi / 2) * steps + 0.99))
    for index in range(1, count + 1):
        t = first + span * index / count
        ex, ey = rx * math.cos(t) + cx, ry * math.sin(t) + cy
        result.append(np.array([c * ex - s * ey, s * ex + c * ey]) + middle)
    return result


def path(d, steps=6):
    """Subpaths of SVG path data as [(points, closed), ...]; curves in `steps`."""
    tokens = _TOKEN.findall(d)
    result, current, index = [], [], 0
    point = start = np.zeros(2)
    control, command = None, None

    def number():
        nonlocal index
        index += 1
        return float(tokens[index - 1])

    def pair(base):
        x = number()
        return np.array([x, number()]) + base

    while index < len(tokens):
        if tokens[index].isalpha():
            command = tokens[index]
            index += 1
        kind, relative = command.upper(), command.islower()
        base = point if relative else np.zeros(2)
        if kind == "Z":
            if current:
                result.append((np.array(current), True))
            current, point, control = [], start, None
            continue
        if kind == "M":
            if len(current) > 1:
                result.append((np.array(current), False))
            point = start = pair(base)
            current, control = [point], None
            command = "l" if relative else "L"
            continue
        if not current:
            current = [point]
        if kind == "L":
            point, control = pair(base), None
            current.append(point)
        elif kind == "H":
            point, control = np.array([number() + base[0], point[1]]), None
            current.append(point)
        elif kind == "V":
            point, control = np.array([point[0], number() + base[1]]), None
            current.append(point)
        elif kind in "CS":
            if kind == "C":
                c1 = pair(base)
            else:
                c1 = 2 * point - control if control is not None and previous in "CS" else point
            c2, end = pair(base), None
            end = pair(base)
            for step in range(1, steps + 1):
                t = step / steps
                current.append((1 - t) ** 3 * point + 3 * (1 - t) ** 2 * t * c1
                               + 3 * (1 - t) * t * t * c2 + t ** 3 * end)
            point, control = end, c2
        elif kind in "QT":
            if kind == "Q":
                c1 = pair(base)
            else:
                c1 = 2 * point - control if control is not None and previous in "QT" else point
            end = pair(base)
            for step in range(1, steps + 1):
                t = step / steps
                current.append((1 - t) ** 2 * point + 2 * (1 - t) * t * c1 + t * t * end)
            point, control = end, c1
        elif kind == "A":
            rx, ry, turn, large, sweep = number(), number(), number(), number(), number()
            end = pair(base)
            current.extend(_svg_arc(point, rx, ry, turn, bool(large), bool(sweep), end, steps))
            point, control = end, None
        previous = kind
    if len(current) > 1:
        result.append((np.array(current), False))
    return result


class Drawing:
    """Shapes of one SVG drawing, converted to mm.

    scale   drawing units per mm
    origin  drawing coordinates of the device's x = 0, y = 0
    """

    def __init__(self, filename, scale, origin):
        self.root = ET.parse(filename).getroot()
        self.scale, self.origin = scale, np.asarray(origin, float)
        self.parents = {child: parent for parent in self.root.iter() for child in parent}
        self.ids = {e.get("id"): e for e in self.root.iter() if e.get("id")}

    def _world(self, element):
        result = np.eye(3)
        while element is not None:
            result = _matrix(element.get("transform")) @ result
            element = self.parents.get(element)
        return result

    def _attribute(self, element, name, default=None):
        while element is not None:
            if element.get(name) is not None:
                return element.get(name)
            element = self.parents.get(element)
        return default

    def shapes(self, identifier, steps=6):
        """Everything drawn under an id: dicts with `lines` [(points, closed)] in
        mm, `fill`, `stroke` and `width` (mm)."""
        result = []
        for element in self.ids[identifier].iter():
            tag = element.tag.split("}")[-1]
            get = lambda name: float(element.get(name, 0))
            if tag == "path":
                lines = path(element.get("d"), steps)
            elif tag == "rect":
                radius = float(element.get("rx", element.get("ry", 0)))
                lines = [(rect(get("x"), get("y"), get("width"), get("height"), radius), True)]
            elif tag == "circle":
                lines = [(circle(get("cx"), get("cy"), get("r"), 32), True)]
            elif tag == "ellipse":
                lines = [(ellipse(get("cx"), get("cy"), get("rx"), get("ry"), 32), True)]
            elif tag in ("polygon", "polyline"):
                values = [float(v) for v in re.split(r"[\s,]+", element.get("points").strip())]
                lines = [(np.array(values).reshape(-1, 2), tag == "polygon")]
            elif tag == "line":
                lines = [(np.array([[get("x1"), get("y1")], [get("x2"), get("y2")]]), False)]
            else:
                continue
            matrix = self._world(element)
            lines = [((np.c_[points, np.ones(len(points))] @ matrix.T[:, :2] - self.origin)
                      / self.scale, closed) for points, closed in lines]
            width = float(self._attribute(element, "stroke-width", "1"))
            width *= math.sqrt(abs(np.linalg.det(matrix[:2, :2]))) / self.scale
            result.append({"lines": lines, "fill": self._attribute(element, "fill", "black"),
                           "stroke": self._attribute(element, "stroke", "none"),
                           "width": width, "id": element.get("id")})
        return result

    def outline(self, identifier, steps=6):
        """The first closed outline under an id, in mm."""
        for item in self.shapes(identifier, steps):
            for points, closed in item["lines"]:
                if len(points) > 2:
                    return clean(points)
        raise KeyError(identifier)

    def ink(self, identifier, colours=None, steps=4):
        """Filled and stroked shapes under an id as a list of glyphs; every glyph
        is a list of outlines for even-odd filling.  `colours` limits the result to
        these fill or stroke values (for instance only the icon, not its button)."""
        glyphs = []
        for item in self.shapes(identifier, steps):
            if item["fill"] != "none" and (colours is None or item["fill"] in colours):
                glyph = [clean(points) for points, _ in item["lines"] if len(points) > 2]
                if glyph:
                    glyphs.append(glyph)
            if item["stroke"] != "none" and (colours is None or item["stroke"] in colours):
                glyphs.extend(stroke(points, item["width"], closed)
                              for points, closed in item["lines"])
        return glyphs


def place(glyphs, centre=None, height=None, scale=None):
    """Move and scale a list of glyphs together (bounding box centre, height)."""
    everything = np.vstack([outline for glyph in glyphs for outline in glyph])
    low, high = everything.min(0), everything.max(0)
    if height is not None:
        scale = height / (high[1] - low[1])
    scale = 1.0 if scale is None else scale
    middle = (low + high) / 2
    centre = middle if centre is None else np.asarray(centre, float)
    return [[(outline - middle) * scale + centre for outline in glyph] for glyph in glyphs]
