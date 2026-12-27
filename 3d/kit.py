"""Modelling kit for the 3D handhelds.  Runs inside Blender.

A device module describes a handheld in DEVICE COORDINATES, in mm:

    x  from the left edge to the right, seen from the front
    y  from the top edge down
    z  from the back plane (0) out to the front

Solids are closed meshes.  They are built from outlines (outline.py), cut and
joined with boolean operations, and then collected in named PARTS, the nodes of
the GLB file.  `Kit.save` checks the meshes, sets the origin of every part, scales
to metres and writes the file: +Y up, the screen towards +Z, the origin in the
middle of the closed body.

Curved bodies, openings with rounded lips, dishes and button caps are in surface.py, the
materials in finish.py; all their functions are methods of `Kit` as well.

Outlines use the two device axes that remain, in alphabetical order:
(x, y) for solids along z, (y, z) along x and (x, z) along y.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math
import os
import tempfile
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon
from mathutils.interpolate import poly_3d_calc

import bake as baking
import finish
import glb
import outline as ol
import surface

# side -> axis along the view, sign of the outward direction on that axis
SIDES = {"front": ("z", 1), "back": ("z", -1), "left": ("x", -1), "right": ("x", 1),
         "top": ("y", -1), "bottom": ("y", 1)}
# side -> outline coordinates (a, b) of one step to the right and one step up, as
# somebody reads them who looks at that side.  The ends are read with the front up,
# the long sides with the top end up.
READING = {"front": ((1, 0), (0, -1)), "back": ((-1, 0), (0, -1)),
           "left": ((0, 1), (-1, 0)), "right": ((0, -1), (-1, 0)),
           "top": ((-1, 0), (0, 1)), "bottom": ((1, 0), (0, 1))}

# "helvetica": the same widths and nearly the same letters as Helvetica and Arial, the usual
# type on cases and labels
FONTS = {"sans": "OpenSans_Regular.ttf", "sans-bold": "OpenSans_Bold.ttf",
         "sans-condensed": "OpenSans_CondBold.ttf", "round": "Comfortaa_Bold.ttf",
         "mukta": "Mukta_Regular.ttf", "helvetica": "LiberationSans-Regular.ttf",
         "helvetica-bold": "LiberationSans-Bold.ttf",
         "helvetica-italic": "LiberationSans-Italic.ttf"}
# where they are looked for, after $IPAQ_FONTS
FONT_FOLDERS = ("/Library/Fonts", "~/Library/Fonts", "~/.fonts", "/usr/share/fonts/truetype/liberation",
                "/System/Library/Fonts", "/System/Library/Fonts/Supplemental")


class Kit(surface.Surfaces):
    def __init__(self, name, size, description=""):
        """name: node name of the whole device, size: published (W, H, D) in mm."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name, self.size, self.description = name, tuple(size), description
        self.materials, self.parts, self.clips = {}, {}, {}
        self.references, self.sheets, self.fonts = {}, set(), {}
        self.root = {"parent": None, "pivot": (size[0] / 2, size[1] / 2, size[2] / 2)}

    # ---------------------------------------------------------------- basics

    def world(self, points):
        """Device mm to Blender mm (Z up, the front looks along -Y)."""
        p = np.asarray(points, float)
        w, h, d = self.size
        return np.stack([p[..., 0] - w / 2, d / 2 - p[..., 2], h / 2 - p[..., 1]], axis=-1)

    def device(self, points):
        p = np.asarray(points, float)
        w, h, d = self.size
        return np.stack([p[..., 0] + w / 2, h / 2 - p[..., 2], d / 2 - p[..., 1]], axis=-1)

    @staticmethod
    def lift(shape, level, axis):
        """Outline points plus a level (number or one per point) to device points."""
        shape = np.asarray(shape, float)
        level = np.asarray(level, float) * np.ones(len(shape))
        a, b = shape.T
        return np.stack({"z": (a, b, level), "x": (level, a, b), "y": (a, level, b)}[axis], axis=1)

    @staticmethod
    def flat(points, axis):
        """Inverse of `lift`: (outline points, levels)."""
        p = np.asarray(points, float)
        order = {"z": (0, 1, 2), "x": (1, 2, 0), "y": (0, 2, 1)}[axis]
        return p[:, order[:2]], p[:, order[2]]

    def material(self, name, colour=None, metallic=None, roughness=None, alpha=None, emit=None,
                 image=None, like=None, **changes):
        """Material by name, see finish.py for the standard ones and for the keys.

        material("silver")                                  the standard one
        material("silver", like="silver", colour="#b0b2b5") the same with another colour
        material("plate", like="pebble", pebble=(0.9, 0.06), edge=0.25)     a new one
        material("plain", like="silver", flakes=None)      without the flakes of the other
        material("lens", "#3c3a36", 0.0, 0.25)              plain: colour, metallic, roughness"""
        given = {"colour": colour, "metallic": metallic, "roughness": roughness, "alpha": alpha,
                 "emit": emit}
        given = {key: value for key, value in given.items() if value is not None}
        given.update(changes)
        if not given and like is None:
            if name in self.materials:
                return self.materials[name]
            if name not in finish.FINISHES:
                raise ValueError(f"no material {name}; standard ones: {', '.join(finish.FINISHES)}")
            like = name
        if like is None and "colour" not in given:
            like = name
        if like is None:
            base = {**finish.PLAIN, "metallic": 0.0, "roughness": 0.5}
            if (alpha is not None and alpha < 1) or emit:
                base = {"metallic": 0.0, "roughness": 0.5}
        elif like in self.materials:
            base = finish.of(self.materials[like])
        else:
            base = finish.FINISHES[like]
        recipe = {key: value for key, value in {**base, **given}.items() if value is not None}
        material = self.materials.get(name) or bpy.data.materials.new(name)
        self.materials[name] = material
        if image:
            recipe["picture"] = True
        finish.remember(material, recipe)
        if image:
            self._picture(material, recipe, image)
        material.use_backface_culling = True          # solids are closed: single-sided
        if recipe.get("alpha", 1.0) < 1:
            material.surface_render_method = "BLENDED"
        return material

    @staticmethod
    def _picture(material, recipe, image):
        """Dark face with a glowing picture: the display."""
        material.use_nodes = True
        nodes = material.node_tree.nodes
        shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = (*finish.linear(recipe["colour"]), 1)
        shader.inputs["Metallic"].default_value = 0.0
        shader.inputs["Roughness"].default_value = recipe["roughness"]
        texture = nodes.new("ShaderNodeTexImage")
        texture.image, texture.interpolation = image, "Closest"
        texture.extension = "EXTEND"
        material.node_tree.links.new(texture.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 1.0

    def _object(self, name, points, faces, material, sheet=False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(p) for p in self.world(points)], [], [tuple(f) for f in faces])
        mesh.materials.append(self.material(material))
        mesh.validate()
        thing = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(thing)
        if sheet:
            self.sheets.add(thing.name)
        elif self._volume(mesh) < 0:
            mesh.flip_normals()
        return thing

    @staticmethod
    def _volume(mesh):
        mesh.calc_loop_triangles()
        points = np.array([v.co for v in mesh.vertices])
        triangles = np.array([t.vertices for t in mesh.loop_triangles])
        a, b, c = (points[triangles[:, k]] for k in range(3))
        return float((a * np.cross(b, c)).sum() / 6)

    def points(self, thing):
        """Device coordinates of all vertices of an object."""
        return self.device(np.array([v.co for v in thing.data.vertices]))

    def move_points(self, thing, points):
        world = self.world(points)
        thing.data.vertices.foreach_set("co", world.astype(np.float32).ravel())
        thing.data.update()

    def copy(self, thing, name=None):
        other = thing.copy()
        other.data = thing.data.copy()
        other.name = name or thing.name + "-copy"
        bpy.context.scene.collection.objects.link(other)
        if thing.name in self.references:
            self.references[other.name] = self.references[thing.name]
        if thing.name in self.sheets:
            self.sheets.add(other.name)
        return other

    def remove(self, thing):
        self.references.pop(thing.name, None)
        self.sheets.discard(thing.name)
        mesh = thing.data
        bpy.data.objects.remove(thing)
        bpy.data.meshes.remove(mesh)

    # ---------------------------------------------------------------- solids

    def loft(self, name, rings, axis="z", material="silver"):
        """Solid through a stack of outlines.  rings: [(outline, level), ...] with
        the same number of points each (see outline.resample); a level may be an array
        with one value per point.  The first and last ring are closed with a cap."""
        rings = [(np.asarray(shape, float), level) for shape, level in rings]
        count = len(rings[0][0])
        if any(len(shape) != count for shape, _ in rings):
            raise ValueError(f"{name}: rings have {[len(s) for s, _ in rings]} points")
        points = np.vstack([self.lift(shape, level, axis) for shape, level in rings])
        faces = []
        for ring in range(len(rings) - 1):
            for i in range(count):
                j = (i + 1) % count
                a = ring * count
                faces.append((a + i, a + j, a + count + j, a + count + i))
        faces.append(tuple(range(count))[::-1])
        faces.append(tuple(range((len(rings) - 1) * count, len(rings) * count)))
        return self._object(name, points, faces, material)

    def prism(self, name, shape, axis, low, high, material="silver", round_low=0.0, round_high=0.0,
              steps=4, scale=None, grid=None):
        """Outline pulled along an axis from level `low` to `high`, edges rounded.

        round_low, round_high   radius, or (inwards, along the axis) for an ellipse, or
                (outline, along the axis): from the shape to that outline of the flat
                face, for large and uneven roundings
        scale   function (points) -> factor for the inward radius per outline point,
                for bodies whose sides are rounder than their ends
        grid    cut the caps into cells of this size, needed before `warp`"""
        shape = ol.positive(shape)
        factor = np.ones(len(shape)) if scale is None else np.asarray(scale(shape), float)

        def quarter(size, level, direction):
            inwards, along = (size, size) if np.isscalar(size) else size
            if not np.isscalar(inwards):
                flat, turns = ol.matched(inwards, shape), np.linspace(0, math.pi / 2, steps + 1)
                return [(flat + (shape - flat) * math.sin(turn),
                         level + direction * along * (1 - math.cos(turn))) for turn in turns]
            if inwards <= 0 and along <= 0:
                return [(shape, level)]
            result = []
            for step in range(steps + 1):
                turn = math.pi / 2 * step / steps
                result.append((ol.offset(shape, -inwards * (1 - math.sin(turn)) * factor),
                               level + direction * along * (1 - math.cos(turn))))
            return result

        try:
            rings = quarter(round_low, low, 1) + quarter(round_high, high, -1)[::-1]
        except ValueError as error:
            raise ValueError(f"rounded edge of {name}: {error}") from None
        clean = [rings[0]]
        for ring in rings[1:]:
            if abs(ring[1] - clean[-1][1]) > 1e-6 or np.abs(ring[0] - clean[-1][0]).max() > 1e-6:
                clean.append(ring)
        thing = self.loft(name, clean, axis, material)
        return self.grid(thing, grid, axis) if grid else thing

    def tube(self, name, shape, width, axis, low, high, material="dark"):
        """Closed wall that follows an outline, `width` thick, centred on it: the tool
        for seams and grooves (use it with `cut`)."""
        shape = ol.positive(shape)
        outer, inner = ol.offset(shape, width / 2, False), ol.offset(shape, -width / 2, False)
        count = len(shape)
        points = np.vstack([self.lift(s, level, axis) for s, level in
                            ((outer, low), (outer, high), (inner, high), (inner, low))])
        faces = []
        for ring in range(4):
            a, b = ring * count, (ring + 1) % 4 * count
            faces += [(a + i, a + (i + 1) % count, b + (i + 1) % count, b + i)
                      for i in range(count)]
        return self._object(name, points, faces, material)

    def line(self, name, points, width, axis, low, high, material="dark"):
        """Open wall along a line: the tool for an open seam."""
        return self.prism(name, ol.stroke(points, width)[0], axis, low, high, material)

    def revolve(self, name, profile, axis, centre, material="chrome", count=48):
        """Solid of revolution.  profile: [(radius, level), ...] from one end to the
        other; centre: the outline coordinates of the axis."""
        turn = np.arange(count) * 2 * math.pi / count
        points, rows = [], []
        for radius, level in profile:
            if radius < 1e-6:
                rows.append([len(points)] * count)
                points.append(self.lift([centre], level, axis)[0])
            else:
                rows.append(list(range(len(points), len(points) + count)))
                points.extend(self.lift(np.stack([centre[0] + radius * np.cos(turn),
                                                  centre[1] + radius * np.sin(turn)], axis=1),
                                        level, axis))
        faces = []
        for first, second in zip(rows, rows[1:]):
            for i in range(count):
                j = (i + 1) % count
                face = [first[i], first[j], second[j], second[i]]
                face = [v for k, v in enumerate(face) if v != face[k - 1]]
                if len(face) > 2:
                    faces.append(face)
        for row in (rows[0], rows[-1]):
            if row[0] != row[1]:
                faces.append(row if row is rows[-1] else row[::-1])
        return self._object(name, points, faces, material)

    def dome(self, name, centre, radius, side, base, top, material="chrome", edge=0.0, count=48,
             steps=8):
        """Round cap: a cylinder of `edge` mm, then a sphere segment up to `top`."""
        axis, sign = SIDES[side]
        rise = abs(top - base) - edge
        ball = (radius * radius + rise * rise) / (2 * rise)
        limit = math.asin(min(1.0, radius / ball)) if rise <= radius else \
            math.pi - math.asin(radius / ball)
        profile = [(radius, base)]
        for step in range(steps + 1):
            turn = limit * (1 - step / steps)
            profile.append((ball * math.sin(turn) if step < steps else 0.0,
                            top - sign * (ball - ball * math.cos(turn))))
        if edge <= 0:
            profile.pop(0)
        return self.revolve(name, profile, axis, centre, material, count)

    def grid(self, thing, step, axis="z"):
        """Cut a solid along a regular grid so that `warp` can bend its flat faces."""
        points = self.points(thing)
        mesh = bmesh.new()
        mesh.from_mesh(thing.data)
        for index in {"z": (0, 1), "x": (1, 2), "y": (0, 2)}[axis]:
            low, high = points[:, index].min(), points[:, index].max()
            for cut in range(1, int((high - low) / step) + 1):
                value = low + cut * (high - low) / (int((high - low) / step) + 1)
                spot = np.array(self.root["pivot"], float)
                spot[index] = value
                direction = np.zeros(3)
                direction[index] = 1
                normal = self.world(spot + direction) - self.world(spot)
                bmesh.ops.bisect_plane(mesh, geom=mesh.verts[:] + mesh.edges[:] + mesh.faces[:],
                                       plane_co=self.world(spot), plane_no=normal, dist=1e-4)
        mesh.to_mesh(thing.data)
        mesh.free()
        thing.data.update()
        return thing

    def warp(self, thing, function):
        """Bend: function(points) gets an (n, 3) array of device points and returns
        the moved points.  Do this before cutting, with a fine enough grid."""
        self.move_points(thing, function(self.points(thing).copy()))
        self.references.pop(thing.name, None)
        return thing

    # ------------------------------------------------------------- booleans

    def _boolean(self, target, tool, operation):
        if target.name not in self.references:
            self.references[target.name] = self._reference(target)
        modifier = target.modifiers.new("b", "BOOLEAN")
        modifier.object, modifier.operation = tool, operation
        modifier.solver, modifier.material_mode = "MANIFOLD", "TRANSFER"
        graph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(target.evaluated_get(graph))
        target.modifiers.clear()
        if not len(mesh.polygons):
            raise ValueError(f"{operation} of {target.name} and {tool.name} leaves nothing; is one "
                             "of them not closed?")
        old, target.data = target.data, mesh
        bpy.data.meshes.remove(old)
        return target

    def cut(self, target, tools, material=None, keep=False):
        """Remove the tools (one or a list) from the target.  The new faces get the
        tool's material, or `material`."""
        for tool in tools if isinstance(tools, (list, tuple)) else [tools]:
            if material:
                tool.data.materials.clear()
                tool.data.materials.append(self.material(material))
            self._boolean(target, tool, "DIFFERENCE")
            if not keep:
                self.remove(tool)
        return target

    def union(self, target, others):
        for other in others if isinstance(others, (list, tuple)) else [others]:
            extra = self.references.get(other.name) or self._reference(other)
            own = self.references.get(target.name) or self._reference(target)
            self.references[target.name] = own + extra
            self._boolean(target, other, "UNION")
            self.remove(other)
        return target

    def common(self, target, tools, keep=False):
        """Keep only what lies inside every tool (one or a list) as well."""
        for tool in tools if isinstance(tools, (list, tuple)) else [tools]:
            self._boolean(target, tool, "INTERSECT")
            if not keep:
                self.remove(tool)
        return target

    def split(self, target, tool, name, keep=False):
        """Cut a solid in two.  The piece inside the tool is returned under `name`;
        the target keeps the rest."""
        inside = self.copy(target, name)
        self._boolean(inside, tool, "INTERSECT")
        self._boolean(target, tool, "DIFFERENCE")
        if not keep:
            self.remove(tool)
        return inside

    def recolour(self, thing, material):
        """Give all faces of an object one material."""
        thing.data.materials.clear()
        thing.data.materials.append(self.material(material))
        thing.data.polygons.foreach_set("material_index", [0] * len(thing.data.polygons))
        return thing

    def repaint(self, thing, material, where, old=None):
        """Another material for a part of the faces.  where: function (x, y, z) of the
        middles of all faces, arrays in device mm, that returns True or False for each;
        old: only faces that have this material now."""
        mesh = thing.data
        names = [m.name for m in mesh.materials]
        if material not in names:
            mesh.materials.append(self.material(material))
            names.append(material)
        count = len(mesh.polygons)
        middle, number = np.empty(count * 3, np.float32), np.empty(count, np.int32)
        mesh.polygons.foreach_get("center", middle)
        mesh.polygons.foreach_get("material_index", number)
        chosen = np.broadcast_to(where(*self.device(middle.reshape(-1, 3)).T), count).astype(bool)
        if old is not None:
            chosen &= number == names.index(old)
        number[chosen] = names.index(material)
        mesh.polygons.foreach_set("material_index", number)
        return thing

    def pocket(self, target, shape, side, floor, material="dark", round_floor=0.0):
        """Recess (or hole) from the outside of `side` down to the level `floor`."""
        axis, sign = SIDES[side]
        beyond = {"z": (0, self.size[2]), "x": (0, self.size[0]), "y": (0, self.size[1])}[axis]
        outside = beyond[1] + 60 if sign > 0 else beyond[0] - 60
        low, high = sorted((floor, outside))
        return self.cut(target, self.prism(
            "pocket", shape, axis, low, high, material,
            round_low=round_floor if sign > 0 else 0, round_high=round_floor if sign < 0 else 0))

    def seam(self, target, shape, side, level, width=0.15, depth=0.4, closed=True):
        """Parting line: a narrow groove along an outline, `depth` below the level."""
        axis, sign = SIDES[side]
        low, high = sorted((level - sign * depth, level + sign * 5))
        tool = self.tube("seam", shape, width, axis, low, high) if closed else \
            self.line("seam", shape, width, axis, low, high)
        return self.cut(target, tool)

    # ---------------------------------------------------------------- print

    def ink(self, name, glyphs, side, level, material="ink", depth=0.0):
        """Print or relief from glyphs (outline.Drawing.ink, or lists of outlines that
        are filled even-odd).  Flat at `level`, or `depth` mm proud with side walls."""
        axis, sign = SIDES[side]
        points, faces = [], []
        for glyph in glyphs:
            loops = [ol.clean(shape) for shape in glyph]
            loops = [shape for shape in loops if len(shape) > 2]
            if not loops:
                continue
            flat = np.vstack(loops)
            triangles = tessellate_polygon([[Vector((a, b, 0)) for a, b in s] for s in loops])
            base = len(points)
            points.extend(self.lift(flat, level + sign * depth, axis))
            for triangle in triangles:
                faces.append(self._outwards([base + i for i in triangle], points, side))
            if depth:
                foot = len(points)
                points.extend(self.lift(flat, level, axis))
                start = 0
                for shape in loops:
                    inside = sum(self._contains(other, shape[0]) for other in loops
                                 if other is not shape) % 2
                    turn = (ol.area(shape) > 0) ^ bool(inside) ^ (sign > 0) ^ (axis == "y")
                    for i in range(len(shape)):
                        j = (i + 1) % len(shape)
                        face = [base + start + i, base + start + j, foot + start + j,
                                foot + start + i]
                        faces.append(face if turn else face[::-1])
                    start += len(shape)
        return self._object(name, np.array(points), faces, material, sheet=True)

    @staticmethod
    def _contains(shape, point):
        a, b = np.asarray(shape, float).T
        a2, b2 = np.roll(a, -1), np.roll(b, -1)
        crossing = (b > point[1]) != (b2 > point[1])
        with np.errstate(divide="ignore", invalid="ignore"):
            where = a + (point[1] - b) * (a2 - a) / (b2 - b)
        return int(np.count_nonzero(crossing & (point[0] < where))) % 2

    def _outwards(self, face, points, side):
        axis, sign = SIDES[side]
        a, b, c = (self.world(points[i]) for i in face)
        direction = {"z": (0, -1, 0), "x": (1, 0, 0), "y": (0, 0, -1)}[axis]
        return face if np.dot(np.cross(b - a, c - a), direction) * sign > 0 else face[::-1]

    def font(self, name):
        """Font by name from FONTS, or a file name, from $IPAQ_FONTS or FONT_FOLDERS."""
        if name not in self.fonts:
            file, own = FONTS.get(name, name), os.environ.get("IPAQ_FONTS")
            places = [Path(folder).expanduser() / file
                      for folder in ([own] if own else []) + list(FONT_FOLDERS)]
            found = [place for place in places if place.is_file()]
            if not found:
                raise ValueError(f"font {file} not found; set IPAQ_FONTS to the folder that has it")
            self.fonts[name] = bpy.data.fonts.load(str(found[0]))
        return self.fonts[name]

    def text(self, name, string, side, at, height, level, material="ink", font="sans",
             align="centre", turn=0.0, depth=0.0, width=None, spacing=1.0, detail=2,
             weight=0.0, fine=0.0):
        """Lettering on a side.  at: outline coordinates of the baseline (its middle,
        left or right end, see `align`); height: of a capital H in mm; width: squeeze
        or stretch to this width; turn: degrees anticlockwise as you read it.
        weight: mm added on each side of every stroke, for print that is heavier than the
        font; fine: no edge longer than this many mm, so that `drape` can bend the letters
        over a small button cap (0.25 is enough)."""
        def shape(body, size):
            curve = bpy.data.curves.new("text", "FONT")
            curve.body, curve.font, curve.size = body, self.font(font), size
            curve.space_character, curve.resolution_u = spacing, detail
            curve.extrude = depth / 2 if body is string else 0
            curve.fill_mode = "FRONT" if depth else "BOTH"
            if body is string:
                curve.offset = weight
            thing = bpy.data.objects.new("text", curve)
            bpy.context.scene.collection.objects.link(thing)
            mesh = bpy.data.meshes.new_from_object(
                thing.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(thing)
            bpy.data.curves.remove(curve)
            points = np.array([v.co for v in mesh.vertices]).reshape(-1, 3)
            faces = [tuple(p.vertices) for p in mesh.polygons]
            if fine and body is string:
                points, faces = self._refine(mesh, fine)
            bpy.data.meshes.remove(mesh)
            return points, faces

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
        axis, sign = SIDES[side]
        flat = np.asarray(at, float) + u[:, None] * right + v[:, None] * up
        levels = level + sign * (points[:, 2] + depth / 2)
        return self._object(name, self.lift(flat, levels, axis), faces, material, sheet=True)

    @staticmethod
    def _refine(mesh, longest):
        """Points and triangles of a mesh with its long edges cut."""
        work = bmesh.new()
        work.from_mesh(mesh)
        bmesh.ops.triangulate(work, faces=work.faces[:])
        for _ in range(10):
            edges = [edge for edge in work.edges if edge.calc_length() > longest]
            if not edges:
                break
            bmesh.ops.subdivide_edges(work, edges=edges, cuts=1)
            bmesh.ops.triangulate(work, faces=[f for f in work.faces if len(f.verts) > 3])
        points = np.array([v.co for v in work.verts]).reshape(-1, 3)
        faces = [tuple(v.index for v in face.verts) for face in work.faces]
        work.free()
        return points, faces

    def drape(self, thing, target, side, gap=0.03):
        """Lay print (or anything) on the real surface of the target: every point moves
        along the side's axis until it stands `gap` mm proud of it."""
        axis, sign = SIDES[side]
        tree = self._tree(target)
        flat, levels = self.flat(self.points(thing), axis)
        base = levels.min() if sign > 0 else levels.max()
        far = 1000.0 * sign
        start = self.world(self.lift(flat, far, axis))
        direction = Vector(self.world(self.lift(flat[:1], 0, axis))[0] - start[0]).normalized()
        result = levels.copy()
        for index, point in enumerate(start):
            hit = tree.ray_cast(Vector(point), direction)[0]
            if hit is None:
                a, b = flat[index]
                raise ValueError(f"{thing.name}: nothing of {target.name} below ({a:.1f}, {b:.1f})")
            surface = self.flat(self.device(np.array([hit])), axis)[1][0]
            result[index] = surface + sign * gap + (levels[index] - base)
        self.move_points(thing, self.lift(flat, result, axis))
        return thing

    def _tree(self, thing):
        mesh = thing.data
        return BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices],
                                    [tuple(p.vertices) for p in mesh.polygons], epsilon=0.0)

    def level(self, target, at, side):
        """Level of the target's surface at an outline position."""
        axis, sign = SIDES[side]
        start, end = (Vector(self.world(self.lift([at], v, axis))[0]) for v in (1000 * sign, 0))
        hit = self._tree(target).ray_cast(start, (end - start).normalized())[0]
        if hit is None:
            raise ValueError(f"nothing of {target.name} at {tuple(at)}")
        return float(self.flat(self.device(np.array([hit])), axis)[1][0])

    # ------------------------------------------------------- common details

    def button(self, name, shape, side, base, top, material="silver", target=None, gap=0.15,
               round_top=0.35, well="dark"):
        """A key: a rounded cap from `base` to `top`; when a target is given, its well
        is cut there with `gap` mm of air all round."""
        axis, sign = SIDES[side]
        if target is not None:
            self.pocket(target, ol.offset(ol.positive(shape), gap), side, base - sign * 0.05, well)
        low, high = sorted((base, top))
        return self.prism(name, shape, axis, low, high, material,
                          round_low=round_top if sign < 0 else 0,
                          round_high=round_top if sign > 0 else 0)

    def screw(self, name, centre, side, level, radius=1.4, recess=0.3, target=None, slots=2,
              material="steel"):
        """Screw head `recess` mm below the surface; slots=2 is a cross, 3 a star."""
        axis, sign = SIDES[side]
        if target is not None:
            self.pocket(target, ol.circle(*centre, radius + 0.1, 24), side,
                        level - sign * (recess + 0.6))
        head = self.dome(name, centre, radius, side, level - sign * (recess + 0.6),
                         level - sign * recess, material, edge=0.3, count=24, steps=4)
        for index in range(slots):
            bar = ol.move(ol.rect(centre[0] - radius * 0.62, centre[1] - radius * 0.13,
                                  radius * 1.24, radius * 0.26), turn=180 / slots * index + 20)
            self.pocket(head, bar, side, level - sign * (recess + 0.4))
        return head

    def led(self, name, shape, side, base, top, colour, off="#3c3a36", parent=None, round_top=0.2):
        """Light with a node of its own, and a second node `<name>-lit` that glows and
        lies just around it.  The lit node has scale 0 (off); clips and web pages show
        it by setting the scale to 1.  Makes the clip `<name>-blink`."""
        axis, sign = SIDES[side]
        low, high = sorted((base, top))
        rounds = {"round_low": round_top if sign < 0 else 0,
                  "round_high": round_top if sign > 0 else 0}
        self.material(name, off, 0.0, 0.25)
        lens = self.prism(name, shape, axis, low, high, name, **rounds)
        self.part(name, lens, parent=parent)
        self.material(name + "-lit", "#000000", 0.0, 0.4, emit=colour)
        glow = self.prism(name + "-lit", ol.offset(ol.positive(shape), 0.02), axis,
                          low - (0.02 if sign < 0 else 0), high + (0.02 if sign > 0 else 0),
                          name + "-lit", **rounds)
        self.part(name + "-lit", glow, parent=parent, scale=0.0)
        self.clip(name + "-blink", {name + "-lit": [(0, {"scale": 1}), (0.5, {"scale": 0}),
                                                    (1.0, {"scale": 0})]}, step=True)

    def display(self, x, y, width, height, z, pixels=(240, 320), parent=None, off="#1d2021",
                glow="#020202", roughness=0.3):
        """The picture area: one rectangle, node, mesh, material and image all named
        `screen`.  UV (0, 0) to (1, 1) covers exactly the pixels, upright, and the
        sampler is set to nearest.

        off         colour of the switched-off panel in daylight; it is the base colour and
                    stays when a picture glows on it
        glow        light of the pixels in the file: next to nothing, the display is off
        roughness   of the panel, which gives web viewers the reflection of the window"""
        image = bpy.data.images.new("screen", *pixels, alpha=False)
        # A new image is written from its generated pixels, which are sRGB values.
        colour = [int(glow[i:i + 2], 16) / 255 for i in (1, 3, 5)] + [1.0]
        image.pixels.foreach_set(np.tile(np.array(colour, np.float32), pixels[0] * pixels[1]))
        image.pack()
        self.material("screen", off, 0.0, roughness, image=image)
        corners = np.array([[x, y + height, z], [x + width, y + height, z], [x + width, y, z],
                            [x, y, z]])
        thing = self._object("screen", corners, [(0, 1, 2, 3)], "screen", sheet=True)
        layer = thing.data.uv_layers.new(name="UVMap")
        for loop, uv in zip(thing.data.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            layer.data[loop.index].uv = uv
        return self.part("screen", thing, parent=parent)

    # --------------------------------------------------------------- shading

    def _corner_normals(self, mesh, sharp=38.0, flat=3.0):
        """One normal per face corner.  Edges above `sharp` degrees stay sharp.  A face
        counts with the area of the whole nearly flat region (steps below `flat`
        degrees) it lies in, so large faces stay flat next to a rounded edge and extra
        cuts in a face do not change the shading."""
        work = bmesh.new()
        work.from_mesh(mesh)
        work.faces.ensure_lookup_table()
        region = list(range(len(work.faces)))

        def find(table, item):
            while table[item] != item:
                table[item] = table[table[item]]
                item = table[item]
            return item

        bend = {}
        for edge in work.edges:
            if len(edge.link_faces) == 2:
                one, two = edge.link_faces
                angle = one.normal.angle(two.normal, 0.0)
                bend[edge.index] = angle
                if angle < math.radians(flat):
                    region[find(region, one.index)] = find(region, two.index)
        area = [0.0] * len(work.faces)
        for face in work.faces:
            area[find(region, face.index)] += face.calc_area()
        weight = [area[find(region, i)] for i in range(len(region))]
        result = np.zeros((len(mesh.loops), 3))
        for vertex in work.verts:
            loops = vertex.link_loops
            group = {loop.face.index: loop.face.index for loop in loops}
            for edge in vertex.link_edges:
                if bend.get(edge.index, 9) < math.radians(sharp):
                    one, two = edge.link_faces
                    group[find(group, one.index)] = find(group, two.index)
            total = {}
            for loop in loops:
                key = find(group, loop.face.index)
                value = np.array(loop.face.normal) * loop.calc_angle() * weight[loop.face.index]
                total[key] = total.get(key, 0) + value
            for loop in loops:
                value = total[find(group, loop.face.index)]
                size = np.linalg.norm(value)
                result[loop.index] = value / size if size > 1e-12 else np.array(loop.face.normal)
        work.free()
        return result

    def _reference(self, thing):
        """Shading of an uncut solid, so that cuts do not disturb it."""
        mesh = thing.data
        normals = self._corner_normals(mesh)
        mesh.calc_loop_triangles()
        points = [v.co.copy() for v in mesh.vertices]
        triangles = [tuple(t.vertices) for t in mesh.loop_triangles]
        return [(BVHTree.FromPolygons(points, triangles), points, triangles,
                 [normals[list(t.loops)] for t in mesh.loop_triangles])]

    def _shade(self, thing):
        mesh = thing.data
        normals = self._corner_normals(mesh)
        for tree, points, triangles, corners in self.references.get(thing.name, []):
            for face in mesh.polygons:
                middle = face.center
                location, normal, index, distance = tree.find_nearest(middle, 0.05)
                if index is None or distance > 0.03 or normal.dot(face.normal) < 0.95:
                    continue
                for loop in face.loop_indices:
                    corner = mesh.vertices[mesh.loops[loop].vertex_index].co
                    probe = corner.lerp(middle, 0.02)     # choose the face on our side
                    spot, _, nearest, gap = tree.find_nearest(probe, 0.05)
                    if nearest is None or gap > 0.02:
                        continue
                    triangle = [points[i] for i in triangles[nearest]]
                    weights = np.array(poly_3d_calc(triangle, corner)).clip(0, 1)
                    value = weights @ corners[nearest]
                    size = np.linalg.norm(value)
                    if size > 1e-6 and value @ np.array(face.normal) > 0.2 * size:
                        normals[loop] = value / size
        return normals

    # ----------------------------------------------------------------- parts

    def part(self, name, things, parent=None, pivot=None, scale=1.0, detail=1.0, **extras):
        """Collect objects into one named node of the file.

        parent  name of the part it moves with (None: the device)
        pivot   device point of the node's origin, for turning parts; default the
                middle of the bounding box
        scale   resting scale, only used by lights
        detail  share of the texture resolution: 0.3 for parts that are mostly hidden
        extras  custom properties, written as glTF extras"""
        things = things if isinstance(things, (list, tuple)) else [things]
        if name in self.parts:
            raise ValueError(f"part {name} exists already")
        if parent is not None and parent not in self.parts:
            raise ValueError(f"make the parent {parent} before {name}")
        points, faces, normals, indices, materials, uvs = [], [], [], [], [], None
        for thing in things:
            mesh = thing.data
            if thing.name not in self.sheets:
                self._audit(thing)
            slots = []
            for material in mesh.materials:
                if material not in materials:
                    materials.append(material)
                slots.append(materials.index(material))
            faces += [tuple(len(points) + v for v in p.vertices) for p in mesh.polygons]
            indices += [slots[p.material_index] for p in mesh.polygons]
            normals.append(self._shade(thing))
            points += [tuple(v.co) for v in mesh.vertices]
            if mesh.uv_layers:
                uvs = [tuple(d.uv) for d in mesh.uv_layers[0].data]
        points = np.array(points)
        device = self.device(points)
        low, high = device.min(0), device.max(0)
        pivot = (low + high) / 2 if pivot is None else np.asarray(pivot, float)
        used = sorted(set(indices))
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(p) for p in points - self.world(pivot)], [], faces)
        for slot in used:
            mesh.materials.append(materials[slot])
        mesh.polygons.foreach_set("material_index", [used.index(i) for i in indices])
        if uvs:
            layer = mesh.uv_layers.new(name="UVMap")
            for item, uv in zip(layer.data, uvs):
                item.uv = uv
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.normals_split_custom_set([tuple(n) for n in np.vstack(normals)])
        for thing in things:
            self.remove(thing)
        thing = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(thing)
        for key, value in extras.items():
            thing[key] = value
        thing["detail"] = float(detail)
        self.parts[name] = {"object": thing, "parent": parent, "pivot": tuple(pivot),
                            "scale": scale, "box": (low, high)}
        return name

    def _audit(self, thing):
        """Every edge of a solid must have exactly two faces."""
        counts, mesh = {}, thing.data
        for face in mesh.polygons:
            for key in face.edge_keys:
                counts[key] = counts.get(key, 0) + 1
        wrong = [key for key, count in counts.items() if count != 2]
        if wrong:
            place = self.device(np.array([mesh.vertices[wrong[0][0]].co]))[0]
            raise ValueError(f"{thing.name}: {len(wrong)} open or shared edges, one near "
                             f"({place[0]:.2f}, {place[1]:.2f}, {place[2]:.2f})")
        if self._volume(mesh) <= 0:
            raise ValueError(f"{thing.name}: turned inside out")

    # ------------------------------------------------------------- animation

    def clip(self, name, keys, step=False):
        """A named animation.  keys: {part: [(seconds, change), ...]}; a change holds
        any of  slide (dx, dy, dz) in device mm,  turn (axis, degrees) about the pivot,
        scale (number).  Changes are relative to the resting state.  Positive degrees
        turn anticlockwise when the device axis points at you (x to the right, y down,
        z to the front).  So about x, seen from the right side: a flip cover hinged at the
        top opens with negative degrees, and so does a door in the back that is hinged at
        its lower edge."""
        for part in keys:
            if part not in self.parts:
                raise ValueError(f"clip {name}: no part {part}")
        self.clips[name] = {"keys": keys, "step": step}

    def press(self, part, travel=0.5, side="front", name=None):
        """Clip `press-<part>`: down and up again."""
        axis, sign = SIDES[side]
        slide = [0.0, 0.0, 0.0]
        slide["xyz".index(axis)] = -sign * travel
        name = name or "press-" + part.replace("button-", "", 1)
        self.clip(name, {part: [(0, {}), (0.1, {"slide": slide}), (0.2, {"slide": slide}),
                                (0.3, {})]})

    def tilt(self, part, reach, travel=1.0, along=()):
        """Clips `press-up`, `press-down`, `press-left` and `press-right` for a direction pad
        or stick in the front.  It rocks about its middle: the pressed edge goes down by
        travel, the other one comes up by 0.6 of that.
        reach  (mm to the left and right edge, mm to the upper and lower edge)
        along  other parts that rock with it, such as a button in the middle"""
        for way, axis, sign, edge in (("up", "x", -1, reach[1]), ("down", "x", 1, reach[1]),
                                      ("left", "y", 1, reach[0]), ("right", "y", -1, reach[0])):
            down = {"slide": (0, 0, -0.2 * travel),
                    "turn": (axis, sign * math.degrees(math.asin(0.8 * travel / edge)))}
            self.clip("press-" + way, {name: [(0, {}), (0.1, down), (0.2, down), (0.3, {})]
                                       for name in (part, *along)})

    def _steady_lights(self):
        """Clips `<light>-on`, and `leds-on` for all of them: on, and they stay on."""
        on = {name: [(0, {"scale": 1}), (0.1, {"scale": 1})]
              for name in self.parts if name.endswith("-lit")}
        for name, keys in on.items():
            self.clip(name.removesuffix("-lit") + "-on", {name: keys}, step=True)
        if on:
            self.clip("leds-on", on, step=True)

    def hold(self, name, changes, seconds=0.8):
        """Clip that goes from rest to a new state and stays there, eased."""
        keys = {}
        for part, change in changes.items():
            keys[part] = []
            for index in range(9):
                t = index / 8
                eased = t * t * (3 - 2 * t)
                now = {}
                if "slide" in change:
                    now["slide"] = tuple(eased * v for v in change["slide"])
                if "turn" in change:
                    now["turn"] = (change["turn"][0], eased * change["turn"][1])
                if "scale" in change:
                    now["scale"] = 1 + eased * (change["scale"] - 1)
                keys[part].append((seconds * t, now))
        self.clip(name, keys)

    # ------------------------------------------------------------------ file

    def save(self, filename, textures=0, master=None):
        """Write the GLB.  Returns a summary dictionary.

        textures  size of the baked pictures in pixels (4096, 2048); 0: plain colours only,
                  which is quick and shows shapes, not surfaces
        master    also write this .blend file with the full Cycles materials, for pictures"""
        used = [part["object"] for part in self.parts.values()]
        spare = [thing for thing in bpy.context.scene.objects if thing not in used]
        if spare:
            print("  in no part, left out:", ", ".join(sorted(t.name for t in spare)))
        for thing in spare:
            bpy.data.objects.remove(thing)
        root = bpy.data.objects.new(self.name, None)
        bpy.context.scene.collection.objects.link(root)
        root["size_mm"] = [float(v) for v in self.size]
        if self.description:
            root["description"] = self.description
        middle = self.world(self.root["pivot"])
        for name, part in self.parts.items():
            thing = part["object"]
            parent = self.parts.get(part["parent"])
            thing.parent = parent["object"] if parent else root
            anchor = self.world(parent["pivot"]) if parent else middle
            part["place"] = (self.world(part["pivot"]) - anchor) * 0.001
            thing.location = part["place"]
            count = len(thing.data.vertices)
            points = np.empty(count * 3, np.float32)
            thing.data.vertices.foreach_get("co", points)
            normals = np.empty(len(thing.data.loops) * 3, np.float32)
            thing.data.corner_normals.foreach_get("vector", normals)
            thing.data.vertices.foreach_set("co", points * np.float32(0.001))
            thing.data.update()
            self._straighten(thing.data, normals)
            thing.data.normals_split_custom_set(normals.reshape(-1, 3).tolist())
        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        bpy.context.view_layer.update()
        solid = [part["object"] for part in self.parts.values()
                 if any(finish.baked(slot.material) for slot in part["object"].material_slots)]
        files = {}
        with tempfile.TemporaryDirectory() as folder:
            if textures and solid:
                files = baking.bake(solid, textures, Path(folder))
            if master:
                self._master(master, filename)
            finish.rebuild(0.001, "flat")
            if files:
                self._one_material(solid)
            for part in self.parts.values():
                del part["object"]["detail"]
            bpy.ops.export_scene.gltf(
                filepath=str(filename), export_format="GLB", export_yup=True, export_apply=False,
                export_animations=False, export_extras=True, export_normals=True,
                export_tangents=False, export_materials="EXPORT", export_cameras=False,
                export_lights=False, export_image_format="AUTO", export_skins=False,
                export_morph=False, export_attributes=False, export_vertex_color="NONE")
            self._steady_lights()
            clips = {name: self._tracks(clip) for name, clip in self.clips.items()}
            scales = {name: part["scale"] for name, part in self.parts.items()
                      if part["scale"] != 1}
            glb.finish(filename, clips, scales, copyright="2026 Koen Kooi, CC BY-SA 4.0",
                       generator="ipaq-files 3d/generate3d.py", textures=files)
        return glb.summary(filename)

    @staticmethod
    def _straighten(mesh, normals):
        """Slivers beside a cut can get blended normals that point into the solid: such
        faces take their own direction.  `normals` is changed in place."""
        count = len(mesh.polygons)
        totals, own = np.empty(count, np.int32), np.empty(count * 3, np.float32)
        mesh.polygons.foreach_get("loop_total", totals)
        mesh.polygons.foreach_get("normal", own)
        own, corner = own.reshape(-1, 3), normals.reshape(-1, 3)
        owner = np.repeat(np.arange(count), totals)
        along = np.bincount(owner, np.einsum("ij,ij->i", corner, own[owner]), minlength=count)
        wrong = (along < 0.1)[owner]
        corner[wrong] = own[owner][wrong]

    def _master(self, filename, model):
        """The scene with the full materials, in metres, at rest."""
        finish.rebuild(0.001, "surface")
        for name, part in self.parts.items():
            part["object"].scale = [part["scale"]] * 3
        bpy.context.scene["glb"] = str(Path(model).resolve())
        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        bpy.data.orphans_purge(do_recursive=True)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(filename).resolve()), copy=True,
                                    compress=True)
        del bpy.context.scene["glb"]                    # a local path, not for the GLB
        for part in self.parts.values():
            part["object"].scale = [1.0] * 3

    @staticmethod
    def _one_material(things):
        """All baked faces use the material `surface`, which gets the textures."""
        shared = bpy.data.materials.new("surface")
        shared.use_nodes = True
        shared.use_backface_culling = True
        for thing in things:
            mesh = thing.data
            old = list(mesh.materials)
            index = np.empty(len(mesh.polygons), np.int32)
            mesh.polygons.foreach_get("material_index", index)
            new, slots = [], []
            for material in old:
                target = shared if finish.baked(material) else material
                if target not in slots:
                    slots.append(target)
                new.append(slots.index(target))
            mesh.materials.clear()
            for material in slots:
                mesh.materials.append(material)
            mesh.polygons.foreach_set("material_index", np.array(new, np.int32)[index])

    def _tracks(self, clip):
        """Device-frame changes to glTF node values (metres, Y up, quaternions)."""
        def vector(v):                      # device direction to glTF direction
            return np.array([v[0], -v[1], v[2]], float)

        tracks = []
        for name, keys in clip["keys"].items():
            part = self.parts[name]
            place = part["place"]
            rest = np.array([place[0], place[2], -place[1]])     # Blender to glTF axes
            times = [float(t) for t, _ in keys]
            if any("slide" in change for _, change in keys):
                tracks.append((name, "translation", times,
                               [list(rest + vector(c.get("slide", (0, 0, 0))) * 0.001)
                                for _, c in keys], clip["step"]))
            if any("turn" in change for _, change in keys):
                values = []
                for _, change in keys:
                    axis, degrees = change.get("turn", ("x", 0))
                    direction = vector(np.eye(3)["xyz".index(axis)])
                    half = math.radians(degrees) / 2
                    values.append([*(direction * math.sin(half)), math.cos(half)])
                tracks.append((name, "rotation", times, values, clip["step"]))
            if any("scale" in change for _, change in keys):
                values = [[float(c.get("scale", part["scale"]))] * 3 for _, c in keys]
                tracks.append((name, "scale", times, values, clip["step"]))
        return tracks
