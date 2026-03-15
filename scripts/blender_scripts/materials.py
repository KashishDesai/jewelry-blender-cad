"""
materials.py
============
Physically-based Blender material builder using shader node graphs.
Covers all jewelry metals and gemstone types.
"""

import bpy
import math


class MaterialBuilder:
    """
    Builds and assigns PBR materials to all objects in a jewelry scene tree.
    """

    def __init__(self, mat_config: dict):
        self.cfg = mat_config
        self._cache: dict[str, bpy.types.Material] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def apply(self, root_obj: bpy.types.Object, preset: dict):
        """
        Walk the object tree rooted at root_obj and assign materials
        based on each object's jewelry_role and stone_type custom properties.
        """
        metal_name = preset.get("metal", "yellow_gold")
        for obj in self._iter_hierarchy(root_obj):
            if obj.type != "MESH":
                continue
            role = obj.get("jewelry_role", "")
            if obj.get("jewelry_metal"):
                mat = self.get_metal_material(metal_name)
                self._assign(obj, mat)
            elif role == "stone":
                stone_type = obj.get("stone_type", "diamond")
                mat = self.get_gem_material(stone_type)
                self._assign(obj, mat)

    def get_metal_material(self, metal_name: str) -> bpy.types.Material:
        cache_key = f"metal_{metal_name}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        cfg = self.cfg.get("metals", {}).get(metal_name, {})
        mat = self._build_metal(metal_name, cfg)
        self._cache[cache_key] = mat
        return mat

    def get_gem_material(self, gem_name: str, variant: str = None) -> bpy.types.Material:
        cache_key = f"gem_{gem_name}_{variant or 'default'}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        cfg = self.cfg.get("gemstones", {}).get(gem_name, {})
        mat = self._build_gem(gem_name, cfg, variant)
        self._cache[cache_key] = mat
        return mat

    # ------------------------------------------------------------------
    # Metal material builder
    # ------------------------------------------------------------------

    def _build_metal(self, name: str, cfg: dict) -> bpy.types.Material:
        mat = bpy.data.materials.new(name=f"Metal_{name}")
        mat.use_nodes = True
        mat.use_backface_culling = False
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()

        # Output
        output = nodes.new("ShaderNodeOutputMaterial")
        output.location = (800, 0)

        # Principled BSDF
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (400, 0)
        links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

        # Base color
        base_color = cfg.get("base_color", [0.95, 0.85, 0.4, 1.0])
        bsdf.inputs["Base Color"].default_value = tuple(base_color)

        # Metal properties
        bsdf.inputs["Metallic"].default_value = cfg.get("metallic", 1.0)
        bsdf.inputs["Roughness"].default_value = cfg.get("roughness", 0.05)
        bsdf.inputs["Specular IOR Level"].default_value = cfg.get("specular", 0.9)
        bsdf.inputs["Anisotropic"].default_value = cfg.get("anisotropy", 0.2)
        bsdf.inputs["Anisotropic Rotation"].default_value = cfg.get("anisotropy_rotation", 0.0)

        # Coat (clearcoat for polished metals)
        if "clearcoat" in cfg:
            bsdf.inputs["Coat Weight"].default_value = cfg["clearcoat"]
            bsdf.inputs["Coat Roughness"].default_value = cfg.get("clearcoat_roughness", 0.03)

        # Surface finish via normal map (if brushed/hammered)
        self._add_surface_noise(nodes, links, bsdf, roughness_base=cfg.get("roughness", 0.05))

        return mat

    def _add_surface_noise(self, nodes, links, bsdf, roughness_base: float):
        """
        Add a subtle procedural noise normal map to simulate micro-surface detail.
        """
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-600, -200)

        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-400, -200)
        mapping.inputs["Scale"].default_value = (80, 80, 80)
        links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-200, -200)
        noise.inputs["Scale"].default_value = 12.0
        noise.inputs["Detail"].default_value = 8.0
        noise.inputs["Roughness"].default_value = 0.7
        noise.inputs["Distortion"].default_value = 0.1
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

        bump = nodes.new("ShaderNodeBump")
        bump.location = (0, -200)
        bump.inputs["Strength"].default_value = 0.04  # Very subtle
        bump.inputs["Distance"].default_value = 0.001
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        # Roughness variation
        rough_add = nodes.new("ShaderNodeMath")
        rough_add.operation = "ADD"
        rough_add.location = (200, -300)
        rough_add.inputs[1].default_value = roughness_base
        links.new(noise.outputs["Fac"], rough_add.inputs[0])

        clamp = nodes.new("ShaderNodeClamp")
        clamp.location = (350, -300)
        clamp.inputs["Min"].default_value = roughness_base
        clamp.inputs["Max"].default_value = min(roughness_base + 0.08, 0.3)
        links.new(rough_add.outputs["Value"], clamp.inputs["Value"])

    # ------------------------------------------------------------------
    # Gemstone material builder
    # ------------------------------------------------------------------

    def _build_gem(self, name: str, cfg: dict, variant: str = None) -> bpy.types.Material:
        mat = bpy.data.materials.new(name=f"Gem_{name}_{variant or 'default'}")
        mat.use_nodes = True
        mat.use_backface_culling = False

        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()

        output = nodes.new("ShaderNodeOutputMaterial")
        output.location = (1000, 0)

        if name == "diamond":
            self._build_diamond_shader(nodes, links, output, cfg, variant)
        elif name == "pearl":
            self._build_pearl_shader(nodes, links, output, cfg, variant)
        elif name == "opal":
            self._build_opal_shader(nodes, links, output, cfg)
        else:
            self._build_colored_gem_shader(nodes, links, output, cfg, variant)

        return mat

    def _build_diamond_shader(self, nodes, links, output, cfg, variant):
        """
        Diamond shader: glass BSDF + dispersion + volumetric scatter.
        Uses principled BSDF with high IOR transmission for correct refraction.
        """
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (400, 0)
        links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

        # Color tint
        color_tints = cfg.get("color_tints", {})
        tint = color_tints.get(variant or "D", [1.0, 1.0, 1.0, 1.0])
        bsdf.inputs["Base Color"].default_value = tuple(tint)

        bsdf.inputs["Roughness"].default_value = cfg.get("roughness", 0.0)
        bsdf.inputs["IOR"].default_value = cfg.get("ior", 2.417)
        bsdf.inputs["Transmission Weight"].default_value = cfg.get("transmission", 1.0)
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Specular IOR Level"].default_value = 1.0

        # Light path trick: make diamond appear brighter in reflections
        light_path = nodes.new("ShaderNodeLightPath")
        light_path.location = (-200, 200)

        mix = nodes.new("ShaderNodeMixShader")
        mix.location = (700, 0)

        glass = nodes.new("ShaderNodeBsdfGlass")
        glass.location = (400, -200)
        glass.inputs["Color"].default_value = tuple(tint)
        glass.inputs["Roughness"].default_value = 0.0
        glass.inputs["IOR"].default_value = cfg.get("ior", 2.417)

        links.new(light_path.outputs["Is Camera Ray"], mix.inputs["Fac"])
        links.new(glass.outputs["BSDF"], mix.inputs[1])
        links.new(bsdf.outputs["BSDF"], mix.inputs[2])
        links.new(mix.outputs["Shader"], output.inputs["Surface"])

    def _build_colored_gem_shader(self, nodes, links, output, cfg, variant):
        """Colored gemstones: ruby, emerald, sapphire — glass + SSS."""
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (400, 0)
        links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

        # Color
        color_variants = cfg.get("color_variants", {})
        if variant and variant in color_variants:
            base_color = color_variants[variant]
        else:
            base_color = cfg.get("base_color", [0.5, 0.1, 0.1, 1.0])

        bsdf.inputs["Base Color"].default_value = tuple(base_color)
        bsdf.inputs["Roughness"].default_value = cfg.get("roughness", 0.01)
        bsdf.inputs["IOR"].default_value = cfg.get("ior", 1.762)
        bsdf.inputs["Transmission Weight"].default_value = cfg.get("transmission", 0.85)

        # Subsurface scattering for depth
        sss_amount = cfg.get("subsurface", 0.1)
        if sss_amount > 0:
            bsdf.inputs["Subsurface Weight"].default_value = sss_amount
            sss_color = cfg.get("subsurface_color", base_color)
            bsdf.inputs["Subsurface Color"].default_value = tuple(sss_color)
            sss_radius = cfg.get("subsurface_radius", [0.5, 0.5, 0.5])
            bsdf.inputs["Subsurface Radius"].default_value = tuple(sss_radius)

    def _build_pearl_shader(self, nodes, links, output, cfg, variant):
        """Pearl: diffuse + sheen + iridescence."""
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (400, 0)
        links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

        color_variants = cfg.get("color_variants", {})
        if variant and variant in color_variants:
            base_color = color_variants[variant]
        else:
            base_color = cfg.get("base_color", [0.98, 0.95, 0.92, 1.0])

        bsdf.inputs["Base Color"].default_value = tuple(base_color)
        bsdf.inputs["Metallic"].default_value = cfg.get("metallic", 0.1)
        bsdf.inputs["Roughness"].default_value = cfg.get("roughness", 0.05)
        bsdf.inputs["Sheen Weight"].default_value = cfg.get("sheen", 0.8)
        bsdf.inputs["Sheen Roughness"].default_value = cfg.get("sheen_roughness", 0.2)

        # Iridescence
        irid_strength = cfg.get("iridescence", 0.4)
        bsdf.inputs["Iridescence"].default_value = irid_strength
        bsdf.inputs["Iridescence IOR"].default_value = cfg.get("iridescence_ior", 1.53)

        # Animate-able: subtle color noise for nacre texture
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (0, -200)
        noise.inputs["Scale"].default_value = 80.0
        noise.inputs["Detail"].default_value = 12.0

        color_ramp = nodes.new("ShaderNodeValToRGB")
        color_ramp.location = (200, -200)
        color_ramp.color_ramp.elements[0].color = (0.88, 0.83, 0.78, 1.0)
        color_ramp.color_ramp.elements[1].color = (1.0, 0.98, 0.96, 1.0)
        links.new(noise.outputs["Fac"], color_ramp.inputs["Fac"])
        links.new(color_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    def _build_opal_shader(self, nodes, links, output, cfg):
        """
        Opal: procedural play-of-color using Voronoi + color ramp.
        """
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-800, 0)

        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-600, 0)
        mapping.inputs["Scale"].default_value = (30, 30, 30)

        voronoi = nodes.new("ShaderNodeTexVoronoi")
        voronoi.location = (-400, 0)
        voronoi.voronoi_dimensions = "3D"
        voronoi.inputs["Scale"].default_value = 8.0
        voronoi.inputs["Randomness"].default_value = 0.9

        wave = nodes.new("ShaderNodeTexWave")
        wave.location = (-400, -200)
        wave.inputs["Scale"].default_value = 5.0
        wave.inputs["Distortion"].default_value = 3.0

        mix_color = nodes.new("ShaderNodeMixRGB")
        mix_color.location = (-200, 0)
        mix_color.blend_type = "MIX"

        fire_ramp = nodes.new("ShaderNodeValToRGB")
        fire_ramp.location = (-100, 200)
        # Play of color: red → orange → green → blue → violet
        ramp = fire_ramp.color_ramp
        ramp.elements[0].color = (1.0, 0.1, 0.0, 1.0)
        ramp.elements[0].position = 0.0
        ramp.elements.new(0.2).color = (1.0, 0.5, 0.0, 1.0)
        ramp.elements.new(0.4).color = (0.1, 0.9, 0.2, 1.0)
        ramp.elements.new(0.6).color = (0.0, 0.4, 1.0, 1.0)
        ramp.elements.new(0.8).color = (0.6, 0.0, 1.0, 1.0)
        ramp.elements[1].color = (1.0, 0.0, 0.5, 1.0)

        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (400, 0)
        bsdf.inputs["Roughness"].default_value = 0.03
        bsdf.inputs["IOR"].default_value = cfg.get("ior", 1.45)
        bsdf.inputs["Transmission Weight"].default_value = cfg.get("transmission", 0.3)
        bsdf.inputs["Iridescence"].default_value = 1.0
        bsdf.inputs["Iridescence IOR"].default_value = 1.45

        links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], voronoi.inputs["Vector"])
        links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
        links.new(voronoi.outputs["Distance"], fire_ramp.inputs["Fac"])
        links.new(fire_ramp.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(voronoi.outputs["Distance"], mix_color.inputs["Fac"])
        links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _assign(obj: bpy.types.Object, mat: bpy.types.Material):
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)

    @staticmethod
    def _iter_hierarchy(obj: bpy.types.Object):
        yield obj
        for child in obj.children:
            yield from MaterialBuilder._iter_hierarchy(child)
