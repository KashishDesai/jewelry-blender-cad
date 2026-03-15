"""
render_360.py
=============
360-degree turntable camera rig and Cycles render pipeline.

Camera orbits around the jewelry piece, rendering one frame per degree.
After all frames are rendered, FFmpeg compiles them into an MP4.
"""

import bpy
import math
import os
import subprocess
import sys


class Renderer360:
    """Builds a 360-degree camera animation and renders it via Cycles."""

    def __init__(self, render_cfg: dict):
        self.cfg = render_cfg
        self.cam_cfg = render_cfg.get("camera", {})
        self.res_cfg = render_cfg.get("resolution", {})
        self.video_cfg = render_cfg.get("video", {})
        self.output_cfg = render_cfg.get("output", {})

    # ------------------------------------------------------------------
    # Main render entry
    # ------------------------------------------------------------------

    def render(self, subject_obj: bpy.types.Object, frames_dir: str, video_path: str):
        """
        Full 360 render pipeline.

        Args:
            subject_obj: The root jewelry object to center the camera on.
            frames_dir:  Directory to write PNG frames.
            video_path:  Output MP4 path.
        """
        scene = bpy.context.scene
        frames = self.video_cfg.get("frames_total", 360)

        # 1. Configure output resolution
        self._configure_resolution(scene)

        # 2. Add camera with 360° orbit animation
        camera = self._setup_camera(subject_obj)

        # 3. Set frame range
        scene.frame_start = 1
        scene.frame_end = frames
        scene.render.fps = self.video_cfg.get("fps", 30)

        # 4. Configure render output
        self._configure_render_output(scene, frames_dir)

        # 5. Apply render quality from config
        self._apply_render_quality(scene)

        # 6. Render all frames
        print(f"[render_360] Rendering {frames} frames → {frames_dir}")
        bpy.ops.render.render(animation=True)

        # 7. Compile frames into MP4 with FFmpeg
        self._compile_video(frames_dir, video_path, frames)

        print(f"[render_360] Video written to: {video_path}")

    # ------------------------------------------------------------------
    # Camera setup
    # ------------------------------------------------------------------

    def _setup_camera(self, subject_obj: bpy.types.Object) -> bpy.types.Object:
        """
        Create a camera on a circular orbit path around the jewelry.
        Uses an Empty as the orbit pivot so rotation is clean.
        """
        scene = bpy.context.scene
        frames = self.video_cfg.get("frames_total", 360)

        # Calculate bounding box center of the jewelry
        center = self._get_world_center(subject_obj)

        # Orbit pivot empty
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=center)
        pivot = bpy.context.active_object
        pivot.name = "Camera_Orbit_Pivot"

        # Camera
        cam_data = bpy.data.cameras.new("Camera_360")
        cam_data.lens = self.cam_cfg.get("lens_mm", 100)
        cam_data.sensor_width = self.cam_cfg.get("sensor_width_mm", 36)
        cam_data.clip_start = self.cam_cfg.get("clip_start", 0.001)
        cam_data.clip_end = self.cam_cfg.get("clip_end", 100.0)

        # Depth of field
        dof_cfg = self.cfg.get("depth_of_field", {})
        if dof_cfg.get("enabled", True):
            cam_data.dof.use_dof = True
            cam_data.dof.focus_object = subject_obj
            cam_data.dof.aperture_fstop = dof_cfg.get("fstop", 8.0)

        cam_obj = bpy.data.objects.new("Camera_360", cam_data)
        bpy.context.collection.objects.link(cam_obj)

        # Position camera at orbit radius and elevation
        radius = self.cam_cfg.get("360_radius", 0.18)
        elev_rad = math.radians(self.cam_cfg.get("elevation_degrees", 25))

        cam_obj.location = (
            radius * math.cos(elev_rad),
            0,
            radius * math.sin(elev_rad) + center.z
        )
        cam_obj.parent = pivot

        # Point camera at subject
        self._point_at(cam_obj, center)

        # Animate pivot Z rotation: 0° at frame 1, 360° at frame end
        pivot.rotation_euler = (0, 0, 0)
        pivot.keyframe_insert(data_path="rotation_euler", frame=1)
        pivot.rotation_euler = (0, 0, math.radians(360))
        pivot.keyframe_insert(data_path="rotation_euler", frame=frames)

        # Set interpolation to linear for constant speed
        if pivot.animation_data and pivot.animation_data.action:
            for fcurve in pivot.animation_data.action.fcurves:
                for kp in fcurve.keyframe_points:
                    kp.interpolation = "LINEAR"

        scene.camera = cam_obj
        return cam_obj

    @staticmethod
    def _get_world_center(obj: bpy.types.Object):
        """Calculate bounding box center of object and all children."""
        from mathutils import Vector
        all_coords = []
        for o in Renderer360._iter_mesh_objects(obj):
            for corner in o.bound_box:
                world_corner = o.matrix_world @ Vector(corner)
                all_coords.append(world_corner)
        if not all_coords:
            return obj.location.copy()
        min_co = Vector((
            min(c.x for c in all_coords),
            min(c.y for c in all_coords),
            min(c.z for c in all_coords),
        ))
        max_co = Vector((
            max(c.x for c in all_coords),
            max(c.y for c in all_coords),
            max(c.z for c in all_coords),
        ))
        return (min_co + max_co) / 2.0

    @staticmethod
    def _iter_mesh_objects(obj):
        if obj.type == "MESH":
            yield obj
        for child in obj.children:
            yield from Renderer360._iter_mesh_objects(child)

    @staticmethod
    def _point_at(cam_obj, target_location):
        """Orient camera to look at target_location."""
        from mathutils import Vector
        direction = target_location - cam_obj.location
        # Point camera down its -Z axis toward target
        rot = direction.to_track_quat("-Z", "Y")
        cam_obj.rotation_euler = rot.to_euler()

    # ------------------------------------------------------------------
    # Resolution & quality
    # ------------------------------------------------------------------

    def _configure_resolution(self, scene):
        scene.render.resolution_x = self.res_cfg.get("width", 3840)
        scene.render.resolution_y = self.res_cfg.get("height", 2160)
        scene.render.resolution_percentage = self.res_cfg.get("percentage", 100)
        scene.render.pixel_aspect_x = 1.0
        scene.render.pixel_aspect_y = 1.0

    def _configure_render_output(self, scene, frames_dir: str):
        scene.render.filepath = os.path.join(frames_dir, "frame_")
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "16"
        scene.render.image_settings.compression = 15
        scene.render.use_overwrite = True
        scene.render.use_placeholder = True
        scene.render.use_file_extension = True

    def _apply_render_quality(self, scene):
        samples_cfg = self.cfg.get("samples", {})
        scene.cycles.samples = samples_cfg.get("render", 1024)
        scene.cycles.use_adaptive_sampling = samples_cfg.get("use_adaptive_sampling", True)
        scene.cycles.adaptive_threshold = samples_cfg.get("adaptive_threshold", 0.01)
        scene.cycles.adaptive_min_samples = samples_cfg.get("adaptive_min_samples", 128)

        denoise_cfg = self.cfg.get("denoising", {})
        scene.cycles.use_denoising = denoise_cfg.get("enabled", True)
        scene.cycles.denoiser = denoise_cfg.get("denoiser", "OPENIMAGEDENOISE")

        rt_cfg = self.cfg.get("ray_tracing", {})
        scene.cycles.max_bounces = rt_cfg.get("max_bounces", 24)
        scene.cycles.diffuse_bounces = rt_cfg.get("diffuse_bounces", 4)
        scene.cycles.glossy_bounces = rt_cfg.get("glossy_bounces", 16)
        scene.cycles.transmission_bounces = rt_cfg.get("transmission_bounces", 24)
        scene.cycles.transparent_max_bounces = rt_cfg.get("transparent_max_bounces", 24)
        scene.cycles.caustics_reflective = rt_cfg.get("caustics_reflective", True)
        scene.cycles.caustics_refractive = rt_cfg.get("caustics_refractive", True)

    # ------------------------------------------------------------------
    # FFmpeg video compilation
    # ------------------------------------------------------------------

    def _compile_video(self, frames_dir: str, video_path: str, frames: int):
        """
        Compile PNG frame sequence into MP4 using FFmpeg.
        Applies high-quality H.264 encoding with optional color grading LUT.
        """
        fps = self.video_cfg.get("fps", 30)
        crf = self.video_cfg.get("crf", 18)
        preset = self.video_cfg.get("preset", "slow")
        pix_fmt = self.video_cfg.get("pix_fmt", "yuv420p")

        frame_pattern = os.path.join(frames_dir, "frame_%04d.png")

        # Check FFmpeg availability
        ffmpeg_path = self._find_ffmpeg()
        if not ffmpeg_path:
            print("[render_360] WARNING: FFmpeg not found. Skipping video compilation.")
            print(f"[render_360] Frames saved to: {frames_dir}")
            return

        os.makedirs(os.path.dirname(video_path), exist_ok=True)

        cmd = [
            ffmpeg_path,
            "-y",                          # Overwrite output
            "-framerate", str(fps),
            "-i", frame_pattern,
            "-c:v", "libx264",
            "-crf", str(crf),
            "-preset", preset,
            "-pix_fmt", pix_fmt,
            "-movflags", "+faststart",     # Optimize for web streaming
            "-vf", self._build_vf_chain(), # Post-processing filters
            video_path,
        ]

        print(f"[render_360] Running FFmpeg: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            print(f"[render_360] FFmpeg error:\n{result.stderr}")
        else:
            print(f"[render_360] FFmpeg completed successfully.")

    def _build_vf_chain(self) -> str:
        """
        Build FFmpeg -vf filter chain:
        - eq: brightness/contrast/saturation
        - unsharp: subtle sharpening
        """
        filters = [
            "eq=brightness=0.02:contrast=1.05:saturation=1.15:gamma=0.95",
            "unsharp=5:5:0.8:3:3:0.0",   # Gentle sharpening
        ]
        return ",".join(filters)

    @staticmethod
    def _find_ffmpeg() -> str | None:
        """Locate FFmpeg binary on the system."""
        import shutil
        return shutil.which("ffmpeg")


# ------------------------------------------------------------------
# Standalone: render a single still (no animation)
# ------------------------------------------------------------------

class StillRenderer:
    """Render a single high-quality still from the current camera."""

    def __init__(self, render_cfg: dict):
        self.cfg = render_cfg

    def render(self, output_path: str):
        scene = bpy.context.scene
        scene.render.filepath = output_path
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "16"

        samples_cfg = self.cfg.get("samples", {})
        scene.cycles.samples = samples_cfg.get("render", 1024)

        bpy.ops.render.render(write_still=True)
        print(f"[StillRenderer] Saved: {output_path}")
