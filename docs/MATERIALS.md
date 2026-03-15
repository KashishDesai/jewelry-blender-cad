# Material Shader Documentation

All materials are built using Blender's Principled BSDF shader via node graphs in `scripts/blender_scripts/materials.py`.

## Metals

### Yellow Gold
- **Principled BSDF** with `Base Color: [1.0, 0.766, 0.336]`, `Metallic: 1.0`, `Roughness: 0.05`
- Anisotropic reflection (`Anisotropy: 0.3`) simulates machine-polished directional grain
- Micro-surface noise bump map (`Strength: 0.04`) gives subtle depth
- 18K vs 24K: configured via `color_tints` in `materials.json`

### White Gold
- Near-white base `[0.95, 0.95, 0.97]` simulating rhodium plating
- `Coat Weight: 0.2` clearcoat for extra specular sharpness
- Ultra-low roughness `0.04` for mirror polish look

### Rose Gold
- Copper-alloy pink tint `[0.93, 0.57, 0.49]`
- Slightly higher roughness than yellow for warmer, softer reflections

### Platinum
- Cool white `[0.97, 0.97, 1.0]`, near-zero roughness
- Higher density visual weight than white gold — achieved via subtle clearcoat IOR difference

## Gemstones

### Diamond
Diamonds require the most complex shader setup for realism:

| Node | Setting | Why |
|------|---------|-----|
| Principled BSDF | `IOR: 2.417` | Diamond's actual refractive index |
| Principled BSDF | `Transmission: 1.0` | Fully transparent for light rays |
| Principled BSDF | `Roughness: 0.0` | Perfect polish |
| Cycles Settings | `caustics_refractive: true` | Light bending caustics on surfaces |
| Cycles Settings | `transmission_bounces: 24` | Enough bounces for internal reflections |

The shader uses a `Mix Shader` blending Principled BSDF (for reflection passes) with a Glass BSDF (for refraction) keyed on the `Is Camera Ray` output — this gives the brilliant sparkle when viewed directly.

**Fire / Dispersion**: True chromatic dispersion requires Blender 4.0+'s new dispersion parameter in Glass BSDF. The `dispersion: 0.044` value in `materials.json` maps to real diamond dispersion (B-G separation: 0.044).

### Ruby / Sapphire / Emerald
All use the same template:
1. **Principled BSDF** with corundum IOR (`1.762` for ruby/sapphire, `1.577` for emerald)
2. **Transmission weight ~0.85** — slightly milkier than diamond
3. **Subsurface Scattering** (`Weight: 0.1`) for the natural depth and glow of natural stones
4. **Subsurface Radius** is set per color channel matching the actual absorption spectrum

### Pearl
Pearls have a unique iridescent nacre look:
1. **Sheen** (`Weight: 0.8`) — soft surface sheen of nacre layers
2. **Iridescence** (`Weight: 0.4`) — rainbow color shift from thin-film interference
3. **Procedural noise** on Base Color simulates the uneven nacre surface texture

### Opal
Most complex gemstone shader — uses a procedural play-of-color:
1. **Voronoi texture** at large scale generates color patch boundaries
2. **Color Ramp** maps voronoi distance to spectral fire colors (red→orange→green→blue→violet)
3. **Iridescence: 1.0** in Principled BSDF adds the interference color layer
4. Wave texture adds orientation to the color pattern

## Surface Finishes

| Finish | Roughness Multiplier | Normal Map Strength | Notes |
|--------|---------------------|---------------------|-------|
| Polished | 1.0x | 0.0 | Mirror-like reflections |
| Brushed | 3.0x | 0.8 | Linear directional grain |
| Hammered | 2.0x | 1.2 | Organic faceted texture |
| Sandblasted | 4.0x | 0.5 | Uniform matte diffuse |
| Matte | 5.0x | 0.3 | Frosted appearance |

Apply a finish by changing `surface_finish` in a preset and passing it to `MaterialBuilder`.

## Lighting Notes for Accurate Metal/Gem Appearance

- **High glossy bounces (16)**: Required for multi-bounce metal reflections (ring reflecting gems, gems reflecting band)
- **High transmission bounces (24)**: Required for light to enter, bounce internally, and exit gems
- **Caustics enabled**: Creates the characteristic light patterns diamonds project — very expensive, disable for drafts
- **HDRI**: Product/jewelry HDRIs from Poly Haven (`studio_small_09.hdr`) give the cleanest results
- **Key light size**: Small key lights (~15cm) give sharp, jewelry-appropriate specular highlights
