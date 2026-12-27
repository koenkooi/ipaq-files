#!/usr/bin/env python3
"""Generate the 3D models (GLB) and their pictures.

    python3 3d/generate3d.py --list
    python3 3d/generate3d.py sl-5500                      quick: shapes, plain colours
    python3 3d/generate3d.py sl-5500 --bake 2048          with textures, half size
    python3 3d/generate3d.py all --bake                   the files of the repository
    python3 3d/generate3d.py sl-5500 --render --screen picture.png
    python3 3d/generate3d.py all --check

Every build also writes masters/<name>.blend below the output directory: the scene with
the full Cycles materials.  The pictures are made from it; --from-glb makes them from
the GLB instead, to see what a web page shows.

Needs Blender 5.2 (set BLENDER to its program when it is not found); the script
starts Blender by itself.  Fonts are read like generate.py does: /Library/Fonts,
$IPAQ_FONTS or --fonts DIR.
"""
# SPDX-FileCopyrightText: 2026 Koen Kooi
# SPDX-License-Identifier: GPL-2.0-or-later

import argparse
import ast
import importlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import glb  # noqa: E402

# model name on the command line: device module
MODELS = {"sl-5500": "collie", "h2200": "h2210", "hx2700": "hx2790",
          "sandisk-connectplus": "card_connectplus", "sandisk-cf-256mb": "card_cf256",
          "integral-cf-512mb": "card_cf512", "sandisk-sd-2gb": "card_sd2",
          "sandisk-ultra-sd-8gb": "card_sd8", "sdxc-64gb": "card_sdxc"}
EXAMPLES = {"sample": "sample"}
BLENDER = ("blender", "/Applications/Blender.app/Contents/MacOS/Blender")


def blender():
    for program in filter(None, (os.environ.get("BLENDER"), *BLENDER)):
        found = shutil.which(program)
        if found:
            return found
    sys.exit("Blender not found: set the environment variable BLENDER to its program")


def run_blender(script, arguments):
    """Start Blender on a script and pass on what the script prints, not Blender's own
    progress lines.  Returns the exit code."""
    command = [blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(script),
               "--", *(str(a) for a in arguments)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    noise = ("Blender 5", "Blender quit", "Fra:", "Saved:", "Time:", "Info:", "INFO")
    for line in process.stdout:
        if line.strip() and not line.startswith(noise) and "| INFO" not in line \
                and "  render  " not in line and "| Saved:" not in line:
            print(line, end="", flush=True)
    return process.wait()


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("models", nargs="*", metavar="MODEL",
                        help=f"{', '.join(MODELS)}, all, or sample")
    parser.add_argument("--list", action="store_true", help="list the models")
    parser.add_argument("--output-dir", type=Path, default=HERE.parent,
                        help="root of the output, default the repository")
    parser.add_argument("--fonts", type=Path, help="directory with the fonts")
    parser.add_argument("--bake", type=int, nargs="?", const=4096, default=0, metavar="PIXELS",
                        help="bake the surfaces into textures of this size, default 4096")
    parser.add_argument("--drawing", action="store_true",
                        help="only write the flat SVG drawings of the memory cards")
    parser.add_argument("--from-glb", action="store_true",
                        help="render the GLB, not the master scene")
    parser.add_argument("--render", action="store_true", help="also write the preview pictures")
    parser.add_argument("--views", help="only these pictures, separated by commas")
    parser.add_argument("--screen", type=Path, help="picture for the display in the previews")
    parser.add_argument("--scale", type=float, default=6.0, help="picture pixels per mm")
    parser.add_argument("--samples", type=int, default=64, help="render samples")
    parser.add_argument("--no-build", action="store_true", help="render from the existing GLB")
    parser.add_argument("--check", action="store_true",
                        help="check that the existing GLB files are ready to publish, "
                             "write nothing (no Blender needed)")
    return parser.parse_args(argv)


def selected(options):
    known = {**MODELS, **EXAMPLES}
    for name in options.models:             # a device module anywhere: path/to/trial.py
        if name.endswith(".py") and Path(name).is_file():
            known[name] = str(Path(name).resolve().with_suffix(""))
    names = list(MODELS) if "all" in options.models else options.models
    for name in names:
        if name not in known:
            sys.exit(f"unknown model {name}; choose from {', '.join(known)} or all")
    return {name: known[name] for name in names}


def constant(module, name):
    """A constant of a device module, read from its text: importing it needs Blender."""
    for item in ast.parse((HERE / f"{module}.py").read_text()).body:
        if isinstance(item, ast.Assign) and item.targets[0].id == name:
            try:
                return ast.literal_eval(item.value)
            except ValueError:
                raise SystemExit(f"{module}.py: write {name} out in full, --check reads it "
                                 "without running the module") from None
    raise ValueError(f"{module}.py has no {name}")


def output(options, module):
    return options.output_dir.resolve() / constant(module, "OUTPUT")


def master(options, module):
    """The .blend file with the full materials that belongs to a model."""
    return options.output_dir.resolve() / "masters" / f"{output(options, module).stem}.blend"


def check(options):
    failed = False
    for name, module in selected(options).items():
        filename = output(options, module)
        found = ["file is missing"]
        if filename.exists():
            found = glb.problems(filename, constant(module, "REQUIRED"), final=True)
        failed |= bool(found)
        print(f"{name}: " + ("ok" if not found else ""), *("\n  " + text for text in found))
    return 1 if failed else 0


def inside(options):
    """The part that runs in Blender."""
    if options.fonts:
        os.environ["IPAQ_FONTS"] = str(options.fonts.resolve())
    import kit
    import studio
    found = []
    for name, module_name in selected(options).items():
        if "/" in module_name:
            sys.path.insert(1, str(Path(module_name).parent))
        module = importlib.import_module(Path(module_name).name)
        filename = output(options, module_name)
        if not options.no_build:
            start = time.time()
            model = kit.Kit(module.NAME, module.SIZE, (module.__doc__ or "").split("\n")[0])
            module.build(model)
            if options.drawing:
                if hasattr(module, "DRAWINGS"):
                    cards = importlib.import_module("cards")
                    cards.write_drawings(model, module.DRAWINGS, filename)
                continue
            info = model.save(filename, options.bake, master(options, module_name))
            found += [f"{name}: {text}" for text in glb.problems(filename, module.REQUIRED)]
            print(f"{name}: {info['triangles']} triangles, {info['bytes'] / 1e6:.2f} MB, "
                  f"{len(info['nodes'])} nodes, {time.time() - start:.0f} s -> {filename}")
        if options.render:
            views = {**studio.VIEWS, **getattr(module, "VIEWS", {})}
            wanted = options.views.split(",") if options.views else list(views)
            for view in wanted:
                if view not in views:
                    raise SystemExit(f"{name} has no view {view}; choose from {', '.join(views)}")
            source = master(options, module_name)
            if options.from_glb or not source.exists():
                source = filename
            studio.pictures(source, {view: views[view] for view in wanted}, options.scale,
                            options.samples, options.screen, filename.parent)
    if found:
        raise SystemExit("PROBLEMS\n  " + "\n  ".join(found))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    options = arguments(argv)
    if options.list or not options.models:
        for name, module in {**MODELS, **EXAMPLES}.items():
            print(f"{name:10s} 3d/{module}.py")
        return 0
    if options.check:
        return check(options)
    selected(options)
    return run_blender(Path(__file__).resolve(), argv)


if __name__ == "__main__":
    if "--" in sys.argv:
        inside(arguments(sys.argv[sys.argv.index("--") + 1:]))
    else:
        sys.exit(main())
