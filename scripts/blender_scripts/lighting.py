"""
lighting.py
===========
Studio lighting setup for jewelry rendering.
Supports HDRI environment maps + 3-point area light rig + shadow catcher.
"""

import bpy
import math
import os


class LightingSetup:
    """Configures world lighting for photorealistic jewelry renders."""

    def __init__(self, render_cfg: dict):
        self.cfg = render_cfg
        self.light_cfg = render_cfg.get("lighting", {})

    def setup(self):
        """Full lighting setup: HDRI + studio lights + shadow catcher + background."""
        self._setup_world_hdri()
        if self.light_cfg.get("use_studio_lights", True):
            self._setup_studio_lights()
        if self.light_cfg.get("shadow_catcher_enabled", True):
            self._setup_shadow_catcher()
        self._configure_render_engine()

    # ------------------------------------------------------------------
    # World / HDRI
    # ------------------------------------------------------------------

    def _setup_world_hdri(self):
        world = bpy.context.scene.world
        if world is None:
            world = bpy.data.worlds.new("Jewelry_World")
            bpy.context.scene.world = world

        world.use_nodes = True
        nodes = world.node_tree.nodes
        links = world.node_tree.links
        nodes.clear()

        output = nodes.new("ShaderNodeOutputWorld")
        output.location = (600, 0)

        background = nodes.new("ShaderNodeBackground")
        background.location = (400, 0)
        background.inputs["Strength"].default_value = self.light_cfg.get("hdri_strength", 1.5)
        links.new(background.outputs["Background"], output.inputs["Surface"])

        hdri_path = self.light_cfg.get("hdri_path", "")
        if hdri_path and os.path.isfile(hdri_path):
            # Use the HDRI file
            tex_coord = nodes.new("ShaderNodeTexCoord")
            tex_coord.location = (-600, 0)

            mapping = nodes.new("ShaderNodeMapping")
            mapping.location = (-400, 0)
            mapping.inputs["Rotation"].default_value = (
                0, 0, math.radians(self.light_cfg.get("hdri_rotation_degrees", 0))
            )
            links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])

            env_tex = nodes.new("ShaderNodeTexEnvironment")
            env_tex.location = (-100, 0)
            env_tex.image = bpy.data.images.load(os.path.abspath(hdri_path))
            links.new(mapping.outputs["Vector"], env_tex.inputs["Vector"])
            links.new(env_tex.outputs["Color"], background.inputs["Color"])
        else:
            # Fallback: gradient sky for studio look
            sky_color = self.light_cfg.get("background_color", [0.02, 0.02, 0.02, 1.0])
            background.inputs["Color"].default_value = tuple(sky_color)

        # Holdout matte for background (clean white/black output)
        holdout = nodes.new("ShaderNodeBackground")
        holdout.location = (400, -200)
        holdout.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        holdout.inputs["Strength"].default_value = 1.0

        light_path = nodes.new("ShaderNodeLightPath")
        light_path.location = (0, -300)

        mix = nodes.new("ShaderNodeMixShader")
        mix.location = (600, -100)

        links.new(light_path.outputs["Is Camera Ray"], mix.inputs["Fac"])
        links.new(background.outputs["Background"], mix.inputs[1])
        links.new(holdout.outputs["Background"], mix.inputs[2])

        # Reconnect mix to output (override previous link)
        for link in links:
            if link.to_node == output and link.to_socket.name == "Surface":
                links.remove(link)
                break
        links.new(mix.outputs["Shader"], output.inputs["Surface"])

    # ------------------------------------------------------------------
    # Studio 3-point light rig
    # ------------------------------------------------------------------

    def _setup_studio_lights(self):
        """
        Three-point area light rig designed for jewelry:
        - Key light: large soft top-front fill
        - Fill light: smaller softer side fill
        - Rim light: sharp backlight for edge definition
        """
        lights = [
            {
                "name": "Key_Light",
                "type": "AREA",
                "energy": self.light_cfg.get("studio_key_strength", 3.0) * 500,
                "size": 0.5,
                "location": (0.12, -0.18, 0.25),
                "rotation_euler": (math.radians(35), 0, 0),
                "color": (1.0, 0.97, 0.92),  # Warm white
            },
            {
                "name": "Fill_Light",
                "type": "AREA",
                "energy": self.light_cfg.get("studio_fill_strength", 1.0) * 200,
                "size": 0.8,
                "location": (-0.20, -0.10, 0.10),
                "rotation_euler": (math.radians(15), math.radians(-45), 0),
                "color": (0.88, 0.93, 1.0),  # Cool blue fill
            },
            {
                "name": "Rim_Light",
                "type": "AREA",
                "energy": self.light_cfg.get("studio_rim_strength", 2.0) * 400,
                "size": 0.15,
                "location": (0.0, 0.25, 0.12),
                "rotation_euler": (math.radians(-20), math.radians(180), 0),
                "color": (1.0, 1.0, 1.0),
            },
            {
                "name": "Under_Light",
                "type": "AREA",
                "energy": 80,
                "size": 0.3,
                "location": (0.0, 0.0, -0.10),
                "rotation_euler": (math.radians(180), 0, 0),
                "color": (0.9, 0.9, 1.0),
            },
        ]

        for light_def in lights:
            light_data = bpy.data.lights.new(name=light_def["name"], type=light_def["type"])
            light_data.energy = light_def["energy"]
            light_data.size = light_def["size"]
            light_data.color = light_def["color"]
            light_data.use_shadow = True
            light_data.shadow_soft_size = light_def["size"] * 0.5

            light_obj = bpy.data.objects.new(light_def["name"], light_data)
            light_obj.location = light_def["location"]
            light_obj.rotation_euler = light_def["rotation_euler"]
            bpy.context.collection.objects.link(light_obj)

    # ------------------------------------------------------------------
    # Shadow catcher
    # ------------------------------------------------------------------

    def _setup_shadow_catcher(self):
        """
        Add a flat plane below the jewelry to catch shadows cleanly.
        Uses shadow catcher render flag for compositing.
        """
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -0.05))
        plane = bpy.context.active_object
        plane.name = "Shadow_Catcher"
        plane.is_shadow_catcher = True
        plane.cycles.is_shadow_catcher = True

        # Material: fully transparent except for shadows
        mat = bpy.data.materials.new("Shadow_Catcher_Mat")
        mat.use_nodes = True
        mat.blend_method = "BLEND"
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()

        output = nodes.new("ShaderNodeOutputMaterial")
        diffuse = nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        diffuse.inputs["Roughness"].default_value = 1.0
        links.new(diffuse.outputs["BSDF"], output.inputs["Surface"])

        plane.data.materials.append(mat)

    # ------------------------------------------------------------------
    # Render engine configuration
    # ------------------------------------------------------------------

    def _configure_render_engine(self):
        scene = bpy.context.scene

        scene.render.engine = "CYCLES"
        cycles = scene.cycles

        # Device
        cycles.device = "GPU"

        # Samples
        cycles.samples = 1024
        cycles.use_adaptive_sampling = True
        cycles.adaptive_threshold = 0.01
        cycles.adaptive_min_samples = 128

        # Denoising
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"

        # Bounces for jewels — needs high transmission/glossy for caustics
        cycles.max_bounces = 24
        cycles.diffuse_bounces = 4
        cycles.glossy_bounces = 16
        cycles.transmission_bounces = 24
        cycles.volume_bounces = 4
        cycles.transparent_max_bounces = 24

        # Caustics (critical for diamonds)
        cycles.caustics_reflective = True
        cycles.caustics_refractive = True

        # Color management
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "High Contrast"
        scene.display_settings.display_device = "sRGB"

        # Motion blur
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.5
