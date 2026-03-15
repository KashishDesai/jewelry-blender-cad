"""
jewelry_generator.py
====================
Main entry point for the jewelry CAD + 360 render pipeline.

Usage (Blender CLI):
    blender --background --python scripts/blender_scripts/jewelry_generator.py -- \
        --type ring \
        --preset solitaire_diamond \
        --metal yellow_gold \
        --render-360 \
        --output output/

Usage (inside Blender scripting workspace):
    Set JEWELRY_TYPE and PRESET at the bottom of this file, then Run Script.
"""

import bpy
import sys
import os
import json
import argparse
import math

# ---------------------------------------------------------------------------
# Path setup: allow sibling imports when running inside Blender
# ---------------------------------------------------------------------------
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from materials import MaterialBuilder
from lighting import LightingSetup
from render_360 import Renderer360
from ring_generator import RingGenerator
from necklace_generator import NecklaceGenerator
from earring_generator import EarringGenerator
from export import JewelryExporter


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------

def load_config(name: str) -> dict:
    path = os.path.join(_PROJECT_ROOT, "config", f"{name}.json")
    with open(path, "r") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Scene setup
# ---------------------------------------------------------------------------

def reset_scene():
    """Clear all objects, materials, lights, and cameras."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for collection in [bpy.data.objects, bpy.data.meshes, bpy.data.materials,
                       bpy.data.lights, bpy.data.cameras, bpy.data.curves]:
        for item in collection:
            collection.remove(item)


def setup_scene_units():
    """Set scene units to millimeters for jewelry scale accuracy."""
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001   # 1 Blender unit = 1 mm
    scene.unit_settings.length_unit = "MILLIMETERS"


# ---------------------------------------------------------------------------
# Main generator
# ---------------------------------------------------------------------------

class JewelryGenerator:
    def __init__(self, render_settings: dict, material_settings: dict, presets: dict):
        self.render_cfg = render_settings
        self.mat_cfg = material_settings
        self.presets = presets
        self.material_builder = MaterialBuilder(material_settings)
        self.lighting = LightingSetup(render_settings)
        self.renderer = Renderer360(render_settings)
        self.exporter = JewelryExporter()

    def build(self, jewelry_type: str, preset_name: str, metal_override: str = None,
              render_360: bool = True, export_stl: bool = True, output_dir: str = "output"):
        """
        Full pipeline: build → material → light → render → export.

        Args:
            jewelry_type:   'ring', 'necklace', 'earring', 'bracelet'
            preset_name:    Key from jewelry_presets.json
            metal_override: Override the preset metal (e.g. 'rose_gold')
            render_360:     Whether to render the 360-degree video
            export_stl:     Whether to export STL for 3D printing
            output_dir:     Root output directory
        """
        reset_scene()
        setup_scene_units()

        # Resolve preset
        preset = self.presets.get(jewelry_type, {}).get(preset_name)
        if preset is None:
            raise ValueError(f"Preset '{preset_name}' not found for type '{jewelry_type}'. "
                             f"Available: {list(self.presets.get(jewelry_type, {}).keys())}")

        if metal_override:
            preset = dict(preset)
            preset["metal"] = metal_override

        print(f"[jewelry_generator] Building {jewelry_type}: {preset_name} in {preset['metal']}")

        # 1. Build jewelry geometry
        jewelry_obj = self._build_jewelry(jewelry_type, preset)

        # 2. Apply materials
        self.material_builder.apply(jewelry_obj, preset)

        # 3. Set up world lighting
        self.lighting.setup()

        # 4. Apply surface subdivision for smooth mesh
        self._apply_subdivision(jewelry_obj)

        # 5. Render 360
        if render_360:
            piece_name = f"{jewelry_type}_{preset_name}_{preset['metal']}"
            frames_dir = os.path.join(output_dir, "renders", piece_name)
            video_path = os.path.join(output_dir, "videos", f"{piece_name}_360.mp4")
            os.makedirs(frames_dir, exist_ok=True)
            os.makedirs(os.path.dirname(video_path), exist_ok=True)
            self.renderer.render(jewelry_obj, frames_dir, video_path)

        # 6. Export STL
        if export_stl:
            stl_path = os.path.join(output_dir, "stl", f"{jewelry_type}_{preset_name}.stl")
            os.makedirs(os.path.dirname(stl_path), exist_ok=True)
            self.exporter.export_stl(jewelry_obj, stl_path)

        print(f"[jewelry_generator] Done. Output: {output_dir}")
        return jewelry_obj

    def _build_jewelry(self, jewelry_type: str, preset: dict):
        """Dispatch to the correct generator based on type."""
        generators = {
            "ring":      RingGenerator,
            "necklace":  NecklaceGenerator,
            "earring":   EarringGenerator,
        }
        generator_cls = generators.get(jewelry_type)
        if generator_cls is None:
            raise ValueError(f"Unsupported jewelry type: '{jewelry_type}'. "
                             f"Supported: {list(generators.keys())}")
        generator = generator_cls()
        return generator.build(preset)

    @staticmethod
    def _apply_subdivision(obj, levels: int = 2):
        """Add subdivision surface modifier for smooth rendering."""
        if obj is None:
            return
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        mod = obj.modifiers.new(name="Subdivision", type="SUBSURF")
        mod.levels = 2
        mod.render_levels = levels
        mod.use_creases = True


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def parse_args():
    """Parse arguments after the '--' separator (Blender passes its own args before it)."""
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    parser = argparse.ArgumentParser(
        description="Jewelry CAD + 360 Render Pipeline",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument("--type", default="ring",
                        choices=["ring", "necklace", "earring", "bracelet"],
                        help="Jewelry type to generate")
    parser.add_argument("--preset", default="solitaire_diamond",
                        help="Preset name from jewelry_presets.json")
    parser.add_argument("--metal", default=None,
                        help="Override metal (e.g. rose_gold, platinum)")
    parser.add_argument("--render-360", action="store_true", default=True,
                        help="Render 360-degree turntable video")
    parser.add_argument("--no-render", action="store_true",
                        help="Skip rendering (generate + export only)")
    parser.add_argument("--export-stl", action="store_true", default=True,
                        help="Export STL for 3D printing")
    parser.add_argument("--output", default="output",
                        help="Output directory root")
    parser.add_argument("--samples", type=int, default=None,
                        help="Override render sample count")
    parser.add_argument("--resolution", default=None,
                        help="Override resolution e.g. '1920x1080'")
    parser.add_argument("--frames", type=int, default=None,
                        help="Override total frame count for 360 video")
    return parser.parse_args(argv)


def main():
    args = parse_args()

    render_cfg = load_config("render_settings")
    mat_cfg = load_config("materials")
    presets = load_config("jewelry_presets")

    # Apply CLI overrides
    if args.samples:
        render_cfg["samples"]["render"] = args.samples
    if args.resolution:
        w, h = args.resolution.split("x")
        render_cfg["resolution"]["width"] = int(w)
        render_cfg["resolution"]["height"] = int(h)
    if args.frames:
        render_cfg["video"]["frames_total"] = args.frames

    output_dir = os.path.abspath(args.output)

    gen = JewelryGenerator(render_cfg, mat_cfg, presets)
    gen.build(
        jewelry_type=args.type,
        preset_name=args.preset,
        metal_override=args.metal,
        render_360=args.render_360 and not args.no_render,
        export_stl=args.export_stl,
        output_dir=output_dir,
    )


# ---------------------------------------------------------------------------
# Interactive / scripting workspace usage
# ---------------------------------------------------------------------------
# When running from within Blender's text editor, set these manually:
INTERACTIVE_TYPE = "ring"
INTERACTIVE_PRESET = "solitaire_diamond"
INTERACTIVE_METAL = "yellow_gold"
INTERACTIVE_RENDER = False   # Set True to trigger full render
INTERACTIVE_OUTPUT = "output"

if __name__ == "__main__":
    # Running via blender --python (CLI mode)
    main()
else:
    # Running interactively inside Blender scripting workspace
    render_cfg = load_config("render_settings")
    mat_cfg = load_config("materials")
    presets = load_config("jewelry_presets")
    gen = JewelryGenerator(render_cfg, mat_cfg, presets)
    gen.build(
        jewelry_type=INTERACTIVE_TYPE,
        preset_name=INTERACTIVE_PRESET,
        metal_override=INTERACTIVE_METAL,
        render_360=INTERACTIVE_RENDER,
        export_stl=False,
        output_dir=INTERACTIVE_OUTPUT,
    )
