"""Texture atlas of a model: unwrap the parts and bake their finishes.  Runs inside Blender.

All opaque parts share one set of textures: base colour, normal, and occlusion with
roughness and metallic in one picture, as glTF wants them.  Every face goes onto one of
six straight views of its part, so 1 mm is the same number of pixels everywhere and the
paint grain has its real size.  Give hidden parts less room with Kit.part(..., detail=0.3).
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import os
import time
from pathlib import Path

import bpy
import numpy as np

import finish

PAD = 4                 # pixels of air round every piece
MM = 0.001


def device(gpu=True):
    """Cycles on the graphics processor when there is one, unless IPAQ_RENDER=CPU."""
    gpu = gpu and os.environ.get("IPAQ_RENDER", "GPU") != "CPU"
    settings = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("METAL", "OPTIX", "CUDA", "HIP") if gpu else ():
        try:
            settings.compute_device_type = kind
        except TypeError:
            continue
        settings.get_devices()
        if any(d.type == kind for d in settings.devices):
            for item in settings.devices:
                item.use = item.type == kind
            bpy.context.scene.cycles.device = "GPU"
            return kind
    bpy.context.scene.cycles.device = "CPU"
    return "CPU"


# ------------------------------------------------------------------- unwrapping


def _groups(count, pairs):
    """Number of the connected group of every item; pairs: (n, 2) connected items."""
    label = np.arange(count)
    if not len(pairs):
        return label
    a, b = pairs.T
    while True:
        low = np.minimum(label[a], label[b])
        new = label.copy()
        np.minimum.at(new, label[a], low)
        np.minimum.at(new, label[b], low)
        new = new[new]
        if (new == label).all():
            break
        label = new
    return np.unique(label, return_inverse=True)[1]


def _pieces(mesh):
    """Direction 0..5 (+X -X +Y -Y +Z -Z) and piece number of every face."""
    count = len(mesh.polygons)
    normals = np.empty(count * 3, np.float32)
    mesh.polygons.foreach_get("normal", normals)
    normals = normals.reshape(-1, 3)
    area = np.empty(count, np.float32)
    mesh.polygons.foreach_get("area", area)
    totals = np.empty(count, np.int32)
    mesh.polygons.foreach_get("loop_total", totals)
    owner = np.repeat(np.arange(count), totals)
    edge = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("edge_index", edge)
    order = np.argsort(edge, kind="stable")
    edge, owner_sorted = edge[order], owner[order]
    same = np.nonzero(edge[1:] == edge[:-1])[0]
    pairs = np.stack([owner_sorted[same], owner_sorted[same + 1]], axis=1)
    # value of each of the six directions for each face
    value = np.concatenate([normals, -normals], axis=1)[:, [0, 3, 1, 4, 2, 5]]
    side = value.argmax(1)
    for _ in range(3):                      # small pieces join a neighbour that also sees them
        inner = pairs[side[pairs[:, 0]] == side[pairs[:, 1]]]
        piece = _groups(count, inner)
        size = np.bincount(piece, area)
        small = size < 1.5 * MM * MM
        border = pairs[piece[pairs[:, 0]] != piece[pairs[:, 1]]]
        border = np.vstack([border, border[:, ::-1]])
        border = border[small[piece[border[:, 0]]]
                        & (size[piece[border[:, 0]]] <= size[piece[border[:, 1]]])]
        if not len(border):
            break
        wanted = {}
        for mine, other in zip(piece[border[:, 0]].tolist(), side[border[:, 1]].tolist()):
            wanted.setdefault(mine, []).append(other)
        worst = np.full((len(size), 6), 9.0, np.float32)
        solid = area > 1e-13
        for direction in range(6):
            np.minimum.at(worst[:, direction], piece[solid], value[solid, direction])
        changed = False
        for mine, others in wanted.items():
            best = max(sorted(set(others)), key=others.count)
            if worst[mine, best] > 0.2:
                side[piece == mine] = best
                changed = True
        if not changed:
            break
    return side, _groups(count, pairs[side[pairs[:, 0]] == side[pairs[:, 1]]])


# right and up of the six straight views, never mirrored
_VIEW = np.array([[[0, 1, 0], [0, 0, 1]], [[0, -1, 0], [0, 0, 1]],
                  [[-1, 0, 0], [0, 0, 1]], [[1, 0, 0], [0, 0, 1]],
                  [[1, 0, 0], [0, 1, 0]], [[-1, 0, 0], [0, 1, 0]]], float)


def _pack(sizes, side, cell=4):
    """Places of rectangles (pixels) in a square, or None when they do not fit."""
    columns = side // cell
    sky = np.zeros(columns, np.int64)
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], -sizes[i][0], i))
    result = np.zeros((len(sizes), 2), np.int64)
    for index in order:
        width, height = sizes[index]
        need = -(-int(width) // cell)
        if need > columns:
            return None
        if need == 1:
            tops = sky
        else:
            tops = np.lib.stride_tricks.sliding_window_view(sky, need).max(1)
        column = int(tops.argmin())
        top = int(tops[column])
        if top + height > side:
            return None
        sky[column:column + need] = top + height
        result[index] = column * cell, top
    return result


def unwrap(things, side):
    """UV coordinates for the objects in one square atlas.  Returns pixels per mm."""
    pieces = []
    for thing in things:
        mesh = thing.data
        direction, piece = _pieces(mesh)
        totals = np.empty(len(mesh.polygons), np.int32)
        mesh.polygons.foreach_get("loop_total", totals)
        vertex = np.empty(len(mesh.loops), np.int32)
        mesh.loops.foreach_get("vertex_index", vertex)
        points = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", points)
        corner = points.reshape(-1, 3)[vertex] / MM
        view = _VIEW[np.repeat(direction, totals)]
        flat = np.einsum("nij,nj->ni", view, corner)
        of = np.repeat(piece, totals)
        count = piece.max() + 1
        low, high = np.full((count, 2), 1e9), np.full((count, 2), -1e9)
        np.minimum.at(low, of, flat)
        np.maximum.at(high, of, flat)
        # wide pieces lie down, so that rows fill well
        extent = high - low
        tall = extent[:, 1] > extent[:, 0]
        local = flat - low[of]
        turned = np.stack([local[:, 1], extent[of, 0] - local[:, 0]], axis=1)
        local = np.where(tall[of, None], turned, local)
        extent = np.where(tall[:, None], extent[:, ::-1], extent)
        pieces.append((thing, of, local, extent * thing.get("detail", 1.0),
                       thing.get("detail", 1.0)))
    extents = np.vstack([p[3] for p in pieces])
    density = np.sqrt(side * side * 0.9 / max(1e-9, float((extents.prod(1)).sum())))
    while True:
        sizes = np.ceil(extents * density).astype(int) + 2 * PAD + 1
        places = _pack(sizes, side)
        if places is not None:
            break
        density *= 0.97
    start = 0
    for thing, of, local, extent, detail in pieces:
        mesh = thing.data
        while mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers[0])
        layer = mesh.uv_layers.new(name="UVMap")
        uv = (local * detail * density + PAD + places[start:start + len(extent)][of]) / side
        layer.data.foreach_set("uv", uv.astype(np.float32).ravel())
        start += len(extent)
    return density, len(extents)


# ----------------------------------------------------------------------- baking


def _save(filename, pixels, quality):
    import OpenImageIO as oiio
    pixels = np.ascontiguousarray((np.clip(pixels, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1])
    spec = oiio.ImageSpec(pixels.shape[1], pixels.shape[0], 3, oiio.UINT8)
    spec.attribute("Compression", f"jpeg:{quality}")
    spec.attribute("jpeg:subsampling", "4:4:4")
    output = oiio.ImageOutput.create(str(filename))
    if not output.open(str(filename), spec):
        raise OSError(output.geterror())
    output.write_image(pixels)
    output.close()


def _without_dots(shade):
    """Occlusion without single black dots.  Thin slivers in a flat face shade themselves and come
    out as short rows of black pixels; a real seam is longer and a real hole is wider."""
    around = np.median([np.roll(shade, (down, right), (0, 1))
                        for down in (-1, 0, 1) for right in (-1, 0, 1)], axis=0)
    dark = shade < around - 0.2
    number = np.full(shade.shape, -1)
    number[dark] = np.arange(dark.sum())
    pairs = []
    for down, right in ((0, 1), (1, 0), (1, 1), (1, -1)):
        other = np.roll(number, (-down, -right), (0, 1))
        both = (number >= 0) & (other >= 0)
        pairs.append(np.stack([number[both], other[both]], axis=1))
    group = _groups(dark.sum(), np.vstack(pairs))
    small = np.zeros(shade.shape, bool)
    small[dark] = np.bincount(group, minlength=len(group))[group] <= 16
    return np.where(small, around, shade)


def bake(things, side, folder, samples=16):
    """Textures of the objects in `folder`; returns {"base", "orm", "normal"}: file names.
    Materials must have finishes; they are left as flat constants."""
    start = time.time()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    device()
    scene.cycles.use_denoising = False
    scene.cycles.seed = 3
    scene.render.bake.margin = PAD
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_selected_to_active = False
    density, count = unwrap(things, side)
    materials = {slot.material for thing in things for slot in thing.material_slots}
    hidden = {thing: thing.hide_render for thing in scene.objects}
    for thing in scene.objects:
        thing.hide_render = thing not in things
        thing.select_set(thing in things)
    bpy.context.view_layer.objects.active = things[0]
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, kind, size, quality, spp in (("base", "EMIT", side, 90, samples),
                                           ("orm", "EMIT", side // 2, 90, samples),
                                           ("normal", "NORMAL", side, 93, samples)):
        image = bpy.data.images.new("bake-" + name, size, size, alpha=True, float_buffer=True)
        image.colorspace_settings.name = "Non-Color"
        image.generated_color = (0, 0, 0, 0)
        finish.rebuild(MM, "surface" if name == "normal" else name, 1 / density, materials)
        for material in sorted(materials, key=lambda m: m.name):
            node = material.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = image
            material.node_tree.nodes.active = node
        scene.cycles.samples = spp
        bpy.ops.object.bake(type=kind, use_clear=True)
        pixels = np.empty(size * size * 4, np.float32)
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(size, size, 4)
        bpy.data.images.remove(image)
        empty = pixels[..., 3] < 0.5
        colour = pixels[..., :3]
        if name == "normal":
            fill = [0.5, 0.5, 1.0]
        else:
            fill = colour[~empty].mean(0) if (~empty).any() else [0.5] * 3
        colour[empty] = fill
        if name == "orm":
            colour[..., 0] = _without_dots(colour[..., 0])
        if name == "base":
            colour = np.where(colour <= 0.0031308, colour * 12.92,
                              1.055 * np.maximum(colour, 1e-9) ** (1 / 2.4) - 0.055)
        files[name] = Path(folder) / f"{name}.jpg"
        _save(files[name], colour, quality)
    for thing, state in hidden.items():
        thing.hide_render = state
        thing.select_set(False)
    size = sum(f.stat().st_size for f in files.values()) / 1e6
    print(f"  baked {len(things)} parts, {count} pieces, {density:.1f} px/mm, {side} px, "
          f"{size:.1f} MB, {time.time() - start:.0f} s")
    return files
