# CAD Export Guide

## Supported Formats

| Format | Extension | Use Case |
|--------|-----------|----------|
| STL | `.stl` | 3D printing, jeweler CAM (Matrix, RhinoGold) |
| OBJ | `.obj` | Universal DCC exchange, ZBrush, Modo |
| FBX | `.fbx` | Maya, 3ds Max, Unity, Unreal Engine |
| GLB/GLTF | `.glb` | Web, AR Quick Look, Sketchfab |
| Blender | `.blend` | Full scene preservation |

## Units

All exports use **millimeter** scale. 1 Blender unit = 1 mm.

- STL: exported in mm (industry standard for jewelry CAM)
- FBX: converted to meters (FBX convention) via `global_scale=0.001`
- OBJ/GLB: mm (Y-up for GLB, per GLTF spec)

## 3D Printing

### Minimum Wall Thickness

| Metal Process | Min Thickness |
|---------------|--------------|
| Lost wax casting | 0.8 mm |
| Direct metal laser sintering (DMLS) | 0.5 mm |
| Stereolithography (SLA) wax | 0.4 mm |
| FDM (plastic prototype) | 1.2 mm |

The parametric generators respect these constraints by default:
- `band_thickness_mm` minimum: 1.5 mm
- Prong wire radius minimum: 0.6 mm

### Print Service Compatibility

Exported STLs are tested with:
- **Shapeways** (Gold, Silver, Platinum)
- **Sculpteo** (Resin wax patterns)
- **i.materialise** (Silver, Brass)
- **Local CAM software**: Matrix 9, RhinoGold 6, ZBrush 2024

### Mesh Check Before Printing

Before sending to a print service, verify:

```bash
# Using Blender CLI:
blender --background --python -c "
import bpy
bpy.ops.wm.stl_import(filepath='output/stl/ring_solitaire_diamond.stl')
obj = bpy.context.active_object
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent()
bpy.ops.mesh.fill_holes()
print('Vertices:', len(obj.data.vertices))
print('Faces:', len(obj.data.polygons))
"
```

Or use [Meshmixer](https://meshmixer.com) (free) for automated repair.

## Web / AR (GLB)

For web product viewers and AR Quick Look (Apple) / Scene Viewer (Android):

```bash
blender --background --python scripts/blender_scripts/export.py -- \
  --input output/exports/ring_solitaire.blend \
  --format GLB \
  --output output/exports/ring_solitaire.glb
```

**GLB optimization tips:**
- Keep polycount under 50k triangles for smooth web performance
- Bake PBR textures (Base Color, Metallic-Roughness, Normal) for fast loading
- Enable Draco compression for files >5MB

## Export All Formats

```python
from scripts.blender_scripts.export import JewelryExporter
exporter = JewelryExporter()
exporter.export_all(ring_obj, output_dir="output", name="ring_solitaire_18k_yellow")
```

Creates: `ring_solitaire_18k_yellow.{stl,obj,fbx,glb,blend}`
