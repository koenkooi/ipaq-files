"""Curved shells, openings with rounded lips, dishes and button caps: part of `Kit`.

A shell is not a slab with rounded edges.  It is described by how it is cut: the outline
at its widest level, the outline of the flat face in front and behind, and how full the
curve between them is.  All of these may differ round the device, so a side can be a
half circle where the end is nearly flat with a sharp lip.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math

import bpy
import numpy as np

import outline as ol

SIDES = {"front": ("z", 1), "back": ("z", -1), "left": ("x", -1), "right": ("x", 1),
         "top": ("y", -1), "bottom": ("y", 1)}


def smooth(value, low, high):
    """0 below low, 1 above high, with a smooth change between; for blending."""
    t = np.clip((np.asarray(value, float) - low) / (high - low), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def _curve(inward, rise, power, steps):
    """Quarter of a superellipse from (0, 0), steep, to (inward, rise), level.
    Returns `steps` + 1 points spread by length and by change of direction."""
    turn = np.linspace(0, math.pi / 2, 400)
    a = max(inward, 1e-6) * (1 - np.cos(turn) ** (2 / power))
    b = max(rise, 1e-6) * np.sin(turn) ** (2 / power)
    da, db = np.diff(a), np.diff(b)
    length = np.hypot(da, db)
    angle = np.unwrap(np.arctan2(da, db))
    bend = np.abs(np.diff(angle, prepend=angle[0]))
    way = np.cumsum(0.4 * length / length.sum() + 0.6 * bend / max(bend.sum(), 1e-9))
    way = np.concatenate([[0], way / way[-1]])
    wanted = np.linspace(0, 1, steps + 1)
    return np.stack([np.interp(wanted, way, a) / max(inward, 1e-6),
                     np.interp(wanted, way, b) / max(rise, 1e-6)], axis=1)


class Surfaces:
    """Methods of `kit.Kit`."""

    def shell(self, name, outline, waist, front, back, material="silver", steps=14, land=0.0,
              cell=3.0, bow=None):
        """Body with a continuous curve from its widest level to the front and to the back.

        outline  (x, y) points at the widest level
        waist    z of the widest level: number, or function(points) for a wavy one
        front, back   (face, level, power) of each half:
                 face   outline of the flat face; its distance from `outline` says how far the
                        curve reaches inwards, 7 mm at a round side, 0.5 mm at a steep end
                 level  z of the face
                 power  2 is an ellipse, 2.4 blends into the face without a visible line,
                        4 is boxy; number or function(points) -> one value per point
        land     straight part at the waist, mm along z
        cell     size of the cells of the faces, for `bow` and `warp`
        bow      function(x, y) -> how far the FRONT is lower there (mm), a crowned face; it
                 fades out towards the waist.  For the back use `warp`."""
        outline = ol.positive(outline)
        count = len(outline)
        middle = np.asarray(waist(outline) if callable(waist) else waist, float) * np.ones(count)
        halves = []
        for face, level, power in (back, front):
            face = ol.matched(face, outline)
            power = np.asarray(power(outline) if callable(power) else power, float) * np.ones(count)
            foot = middle + (land / 2 if level > middle.mean() else -land / 2)
            reach = np.linalg.norm(outline - face, axis=1)
            rows = np.empty((steps + 1, count, 3))
            cache = {}
            for i in range(count):
                key = (round(reach[i], 2), round(abs(level - foot[i]), 2), round(power[i], 2))
                if key not in cache:
                    cache[key] = _curve(*key, steps)
                part = cache[key]
                rows[:, i, :2] = outline[i] + (face[i] - outline[i]) * part[:, :1]
                rows[:, i, 2] = foot[i] + (level - foot[i]) * part[:, 1]
            halves.append(rows)
        lower, upper = halves
        rows = np.vstack([lower[::-1], upper if land else upper[1:]])
        thing = self.loft(name, [(row[:, :2], row[:, 2]) for row in rows], "z", material)
        self.grid(thing, cell)
        if bow:
            top, base = front[1], float(middle.mean())

            def lower_front(points):
                share = np.clip((points[:, 2] - base) / (top - base), 0, 1) ** 2
                points[:, 2] -= share * bow(points[:, 0], points[:, 1])
                return points
            self.warp(thing, lower_front)
        return thing

    def trim(self, target, side, curve, bulge=None, material=None, rows=16):
        """Cut a body off with a curved surface, as the end of a shell: the edge stays crisp
        all the way round, which a blended shell cannot do.

        curve   points of the cut as you look at the front (or at the outline axes of the
                end's neighbour): for "top" and "bottom" (x, y), for "left" and "right" (x, y)
                as well; from one border of the body to the other, past both
        bulge   function(z, across) -> how much deeper the cut is at that height (mm); `across`
                is the array of the curve's other coordinate
        rows    number of steps in height, or the heights themselves"""
        axis, sign = SIDES[side]
        across = 0 if axis == "y" else 1
        curve = np.asarray(curve, float)
        curve = curve[np.argsort(curve[:, across], kind="stable")]
        if (np.diff(curve[:, across]) <= 0).any():
            raise ValueError("the curve of a trim must not turn back")
        far = (max if sign > 0 else min)(curve[:, 1 - across]) + sign * 40
        ends = curve[[-1, 0]].copy()
        ends[:, 1 - across] = far
        rings = []
        if np.isscalar(rows):
            rows = np.linspace(-1.0, self.size[2] + 1.0, rows + 1)
        for z in rows:
            line = curve.copy()
            line[:, 1 - across] -= sign * (bulge(z, curve[:, across]) if bulge else 0.0)
            rings.append((np.vstack([line, ends]), z))
        return self.cut(target, self.loft("trim", rings, "z",
                                          material or target.data.materials[0].name))

    def levels(self, target, shape, side):
        """Level of the target's surface at each point of an outline; points beside the
        target get the level of their nearest neighbour that hits."""
        from mathutils import Vector
        axis, sign = SIDES[side]
        tree = self._tree(target)
        start = self.world(self.lift(shape, 1000.0 * sign, axis))
        way = Vector(self.world(self.lift(shape[:1], 0, axis))[0] - start[0]).normalized()
        result = np.full(len(shape), np.nan)
        for index, point in enumerate(start):
            hit = tree.ray_cast(Vector(point), way)[0]
            if hit is not None:
                result[index] = self.flat(self.device(np.array([hit])), axis)[1][0]
        good = np.nonzero(~np.isnan(result))[0]
        if not len(good):
            raise ValueError(f"nothing of {target.name} below the outline")
        for index in np.nonzero(np.isnan(result))[0]:
            nearest = np.linalg.norm(shape[good] - shape[index], axis=1).argmin()
            result[index] = result[good[nearest]]
        return result

    def opening(self, target, shape, side, floor=None, depth=None, lip=0.3, draft=0.0, corner=0.2,
                material=None, floor_material=None, steps=5, keep_level=False):
        """Recess with a rounded lip that follows a curved surface.

        floor      level of the floor (device mm), or
        depth      depth below the surface at every point (the floor follows the surface)
        lip        radius of the rounded edge; the outline is the wall just below it
        draft      how much narrower the floor is than the wall, on each side
        corner     radius between wall and floor
        material   of the wall and floor; default: the target's own (moulded in one piece)
        keep_level measure the surface once, in the middle, instead of at every point"""
        axis, sign = SIDES[side]
        shape = ol.positive(shape)
        outer = ol.offset(shape, lip) if lip else shape
        level = self.levels(target, outer, side)
        if keep_level:
            level = np.full(len(shape), np.median(level))
        end = level - sign * depth if depth is not None else np.full(len(shape), float(floor))
        if material is None:
            material = target.data.materials[0].name
        rings = [(ol.offset(shape, lip * 0.8) if lip else shape, level + sign * 12)]
        for turn in np.linspace(math.radians(12), math.pi / 2, steps) if lip else ():
            rings.append((ol.offset(shape, lip * (1 - math.sin(turn))),
                          level - sign * lip * (1 - math.cos(turn))))
        if not lip:
            rings.append((shape, level))
        height = np.abs(level - end) - lip
        corner = min(corner, 0.8 * float(height.min()))
        if corner > 0:
            for turn in np.linspace(0, math.pi / 2, steps):
                share = 1 - corner * (1 - math.sin(turn)) / height
                rings.append((ol.offset(shape, -draft * share - corner * (1 - math.cos(turn))),
                              end + sign * corner * (1 - math.sin(turn))))
        else:
            rings.append((ol.offset(shape, -draft), end))
        if sign > 0:
            rings = rings[::-1]
        tool = self.loft("opening", rings, axis, material)
        if floor_material:
            slot = len(tool.data.materials)
            tool.data.materials.append(self.material(floor_material))
            tool.data.polygons[-2 if sign > 0 else -1].material_index = slot
        return self.cut(target, tool)

    def dish(self, target, centre, radius, depth, side="front", lip=0.4, power=2.0, count=72,
             material=None, squeeze=(1.0, 1.0)):
        """Shallow round hollow in a surface, as round a button: `radius` to the start of
        the lip, `depth` in the middle.  power 2 is a bowl, 4 has a flatter floor."""
        axis, sign = SIDES[side]
        circle = ol.positive(ol.circle(0, 0, 1.0, count)) * squeeze
        outer = circle * (radius + lip) + centre
        level = self.levels(target, outer, side)
        rings = [(circle * (radius + 0.8 * lip) + centre, level + sign * 12)]
        slope = power * depth / radius                     # of the bowl at its edge
        for t in np.linspace(0.08, 1, 6):                  # lip: level at the outside, then bends in
            rings.append((circle * (radius + lip * (1 - t)) + centre,
                          level - sign * slope * lip * t * t / 2))
        start = slope * lip / 2
        middle = float(np.mean(level))
        for t in np.linspace(0, 1, 11)[1:]:
            r = radius * math.cos(t * math.pi / 2) if t < 1 else radius * 0.02
            share = (r / radius) ** power
            rings.append((circle * r + centre,
                          (level - middle) * (r / radius) + middle
                          - sign * (start + depth * (1 - share))))
        if sign > 0:
            rings = rings[::-1]
        tool = self.loft("dish", rings, axis, material or target.data.materials[0].name)
        return self.cut(target, tool)

    def cap(self, name, shape, side, base, top, material="chrome", edge=0.3, crown=0.0, rim=0.0,
            follow=None, steps=5, rows=9):
        """Button with a curved top.

        shape    outline, star-shaped seen from its middle
        base, top   levels of the foot and of the highest part of the edge
        edge     radius of the rounded edge
        crown    height of the middle above the edge; negative: dished
        rim      width of a level border before a dished middle starts, mm
        follow   object whose surface the top runs parallel to: `top` is then the height above
                 that surface"""
        axis, sign = SIDES[side]
        shape = ol.positive(shape)
        centre = (shape.min(0) + shape.max(0)) / 2
        inner = ol.offset(shape, -edge)
        if follow is not None:
            surface = self.levels(follow, inner, side)
            middle = self.level(follow, centre, side)
        else:
            surface, middle = np.zeros(len(shape)), 0.0
        rings = [(shape, np.full(len(shape), float(base)))]
        for turn in np.linspace(0, math.pi / 2, steps + 1):
            rings.append((ol.offset(shape, -edge * (1 - math.cos(turn))),
                          surface + top - sign * edge * (1 - math.sin(turn))))
        reach = float(np.linalg.norm(inner - centre, axis=1).min())
        begin = max(0.0, 1 - rim / reach)
        shares = [1 - (k / rows) ** 1.0 for k in range(1, rows)] + [0.03]
        if rim:
            shares = sorted({*shares, begin, begin - 0.04}, reverse=True)
        for share in shares:
            level = surface * share + middle * (1 - share) + top
            t = min(1.0, share / begin) if begin else 1.0
            if crown > 0:
                level = level + sign * crown * (1 - share ** 2)
            elif crown < 0:
                level = level + sign * crown * (1 - t * t) ** 1.5
            rings.append((centre + (inner - centre) * share, level))
        if sign < 0:
            rings = rings[::-1]
        return self.loft(name, rings, axis, material)

    def panel(self, target, shape, side, name, inner, gap=0.15, material=None):
        """Cut a piece out of a shell as a part of its own, with air round it.

        shape    outline of the gap's middle; inner: level of the underside of the piece
        gap      width of the air gap; it is as deep as the piece is thick"""
        axis, sign = SIDES[side]
        shape = ol.positive(shape)
        reach = {"z": self.size[2], "x": self.size[0], "y": self.size[1]}[axis]
        outside = reach + 30 if sign > 0 else -30
        low, high = sorted((inner, outside))
        piece = self.copy(target, name)
        tool = self.prism("tool", ol.offset(shape, -gap / 2), axis, low, high)
        self._boolean(piece, tool, "INTERSECT")
        self.remove(tool)
        deeper = inner - sign * 0.1
        low, high = sorted((deeper, outside))
        self.cut(target, self.prism("tool", ol.offset(shape, gap / 2), axis, low, high, "dark"))
        return self.recolour(piece, material) if material else piece

    def shift(self, thing, dx=0.0, dy=0.0, dz=0.0):
        """Move an object that is not a part yet."""
        return self.warp(thing, lambda points: points + [dx, dy, dz])

    def cage(self, name, points, faces, material="silver", levels=3, creases=()):
        """Subdivision surface from a coarse closed cage in device mm.

        creases  [((i, j), 0..1), ...]: edges between two cage points that stay sharper"""
        thing = self._object(name, points, faces, material)
        if creases:
            sharp = thing.data.attributes.new("crease_edge", "FLOAT", "EDGE")
            index = {tuple(sorted(e.vertices)): e.index for e in thing.data.edges}
            for pair, value in creases:
                sharp.data[index[tuple(sorted(pair))]].value = value
        modifier = thing.modifiers.new("s", "SUBSURF")
        modifier.levels = modifier.render_levels = levels
        graph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(graph))
        thing.modifiers.clear()
        old, thing.data = thing.data, mesh
        bpy.data.meshes.remove(old)
        return thing
