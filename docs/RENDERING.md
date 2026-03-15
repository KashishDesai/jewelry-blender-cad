# Rendering Guide

## Quick Reference: Sample Count vs Quality

| Samples | Time (4K GPU) | Use Case |
|---------|--------------|----------|
| 64 | ~2 min/frame | Quick preview |
| 256 | ~8 min/frame | Draft review |
| 512 | ~18 min/frame | Client review |
| 1024 | ~35 min/frame | **Default — production** |
| 2048 | ~70 min/frame | Hero shots / print |

With adaptive sampling + OIDN denoising, 1024 samples looks nearly identical to 2048 at half the render time.

## GPU vs CPU

Always use GPU for jewelry rendering. The ray depth needed for diamonds (24 transmission bounces + caustics) is 10-50x slower on CPU.

**NVIDIA**: CUDA or OptiX denoiser (fastest — use OptiX when available)
**AMD**: HIP
**Apple Silicon**: Metal (set device to "Metal" in Blender preferences)
**Intel Arc**: oneAPI

Configure in `config/render_settings.json → device`.

## Caustics

Diamond caustics (the rainbow light patterns projected on surfaces) are disabled by default in Cycles for performance. To enable:

```json
"ray_tracing": {
  "caustics_reflective": true,
  "caustics_refractive": true
}
```

Caustics add ~3-5x render time. Enable for final renders only. With caustics enabled, you need ≥512 samples or denoising artifacts become visible.

## HDRI Recommendations

Download from [Poly Haven](https://polyhaven.com/hdris) and place in `assets/hdri/`:

| HDRI | Best For |
|------|----------|
| `studio_small_09.hdr` | Rings, general jewelry |
| `jewelry_studio.hdr` | Ultra-clean product shots |
| `venice_dawn_1k.hdr` | Lifestyle context |
| `san_giuseppe_bridge_2k.hdr` | Dramatic outdoor |

Set `lighting.hdri_path` in `render_settings.json`.

## Resolution Settings

| Resolution | Pixels | Use Case |
|-----------|--------|----------|
| 3840×2160 | 8.3MP | Master / 4K platform |
| 1920×1080 | 2.1MP | Web / standard |
| 1080×1080 | 1.2MP | Instagram square |
| 1080×1920 | 2.1MP | TikTok / Reels |

Use `post_process.py` to generate all variants from one 4K master.

## Camera Settings

- **Lens: 100mm** — telephoto compresses perspective, reduces band distortion on ring shots
- **f/8.0** — sharp across the piece with slight background fall-off
- **Focus distance: auto** — targets the ring's center automatically
- **Orbit radius: 180mm** — keeps the piece filling ~60% of the frame

## Color Management

| Setting | Value | Why |
|---------|-------|-----|
| View Transform | Filmic | Photographic tone mapping, avoids blown highlights |
| Look | High Contrast | Punchy, commercial jewelry appearance |
| Exposure | 0.0 | Set via studio lights, not camera exposure |
| Gamma | 1.0 | Correct linear workflow |

Always render in 16-bit PNG to preserve dynamic range. Convert to 8-bit JPG only for final delivery.

## 360 Video Optimization

Default: 360 frames = 12 seconds at 30fps (one degree per frame)

For smoother slow motion: use 120fps output
```json
"video": {
  "fps": 120,
  "frames_total": 360
}
```

For looping: the first and last frame are at the same angle (360°), so the video loops seamlessly.

## Draft Render Settings (for testing)

To quickly preview geometry and materials without full quality:

```bash
blender --background --python scripts/blender_scripts/jewelry_generator.py -- \
  --type ring --preset solitaire_diamond \
  --samples 32 \
  --resolution 960x540 \
  --frames 36 \
  --no-render
```

This generates the scene in ~30 seconds without rendering.

## Render Farm / Cloud

For large batches, the pipeline supports parallel rendering via `batch_render.py`. Each job spawns a separate Blender process to avoid memory leaks.

Cloud render options:
- **Render Street** — Cycles GPU, pay-per-minute
- **SheepIt** — Free distributed CPU rendering
- **AWS/GCP** with a Blender Docker image — most control
