#!/usr/bin/env python3
"""Tests of the 3D kit and of the photo comparison.

    python3 3d/test_3d.py [WORK-DIRECTORY]

The comparison is proven on made-up photographs: Blender draws the sample device
with a known camera, its own projection says where the picked points are, and
compare.py has to find the camera again.  One of the points is wrong on purpose.
Needs Blender; the pictures stay in the work directory when one is given.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import json
import math
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

# device mm, name, check?   corners and marks of the sample device
POINTS = [((8, 8, 11.8), "recess left top", 0), ((52, 8, 11.8), "recess right top", 0),
          ((8, 64, 11.8), "recess left bottom", 0), ((52, 64, 11.8), "recess right bottom", 0),
          ((11, 11, 11.9), "picture left top", 1), ((49, 61.667, 11.9), "picture right bottom", 1),
          ((30, 79, 14.6), "home button", 1), ((52, 6, 13.7), "light", 0),
          ((12, 0, 7), "jack", 0), ((43, 0, 7), "slot", 0), ((30, 90, 7), "bottom end", 0)]
BACK = [((10, 80, 0.3), "screw", 1), ((30, 40, 0), "label", 1), ((55, 0, 9), "stylus", 0),
        ((12, 0, 7), "jack", 0), ((43, 0, 7), "slot", 0), ((5, 10, 0), "left top", 0),
        ((55, 10, 0), "right top", 0), ((5, 80, 0), "left bottom", 0),
        ((55, 80, 0), "right bottom", 0), ((60, 45, 7), "left side", 0),
        ((60, 20, 7), "left side top", 0), ((60, 75, 7), "left side bottom", 0)]


def scene(folder):
    """In Blender: draw the photographs and write their view files."""
    import bpy
    import numpy as np
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    import camera
    import compare
    import studio
    model = folder / "sample/sample.glb"
    for name, points, side, turn, rise, lens, radial in (
            ("front-tilted", POINTS, "front", 24, 17, 1.6, 0.0),
            ("back-wide", BACK, "back", 152, 28, 1.1, -0.03)):
        studio.load(model)
        size = (1200, 1600)
        turned, risen = math.radians(turn), math.radians(rise)
        direction = Vector((math.sin(turned) * math.cos(risen), -math.cos(turned) * math.cos(risen),
                            math.sin(risen)))
        matrix = studio.look(direction, (0.05, 0.02, 1), (0.003, 0, -0.002), 0.105 * lens * 1.4)
        thing = studio.camera(matrix, focal=lens)
        studio.light(matrix)
        studio.room("#2f7fd0", 1.0)                 # plain background, unlike the device ..
        seen = bpy.context.scene.world.cycles_visibility
        seen.glossy = seen.diffuse = False          # .. which must not mirror it
        studio.settings(size, 48, transparent=False)
        bpy.context.scene.render.filepath = str(folder / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        scene = bpy.context.scene
        picked = []
        for (x, y, z), label, check in points:
            place = Vector((x - 30, 7 - z, 45 - y)) * 0.001
            u, v, _ = world_to_camera_view(scene, thing, place)
            picked.append([u * size[0], (1 - v) * size[1]])
        if radial:                          # bend the picture like a phone lens does
            lens_model = camera.Camera(np.eye(3), 0, 0, 1, 0, size[0] / 2, size[1] / 2, radial,
                                       (0, 0, 0), size)
            flat = compare.read_picture(folder / f"{name}.png")
            columns, rows = np.meshgrid(np.arange(size[0]) + 0.5, np.arange(size[1]) + 0.5)
            ideal = lens_model.undistort(np.stack([columns.ravel(), rows.ravel()], axis=1))
            bent = compare.sample(flat, ideal[:, 0].reshape(size[::-1]) + size[0] / 2,
                                  ideal[:, 1].reshape(size[::-1]) + size[1] / 2)
            compare.write_picture(folder / f"{name}.png", bent)
            offset = np.array(picked) - [size[0] / 2, size[1] / 2]
            norm = (size[0] ** 2 + size[1] ** 2) / 4
            picked = (offset * (1 + radial * (offset ** 2).sum(1, keepdims=True) / norm)
                      + [size[0] / 2, size[1] / 2]).tolist()
        items = []
        for ((x, y, z), label, check), px in zip(points, picked):
            items.append({"name": label, "px": px, "mm": [x, y, z], "check": bool(check)})
        if side == "front":
            x, y, z = 30, 79, 14.6
            items.append({"name": "home as a part", "px": picked[6], "part": "button-home",
                          "check": True})
            # the same pixel, with the model 1 mm away from it: must be reported as 1 mm
            items.append({"name": "wrong by 1 mm", "px": picked[6], "mm": [x + 1, y, z],
                          "check": True})
        view = {"model": "sample/sample.glb", "photo": f"{name}.png", "side": side,
                "radial": bool(radial), "points": items, "snap": 1.5}
        (folder / f"{name}.json").write_text(json.dumps(view, indent=1))


def shapes():
    """In Blender's Python: outlines and solver."""
    import camera
    import outline as ol
    camera.selftest()
    assert abs(ol.area(ol.circle(3, 4, 2, 400)) - math.pi * 4) < 0.01
    assert abs(ol.area(ol.positive(ol.rect(0, 0, 10, 5, 1, 16))) - (50 - (4 - math.pi))) < 0.01
    assert abs(ol.area(ol.positive(ol.pill(0, 0, 3, 9, 30))) - (18 + math.pi * 2.25)) < 0.02
    bent = ol.arc((0, 0), (10, 0), 2)
    assert abs(bent[12][1] - 2) < 1e-9 and abs(bent[0]).max() < 1e-9
    (line, closed), = ol.path("M1 1h4v2q0 1-1 1a3 3 0 0 1-3-3z")
    assert closed and abs(line.min() - 1) < 1e-9 and abs(line.max() - 5) < 1e-9
    print("outlines ok")


def surfaces():
    """In Blender: shells, trimmed ends, openings, caps and panels have the right sizes."""
    import bpy
    import numpy as np
    import bmesh
    import kit
    import outline as ol
    model = kit.Kit("test", (40, 60, 12))

    def closed(thing):
        shape = bmesh.new()
        shape.from_mesh(thing.data)
        bad = sum(not edge.is_manifold for edge in shape.edges)
        volume = shape.calc_volume(signed=True)
        shape.free()
        assert not bad, f"{thing.name} has {bad} open edges"
        return volume

    def top(thing, x, y):
        return model.level(thing, (x, y), "front")
    outline = ol.resample(ol.rect(0, -8, 40, 68, 6, segments=20), 400)
    face = ol.rect(5, -3, 30, 58, 4, segments=20)
    body = model.shell("body", outline, 6, front=(face, 12, 2.35), back=(face, 0, 2.35))
    full = closed(body)
    assert 0.8 * 40 * 68 * 12 < full < 40 * 68 * 12
    assert abs(top(body, 20, 30) - 12) < 0.02 and 6 < top(body, 1, 30) < 11.5
    model.trim(body, "top", ol.arc((-1, 1), (41, 1), -1, 30), lambda z, x: 0.3 * abs(z / 6 - 1))
    assert abs(model.level(body, (20, 6), "top")) < 0.05
    assert abs(model.level(body, (20, 11.5), "top") - 0.275) < 0.05
    model.opening(body, ol.rect(10, 10, 20, 20, 1), "front", floor=9, lip=0.3)
    assert abs(top(body, 20, 20) - 9) < 0.01 and 11.7 < top(body, 9.9, 20) < 12.01
    model.dish(body, (20, 45), 5, 0.8, "front")
    assert 11.0 < top(body, 20, 45) < 11.4 and top(body, 14, 45) > 11.95
    panel = model.panel(body, ol.rect(20, 3, 20, 6, 2), "left", "grip", 2.0, material="rubber")
    assert abs(top(body, 20, 45) - 11.2) < 0.21
    button = model.cap("button", ol.circle(20, 45, 3), "front", 10, 12.4, crown=-0.3, rim=0.4)
    assert abs(top(button, 20, 45) - 12.1) < 0.03 and abs(top(button, 17.5, 45) - 12.4) < 0.1
    for thing in (body, panel, button):
        assert closed(thing) > 0
    assert len(bpy.context.scene.objects) == 3, [t.name for t in bpy.context.scene.objects]
    half = model.common(model.copy(body, "half"), model.prism("tool", ol.rect(-1, -1, 21, 70), "z",
                                                              -1, 14))
    assert 0.4 < closed(half) / closed(body) < 0.6
    model.repaint(half, "rubber", lambda x, y, z: (y > 40) & (z > 11), "silver")
    names = [m.name for m in half.data.materials]
    low = min(model.points(half)[list(face.vertices), 1].max() for face in half.data.polygons
              if names[face.material_index] == "rubber")
    assert low > 40 and {"silver", "rubber"} <= {names[f.material_index] for f in half.data.polygons}
    model.remove(half)
    print("shells ok")


def letters():
    """In Blender: print has the size, weight and fineness that were asked for."""
    import bpy
    import numpy as np
    import kit
    model = kit.Kit("test", (40, 60, 12))

    def print_of(**options):
        thing = model.text("text", "HI", "front", (20, 30), 5.0, 12, **options)
        points = model.points(thing)
        area = sum(face.area for face in thing.data.polygons)
        longest = max((thing.data.vertices[a].co - thing.data.vertices[b].co).length
                      for a, b in thing.data.edge_keys)
        model.remove(thing)
        return np.ptp(points[:, 0]), np.ptp(points[:, 1]), area, longest
    plain, heavy, fine = print_of(), print_of(weight=0.1), print_of(fine=0.25)
    assert abs(plain[1] - 5) < 0.01 and abs(heavy[1] - 5.2) < 0.02, (plain, heavy)
    assert heavy[2] > 1.2 * plain[2] and abs(fine[2] - plain[2]) < 0.01
    assert plain[3] > 2 and fine[3] <= 0.2501, fine
    try:
        model.font("no-such-font.ttf")
        raise AssertionError("a missing font must be reported")
    except ValueError as error:
        assert "IPAQ_FONTS" in str(error)
    assert not bpy.data.objects
    print("letters ok")


def chunks(filename):
    """Names of the parts of a PNG file."""
    data, place, names = Path(filename).read_bytes(), 8, []
    while place < len(data):
        names.append(data[place + 4:place + 8].decode())
        place += 12 + int.from_bytes(data[place:place + 4], "big")
    return names


def turned(filename):
    """The sample's cover and door open outwards, half way through their clips."""
    import glb
    names = glb.summary(filename)["nodes"]
    for clip, node, sign in (("cover-open", "cover", 1),
                             ("battery-door-open", "battery-door", -1)):
        x, y, z, w = glb.pose(filename, {clip: {"amount": 0.5}})[node]["rotation"]
        low, high = names[node]["box"]
        # middle of the part, relative to its pivot, in glTF axes (y up, z to the front)
        up = names[node]["place"][1] * 1000 - (45 - (low[1] + high[1]) / 2)
        angle = 2 * math.atan2(x, w)
        front = -up * math.sin(angle)
        assert front * sign > 5, f"{node} opens to the wrong side"
    print("clips turn outwards")
    # the pressed edge goes down, the other one comes up; lights stay on
    rest = glb.pose(filename, {"press-home": 0})["button-home"]["translation"][2]
    for way, axis, side in (("up", 1, 1), ("down", 1, -1), ("left", 0, -1), ("right", 0, 1)):
        pose = glb.pose(filename, {f"press-{way}": 0.5})["button-home"]
        x, y, z, w = pose["rotation"]
        slope = 2 * (y * z + w * x) if axis else 2 * (x * z - w * y)
        middle = (pose["translation"][2] - rest) * 1000
        assert abs(middle + 4 * side * slope + 0.6) < 0.01, f"press-{way}: wrong edge"
        assert abs(middle - 4 * side * slope - 0.36) < 0.01, f"press-{way}: does not rock"
    for clip in ("led-power-on", "leds-on"):
        assert glb.pose(filename, {clip: 1})["led-power-lit"]["scale"] == [1, 1, 1], clip
    print("pad tilts, lights stay on")


def main():
    import generate3d
    import glb
    keep = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    if keep:
        keep.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=keep) as temporary:
        folder = keep or Path(temporary)
        assert generate3d.main(["sample", "--output-dir", str(folder)]) == 0
        turned(folder / "sample/sample.glb")
        # a small bake: everything a published model needs, except the size of its pictures
        assert generate3d.main(["sample", "--bake", "1024", "--output-dir",
                                str(folder / "baked")]) == 0
        left = glb.problems(folder / "baked/sample/sample.glb", final=True)
        assert left == ["textures of 1024 pixels are a draft"], left
        print("bake ok")
        assert generate3d.run_blender(Path(__file__).resolve(), [folder]) == 0
        # a picture on the table, without any text about this computer in the file
        assert generate3d.main(["sample", "--no-build", "--render", "--views", "three-quarter",
                                "--samples", "16", "--scale", "4", "--output-dir", str(folder)]) == 0
        extra = set(chunks(folder / "sample/preview-3d-three-quarter.png")) & {"tEXt", "zTXt", "iTXt",
                                                                               "eXIf", "tIME"}
        assert not extra, extra
        print("picture ok")
        import compare
        views = [str(folder / f"{name}.json") for name in ("front-tilted", "back-wide")]
        assert compare.main([*views, "--out", str(folder)]) == 0
        failed = []
        for name in ("front-tilted", "back-wide"):
            text = (folder / f"{name}.txt").read_text()
            solved = float(re.search(r"solved with: rms ([\d.]+)", text).group(1))
            rows = dict(re.findall(r"^  (\S.*?)\s{2,}[-\d. ]* ([\d.]+)$",
                                   text[text.index("CHECK"):], re.M))
            middle, spread = re.search(r"median ([-+\d.]+), 90 % within ([\d.]+)", text).groups()
            limits = [("solved points", solved, 0, 0.06), ("outline median", float(middle), 0, 0.08),
                      ("outline 90 %", float(spread), 0, 0.25)]
            limits += [(point, float(value), 1.0 if "wrong" in point else 0.0, 0.12)
                       for point, value in rows.items()]
            for what, value, wanted, tolerance in limits:
                good = abs(value - wanted) <= tolerance
                print(f"{'ok  ' if good else 'FAIL'} {name}: {what} {value:.2f} mm, "
                      f"expected {wanted:.0f} +- {tolerance}")
                failed += [] if good else [what]
        # the light of a made-up photo is found again
        master = folder / "masters/sample.blend"
        assert compare.main([views[0], "--out", str(folder), "--model", str(master), "--photo",
                             "--samples", "32", "--refit"]) == 0
        text = (folder / "front-tilted.txt").read_text()
        miss = float(re.search(r"middle error (\d+) %", text).group(1))
        print(f"{'ok  ' if miss <= 15 else 'FAIL'} light of the photo: {miss:.0f} % away")
        failed += [] if miss <= 15 else ["light"]
        return 1 if failed else 0


if __name__ == "__main__":
    if "--" in sys.argv:
        shapes()
        surfaces()
        letters()
        scene(Path(sys.argv[sys.argv.index("--") + 1]))
    else:
        sys.exit(main())
