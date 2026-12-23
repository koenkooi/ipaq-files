"""Pictures of a finished model: studio, lamps, cameras, poses.  Runs inside Blender.

A picture is made from the master scene (.blend, full materials) or from the GLB (what
other programs get).  The device lies on a sheet of paper that curves up behind it, the
lamps are large soft boxes with dark gaps between them, and the camera is a 90 mm lens.
Polished parts also mirror a real room: one of the small panoramas that come with Blender
(Poly Haven, CC0; read from the Blender installation, not part of this repository).
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import bake
import finish
import glb

# "side": straight at that side.  "from": (degrees to the right, degrees up) as seen from
# the front.  "table": (degrees to the right, degrees above the table), the device lies on
# its back and the camera stands at its lower end; with "face": "down" it lies on its front.
# "clips": {clip: moment 0..1}.
# Close-up: add "at": (x, y, z) in device mm and "width": mm across the picture, which
# is then square and 1200 pixels wide.
# Also: "stop": f-number, less is a shallower sharp zone; "light": one of LIGHTS;
# "paper": colour of the sheet, or None for a transparent picture without shadow.
VIEWS = {
    "front": {"side": "front"}, "back": {"side": "back"},
    "left": {"side": "left"}, "right": {"side": "right"},
    "top": {"side": "top"}, "bottom": {"side": "bottom"},
    "three-quarter": {"table": (-28, 42)},
    "back-three-quarter": {"table": (28, 46), "face": "down"},
}
# side: (direction from the device to the camera, up) in Blender axes
STRAIGHT = {"front": ((0, -1, 0), (0, 0, 1)), "back": ((0, 1, 0), (0, 0, 1)),
            "left": ((-1, 0, 0), (0, 0, 1)), "right": ((1, 0, 0), (0, 0, 1)),
            "top": ((0, 0, 1), (0, -1, 0)), "bottom": ((0, 0, -1), (0, -1, 0))}
MM = 0.001


def load(filename):
    """Empty scene with the model; returns {node name: object}.  Animations are left out,
    poses are set with `pose`."""
    if str(filename).endswith(".blend"):
        bpy.ops.wm.open_mainfile(filepath=str(filename))
        names = {node["name"] for node in glb.read(model_of(filename))[0]["nodes"]}
        for thing in list(bpy.context.scene.objects):
            if thing.name not in names:                  # left over from building
                bpy.data.objects.remove(thing)
        objects = {thing.name: thing for thing in bpy.context.scene.objects}
        for thing in objects.values():
            thing.rotation_mode = "QUATERNION"
        return objects, glb.summary(model_of(filename))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(filename))
    objects = {thing.name: thing for thing in bpy.context.scene.objects}
    for thing in objects.values():
        thing.animation_data_clear()
        thing.rotation_mode = "QUATERNION"
    info = glb.summary(filename)
    document, _ = glb.read(filename)
    for node in document["nodes"]:                       # resting state
        _place(objects[node["name"]], {"translation": node.get("translation", [0, 0, 0]),
                                       "rotation": [0, 0, 0, 1],
                                       "scale": node.get("scale", [1, 1, 1])})
    picture = bpy.data.materials.get("screen")
    for node in picture.node_tree.nodes if picture else []:
        if node.type == "TEX_IMAGE":
            node.interpolation = "Closest"
    # a clear sheet needs its mirror image, which alpha blending alone does not give
    for material in list(bpy.data.materials):
        standard = finish.FINISHES.get(material.name.split(".")[0], {})
        if standard.get("clear") or standard.get("milky") is not None:
            finish.remember(material, standard)
            finish.build(material, MM)
    bpy.context.view_layer.update()
    return objects, info


def model_of(filename):
    """The GLB that belongs to a master scene (the poses come from it)."""
    filename = Path(filename)
    if filename.suffix != ".blend":
        return filename
    if bpy.data.filepath and Path(bpy.data.filepath).resolve() == filename.resolve():
        return Path(bpy.context.scene["glb"])
    raise ValueError(f"load {filename} first")


def _place(thing, values):
    if "translation" in values:
        x, y, z = values["translation"]
        thing.location = (x, -z, y)
    if "rotation" in values:
        x, y, z, w = values["rotation"]
        thing.rotation_quaternion = Quaternion((w, x, -z, y))
    if "scale" in values:
        x, y, z = values["scale"]
        thing.scale = (x, z, y)


def pose(objects, filename, states):
    for name, values in glb.pose(model_of(filename), states or {}).items():
        _place(objects[name], values)
    bpy.context.view_layer.update()


def show(picture):
    """Put a picture on the display.  Any size: it fills the display exactly."""
    image = bpy.data.images.load(str(Path(picture).resolve()))
    material = bpy.data.materials["screen"]
    for node in material.node_tree.nodes:
        if node.type == "TEX_IMAGE":
            node.image, node.interpolation = image, "Closest"


def bounds(objects):
    """All corners of the visible meshes, in metres."""
    points = [thing.matrix_world @ Vector(corner) for thing in objects.values()
              if thing.type == "MESH" and thing.scale[0] for corner in thing.bound_box]
    return np.array(points)


# ------------------------------------------------------------------------ light

# Lamps are glowing sheets: direction from the device to the lamp (right, up, off the
# paper), size (across, high) and distance in metres, strength, colour, softness of the
# border (0 hard .. 1 no flat middle).
# "mirror": panorama, strength and turn, see `surroundings`; or "room": colour and strength
# of an even light from everywhere.
LIGHTS = {
    # for straight views and close-ups: a box beside the camera, whose soft border runs over
    # flat chrome and the display, a strip on each side, dark in between
    "studio": {"lamps": [((-0.80, 0.40, 1.05), (1.10, 1.10), 0.70, 9.5, "#fffaf3", 1.0),
                         ((-1.0, 0.00, 0.30), (0.14, 1.00), 0.62, 9.0, "#f4f8ff", 0.6),
                         ((1.0, 0.15, 0.30), (0.14, 1.00), 0.62, 9.0, "#ffffff", 0.6),
                         ((0.20, 1.30, 0.45), (1.00, 0.22), 0.75, 5.0, "#f4f8ff", 0.7)],
               "mirror": ("interior", 0.40, 0), "exposure": 0.30},
    # for a device on the table: box from the left, light from behind along the edges
    "table": {"lamps": [((-0.95, 0.55, 1.10), (0.80, 0.80), 0.70, 12.0, "#fffaf3", 0.8),
                        ((1.0, 0.15, 0.35), (0.15, 1.00), 0.62, 6.0, "#ffffff", 0.6),
                        ((0.20, 1.30, 0.45), (1.00, 0.22), 0.75, 5.0, "#f4f8ff", 0.7)],
              "mirror": ("studio", 0.35, 90), "exposure": 0.50},
    # one large window from the left, for a calm picture of dark devices
    "window": {"lamps": [((-1.0, 0.55, 0.75), (0.80, 0.80), 0.70, 13.0, "#f3f7ff", 0.6),
                         ((1.0, 0.30, 0.15), (0.12, 0.90), 0.60, 7.0, "#fff6ea", 0.6)],
               "room": ("#d8dce2", 0.36), "exposure": 0.25},
    # stripes: reflections of parallel lamps show every dent and pinch of a surface
    "stripes": {"lamps": [((-0.60 + 0.24 * i, 1.0, 1.0), (0.055, 2.0), 0.60, 9.0, "#ffffff", 0.1)
                          for i in range(6)], "room": ("#ffffff", 0.05), "exposure": 0.0},
}
PAPER = "#f0f0ee"


def _glow(name, colour, strength, border):
    """Emission that fades towards the border of a sheet."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    place, split = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(place.outputs["Generated"], split.inputs[0])
    shares = []
    for axis in (0, 1):
        away = tree.nodes.new("ShaderNodeMath")            # 0 in the middle, 1 at the border
        away.operation = "MULTIPLY_ADD"
        tree.links.new(split.outputs[axis], away.inputs[0])
        away.inputs[1].default_value, away.inputs[2].default_value = 2, -1
        size = tree.nodes.new("ShaderNodeMath")
        size.operation = "ABSOLUTE"
        tree.links.new(away.outputs[0], size.inputs[0])
        fade = tree.nodes.new("ShaderNodeMapRange")
        fade.interpolation_type = "SMOOTHSTEP"
        tree.links.new(size.outputs[0], fade.inputs["Value"])
        fade.inputs["From Min"].default_value = min(0.98, 1 - border)
        fade.inputs["From Max"].default_value = 1.0
        fade.inputs["To Min"].default_value, fade.inputs["To Max"].default_value = strength, 0.0
        shares.append(fade.outputs[0])
    both = tree.nodes.new("ShaderNodeMath")
    both.operation = "MULTIPLY"
    tree.links.new(shares[0], both.inputs[0])
    tree.links.new(shares[1], both.inputs[1])
    scale = tree.nodes.new("ShaderNodeMath")
    scale.operation = "DIVIDE"
    tree.links.new(both.outputs[0], scale.inputs[0])
    scale.inputs[1].default_value = max(strength, 1e-9)
    glow, out = tree.nodes.new("ShaderNodeEmission"), tree.nodes.new("ShaderNodeOutputMaterial")
    glow.inputs["Color"].default_value = (*finish.linear(colour), 1)
    tree.links.new(scale.outputs[0], glow.inputs["Strength"])
    # added to what is behind the sheet: lamps that overlap have no edges in a mirror
    behind, total = tree.nodes.new("ShaderNodeBsdfTransparent"), tree.nodes.new("ShaderNodeAddShader")
    tree.links.new(glow.outputs[0], total.inputs[0])
    tree.links.new(behind.outputs[0], total.inputs[1])
    tree.links.new(total.outputs[0], out.inputs[0])
    return material


def lamp(direction, size, distance, strength, colour="#ffffff", border=0.5, target=(0, 0, 0)):
    """Glowing sheet that looks at the target; the camera does not see it, mirrors do.
    direction in Blender axes, sizes in metres."""
    mesh = bpy.data.meshes.new("lamp")
    w, h = size[0] / 2, size[1] / 2
    mesh.from_pydata([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [], [(0, 1, 2, 3)])
    mesh.materials.append(_glow("lamp", colour, strength, border))
    thing = bpy.data.objects.new("lamp", mesh)
    bpy.context.scene.collection.objects.link(thing)
    away = Vector(direction).normalized()
    thing.location = Vector(target) + away * distance
    thing.rotation_euler = away.to_track_quat("Z", "Y").to_euler()
    thing.visible_camera = False
    thing.visible_shadow = False
    return thing


def room(colour="#cfd4da", strength=0.16, up=None, contrast=0.0):
    """Dim light from everywhere; with `up` it is brighter from that direction (Blender axes),
    by a factor of 1 +- contrast.  A room without any difference makes surfaces look flat."""
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("room")
    scene.world.use_nodes = True
    background = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Color"].default_value = (*finish.linear(colour), 1)
    background.inputs["Strength"].default_value = strength
    if up is None or not contrast:
        return
    nodes, links = scene.world.node_tree.nodes, scene.world.node_tree.links
    place, along = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeVectorMath")
    along.operation = "DOT_PRODUCT"
    links.new(place.outputs["Generated"], along.inputs[0])
    along.inputs[1].default_value = Vector(up).normalized()
    change = nodes.new("ShaderNodeMapRange")
    change.interpolation_type = "SMOOTHSTEP"
    links.new(along.outputs["Value"], change.inputs["Value"])
    change.inputs["From Min"].default_value, change.inputs["From Max"].default_value = -1, 1
    change.inputs["To Min"].default_value = strength * (1 - contrast)
    change.inputs["To Max"].default_value = strength * (1 + contrast)
    links.new(change.outputs[0], background.inputs["Strength"])


def stage(camera_matrix, face=None):
    """Axes (right, up, off the paper) of the studio: the paper lies behind the side of the
    device that the camera sees most of, or behind `face` ("front": the back is on the
    paper).  Returns (3x3 matrix, axis number, sign)."""
    back = camera_matrix.to_3x3() @ Vector((0, 0, 1))
    if face:
        back = Vector(STRAIGHT[face][0])
    axis = max(range(3), key=lambda i: abs(back[i]))
    sign = math.copysign(1, back[axis])
    normal = Vector([sign if i == axis else 0 for i in range(3)])
    up = camera_matrix.to_3x3() @ Vector((0, 1, 0))
    up = (up - normal * up.dot(normal)).normalized()
    return Matrix((up.cross(normal), up, normal)).transposed(), axis, sign


def light(camera_matrix, name="studio", target=(0, 0, 0), face=None):
    """The lamps of a set.  They stand still relative to the paper and turn with the camera."""
    clear_stage()
    setup = LIGHTS[name] if isinstance(name, str) else name
    turn = stage(camera_matrix, face)[0]
    for direction, size, distance, strength, colour, border in setup["lamps"]:
        lamp(turn @ Vector(direction), size, distance, strength, colour, border, target)
    if "mirror" in setup:
        picture, strength, about = setup["mirror"]
        surroundings(picture, strength, turn, about)
    else:
        colour, strength = setup["room"]
        room(colour, strength, turn @ Vector((-0.45, 0.9, 0.3)), 0.75)
    bpy.context.scene.view_settings.exposure = setup["exposure"]


def clear_stage():
    for thing in [t for t in bpy.context.scene.objects
                  if t.type == "LIGHT" or t.name.split(".")[0] in ("lamp", "paper")]:
        bpy.data.objects.remove(thing)


def paper(points, camera_matrix, colour=PAPER, size=0.9, face=None):
    """Sheet under the device: it touches the side that looks away from the camera and
    curves up far behind it."""
    turn, axis, sign = stage(camera_matrix, face)
    right, up, normal = (turn.col[i].copy() for i in range(3))
    low = points[:, axis].min() if sign > 0 else points[:, axis].max()
    middle = Vector((points.min(0) + points.max(0)) / 2)
    foot = middle - normal * middle.dot(normal) + Vector([low if i == axis else 0 for i in range(3)])
    profile = [(-size, 0.0), (size * 0.55, 0.0)]
    bend = 0.35
    for step in range(1, 13):
        angle = math.pi / 2 * step / 12 * 0.9
        profile.append((size * 0.55 + bend * math.sin(angle), bend * (1 - math.cos(angle))))
    corners, faces = [], []
    for along, rise in profile:
        for side in (-2 * size, 2 * size):
            corners.append(tuple(foot + up * along + normal * (rise - 0.00002) + right * side))
    for i in range(len(profile) - 1):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    mesh = bpy.data.meshes.new("paper")
    mesh.from_pydata(corners, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    material = bpy.data.materials.new("paper")
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*finish.linear(colour), 1)
    shader.inputs["Roughness"].default_value = 0.75
    shader.inputs["Specular IOR Level"].default_value = 0.25
    mesh.materials.append(material)
    thing = bpy.data.objects.new("paper", mesh)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def surroundings(picture, strength, axes, turn=0.0, colour=0.35):
    """A photographed room instead of the even light of `room`: metal and glass mirror
    things in it.  picture: name of a panorama of Blender ("interior", "studio", "city",
    "courtyard", ...); axes: 3x3 matrix with right, up and off the paper as columns; the
    ceiling of the room is where the paper faces; turn: degrees about that direction;
    colour: 0 grey .. 1 as photographed, so that silver stays silver."""
    filename = Path(bpy.utils.resource_path("LOCAL")) / "datafiles/studiolights/world" \
        / f"{picture}.exr"
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("surroundings")
    scene.world.use_nodes = True
    nodes, links = scene.world.node_tree.nodes, scene.world.node_tree.links
    background = next(n for n in nodes if n.type == "BACKGROUND")
    image = nodes.new("ShaderNodeTexEnvironment")
    image.image = bpy.data.images.load(str(filename), check_existing=True)
    place, pack = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeCombineXYZ")
    axes = axes @ Matrix.Rotation(math.radians(turn), 3, "Z")
    for index in range(3):
        along = nodes.new("ShaderNodeVectorMath")
        along.operation = "DOT_PRODUCT"
        links.new(place.outputs["Generated"], along.inputs[0])
        along.inputs[1].default_value = axes.col[index]
        links.new(along.outputs["Value"], pack.inputs[index])
    links.new(pack.outputs[0], image.inputs["Vector"])
    pale = nodes.new("ShaderNodeHueSaturation")
    pale.inputs["Saturation"].default_value = colour
    links.new(image.outputs["Color"], pale.inputs["Color"])
    links.new(pale.outputs["Color"], background.inputs["Color"])
    background.inputs["Strength"].default_value = strength


def world(strength=0.55):
    """Old name: dim room, for callers that add their own lamps."""
    room("#e6eaee", strength)


TONE = ("AgX", "AgX - Punchy")


def settings(size, samples, transparent=True, tone=TONE):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    bake.device()
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = True, 0.008
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.denoising_prefilter = "ACCURATE"
    scene.cycles.seed = 1
    scene.cycles.max_bounces, scene.cycles.transparent_max_bounces = 10, 16
    scene.cycles.sample_clamp_indirect = 6.0
    scene.cycles.blur_glossy = 0.3
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = transparent
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.view_settings.view_transform, scene.view_settings.look = tone
    for name in dir(scene.render):          # no paths, dates and render times in the PNG
        if name.startswith("use_stamp_"):
            setattr(scene.render, name, False)


def camera(matrix, focal=None, width=None, clip=(0.005, 20)):
    """Camera object; `focal`: focal length in picture widths, or `width`: the visible
    width in metres of a view without perspective."""
    scene = bpy.context.scene
    if scene.camera:
        bpy.data.objects.remove(scene.camera)
    data = bpy.data.cameras.new("camera")
    thing = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(thing)
    data.sensor_fit = "HORIZONTAL"
    data.clip_start, data.clip_end = clip
    if width:
        data.type, data.ortho_scale = "ORTHO", width
    else:
        data.sensor_width, data.lens = 36.0, 36.0 * focal
    thing.matrix_world = matrix
    scene.camera = thing
    return thing


def sharpen(thing, point, stop):
    """Real lens: only the distance of `point` is fully sharp."""
    data = thing.data
    data.dof.use_dof = True
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 9
    along = thing.matrix_world.to_3x3() @ Vector((0, 0, -1))
    data.dof.focus_distance = (Vector(point) - thing.matrix_world.translation).dot(along)


def look(direction, up, centre, distance):
    back = Vector(direction).normalized()
    right = Vector(up).cross(back).normalized()
    matrix = Matrix((right, back.cross(right), back)).transposed().to_4x4()
    matrix.translation = Vector(centre) + back * distance
    return matrix


DISTANCE = 0.50        # metres from the lens to the device: a 90 mm lens at arm's length
CLOSE = 1200            # pixels of a close-up


def facing(view):
    """The side that looks up in a "table" view, or None."""
    return None if "table" not in view else "back" if view.get("face") == "down" else "front"


def frame(objects, view, scale, device, margin=None):
    """Camera and picture size for one of the VIEWS."""
    points = bounds(objects)
    centre = (points.min(0) + points.max(0)) / 2
    margin = margin if margin is not None else 2.0 if view.get("paper", PAPER) is None else 9.0
    if "at" in view:
        centre = np.array([view["at"][0] - device[0] / 2, device[2] / 2 - view["at"][2],
                           device[1] / 2 - view["at"][1]]) * MM
    if "side" in view:
        direction, up = STRAIGHT[view["side"]]
    elif "table" in view:
        turn, rise = (math.radians(v) for v in view["table"])
        up = Vector(STRAIGHT[facing(view)][0])
        away = Vector((0, 0, 1))                             # from the lower end to the top
        right = away.cross(up)
        direction = up * math.sin(rise) + math.cos(rise) * (right * math.sin(turn)
                                                            - away * math.cos(turn))
    else:
        turn, rise = (math.radians(v) for v in view["from"])
        direction = (math.sin(turn) * math.cos(rise), -math.cos(turn) * math.cos(rise),
                     math.sin(rise))
        up = (0, 0, 1)
    matrix = look(direction, up, centre, DISTANCE)
    if "at" in view:
        thing = camera(matrix, focal=DISTANCE / (view["width"] * MM))
        sharpen(thing, centre, view.get("stop", 20))
        return [round(CLOSE * scale / 6)] * 2
    inverse = np.array(matrix.inverted())
    local = points @ inverse[:3, :3].T + inverse[:3, 3]
    flat = local[:, :2] / -local[:, 2:]
    low, high = flat.min(0) * DISTANCE, flat.max(0) * DISTANCE
    middle, extent = (low + high) / 2, high - low + 2 * margin * MM
    size = [round(v / MM * scale) for v in extent]
    thing = camera(matrix, focal=DISTANCE / (size[0] / scale * MM))
    thing.data.shift_x = middle[0] / extent[0]
    thing.data.shift_y = middle[1] / extent[0]
    # sharp on the nearest face, a little soft towards the far end
    way = np.array(Vector(direction).normalized())
    reach = float((points @ way).max() - centre @ way)
    near = centre + way * (reach if "side" in view else min(reach, 0.01))
    sharpen(thing, near, view.get("stop", 22))
    return size


def strip(filename):
    """Take the text out of a PNG file: Blender notes render times and file names there."""
    data, place = Path(filename).read_bytes(), 8
    kept = [data[:place]]
    while place < len(data):
        end = place + 12 + int.from_bytes(data[place:place + 4], "big")
        if data[place + 4:place + 8] not in (b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"):
            kept.append(data[place:end])
        place = end
    Path(filename).write_bytes(b"".join(kept))


def pictures(filename, views, scale=6.0, samples=128, screen=None, folder=None):
    """Write preview-3d-<view>.png in `folder`, default next to the file."""
    folder = Path(folder or Path(filename).parent)
    folder.mkdir(parents=True, exist_ok=True)
    for name, view in views.items():
        objects, info = load(filename)
        pose(objects, filename, view.get("clips"))
        if screen:
            show(screen)
        size = frame(objects, view, scale, info["size_mm"])
        matrix = bpy.context.scene.camera.matrix_world
        light(matrix, view.get("light", "table" if facing(view) else "studio"), face=facing(view))
        sheet = view.get("paper", PAPER)
        if sheet:
            paper(bounds(objects), matrix, sheet, face=facing(view))
        settings(size, samples, transparent=not sheet)
        target = folder / f"preview-3d-{name}.png"
        bpy.context.scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        strip(target)
        print(f"  {target} {size[0]}x{size[1]}")
