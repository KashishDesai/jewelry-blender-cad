# Jewelry CAD + 360 Ultra-Realistic Renderer

Procedural jewelry CAD generation and photorealistic 360-degree video rendering pipeline built entirely in **Blender Python (bpy)**. Generate rings, necklaces, earrings, and bracelets as parametric 3D models, then render them as 4K 360-degree turntable videos with studio-quality realism.

---

## Features

- **Parametric CAD generation** — rings, necklaces, earrings, bracelets, pendants
- **Physically accurate PBR materials** — yellow/white/rose gold, silver, platinum, palladium
- **Gemstone shaders** — diamond (caustics), ruby, emerald, sapphire, pearl, opal
- **360-degree turntable rendering** — full orbit camera animation at any resolution
- **Ultra-realistic Cycles rendering** — HDRI lighting, caustics, ray-traced reflections, DOF, motion blur
- **4K output** — 3840×2160 PNG frame sequence + final MP4 video via FFmpeg
- **STL/OBJ export** — print-ready CAD export for jewelers
- **Batch pipeline** — render multiple jewelry pieces unattended

---

## Requirements

| Tool | Version | Purpose |
|------|---------|---------|
| [Blender](https://blender.org) | 4.0+ | 3D modeling + rendering engine |
| Python | 3.10+ (bundled with Blender) | Scripting via `bpy` |
| FFmpeg | 6.0+ | Frame sequence → MP4 compilation |

### Python dependencies (post-processing only)

```bash
pip install -r requirements.txt
```

---

## Quick Start

### 1. Generate a ring and render 360 video

```bash
blender --background --python scripts/blender_scripts/jewelry_generator.py -- \
  --type ring \
  --preset solitaire_diamond \
  --metal yellow_gold \
  --render-360 \
  --output output/
```

### 2. Batch render all presets

```bash
./scripts/pipeline/run_pipeline.sh
```

### 3. Run from inside Blender

Open Blender → Scripting workspace → open `scripts/blender_scripts/jewelry_generator.py` → Run Script.

---

## Project Structure

```
jewelry-blender-cad/
├── config/
│   ├── render_settings.json       # Cycles render quality settings
│   ├── jewelry_presets.json       # Parametric jewelry definitions
│   └── materials.json             # PBR material library
├── scripts/
│   ├── blender_scripts/
│   │   ├── jewelry_generator.py   # Main entry point (run this)
│   │   ├── ring_generator.py      # Ring CAD builder
│   │   ├── necklace_generator.py  # Necklace CAD builder
│   │   ├── earring_generator.py   # Earring CAD builder
│   │   ├── materials.py           # PBR material nodes
│   │   ├── lighting.py            # HDRI + studio lighting
│   │   ├── render_360.py          # 360-degree camera + render pipeline
│   │   └── export.py              # STL / OBJ export
│   └── pipeline/
│       ├── batch_render.py        # Unattended multi-piece batch render
│       ├── post_process.py        # FFmpeg video compilation + color grade
│       └── run_pipeline.sh        # End-to-end shell pipeline
├── assets/
│   ├── hdri/                      # Place .hdr / .exr environment maps here
│   ├── textures/                  # Metal brushed/scratched normal maps
│   └── brushes/                   # Surface finish brushes
├── output/
│   ├── renders/                   # Per-frame PNG sequences
│   ├── videos/                    # Final compiled MP4s
│   ├── exports/                   # OBJ/FBX for other software
│   └── stl/                       # Print-ready STL files
├── examples/
│   └── screenshots/               # Example renders
└── docs/
    ├── MATERIALS.md               # Material shader documentation
    ├── RENDERING.md               # Render settings guide
    └── EXPORT.md                  # CAD export workflow
```

---

## Jewelry Types & Presets

| Type | Presets |
|------|---------|
| Ring | `solitaire_diamond`, `pavé_band`, `eternity_band`, `halo`, `trilogy`, `signet` |
| Necklace | `solitaire_pendant`, `chain_only`, `tennis_necklace`, `cross_pendant` |
| Earrings | `stud_round`, `drop_earring`, `hoop`, `chandelier` |
| Bracelet | `tennis_bracelet`, `bangle`, `charm_bracelet`, `cuff` |

---

## Render Settings

Configured in `config/render_settings.json`. Key defaults:

| Setting | Default | Notes |
|---------|---------|-------|
| Engine | Cycles | GPU accelerated |
| Samples | 1024 | Higher = more realism |
| Denoiser | OIDN | Intel Open Image Denoise |
| Resolution | 3840×2160 | 4K |
| Frames | 360 | One frame per degree |
| FPS | 30 | 12-second video |
| Color Space | ACES | Filmic tone mapping |

---

## Materials

See `docs/MATERIALS.md` for the full node graph documentation.

**Metals:**
- `yellow_gold` — 18K/24K parametric tint
- `white_gold` — rhodium-plated finish
- `rose_gold` — copper-alloy PBR
- `sterling_silver` — oxidation variation
- `platinum` — cool near-white metal
- `palladium` — ultra-white variant

**Gemstones:**
- `diamond` — IOR 2.417, dispersion caustics, proper refraction
- `ruby` — chromium red, subsurface
- `emerald` — vanadium green
- `sapphire` — corundum blue
- `pearl` — iridescent nacre shader
- `opal` — procedural play-of-color

---

## HDRI Lighting

Drop `.hdr` or `.exr` files into `assets/hdri/`. Recommended free sources:
- [Poly Haven](https://polyhaven.com/hdris) — Studio, product, jewelry-specific HDRIs
- [HDRI Haven](https://hdrihaven.com) — High-quality free maps

Configured via `config/render_settings.json → lighting.hdri_path`.

---

## Export for 3D Printing

```bash
blender --background --python scripts/blender_scripts/export.py -- \
  --input output/exports/ring_solitaire.blend \
  --format STL \
  --output output/stl/ring_solitaire.stl
```

Exported STL files are scaled to real-world millimeter units for direct import into jeweler CAM software (Matrix, RhinoGold, ZBrush).

---

## License

MIT — free to use for commercial and personal projects.
