#!/usr/bin/env python3
"""Compare a model with a photograph, in mm.

    python3 3d/compare.py VIEW.json [VIEW.json ...] [--out DIR]
    python3 3d/compare.py --solve VIEW.json           only the camera, no model needed
    python3 3d/compare.py --measure VIEW.json --plane z=18 --px 100,200 --px 300,200

A view file belongs to one photograph.  Points picked by hand (pixel in the photo,
place on the device) give the camera; the GLB is then drawn from that camera over the
photo.  Output next to each other in DIR, named after the view file:

    <view>-side.png      photo | model
    <view>-blend.png     half photo, half model
    <view>-lines.png     edges of the model (cyan), silhouette (magenta) over the photo;
                         check points: yellow cross = photo, red cross = model
    <view>.txt           the errors, also printed
    <view>-photo.png     with --photo: the photo | the photo with the model rendered into it,
                         in the light of the photo; this is the picture to judge the look by
    <view>-light.json    the light found for it; used again until --refit

--photo surrounds the device with 48 soft lamps and works out how bright and what colour
each has to be so that the model looks like the photo.  That finds a warm lamp above, a
window at the left or a red table below by itself.  It cannot tell a wrong paint colour
from coloured light: judge colours on several photos.  Give the master scene as --model.

View file (JSON); file names are relative to the view file:

    {"model": "../../ipaq-files/sl-5500/sl-5500.glb",
     "photo": "front.jpg",
     "side": "front",            what the photo mostly shows, helps the solver
     "radial": false,            true for phone and wide-angle pictures with 12+ points
     "centre": "middle",         "free" for a cropped picture, or [u, v]
     "distance": 500,            optional rough distance of the lens in mm, needed when
                                 all points lie in one plane that faces the camera
     "straight": false,          true when such a photo looks square at the side
     "clips": {"slider-open": 1, "cover-open": {"amount": 0.4}},   pose: a moment of the
                                 clip 0..1, or how much of the whole movement
     "points": [
       {"name": "corner", "px": [111.4, 37.1], "mm": [5.1, 5.95, 18]},      solves
       {"name": "home", "px": [250, 471], "mm": [36.8, 103, 18.4], "check": true},
       {"name": "ok", "px": [345, 545], "part": "button-ok", "check": true}
     ],
     "in-front": [[[u, v], ...]],   outlines of things that hide the device, a thumb
     "outlines": [{"name": "body", "parts": null, "px": [[89, 300], [418, 300]]}],
     "snap": 1.5}

Pixels are counted in the stored picture from its top left corner (not turned by an
EXIF orientation).  "mm" are device coordinates (x right, y down, z out) as they are
in the photo, so with a moved part at its moved place.  A check point takes no part in
solving.  With "part" the place is the middle of the front of that part's box, taken
from the model in its pose.  "outlines" are points picked on the edge of the device in
the photo ("parts": null) or on the visible edge of named parts; the distance to the
model's edge is reported, positive when the model is too large.  "snap" (mm) searches the
edge of the device by itself, from the background towards the model's silhouette (green
dots); use it only for photos with a plain background, and look: a shadow counts as
device.  Clear parts (window, cover) are left out of the edges.  Errors are measured in the
picture, so a slanted view shortens them.  When all points lie on one face of the device,
the camera is only right near that face: look at the silhouette before trusting it.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import argparse
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

LONGEST = 1600          # pixels of the longer side of the output pictures


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("views", nargs="+", type=Path, metavar="VIEW.json")
    parser.add_argument("--out", type=Path, help="directory, default next to the view file")
    parser.add_argument("--model", type=Path, help="GLB, or the master scene (.blend) with the "
                        "full materials, instead of the GLB in the view file")
    parser.add_argument("--solve", action="store_true", help="solve and report, no pictures")
    parser.add_argument("--measure", action="store_true",
                        help="print the device mm of the --px on --plane")
    parser.add_argument("--plane", default="z=18", help="for --measure, e.g. z=18 or x=0")
    parser.add_argument("--px", action="append", default=[], metavar="U,V")
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--photo", action="store_true",
                        help="render the model into the photo, in the light of the photo")
    parser.add_argument("--refit", action="store_true", help="find the light of the photo again")
    parser.add_argument("--crop", metavar="U,V,W,H", help="part of the photo for --photo, pixels")
    parser.add_argument("--screen", type=Path, help="picture for the display")
    return parser.parse_args(argv)


# ---------------------------------------------------------------- in Blender


def read_picture(filename):
    """Picture as a float array (rows, columns, 3)."""
    import numpy as np
    import OpenImageIO as oiio
    data = oiio.ImageBuf(str(filename))
    if data.has_error:
        raise SystemExit(f"{filename}: {data.geterror()}")
    pixels = data.get_pixels(oiio.FLOAT)
    if pixels.shape[2] < 3:
        pixels = np.repeat(pixels[:, :, :1], 3, axis=2)
    return pixels[:, :, :3].astype(np.float32)


def write_picture(filename, pixels):
    import numpy as np
    import OpenImageIO as oiio
    pixels = (np.clip(pixels, 0, 1) * 255 + 0.5).astype(np.uint8)
    pixels = np.ascontiguousarray(pixels[:, :, :3])
    output = oiio.ImageOutput.create(str(filename))
    output.open(str(filename), oiio.ImageSpec(pixels.shape[1], pixels.shape[0], 3, oiio.UINT8))
    output.write_image(pixels)
    output.close()


def sample(pixels, u, v):
    """Bilinear lookup; u, v count from the corner of the picture."""
    import numpy as np
    height, width = pixels.shape[:2]
    x, y = np.clip(u - 0.5, 0, width - 1.001), np.clip(v - 0.5, 0, height - 1.001)
    column, row = x.astype(int), y.astype(int)
    a, b = (x - column)[..., None], (y - row)[..., None]
    pixels = pixels if pixels.ndim == 3 else pixels[:, :, None]
    return ((pixels[row, column] * (1 - a) + pixels[row, column + 1] * a) * (1 - b)
            + (pixels[row + 1, column] * (1 - a) + pixels[row + 1, column + 1] * a) * b)


def shrink(pixels, factor):
    """Averaged picture, `factor` pixels become one."""
    if factor < 2:
        return pixels
    height, width = (n // factor * factor for n in pixels.shape[:2])
    return pixels[:height, :width].reshape(height // factor, factor, width // factor, factor,
                                           -1).mean((1, 3))


def solve_view(view, size):
    import camera
    known = [p for p in view["points"] if "mm" in p and not p.get("check")]
    centre = view.get("centre", "middle")
    solved = camera.solve([p["mm"] for p in known], [p["px"] for p in known], size,
                          centre=centre if isinstance(centre, str) else tuple(centre),
                          radial=view.get("radial", False), view=view.get("side"),
                          distance=view.get("distance"),
                          straight=view.get("straight", False))
    return solved, known


def plane_of(view):
    """Axis and outward sign of the side that the photo shows."""
    side = view.get("side", "front")
    return {"front": ("z", 1), "back": ("z", -1), "left": ("x", -1), "right": ("x", 1),
            "top": ("y", -1), "bottom": ("y", 1)}[side]


def table(solved, points, view, title, say):
    """Residuals of points, in mm on the plane through each point."""
    import numpy as np
    if not points:
        return
    axis, _ = plane_of(view)
    index = "xyz".index(axis)
    others = [i for i in range(3) if i != index]
    mm = np.array([p["mm"] for p in points], float)
    px = np.array([p["px"] for p in points], float)
    seen = np.array([solved.unproject([pixel], axis, place[index])[0]
                     for pixel, place in zip(px, mm)])
    pixels = solved.project(mm) - px
    error = np.linalg.norm(pixels, axis=1) / solved.pixels_per_mm(mm)
    names = "xyz"[others[0]], "xyz"[others[1]]
    say(f"{title}: rms {math.sqrt((error ** 2).mean()):.2f} mm, largest {error.max():.2f} mm")
    say(f"  {'point':24s}{'model ' + names[0]:>9s}{'model ' + names[1]:>9s}"
        f"{'photo ' + names[0]:>9s}{'photo ' + names[1]:>9s}{'error mm':>10s}")
    for point, place, found, value in zip(points, mm, seen, error):
        say(f"  {point['name']:24s}" + "".join(f"{place[i]:9.2f}" for i in others)
            + "".join(f"{found[i]:9.2f}" for i in others) + f"{value:10.2f}")


def blender_camera(solved, region, scale):
    """Set the scene camera so that a render shows `region` (u, v, w, h) of the photo.

    Lens distortion is not part of it; `Overlay` bends the render afterwards."""
    import numpy as np
    from mathutils import Matrix
    import studio
    width, height, depth = scale["size"]
    turn = np.array([[1, 0, 0], [0, 0, -1], [0, -1, 0]], float)       # device to Blender axes
    right, down, forward = solved.axes()
    middle = np.array([width / 2, height / 2, depth / 2])
    axes = np.stack([turn @ right, turn @ -down, turn @ -forward], axis=1)
    u, v, w, h = region
    if solved.k > 1e-5:
        eye, focal, options = solved.eye(), solved.focal, {}
        options["focal"] = focal / w
    else:
        # parallel view: put the camera 1 m away on the line of sight
        eye = solved.reference - solved.tx * right - solved.ty * down - 1000 * forward
        options = {"width": w / solved.s * studio.MM}
    distance = np.linalg.norm(eye - middle)
    matrix = Matrix(axes.tolist()).to_4x4()
    matrix.translation = (turn @ (eye - middle) * studio.MM).tolist()
    thing = studio.camera(matrix, clip=(max(0.005, (distance - 400) * studio.MM),
                                        (distance + 400) * studio.MM), **options)
    thing.data.shift_x = (u + w / 2 - solved.cu) / w
    thing.data.shift_y = -(v + h / 2 - solved.cv) / w
    return thing


def render_passes(folder, size, samples, objects):
    """Shaded picture and per-pixel object, material, normal and depth."""
    import bpy
    import numpy as np
    import OpenImageIO as oiio
    import studio
    scene = bpy.context.scene
    studio.settings(size, samples)
    layer = scene.view_layers[0]
    target = folder / "render.png"
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)
    data = oiio.ImageBuf(str(target)).get_pixels(oiio.FLOAT)
    shaded, alpha = data[:, :, :3], data[:, :, 3]
    target.unlink()
    # one sample in the middle of every pixel: hard edges
    for index, thing in enumerate(t for t in objects.values() if t.type == "MESH"):
        thing.pass_index = index + 1
    for index, material in enumerate(bpy.data.materials):
        material.pass_index = index + 1
    # clear parts would scatter the passes: leave them out, their edges are not drawn
    for thing in objects.values():
        if thing.type == "MESH" and all(slot.material.surface_render_method == "BLENDED"
                                        for slot in thing.material_slots):
            thing.hide_render = True
    layer.use_pass_object_index = layer.use_pass_material_index = True
    layer.use_pass_normal = layer.use_pass_z = True
    layer.pass_alpha_threshold = 0.5
    scene.cycles.samples, scene.cycles.use_denoising = 1, False
    scene.cycles.use_adaptive_sampling = False
    scene.camera.data.dof.use_dof = False
    scene.cycles.pixel_filter_type = "BOX"
    scene.cycles.filter_width = 0.01
    scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "32"
    target = folder / "passes.exr"
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)
    found = {}
    source = oiio.ImageInput.open(str(target))
    part = 0
    while source.seek_subimage(part, 0):
        spec = source.spec()
        pixels = source.read_image(part, 0, 0, spec.nchannels, oiio.FLOAT)
        pixels = pixels.reshape(spec.height, spec.width, spec.nchannels)
        for channel, name in enumerate(spec.channelnames):
            found[name.split("ViewLayer.")[-1]] = pixels[:, :, channel]
        part += 1
    source.close()
    target.unlink()

    def channel(*names):
        for name in names:
            for key, value in found.items():
                if key.startswith(name):
                    return value
        raise KeyError(f"{names} not in {sorted(found)}")
    item = channel("Object Index", "IndexOB")
    paint = channel("Material Index", "IndexMA")
    deep = channel("Depth", "Z")
    normal = np.stack([channel(f"Normal.{axis}") for axis in "XYZ"], axis=2)
    index = {t.name: t.pass_index for t in objects.values() if t.type == "MESH"}
    return shaded, alpha, np.rint(item).astype(int), np.rint(paint).astype(int), normal, deep, index


def edges(item, paint, normal, deep, limit):
    """Pixels where the part, the material, the direction or the depth changes."""
    import numpy as np
    found = np.zeros(item.shape, bool)
    flat = np.where(item > 0, deep, 0)
    for axis in (0, 1):
        def step(values):
            return np.take(values, range(1, values.shape[axis]), axis), \
                np.take(values, range(values.shape[axis] - 1), axis)
        a, b = step(item)
        c, d = step(paint)
        n, m = step(normal)
        # depth: a jump, not a steady slope as on a surface seen at a small angle
        bend = np.abs(np.diff(flat, n=2, axis=axis))
        bend = np.concatenate([bend, np.zeros_like(np.take(flat, [0], axis))], axis)
        change = (a != b) | (c != d) | ((n * m).sum(2) < 0.82) | (bend > limit)
        change &= (a > 0) | (b > 0)
        if axis == 0:
            found[1:] |= change
        else:
            found[:, 1:] |= change
    return found


def border(mask):
    """Coordinates (u, v) of the border of a mask, on the pixel edges."""
    import numpy as np
    padded = np.pad(mask, 1)
    rows, columns = np.nonzero(padded[1:, 1:] != padded[:-1, 1:])
    across = np.stack([columns + 0.5, rows], axis=1)
    rows, columns = np.nonzero(padded[1:, 1:] != padded[1:, :-1])
    along = np.stack([columns, rows + 0.5], axis=1)
    return np.vstack([across, along]).astype(float)


def paint_marks(picture, points, colour, size, cross=True):
    import numpy as np
    height, width = picture.shape[:2]
    for u, v in points:
        u, v = int(round(u)), int(round(v))
        spots = [(u + d, v) for d in range(-size, size + 1)] + \
                [(u, v + d) for d in range(-size, size + 1)] if cross else \
                [(u + a, v + b) for a in range(-size, size + 1) for b in range(-size, size + 1)]
        for a, b in spots:
            if 0 <= a < width and 0 <= b < height:
                picture[b, a] = np.array(colour, float)


class Raster:
    """Part of the photo at `zoom` output pixels per photo pixel, and the render for it."""

    def __init__(self, solved, region, zoom, device):
        import numpy as np
        self.solved, self.region, self.zoom = solved, region, zoom
        self.out = [round(region[2] * zoom), round(region[3] * zoom)]
        # lens distortion: draw a bit more and look the pixels up through the solved lens
        grow = 1.06 if solved.radial else 1.0
        self.drawn = [region[0] - region[2] * (grow - 1) / 2, region[1] - region[3] * (grow - 1) / 2,
                      region[2] * grow, region[3] * grow]
        self.size = [round(self.out[0] * grow), round(self.out[1] * grow)]
        self.drawn[3] = self.drawn[2] * self.size[1] / self.size[0]
        columns, rows = np.meshgrid((np.arange(self.out[0]) + 0.5) / zoom + region[0],
                                    (np.arange(self.out[1]) + 0.5) / zoom + region[1])
        self.columns, self.rows = columns, rows
        blender_camera(solved, self.drawn, {"size": device})

    def bend(self, pixels):
        """The render as the lens of the photo would have drawn it."""
        import numpy as np
        if not self.solved.radial:
            return pixels
        flat = np.stack([self.columns.ravel(), self.rows.ravel()], axis=1)
        ideal = self.solved.undistort(flat) + [self.solved.cu, self.solved.cv]
        column = ((ideal[:, 0] - self.drawn[0]) * self.size[0] / self.drawn[2])
        row = ((ideal[:, 1] - self.drawn[1]) * self.size[1] / self.drawn[3])
        shape = self.out[::-1]
        return sample(pixels, column.reshape(shape), row.reshape(shape))

    def photo(self, pixels):
        factor = max(1, int(round(1 / self.zoom)))
        small = shrink(pixels, factor) if factor > 1 else pixels
        return sample(small, self.columns / factor, self.rows / factor)


def layers(folder, name="lamps.exr"):
    """Render the scene to an EXR file and return its channels in linear light."""
    import bpy
    import OpenImageIO as oiio
    scene = bpy.context.scene
    scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "32"
    target = folder / name
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)
    found, part = {}, 0
    source = oiio.ImageInput.open(str(target))
    while source.seek_subimage(part, 0):
        spec = source.spec()
        pixels = source.read_image(part, 0, 0, spec.nchannels, oiio.FLOAT)
        pixels = pixels.reshape(spec.height, spec.width, spec.nchannels)
        for channel, label in enumerate(spec.channelnames):
            found[label.split("ViewLayer.")[-1]] = pixels[:, :, channel]
        part += 1
    source.close()
    target.unlink()
    return found


def to_linear(pixels):
    import numpy as np
    return np.where(pixels <= 0.04045, pixels / 12.92,
                    ((np.maximum(pixels, 0) + 0.055) / 1.055) ** 2.4)


def to_screen(pixels):
    """Linear light to sRGB with a soft shoulder, as a phone does it."""
    import numpy as np
    pixels = np.maximum(pixels, 0)
    knee = 0.65
    pixels = np.where(pixels < knee, pixels,
                      knee + (1 - knee) * (1 - np.exp(-(pixels - knee) / (1 - knee))))
    return np.where(pixels <= 0.0031308, pixels * 12.92,
                    1.055 * np.maximum(pixels, 1e-9) ** (1 / 2.4) - 0.055)


def lamp_ring(count=48):
    """Directions all round the device (Blender axes), evenly spread."""
    result = []
    for index in range(count):
        z = 1 - (2 * index + 1) / count
        turn = index * math.pi * (3 - math.sqrt(5))
        flat = math.sqrt(1 - z * z)
        result.append((flat * math.cos(turn), flat * math.sin(turn), z))
    return result


def set_lamps(colours):
    """The lamps, each with a colour of its own (None: white, in light groups)."""
    import bpy
    import studio
    studio.clear_stage()
    layer = bpy.context.scene.view_layers[0]
    while layer.lightgroups:
        layer.lightgroups.remove(layer.lightgroups[0])
    names = []
    for index, direction in enumerate([*lamp_ring(), None]):
        name = f"g{index:02d}"
        value = [1.0] * 3 if colours is None else colours[index]
        if direction is None:
            studio.room("#ffffff", 1.0)
            background = next(n for n in bpy.context.scene.world.node_tree.nodes
                              if n.type == "BACKGROUND")
            background.inputs["Color"].default_value = (*value, 1)
            thing = bpy.context.scene.world
        else:
            thing = studio.lamp(direction, (0.66, 0.66), 0.6, 1.0, "#ffffff", 1.0)
            glow = next(n for n in thing.data.materials[0].node_tree.nodes
                        if n.type == "EMISSION")
            glow.inputs["Color"].default_value = (*value, 1)
        if colours is None:
            layer.lightgroups.add(name=name)
            thing.lightgroup = name
        names.append(name)
    return names


def covered(view, raster):
    """Share 0..1 of every output pixel that something in front of the device hides."""
    import numpy as np
    result = np.zeros(raster.out[::-1])
    for shape in view.get("in-front", []):
        a, b = np.array(shape, float).T
        a2, b2 = np.roll(a, -1), np.roll(b, -1)
        inside = np.zeros(result.shape, bool)
        for x, y, x2, y2 in zip(a, b, a2, b2):
            if y != y2:
                inside ^= ((y > raster.rows) != (y2 > raster.rows)) \
                    & (raster.columns < x + (raster.rows - y) * (x2 - x) / (y2 - y))
        result = np.maximum(result, inside)
    for axis in (0, 1):                                 # soft border
        result = (np.roll(result, 1, axis) + 2 * result + np.roll(result, -1, axis)) / 4
    return result


def fit_light(solved, region, device, photo, folder, hidden, say):
    """Colours of the lamps with which the model looks most like the photo."""
    import bpy
    import numpy as np
    import studio
    raster = Raster(solved, region, 420 / max(region[2:]), device)
    bpy.context.scene.camera.data.dof.use_dof = False
    names = set_lamps(None)
    studio.settings(raster.size, 160)
    bpy.context.scene.cycles.use_denoising = False
    bpy.context.scene.view_layers[0].use_pass_combined = True
    bpy.context.scene.view_layers[0].use_pass_normal = True
    found = layers(folder)
    bpy.context.scene.view_layers[0].use_pass_normal = False

    def group(name):
        keys = [f"{pattern}.{c}" for c in "RGB" for pattern in (f"Combined_{name}",)]
        return np.stack([found[k] for k in keys], axis=2)
    alpha = next(v for k, v in found.items() if k.startswith("Combined.A") or k == "Combined.A")
    alpha = raster.bend(alpha[:, :, None])[..., 0]
    # leave the border out: there the photo shows what lies behind the device
    inside = (alpha > 0.995) & (hidden(raster) == 0)
    for _ in range(3):
        inside[1:-1, 1:-1] &= inside[2:, 1:-1] & inside[:-2, 1:-1] & inside[1:-1, 2:] \
            & inside[1:-1, :-2]
        inside[[0, -1]], inside[:, [0, -1]] = False, False
    target = to_linear(raster.photo(photo))[inside]
    basis = np.stack([raster.bend(group(name))[inside] for name in names], axis=2)   # n, rgb, lamps
    colours = np.zeros((len(names), 3))
    # small faces that look another way (the end of the device) count as much as large ones
    normal = raster.bend(np.stack([found[f"Normal.{c}"] for c in "XYZ"], axis=2))[inside]
    ring = np.array(lamp_ring(), float)
    side = (normal @ (ring / np.linalg.norm(ring, axis=1, keepdims=True)).T).argmax(1)
    count = np.bincount(side, minlength=len(ring))
    mean = np.bincount(side, target.mean(1), minlength=len(ring)) / np.maximum(count, 1)
    # and an error counts by how bright that face is, dark ones are not less important
    start = 1 / (mean[side] + 0.01) / np.sqrt(np.maximum(count[side], 400))
    start /= start.mean()
    weight = start
    for _ in range(6):
        for c in range(3):
            a = basis[:, c] * weight[:, None]
            b = target[:, c] * weight
            normal, right = a.T @ a, a.T @ b
            normal += np.eye(len(names)) * 2e-3 * np.trace(normal) / len(names)
            x = np.maximum(colours[:, c], 1e-3)
            step = 1 / np.linalg.eigvalsh(normal)[-1]
            momentum, previous = 1.0, x.copy()
            for _ in range(4000):                       # least squares without negative light
                following = (1 + math.sqrt(1 + 4 * momentum ** 2)) / 2
                y = x + (momentum - 1) / following * (x - previous)
                previous, momentum = x, following
                x = np.maximum(y - step * (normal @ y - right), 0)
            colours[:, c] = x
        miss = np.abs(np.einsum("ncl,lc->nc", basis, colours) - target).mean(1) \
            / (mean[side] + 0.01)
        weight = start * np.maximum(0.1, 1 / (1 + (miss / 1.0) ** 2))
    if os.environ.get("IPAQ_DEBUG"):
        found_ = np.einsum("ncl,lc->nc", basis, colours)
        for index, d in enumerate(ring):
            here = side == index
            if here.sum() > 20:
                print("  bin", d, here.sum(), "photo", np.round(np.median(target[here], 0), 3),
                      "fit", np.round(np.median(found_[here], 0), 3))
        for d, c in zip([*lamp_ring(), "room"], colours):
            print("  lamp", d, np.round(c, 3))
    say(f"  light of the photo: middle error {100 * np.median(miss):.0f} % of the brightness")
    layer = bpy.context.scene.view_layers[0]
    while layer.lightgroups:
        layer.lightgroups.remove(layer.lightgroups[0])
    return colours.tolist()


def into_photo(solved, region, device, photo, folder, stem, view, options, say):
    """<view>-photo.png"""
    import bpy
    import numpy as np
    import studio
    if options.crop:
        region = [float(v) for v in options.crop.split(",")]
    kept = folder / f"{stem}-light.json"
    if kept.exists() and not options.refit:
        colours = json.loads(kept.read_text())
    else:
        colours = fit_light(solved, region, device, photo, folder,
                            lambda raster: covered(view, raster), say)
        kept.write_text(json.dumps(colours))
    raster = Raster(solved, region, 1.0, device)       # as many pixels as the photo has
    bpy.context.scene.camera.data.dof.use_dof = False
    set_lamps(colours)
    studio.settings(raster.size, max(96, options.samples))
    found = layers(folder)
    render = np.stack([next(v for k, v in found.items() if k in (f"Combined.{c}", f"Image.{c}"))
                       for c in "RGBA"], axis=2)
    render = raster.bend(render)
    render = render * (1 - covered(view, raster)[..., None])
    alpha = np.clip(render[..., 3:], 0, 1)
    plain = raster.photo(photo)
    noise = np.random.default_rng(1).normal(0, 0.006, render[..., :1].shape)
    both = to_screen(render[..., :3] + to_linear(plain) * (1 - alpha))
    both = np.where(alpha > 0.5, both + noise, both)
    big = max(1, round(1500 / max(raster.out)))
    pair = np.hstack([plain, np.ones((raster.out[1], 6, 3)), both])
    write_picture(folder / f"{stem}-photo.png", pair.repeat(big, 0).repeat(big, 1) if big < 2
                  else enlarge(pair, big))
    say(f"  {folder}/{stem}-photo.png")


def enlarge(pixels, factor):
    import numpy as np
    height, width = pixels.shape[:2]
    columns, rows = np.meshgrid((np.arange(width * factor) + 0.5) / factor,
                                (np.arange(height * factor) + 0.5) / factor)
    return sample(pixels, columns, rows)


def compare(path, view, options):
    import numpy as np
    import glb
    import studio
    lines = []

    def say(text):
        print(text)
        lines.append(text)

    folder = (options.out or path.parent).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    photo = read_picture(path.parent / view["photo"])
    size = photo.shape[1], photo.shape[0]
    solved, known = solve_view(view, size)
    eye = f"{1 / solved.k:.0f} mm away" if solved.k > 1e-5 else "very far away"
    say(f"{path.stem}: {Path(view['photo']).name} {size[0]}x{size[1]}, camera {eye}, "
        f"{solved.s:.2f} px/mm, radial {solved.radial:+.3f}")
    table(solved, known, view, "solved with", say)
    if options.measure:
        axis, value = options.plane.split("=")
        for text in options.px:
            place = solved.unproject([[float(v) for v in text.split(",")]], axis, float(value))[0]
            say(f"  px {text} on {options.plane}: x {place[0]:.2f}  y {place[1]:.2f}  z {place[2]:.2f}")
        return
    checks = [p for p in view["points"] if p.get("check")]
    if options.solve:
        table(solved, [p for p in checks if "mm" in p], view, "check points", say)
        return

    model = options.model or path.parent / view["model"]
    objects, info = studio.load(model)
    rest = {name: thing.matrix_world.copy() for name, thing in objects.items()}
    clips = view.get("clips", {})
    for clip in set(clips) - set(info["clips"]):
        say(f"  PROBLEM: the model has no clip {clip}, its part stays at rest")
    studio.pose(objects, model, {c: v for c, v in clips.items() if c in info["clips"]})
    device = info["size_mm"]
    axis, sign = plane_of(view)
    index = "xyz".index(axis)
    for point in checks:
        if "part" not in point:
            continue
        name = point["part"]
        if name not in objects:
            say(f"  PROBLEM: the model has no part {name}")
            continue
        low, high = np.array(info["nodes"][name]["box"])
        place = (low + high) / 2
        place[index] = high[index] if sign > 0 else low[index]
        # move with the pose
        w, h, d = device
        start = np.array([place[0] - w / 2, d / 2 - place[2], h / 2 - place[1]]) * studio.MM
        moved = objects[name].matrix_world @ rest[name].inverted()
        moved = np.array(moved @ __import__("mathutils").Vector(start)) / studio.MM
        point["mm"] = [moved[0] + w / 2, h / 2 - moved[2], d / 2 - moved[1]]
    checks = [p for p in checks if "mm" in p]
    table(solved, checks, view, "CHECK points", say)

    if options.screen:
        studio.show(options.screen)
    # the part of the photo with the device in it
    corners = studio.bounds(objects) / studio.MM
    corners = np.stack([corners[:, 0] + device[0] / 2, device[1] / 2 - corners[:, 2],
                        device[2] / 2 - corners[:, 1]], axis=1)
    flat = solved.project(corners)
    margin = 0.04 * np.ptp(flat, axis=0).max()
    low = np.floor(np.maximum(flat.min(0) - margin, 0))
    high = np.ceil(np.minimum(flat.max(0) + margin, size))
    if "crop" in view:
        u, v, w, h = view["crop"]
        low, high = np.array([u, v], float), np.array([u + w, v + h], float)
    region = [*low, *(high - low)]
    if options.photo:
        into_photo(solved, region, device, photo, folder, path.stem, view, options, say)
        (folder / f"{path.stem}.txt").write_text("\n".join(lines) + "\n")
        return
    zoom = LONGEST / max(region[2:])
    raster = Raster(solved, region, zoom, device)
    out, drawn, drawn_size = raster.out, raster.drawn, raster.size
    columns, rows = raster.columns, raster.rows
    studio.light(__import__("bpy").context.scene.camera.matrix_world)
    shaded, alpha, item, paint, normal, deep, names = render_passes(
        folder, drawn_size, options.samples, objects)
    if solved.radial:
        pixels = np.stack([columns.ravel(), rows.ravel()], axis=1)
        ideal = solved.undistort(pixels) + [solved.cu, solved.cv]
        column = ((ideal[:, 0] - drawn[0]) * drawn_size[0] / drawn[2]).reshape(out[::-1])
        row = ((ideal[:, 1] - drawn[1]) * drawn_size[1] / drawn[3]).reshape(out[::-1])
        nearest = (np.clip(row, 0, drawn_size[1] - 1).astype(int),
                   np.clip(column, 0, drawn_size[0] - 1).astype(int))
        shaded, alpha = raster.bend(shaded), raster.bend(alpha)[..., 0]
        item, paint = item[nearest], paint[nearest]
        normal, deep = normal[nearest], deep[nearest]
    picture = raster.photo(photo)

    pixels_per_mm = solved.s * zoom
    alpha = alpha[..., None]
    blank = np.array([0.42, 0.45, 0.5])
    model_picture = shaded + (1 - alpha) * blank       # render has premultiplied colour
    write_picture(folder / f"{path.stem}-side.png", np.hstack([picture, model_picture]))
    write_picture(folder / f"{path.stem}-blend.png",
                  picture * (1 - 0.5 * alpha) + 0.5 * (shaded + (1 - alpha) * 0) * 1.0)
    drawing = picture * 0.75 + 0.12
    found = edges(item, paint, normal, deep, 0.6 * studio.MM)
    drawing[found] = [0.0, 0.85, 0.95]
    whole = item > 0
    rim = border(whole)
    paint_marks(drawing, rim, [1.0, 0.0, 0.8], 1, cross=False)

    def to_out(pixels):
        return (np.asarray(pixels, float) - region[:2]) * zoom

    for line in view.get("outlines", []):
        mask = whole
        if line.get("parts"):
            wanted = [n for n in names if n in line["parts"]]
            mask = np.isin(item, [names[n] for n in wanted])
            if not mask.any():
                say(f"  PROBLEM: outline {line['name']}: parts {line['parts']} not visible")
                continue
        edge = border(mask)
        spots = to_out(line["px"])
        distance = np.linalg.norm(edge[None] - spots[:, None], axis=2)
        error = distance.min(1) / pixels_per_mm
        for i, (u, v) in enumerate(spots.astype(int)):
            inside = 0 <= u < out[0] and 0 <= v < out[1] and mask[v, u]
            error[i] *= 1 if inside else -1
        say(f"OUTLINE {line['name']}: {len(error)} points, mean {error.mean():+.2f}, "
            f"rms {math.sqrt((error ** 2).mean()):.2f}, largest {error[np.abs(error).argmax()]:+.2f}"
            " mm (+ = model too large)")
        say("  " + " ".join(f"{value:+.2f}" for value in error))
        paint_marks(drawing, spots, [1.0, 0.9, 0.0], 5)
    if view.get("snap"):
        snap(view["snap"], whole, rim, picture, pixels_per_mm, drawing, say)
    if checks:
        paint_marks(drawing, to_out([p["px"] for p in checks]), [1.0, 0.9, 0.0], 7)
        paint_marks(drawing, to_out(solved.project([p["mm"] for p in checks])), [1.0, 0.1, 0.1], 7)
    write_picture(folder / f"{path.stem}-lines.png", drawing)
    (folder / f"{path.stem}.txt").write_text("\n".join(lines) + "\n")
    print(f"  pictures: {folder}/{path.stem}-side.png, -blend.png, -lines.png")
    return


def snap(reach, mask, rim, picture, pixels_per_mm, drawing, say):
    """Where the photo stops looking like its background, within `reach` mm of the
    model's silhouette."""
    import numpy as np
    soft = mask.astype(float)
    for _ in range(4):                                  # smooth mask: its slope is the normal
        for axis in (0, 1):
            soft = (np.roll(soft, 3, axis) + soft + np.roll(soft, -3, axis)) / 3
    slope_v, slope_u = np.gradient(soft)
    chosen = rim[::max(1, len(rim) // 400)]
    height, width = mask.shape
    steps = np.arange(-reach * pixels_per_mm, reach * pixels_per_mm + 0.5, 0.5)
    found = []
    for u, v in chosen:
        a, b = min(int(u), width - 1), min(int(v), height - 1)
        normal = -np.array([slope_u[b, a], slope_v[b, a]])
        if np.linalg.norm(normal) < 1e-6:
            continue
        normal /= np.linalg.norm(normal)
        line = np.array([u, v]) + steps[:, None] * normal
        if line.min() < 2 or (line > [width - 3, height - 3]).any():
            continue
        values = sample(picture, line[:, 0], line[:, 1])[::-1]        # from outside inwards
        change = np.abs(values - values[:6].mean(0)).max(1)
        step = change.max()
        if step < 0.1 or change[:6].max() > 0.3 * step:
            continue
        best = len(values) - 1 - int(np.argmax(change > 0.4 * step))
        found.append((-steps[best] / pixels_per_mm, *line[best]))
    if not found:
        return say("SNAP: no clear edge near the silhouette")
    found = np.array(found)
    error = found[:, 0]
    say(f"SNAP silhouette: {len(error)} of {len(chosen)} places, median {np.median(error):+.2f}, "
        f"90 % within {np.percentile(np.abs(error), 90):.2f} mm (+ = model too large)")
    paint_marks(drawing, found[:, 1:], [0.2, 1.0, 0.2], 1, cross=False)


def inside(options):
    failed = 0
    for path in options.views:
        path = path.resolve()
        try:
            compare(path, json.loads(path.read_text()), options)
        except (ValueError, KeyError, OSError) as error:
            failed += 1
            print(f"PROBLEM: {path.name} not compared: {type(error).__name__} {error}")
    if failed:
        raise SystemExit(1)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    arguments(argv)
    import generate3d
    return generate3d.run_blender(Path(__file__).resolve(), argv)


if __name__ == "__main__":
    if "--" in sys.argv:
        inside(arguments(sys.argv[sys.argv.index("--") + 1:]))
    else:
        sys.exit(main())
