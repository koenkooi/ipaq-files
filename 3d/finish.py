"""Surfaces: what the parts are made of.  Runs inside Blender.

A finish is a small dictionary.  `build` turns it into Cycles nodes; `bake.py` turns
the same nodes into the textures of the GLB, so both show the same surface.

    colour      sRGB, "#rrggbb"
    metallic, roughness, alpha
    edge        mm: radius that every edge of the part seems to have (0.1 to 0.3).  Only the
                shading is rounded, the outline stays; larger radii belong in the shape
    peel        (size, depth) mm: soft waves of a painted or moulded face, "orange peel"
    grain       (size, depth) mm: fine texture of satin plastic or rubber
    pebble      (size, depth) mm: rounded bumps side by side, as on a leather-like plate
    brushed     (axis, width, depth): fine lines along the device axis "x", "y" or "z"
    flakes      (size mm, tilt, brightness): metal flakes in paint; tilt 0.1 is satin,
                0.25 sparkles; brightness 0.1 is a change of 10 %
    speckle     (size mm, light colour, dark colour, amount): two-tone sprinkle
    ramp        (axis, [(mm, colour), ...]): the colour changes along the device axis "x" or "y",
                counted from the origin of the part.  `colour` is then what flat previews show
    weave       (size mm, colour, amount): faint bands along x and y in another tone
    wear        0.0 to 0.3: slow change of the roughness, as from handling
    specular    strength of the mirror reflection of plastic, 0..1; 0.5 is normal plastic.  Only
                in the Cycles pictures: the GLB has one material for all opaque parts
    clear       True: see-through sheet with a full mirror reflection (display window)
    layers      number of surfaces of a clear sheet that reflect; a touch panel has an air
                gap in it and mirrors about 2.5 times as much as one sheet of glass
    milky       0..1: a frosted sheet; how much light each of its two faces scatters.  The rest
                comes through unsharp: what touches the sheet stays readable, things further
                away melt.  `alpha` is what the GLB shows instead
    emit        glowing colour

Sizes are real sizes on the device.  Every key may be left out.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import bpy

# A device module changes one with Kit.material("silver", like="silver", colour="#...") or
# makes its own from the nearest one.
FINISHES = {
    # metallic paint on plastic, the shells of all three devices
    "silver": {"colour": "#b5b7ba", "metallic": 0.86, "roughness": 0.36, "edge": 0.22,
               "peel": (0.55, 0.0016), "grain": (0.12, 0.0008), "flakes": (0.075, 0.055, 0.05),
               "wear": 0.05},
    "silver-dark": {"colour": "#85888d", "metallic": 0.84, "roughness": 0.42, "edge": 0.18,
                    "peel": (0.55, 0.0020), "grain": (0.13, 0.0011), "flakes": (0.085, 0.14, 0.15),
                    "wear": 0.05},
    # dark metallic paint with visible speckle (face of the hx2790)
    "slate": {"colour": "#5b616b", "metallic": 0.75, "roughness": 0.42, "edge": 0.18,
              "peel": (0.5, 0.0020), "grain": (0.13, 0.0012), "flakes": (0.10, 0.20, 0.32),
              "wear": 0.05},
    # flat silver with a white sprinkle (key bar of the hx2790)
    "sprinkle": {"colour": "#b9bbc0", "metallic": 0.7, "roughness": 0.42, "edge": 0.15,
                 "grain": (0.13, 0.0011), "flakes": (0.12, 0.16, 0.22),
                 "speckle": (0.22, "#dcdee2", "#8f9298", 0.35), "wear": 0.04},
    # silver plate with a leather-like texture (card cover on the back of the h2210)
    "pebble": {"colour": "#a9abae", "metallic": 0.86, "roughness": 0.40, "edge": 0.18,
               "pebble": (0.75, 0.05), "flakes": (0.085, 0.12, 0.10), "wear": 0.04},
    "chrome": {"colour": "#d4d6d9", "metallic": 1.0, "roughness": 0.055, "edge": 0.10,
               "wear": 0.035},
    "steel": {"colour": "#a9abad", "metallic": 1.0, "roughness": 0.30, "edge": 0.06,
              "grain": (0.08, 0.0007), "wear": 0.08},
    "brushed": {"colour": "#b4b6b9", "metallic": 1.0, "roughness": 0.30, "edge": 0.10,
                "brushed": ("x", 0.05, 0.0009), "wear": 0.05},
    "gold": {"colour": "#d2a748", "metallic": 1.0, "roughness": 0.26, "edge": 0.05, "wear": 0.06},
    "black": {"colour": "#17181a", "metallic": 0.0, "roughness": 0.46, "edge": 0.15,
              "grain": (0.14, 0.0022), "wear": 0.05},
    "black-gloss": {"colour": "#08080a", "metallic": 0.0, "roughness": 0.075, "edge": 0.15,
                    "peel": (0.9, 0.0008), "wear": 0.05},
    "rubber": {"colour": "#101012", "metallic": 0.0, "roughness": 0.50, "edge": 0.20,
               "grain": (0.10, 0.0032), "peel": (1.4, 0.004), "wear": 0.10},
    "dark": {"colour": "#060607", "metallic": 0.0, "roughness": 0.85},
    "board": {"colour": "#17452c", "metallic": 0.0, "roughness": 0.35, "edge": 0.05,
              "peel": (0.8, 0.003)},
    "ivory": {"colour": "#d8d2bd", "metallic": 0.0, "roughness": 0.42, "edge": 0.10,
              "grain": (0.14, 0.0016)},              # bare connector plastic
    "ink": {"colour": "#26272a", "metallic": 0.0, "roughness": 0.48},
    "ink-light": {"colour": "#c9cacb", "metallic": 0.0, "roughness": 0.48},
    "white": {"colour": "#e9e9e6", "metallic": 0.0, "roughness": 0.42},
    "hp-blue": {"colour": "#14498f", "metallic": 0.0, "roughness": 0.34},
    "glass": {"colour": "#101214", "metallic": 0.0, "roughness": 0.03, "alpha": 0.07, "clear": True},
    # plastic film of a touch panel: the reflection is soft
    "film": {"colour": "#101214", "metallic": 0.0, "roughness": 0.17, "alpha": 0.10, "clear": True,
             "layers": 1.4},
    "cover": {"colour": "#3a3d42", "metallic": 0.0, "roughness": 0.06, "alpha": 0.22,
              "clear": True},
    "frosted": {"colour": "#dfe2e1", "metallic": 0.0, "roughness": 0.22, "alpha": 0.42,
                "milky": 0.16},
    "clear-plastic": {"colour": "#dfe4e6", "metallic": 0.0, "roughness": 0.05, "alpha": 0.25,
                      "clear": True},
}
PLAIN = {"edge": 0.12, "grain": (0.14, 0.0010), "wear": 0.04}   # for a material made from a colour only

_known = {}             # material name: finish


def linear(colour):
    """'#rrggbb' to linear RGB."""
    values = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]


def remember(material, finish):
    _known[material.name] = dict(finish)


def of(material):
    return _known.get(material.name)


def baked(material):
    """Does this material go into the textures?  Clear, glowing and picture ones do not."""
    finish = _known.get(material.name)
    return bool(finish) and finish.get("alpha", 1.0) >= 1.0 and not finish.get("emit") \
        and not finish.get("picture")


class _Tree:
    """Short names for making nodes."""

    def __init__(self, material):
        self.tree = material.node_tree
        self.tree.nodes.clear()

    def node(self, kind, **values):
        node = self.tree.nodes.new("ShaderNode" + kind)
        for name, value in values.items():
            setattr(node, name, value)
        return node

    def put(self, socket, value):
        """Connect an output, or set a constant."""
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=0.0, c=None):
        node = self.node("Math", operation=operation)
        self.put(node.inputs[0], a)
        self.put(node.inputs[1], b)
        if c is not None:
            self.put(node.inputs[2], c)
        return node.outputs[0]

    def vector(self, operation, a, b=None, scale=None):
        node = self.node("VectorMath", operation=operation)
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        if scale is not None:
            self.put(node.inputs["Scale"], scale)
        return node.outputs[0]

    def noise(self, place, size, detail=2.0):
        """Smooth noise around 0, about -1..1; `size` is the length of a wave."""
        node = self.node("TexNoise")
        self.put(node.inputs["Vector"], place)
        node.inputs["Scale"].default_value = 1.0 / size
        node.inputs["Detail"].default_value = detail
        return self.math("MULTIPLY_ADD", node.outputs[0], 4.0, -2.0)

    def cells(self, place, size, smooth=False):
        node = self.node("TexVoronoi")
        if smooth:
            node.feature = "SMOOTH_F1"
            node.inputs["Smoothness"].default_value = 0.35
        self.put(node.inputs["Vector"], place)
        node.inputs["Scale"].default_value = 1.0 / size
        return node

    def mix(self, amount, a, b):
        node = self.node("Mix", data_type="RGBA")
        self.put(node.inputs[0], amount)
        self.put(node.inputs[6], a)
        self.put(node.inputs[7], b)
        return node.outputs[2]


def build(material, unit=1.0, output="surface", texel=0.0, seam=8.0):
    """Make the nodes of a material from its finish.

    unit    length of 1 mm in the scene (1 while modelling, 0.001 in a finished one)
    output  "surface": for pictures;  "flat": only the constants, for the glTF exporter;
            "base", "orm": emission of the base colour or of occlusion, roughness and
            metallic, for baking
    texel   mm per texture pixel while baking: finer flakes and grain are made this size"""
    finish = _known[material.name]
    if finish.get("picture"):
        return
    material.use_nodes = True
    t = _Tree(material)
    out = t.node("OutputMaterial")
    colour = (*linear(finish["colour"]), 1.0)
    metallic, roughness = finish.get("metallic", 0.0), finish.get("roughness", 0.5)
    alpha = finish.get("alpha", 1.0)

    if output == "flat":
        shader = t.node("BsdfPrincipled")
        shader.inputs["Base Color"].default_value = colour
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Alpha"].default_value = alpha
        shader.inputs["Specular IOR Level"].default_value = finish.get("specular", 0.5)
        if finish.get("emit"):
            shader.inputs["Emission Color"].default_value = (*linear(finish["emit"]), 1)
            shader.inputs["Emission Strength"].default_value = 1.0
        t.put(out.inputs[0], shader.outputs[0])
        return

    place = t.node("TexCoord").outputs["Object"]

    def size_of(value, pixels=2.4):
        return max(value, pixels * texel) * unit

    # direction of the surface: rounded edges, then waves and grain, then tilted flakes
    normal = None
    if finish.get("edge") and finish["edge"] >= 1.5 * texel:     # else it shows as single pixels
        bevel = t.node("Bevel")
        bevel.samples = 8 if texel else 4
        bevel.inputs["Radius"].default_value = finish["edge"] * unit
        normal = bevel.outputs[0]
    heights = []
    for key, detail in (("peel", 1.0), ("grain", 2.0)):
        if finish.get(key):
            size, depth = finish[key]
            wide = size_of(size, 3.0)
            # keep the slope when the texture is coarser than the real grain
            heights.append(t.math("MULTIPLY", t.noise(place, wide, detail),
                                  depth * unit * min(2.0, wide / (size * unit))))
    if finish.get("pebble"):
        size, depth = finish["pebble"]
        cells = t.cells(place, size * unit, smooth=True)
        bump = t.math("SUBTRACT", 1.0, t.math("POWER", cells.outputs["Distance"], 2.0))
        heights.append(t.math("MULTIPLY", bump, depth * unit))
    if finish.get("brushed"):
        axis, width, depth = finish["brushed"]
        # device axes to Blender's: x stays, y is down (Z), z is to the front (Y)
        stretch = [1.0, 1.0, 1.0]
        stretch[{"x": 0, "y": 2, "z": 1}[axis]] = 0.012
        lines = t.vector("MULTIPLY", place, stretch)
        heights.append(t.math("MULTIPLY", t.noise(lines, size_of(width), 3.0), depth * unit))
    if heights:
        total = heights[0]
        for item in heights[1:]:
            total = t.math("ADD", total, item)
        bump = t.node("Bump")
        t.put(bump.inputs["Height"], total)
        bump.inputs["Distance"].default_value = 1.0
        bump.inputs["Strength"].default_value = 1.0
        if normal:
            t.put(bump.inputs["Normal"], normal)
        normal = bump.outputs[0]

    base, rough = colour, roughness
    if finish.get("ramp") or finish.get("weave"):
        where = t.node("SeparateXYZ")
        t.put(where.inputs[0], place)
    if finish.get("ramp"):
        axis, stops = finish["ramp"]
        first, last = stops[0][0], stops[-1][0]
        along = t.math("MULTIPLY", where.outputs[{"x": 0, "y": 2}[axis]],
                       {"x": 1.0, "y": -1.0}[axis] / unit)
        ramp = t.node("ValToRGB")
        t.put(ramp.inputs[0], t.math("DIVIDE", t.math("SUBTRACT", along, first), last - first))
        for index, (at, tone) in enumerate(stops):
            spot = (at - first) / (last - first)
            stop = ramp.color_ramp.elements[index] if index < 2 else \
                ramp.color_ramp.elements.new(spot)
            stop.position, stop.color = spot, (*linear(tone), 1.0)
        base = ramp.outputs[0]
    if finish.get("weave"):
        size, tone, amount = finish["weave"]
        for stretch in ((0.04, 1.0, 1.0), (1.0, 1.0, 0.04)):
            band = t.noise(t.vector("MULTIPLY", place, stretch), size * unit, 1.0)
            part = t.node("MapRange")
            t.put(part.inputs["Value"], band)
            part.inputs["From Max"].default_value = 0.9
            part.inputs["To Max"].default_value = amount
            base = t.mix(part.outputs[0], base, (*linear(tone), 1.0))
    if finish.get("flakes"):
        size, tilt, brightness = finish["flakes"]
        # a texture pixel holds many flakes, and what they do evens out
        weaker = min(1.0, size / max(size, 2.4 * texel))
        tilt, brightness = tilt * weaker, brightness * weaker
        flake = t.cells(place, size_of(size))
        spin = t.vector("SUBTRACT", flake.outputs["Color"], (0.5, 0.5, 0.5))
        if normal is None:
            normal = t.node("NewGeometry").outputs["Normal"]
        normal = t.vector("NORMALIZE", t.vector("ADD", normal, t.vector("SCALE", spin,
                                                                        scale=2 * tilt)))
        split = t.node("SeparateColor")
        t.put(split.inputs[0], flake.outputs["Color"])
        change = t.math("MULTIPLY_ADD", split.outputs[0], 2 * brightness, 1.0 - brightness)
        base = t.vector("SCALE", base[:3], scale=change)
        rough = t.math("MULTIPLY_ADD", split.outputs[1], 0.12, roughness - 0.06)
    if finish.get("speckle"):
        size, light, dark, amount = finish["speckle"]
        grain = t.noise(place, size_of(size), 1.0)
        for tone, side in ((light, 1.0), (dark, -1.0)):
            part = t.node("MapRange")
            t.put(part.inputs["Value"], t.math("MULTIPLY", grain, side))
            part.inputs["From Min"].default_value = 0.25
            part.inputs["From Max"].default_value = 0.6
            part.inputs["To Max"].default_value = amount
            base = t.mix(part.outputs[0], base, (*linear(tone), 1.0))
    if finish.get("wear"):
        amount = finish["wear"]
        slow = t.noise(place, 9.0 * unit, 5.0)
        rough = t.math("MULTIPLY_ADD", slow, amount * 0.6, rough)
    if not isinstance(rough, float):
        rough = t.math("MINIMUM", t.math("MAXIMUM", rough, 0.03), 0.95)

    if output in ("base", "orm"):
        glow = t.node("Emission")
        if output == "base":
            t.put(glow.inputs["Color"], base)
        else:
            shade = t.node("AmbientOcclusion", only_local=True, samples=12)
            shade.inputs["Distance"].default_value = seam * unit
            pack = t.node("CombineColor")
            t.put(pack.inputs[0], shade.outputs["AO"])
            t.put(pack.inputs[1], rough)
            t.put(pack.inputs[2], metallic)
            t.put(glow.inputs["Color"], pack.outputs[0])
        t.put(out.inputs[0], glow.outputs[0])
        return

    if finish.get("clear"):
        # a sheet of glass: what lies behind, a little darker, plus a full mirror image
        see = t.node("BsdfTransparent")
        tint = [1 - alpha * (1 - v) for v in colour[:3]]
        see.inputs[0].default_value = (*tint, 1)
        mirror = t.node("BsdfGlossy")
        mirror.inputs["Color"].default_value = (1, 1, 1, 1)
        t.put(mirror.inputs["Roughness"], rough)
        fresnel = t.node("Fresnel")
        fresnel.inputs[0].default_value = 1.49
        if normal:
            t.put(mirror.inputs["Normal"], normal)
        # only the outer skin reflects, seen from outside
        facing = t.node("NewGeometry")
        amount = t.math("MULTIPLY", fresnel.outputs[0],
                        t.math("MULTIPLY", finish.get("layers", 1.0),
                               t.math("SUBTRACT", 1.0, facing.outputs["Backfacing"])))
        amount = t.math("MINIMUM", amount, 1.0)
        both = t.node("MixShader")
        t.put(both.inputs[0], amount)
        t.put(both.inputs[1], see.outputs[0])
        t.put(both.inputs[2], mirror.outputs[0])
        t.put(out.inputs[0], both.outputs[0])
        return

    shader = t.node("BsdfPrincipled")
    t.put(shader.inputs["Base Color"], base)
    t.put(shader.inputs["Metallic"], metallic)
    t.put(shader.inputs["Roughness"], rough)
    shader.inputs["Specular IOR Level"].default_value = finish.get("specular", 0.5)
    if normal:
        t.put(shader.inputs["Normal"], normal)
    if finish.get("emit"):
        shader.inputs["Emission Color"].default_value = (*linear(finish["emit"]), 1)
        shader.inputs["Emission Strength"].default_value = 1.0
    result = shader.outputs[0]
    if finish.get("milky") is not None:
        # frosted sheet: part of the light is scattered, part comes through unsharp.  Light on
        # its way to a lamp passes straight on, or the things below would lie in the dark
        see = t.node("BsdfRefraction")
        see.inputs["Color"].default_value = (*[v ** 0.2 for v in colour[:3]], 1)
        see.inputs["Roughness"].default_value = roughness
        see.inputs["IOR"].default_value = 1.40
        through = t.node("BsdfTransparent")
        through.inputs[0].default_value = (*[v ** 0.2 for v in colour[:3]], 1)
        path = t.node("LightPath")
        straight = t.math("MAXIMUM", path.outputs["Is Shadow Ray"], path.outputs["Is Diffuse Ray"])
        clear = t.node("MixShader")
        t.put(clear.inputs[0], straight)
        t.put(clear.inputs[1], see.outputs[0])
        t.put(clear.inputs[2], through.outputs[0])
        thin = t.node("BsdfTranslucent")
        thin.inputs["Color"].default_value = colour
        milk = t.node("MixShader")
        milk.inputs[0].default_value = 0.45
        t.put(milk.inputs[1], shader.outputs[0])
        t.put(milk.inputs[2], thin.outputs[0])
        both = t.node("MixShader")
        both.inputs[0].default_value = finish["milky"]
        t.put(both.inputs[1], clear.outputs[0])
        t.put(both.inputs[2], milk.outputs[0])
        result = both.outputs[0]
    elif alpha < 1:
        shader.inputs["Alpha"].default_value = alpha
    t.put(out.inputs[0], result)


def rebuild(unit=1.0, output="surface", texel=0.0, only=None):
    """`build` for all materials of the file, or for those in `only`."""
    for name in list(_known):
        material = bpy.data.materials.get(name)
        if material and (only is None or material in only):
            build(material, unit, output, texel)
