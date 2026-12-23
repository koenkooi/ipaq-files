"""Read, finish and check GLB files (standard library only).

    python3 glb.py ../sl-5500/sl-5500.glb          table of the nodes, clips, size
    python3 glb.py --check ../sl-5500/sl-5500.glb  also fail on problems
    python3 glb.py --clips-from out/sl-5500/sl-5500.glb ../sl-5500/sl-5500.glb
        take over the clips of a quick build without textures
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import json
import math
import struct
import sys

_FORMAT = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
LIMIT = 15_000_000
TRIANGLES = 600_000


def read(filename):
    """(JSON dictionary, binary chunk)"""
    with open(filename, "rb") as stream:
        data = stream.read()
    magic, version, length = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2 or length != len(data):
        raise ValueError(f"{filename} is not a glTF 2 binary file")
    position, document, binary = 12, None, b""
    while position < length:
        size, kind = struct.unpack_from("<I4s", data, position)
        chunk = data[position + 8:position + 8 + size]
        if kind == b"JSON":
            document = json.loads(chunk)
        elif kind == b"BIN\0":
            binary = chunk
        position += 8 + size
    return document, binary


def write(filename, document, binary):
    text = json.dumps(document, separators=(",", ":"), ensure_ascii=False).encode()
    text += b" " * (-len(text) % 4)
    binary += b"\0" * (-len(binary) % 4)
    length = 12 + 8 + len(text) + 8 + len(binary)
    with open(filename, "wb") as stream:
        stream.write(struct.pack("<4sII", b"glTF", 2, length))
        stream.write(struct.pack("<I4s", len(text), b"JSON") + text)
        stream.write(struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def accessor(document, binary, index):
    """Values of an accessor as a list of tuples (or numbers for scalars)."""
    item = document["accessors"][index]
    view = document["bufferViews"][item["bufferView"]]
    count, letter = _COUNT[item["type"]], _FORMAT[item["componentType"]]
    size = struct.calcsize(letter) * count
    stride = view.get("byteStride", size)
    start = view.get("byteOffset", 0) + item.get("byteOffset", 0)
    if stride == size:
        flat = struct.unpack_from(f"<{item['count'] * count}{letter}", binary, start)
        return list(flat) if count == 1 else [flat[i:i + count]
                                              for i in range(0, len(flat), count)]
    rows = [struct.unpack_from(f"<{count}{letter}", binary, start + i * stride)
            for i in range(item["count"])]
    return [row[0] for row in rows] if count == 1 else rows


def _append(document, binary, rows, kind):
    binary += b"\0" * (-len(binary) % 4)
    flat = [v for row in rows for v in (row if isinstance(row, (list, tuple)) else [row])]
    data = struct.pack(f"<{len(flat)}f", *flat)
    document["bufferViews"].append({"buffer": 0, "byteOffset": len(binary),
                                    "byteLength": len(data)})
    item = {"bufferView": len(document["bufferViews"]) - 1, "componentType": 5126,
            "count": len(rows), "type": kind}
    if kind == "SCALAR":
        item["min"], item["max"] = [min(flat)], [max(flat)]
    document["accessors"].append(item)
    return len(document["accessors"]) - 1, binary + data


def _textures(document, binary, files):
    """Put the baked pictures into the material `surface`."""
    material = next(m for m in document["materials"] if m["name"] == "surface")
    samplers = document.setdefault("samplers", [])
    samplers.append({"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071})
    place = {}
    for name, filename in files.items():
        with open(filename, "rb") as stream:
            data = stream.read()
        binary += b"\0" * (-len(binary) % 4)
        document["bufferViews"].append({"buffer": 0, "byteOffset": len(binary),
                                        "byteLength": len(data)})
        binary += data
        images, textures = document.setdefault("images", []), document.setdefault("textures", [])
        images.append({"name": name, "mimeType": "image/jpeg",
                       "bufferView": len(document["bufferViews"]) - 1})
        textures.append({"sampler": len(samplers) - 1, "source": len(images) - 1})
        place[name] = {"index": len(textures) - 1}
    material["pbrMetallicRoughness"] = {"baseColorTexture": place["base"],
                                        "metallicRoughnessTexture": place["orm"]}
    material["occlusionTexture"] = place["orm"]
    material["normalTexture"] = place["normal"]
    return binary


def finish(filename, clips, scales, copyright, generator, textures=None):
    """Add the animations and resting scales that belong to the device.

    clips   {name: [(node, path, times, values, step), ...]}
    scales  {node: resting scale}
    textures {"base" | "orm" | "normal": JPEG file} for the material `surface`"""
    document, binary = read(filename)
    nodes = {node["name"]: index for index, node in enumerate(document["nodes"])}
    document["asset"]["copyright"], document["asset"]["generator"] = copyright, generator
    if textures:
        binary = _textures(document, binary, textures)
    for name, scale in scales.items():
        document["nodes"][nodes[name]]["scale"] = [float(scale)] * 3
    animations, shared = [], {}
    for name, tracks in clips.items():
        samplers, channels = [], []
        for node, path, times, values, step in tracks:
            key = tuple(times)
            if key not in shared:
                shared[key], binary = _append(document, binary, times, "SCALAR")
            output, binary = _append(document, binary, values,
                                     "VEC4" if path == "rotation" else "VEC3")
            samplers.append({"input": shared[key], "output": output,
                             "interpolation": "STEP" if step else "LINEAR"})
            channels.append({"sampler": len(samplers) - 1,
                             "target": {"node": nodes[node], "path": path}})
        animations.append({"name": name, "samplers": samplers, "channels": channels})
    if animations:
        document["animations"] = animations
    binary += b"\0" * (-len(binary) % 4)
    document["buffers"][0]["byteLength"] = len(binary)
    write(filename, document, binary)


def take_clips(filename, source):
    """Replace the animations of a file by those of another build of the same model, so
    that a new clip does not need new textures.  The animations are the last data."""
    document, binary = read(filename)
    other, data = read(source)
    places = [[(n["name"], n.get("translation"), n.get("scale"), n.get("children"))
               for n in d["nodes"]] for d in (document, other)]
    if places[0] != places[1]:
        raise ValueError(f"{filename} and {source} do not have the same nodes")
    old = {s[key] for item in document.pop("animations", []) for s in item["samplers"]
           for key in ("input", "output")}
    if old:
        first = min(old)
        views = {document["accessors"][index]["bufferView"] for index in old}
        if (old != set(range(first, len(document["accessors"])))
                or views != set(range(min(views), len(document["bufferViews"])))):
            raise ValueError(f"{filename}: the animations are not the last data")
        binary = binary[:document["bufferViews"][min(views)]["byteOffset"]]
        del document["accessors"][first:], document["bufferViews"][min(views):]
    names = {node["name"]: index for index, node in enumerate(document["nodes"])}
    shared, document["animations"] = {}, []
    for item in other["animations"]:
        samplers, channels = [], []
        for channel in item["channels"]:
            sampler, target = item["samplers"][channel["sampler"]], channel["target"]
            times = tuple(accessor(other, data, sampler["input"]))
            if times not in shared:
                shared[times], binary = _append(document, binary, times, "SCALAR")
            values = accessor(other, data, sampler["output"])
            output, binary = _append(document, binary, values,
                                     other["accessors"][sampler["output"]]["type"])
            samplers.append({"input": shared[times], "output": output,
                             "interpolation": sampler["interpolation"]})
            node = names[other["nodes"][target["node"]]["name"]]
            channels.append({"sampler": len(samplers) - 1,
                             "target": {"node": node, "path": target["path"]}})
        document["animations"].append({"name": item["name"], "samplers": samplers,
                                       "channels": channels})
    binary += b"\0" * (-len(binary) % 4)
    document["buffers"][0]["byteLength"] = len(binary)
    write(filename, document, binary)


def _along(first, second, amount):
    """Rotation part of the way between two quaternions (at a constant speed)."""
    dot = sum(a * b for a, b in zip(first, second))
    second = [math.copysign(1, dot) * v for v in second]
    angle = math.acos(min(1.0, abs(dot)))
    if angle < 1e-6:
        return second
    return [(math.sin((1 - amount) * angle) * a + math.sin(amount * angle) * b) / math.sin(angle)
            for a, b in zip(first, second)]


def pose(filename, states):
    """Node values for a pose.  states: {clip name: moment}; the moment is a part of the
    clip's time (0..1), or {"amount": 0..1}: that part of the way from the first to the
    last key, whatever the easing.  Returns
    {node: {"translation" | "rotation" | "scale": values}}."""
    document, binary = read(filename)
    result = {}
    known = {item["name"]: item for item in document.get("animations", [])}
    for name, moment in states.items():
        if name not in known:
            raise ValueError(f"{filename} has no clip {name}; it has {', '.join(known)}")
        item = known[name]
        for channel in item["channels"]:
            sampler = item["samplers"][channel["sampler"]]
            times = accessor(document, binary, sampler["input"])
            values = accessor(document, binary, sampler["output"])
            if isinstance(moment, dict):
                times, values, amount = [0.0, 1.0], [values[0], values[-1]], moment["amount"]
                if channel["target"]["path"] == "rotation":
                    values[1], amount = _along(*values, amount), 1.0
            else:
                amount = moment
            now = times[0] + amount * (times[-1] - times[0])
            index = max(i for i, t in enumerate(times) if t <= now + 1e-9)
            value = values[index]
            if index + 1 < len(times) and sampler.get("interpolation") != "STEP":
                part = (now - times[index]) / (times[index + 1] - times[index])
                value = [a + (b - a) * part for a, b in zip(value, values[index + 1])]
            if channel["target"]["path"] == "rotation":
                size = math.sqrt(sum(v * v for v in value))
                value = [v / size for v in value]
            node = document["nodes"][channel["target"]["node"]]["name"]
            result.setdefault(node, {})[channel["target"]["path"]] = list(value)
    return result


def summary(filename):
    """Nodes with their boxes in device mm, clips, triangle count, file size."""
    document, binary = read(filename)
    nodes = document["nodes"]
    roots = document["scenes"][document.get("scene", 0)]["nodes"]
    size = nodes[roots[0]].get("extras", {}).get("size_mm", [0, 0, 0])
    with open(filename, "rb") as stream:
        length = len(stream.read())
    result = {"file": str(filename), "bytes": length, "root": nodes[roots[0]]["name"],
              "size_mm": size, "nodes": {}, "triangles": 0,
              "clips": [a["name"] for a in document.get("animations", [])],
              "materials": [m["name"] for m in document.get("materials", [])]}

    def visit(index, offset, parent):
        node = nodes[index]
        place = [a + b for a, b in zip(offset, node.get("translation", [0, 0, 0]))]
        entry = {"parent": parent, "place": place, "triangles": 0}
        if "mesh" in node:
            low, high = [math.inf] * 3, [-math.inf] * 3
            for primitive in document["meshes"][node["mesh"]]["primitives"]:
                item = document["accessors"][primitive["attributes"]["POSITION"]]
                low = [min(a, b) for a, b in zip(low, item["min"])]
                high = [max(a, b) for a, b in zip(high, item["max"])]
                entry["triangles"] += document["accessors"][primitive["indices"]]["count"] // 3
            low = [(a + b) * 1000 for a, b in zip(low, place)]
            high = [(a + b) * 1000 for a, b in zip(high, place)]
            # glTF axes to device mm
            entry["box"] = [
                [low[0] + size[0] / 2, size[1] / 2 - high[1], low[2] + size[2] / 2],
                [high[0] + size[0] / 2, size[1] / 2 - low[1], high[2] + size[2] / 2]]
            result["triangles"] += entry["triangles"]
        result["nodes"][node["name"]] = entry
        for child in node.get("children", []):
            visit(child, place, node["name"])

    for index in roots:
        visit(index, [0, 0, 0], None)
    return result


def _against(points, normals, corners):
    """Number of triangles that look away from their own normals.  Slivers thinner than
    0.01 mm do not count: nobody sees them, and their direction is only rounding."""
    count = 0
    for i in range(0, len(corners), 3):
        a, b, c = (points[k] for k in corners[i:i + 3])
        u, v = [q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)]
        face = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        size = math.sqrt(sum(x * x for x in face))
        total = [sum(normals[k][axis] for k in corners[i:i + 3]) for axis in range(3)]
        longest = max(math.dist(a, b), math.dist(b, c), math.dist(c, a))
        if size > 1e-5 * longest and sum(p * q for p, q in zip(face, total)) < -0.05 * size:
            count += 1
    return count


def _jpeg_size(data):
    """(width, height) from the frame header of a JPEG file."""
    place = 2
    while place < len(data):
        kind, length = data[place + 1], struct.unpack_from(">H", data, place + 2)[0]
        if 0xC0 <= kind <= 0xCF and kind not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack_from(">HH", data, place + 5)
            return width, height
        place += 2 + length
    raise ValueError("no JPEG picture")


def _surfaces(document, binary):
    """What a published model still lacks: the baked surfaces."""
    material = next((m for m in document.get("materials", []) if m["name"] == "surface"), None)
    if material is None:
        return ["has no baked surfaces, build it with --bake"]
    found, plain = [], material.get("pbrMetallicRoughness", {})
    for label, entry in (("base colour", plain.get("baseColorTexture")),
                         ("roughness", plain.get("metallicRoughnessTexture")),
                         ("occlusion", material.get("occlusionTexture")),
                         ("normal", material.get("normalTexture"))):
        if entry is None:
            found.append(f"the surface has no {label} texture")
            continue
        image = document["images"][document["textures"][entry["index"]]["source"]]
        view = document["bufferViews"][image["bufferView"]]
        size = _jpeg_size(binary[view["byteOffset"]:view["byteOffset"] + view["byteLength"]])
        if size[0] != size[1] or size[0] not in (512, 1024, 2048, 4096):
            found.append(f"{label} texture has {size[0]}x{size[1]} pixels")
        elif label == "base colour" and size[0] < 2048:
            found.append(f"textures of {size[0]} pixels are a draft")
    index = document["materials"].index(material)
    for mesh in document["meshes"]:
        for primitive in mesh["primitives"]:
            if primitive.get("material") != index:
                continue
            if "TEXCOORD_0" not in primitive["attributes"]:
                found.append(f"mesh {mesh['name']} has no texture coordinates")
                continue
            item = accessor(document, binary, primitive["attributes"]["TEXCOORD_0"])
            if min(map(min, item)) < 0 or max(map(max, item)) > 1:
                found.append(f"mesh {mesh['name']} has texture coordinates outside the picture")
    return found


def problems(filename, required=(), final=False):
    """What a viewer or a reader could trip over; an empty list is good.
    final: also what a model must have before it is published."""
    document, binary = read(filename)
    info = summary(filename)
    found = _surfaces(document, binary) if final else []
    if info["bytes"] > LIMIT:
        found.append(f"{info['bytes'] / 1e6:.2f} MB is more than {LIMIT / 1e6:.0f} MB")
    if info["triangles"] > TRIANGLES:
        found.append(f"{info['triangles']} triangles are more than {TRIANGLES}")
    if any("extras" in scene for scene in document.get("scenes", [])):
        found.append("the scene has private properties")
    names = [node.get("name") for node in document["nodes"]]
    found += [f"node name {name} is used twice" for name in sorted(set(names))
              if names.count(name) > 1]
    found += [f"node {name} is missing" for name in ("screen", *required) if name not in names]
    if document.get("extensionsRequired"):
        found.append(f"requires extensions {document['extensionsRequired']}")
    for node in document["nodes"]:
        if "rotation" in node or "matrix" in node:
            found.append(f"node {node['name']} has a resting rotation")
        scale = node.get("scale")
        if scale and (max(scale) - min(scale) > 1e-6 or scale[0] not in (0.0, 1.0)):
            found.append(f"node {node['name']} has the resting scale {scale}")
    for mesh in document["meshes"]:
        for primitive in mesh["primitives"]:
            values = primitive["attributes"]
            if "NORMAL" not in values:
                found.append(f"mesh {mesh['name']} has no normals")
                continue
            points = accessor(document, binary, values["POSITION"])
            normals = accessor(document, binary, values["NORMAL"])
            corners = accessor(document, binary, primitive["indices"])
            if any(abs(math.sqrt(sum(v * v for v in n)) - 1) > 0.02 for n in normals):
                found.append(f"mesh {mesh['name']}: normals are not unit vectors")
            against = _against(points, normals, corners)
            if against:
                found.append(f"mesh {mesh['name']}: {against} triangles face away from "
                             "their normals")
    for material in document.get("materials", []):
        for extension in material.get("extensions", {}):
            if extension not in ("KHR_materials_emissive_strength", "KHR_materials_ior",
                                 "KHR_materials_specular"):
                found.append(f"material {material['name']} uses {extension}")
    found += _screen_problems(document, binary)
    size, body = info["size_mm"], info["nodes"].get("body", {}).get("box")
    if body and size[0]:
        for axis, label in enumerate(("width", "height", "depth")):
            extent = body[1][axis] - body[0][axis]
            if extent > size[axis] + 0.4:
                found.append(f"node body is {extent:.1f} mm in {label}, "
                             f"published {size[axis]} mm")
    return found


def _screen_problems(document, binary):
    found = []
    mesh = next((m for m in document["meshes"] if m["name"] == "screen"), None)
    if mesh is None:
        return found
    values = mesh["primitives"][0]["attributes"]
    if "TEXCOORD_0" not in values:
        return ["the screen has no texture coordinates"]
    uvs = accessor(document, binary, values["TEXCOORD_0"])
    points = accessor(document, binary, values["POSITION"])
    corners = {tuple(round(v, 4) + 0.0 for v in uv) for uv in uvs}
    if corners != {(0, 0), (1, 0), (1, 1), (0, 1)}:
        found.append(f"screen texture coordinates are {sorted(corners)}")
    left_top = points[min(range(len(uvs)), key=lambda i: uvs[i][0] + uvs[i][1])]
    if left_top[0] > 0 or left_top[1] < 0:
        found.append("the picture on the screen is not upright")
    if not any(s.get("magFilter") == 9728 for s in document.get("samplers", [])):
        found.append("the screen texture is not sampled with nearest")
    return found


def main(arguments):
    if arguments[:1] == ["--clips-from"]:
        take_clips(arguments[2], arguments[1])
        arguments = arguments[2:]
    check = "--check" in arguments
    failed = False
    for filename in (a for a in arguments if not a.startswith("--")):
        info = summary(filename)
        print(f"{filename}: {info['bytes'] / 1e6:.2f} MB, {info['triangles']} triangles, "
              f"{len(info['nodes'])} nodes, {len(info['clips'])} clips")
        print(f"  {'node':28s}{'parent':16s}{'tris':>7s}   box in device mm (x, y, z)")
        for name, node in info["nodes"].items():
            box = node.get("box")
            text = "  ".join(f"{a:.1f}..{b:.1f}" for a, b in zip(*box)) if box else "-"
            print(f"  {name:28s}{node['parent'] or '-':16s}{node['triangles']:7d}   {text}")
        print("  clips: " + ", ".join(info["clips"]))
        print("  materials: " + ", ".join(info["materials"]))
        for text in problems(filename):
            failed = True
            print("  PROBLEM: " + text)
    return 1 if check and failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
