"""
necklace_generator.py
=====================
Parametric necklace builder: chains (cable, curb, figaro, tennis), bails, and pendants.
"""

import bpy
import bmesh
import math
from mathutils import Vector


class NecklaceGenerator:

    def build(self, preset: dict) -> bpy.types.Object:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
        root = bpy.context.active_object
        root.name = "Necklace_Root"

        chain_type = preset.get("chain_type", "cable")
        length_mm = preset.get("chain_length_mm", 450)

        if chain_type == "cable":
            chain_obj = self._build_cable_chain(preset, length_mm)
        elif chain_type == "tennis":
            chain_obj = self._build_tennis_chain(preset, length_mm)
        elif chain_type == "curb":
            chain_obj = self._build_curb_chain(preset, length_mm)
        else:
            chain_obj = self._build_cable_chain(preset, length_mm)

        if chain_obj:
            chain_obj.parent = root

        # Pendant
        pendant_cfg = preset.get("pendant")
        if pendant_cfg:
            pendant_obj = self._build_pendant(pendant_cfg, length_mm)
            if pendant_obj:
                pendant_obj.parent = root

        return root

    # ------------------------------------------------------------------
    # Cable chain
    # ------------------------------------------------------------------

    def _build_cable_chain(self, preset: dict, length_mm: float) -> bpy.types.Object:
        """Build a cable chain as a series of oval torus links."""
        link_d = preset.get("chain_link_diameter_mm", 1.2)
        wire_t = preset.get("chain_wire_thickness_mm", 0.7)

        link_major_r = link_d / 2.0
        wire_r = wire_t / 2.0
        link_spacing = link_major_r * 2.0 + wire_r * 2.0

        # Build a single link then array along curve
        bpy.ops.mesh.primitive_torus_add(
            major_radius=link_major_r,
            minor_radius=wire_r,
            major_segments=32,
            minor_segments=12,
        )
        link = bpy.context.active_object
        link.name = "Chain_Link_Template"
        link["jewelry_role"] = "chain"
        link["jewelry_metal"] = True

        # Calculate link count
        num_links = int(length_mm / link_spacing)

        # Use Array + Curve modifier to distribute links along a semicircle
        # Representing the front half of the necklace
        curve_data = bpy.data.curves.new("Chain_Curve", type="CURVE")
        curve_data.dimensions = "3D"
        spline = curve_data.splines.new("BEZIER")
        spline.bezier_points.add(3)

        radius = length_mm / (2 * math.pi)  # Full circle radius
        pts = spline.bezier_points
        pts[0].co = (-radius, 0, 0)
        pts[0].handle_left  = (-radius, -radius * 0.552, 0)
        pts[0].handle_right = (-radius,  radius * 0.552, 0)
        pts[1].co = (0, radius, 0)
        pts[1].handle_left  = (-radius * 0.552, radius, 0)
        pts[1].handle_right = ( radius * 0.552, radius, 0)
        pts[2].co = (radius, 0, 0)
        pts[2].handle_left  = (radius,  radius * 0.552, 0)
        pts[2].handle_right = (radius, -radius * 0.552, 0)

        spline.use_cyclic_u = False

        curve_obj = bpy.data.objects.new("Chain_Path", curve_data)
        bpy.context.collection.objects.link(curve_obj)

        # Array modifier
        array_mod = link.modifiers.new("Chain_Array", "ARRAY")
        array_mod.fit_type = "FIT_CURVE"
        array_mod.curve = curve_obj
        array_mod.use_relative_offset = True
        array_mod.relative_offset_displace = (link_spacing / link_major_r, 0, 0)

        # Curve modifier
        curve_mod = link.modifiers.new("Chain_Curve", "CURVE")
        curve_mod.object = curve_obj
        curve_mod.deform_axis = "POS_X"

        # Alternate link rotation 90° for interlock effect
        link.rotation_euler = (0, 0, 0)

        return link

    # ------------------------------------------------------------------
    # Tennis chain
    # ------------------------------------------------------------------

    def _build_tennis_chain(self, preset: dict, length_mm: float) -> bpy.types.Object:
        """Build a tennis chain with stones set in individual collets."""
        stone_cfg = preset.get("stone", {})
        stone_count = preset.get("stone_count", 45)
        setting_type = preset.get("setting_type", "four_prong")
        stone_d = stone_cfg.get("diameter_mm", 3.0)
        stone_r = stone_d / 2.0

        spacing = length_mm / stone_count

        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
        chain_root = bpy.context.active_object
        chain_root.name = "Tennis_Chain_Root"
        chain_root["jewelry_role"] = "chain"

        radius = length_mm / (2 * math.pi)

        for i in range(stone_count):
            angle = math.radians(i * 360.0 / stone_count)
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            z = 0.0

            # Stone collet
            bpy.ops.mesh.primitive_torus_add(
                major_radius=stone_r + 0.3,
                minor_radius=0.25,
                major_segments=32,
                minor_segments=8,
                location=(x, y, z)
            )
            collet = bpy.context.active_object
            collet.name = f"Tennis_Collet_{i:03d}"
            collet.parent = chain_root
            collet["jewelry_role"] = "setting"
            collet["jewelry_metal"] = True

            # Round brilliant stone
            gem = self._build_simple_stone(stone_r)
            gem.location = (x, y, z)
            gem.parent = chain_root
            gem["jewelry_role"] = "stone"
            gem["stone_type"] = stone_cfg.get("type", "diamond")

        return chain_root

    def _build_simple_stone(self, radius: float) -> bpy.types.Object:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius)
        # Flatten bottom to simulate pavilion
        for v in bm.verts:
            if v.co.z < -radius * 0.3:
                v.co.z *= 0.5
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new("Stone_Simple")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new("Stone", mesh)
        bpy.context.collection.objects.link(obj)
        return obj

    # ------------------------------------------------------------------
    # Curb chain
    # ------------------------------------------------------------------

    def _build_curb_chain(self, preset: dict, length_mm: float) -> bpy.types.Object:
        """Flat interlocking curb links."""
        link_d = preset.get("chain_link_diameter_mm", 2.0)
        wire_t = preset.get("chain_wire_thickness_mm", 0.9)
        wire_r = wire_t / 2.0
        link_major_r = link_d / 2.0

        bpy.ops.mesh.primitive_torus_add(
            major_radius=link_major_r,
            minor_radius=wire_r,
            major_segments=16,
            minor_segments=8,
        )
        link = bpy.context.active_object
        link.name = "Curb_Link"
        link.scale = (1.0, 1.4, 0.4)   # Flatten to curb shape
        bpy.ops.object.transform_apply(scale=True)
        link["jewelry_role"] = "chain"
        link["jewelry_metal"] = True

        curve_data = bpy.data.curves.new("Curb_Curve", type="CURVE")
        curve_data.dimensions = "3D"
        spline = curve_data.splines.new("NURBS")
        spline.points.add(3)
        r = length_mm / (2 * math.pi)
        for i, pt in enumerate(spline.points):
            angle = math.radians(i * 90)
            pt.co = (r * math.cos(angle), r * math.sin(angle), 0, 1)

        curve_obj = bpy.data.objects.new("Curb_Path", curve_data)
        bpy.context.collection.objects.link(curve_obj)

        array_mod = link.modifiers.new("Curb_Array", "ARRAY")
        array_mod.fit_type = "FIT_CURVE"
        array_mod.curve = curve_obj

        curve_mod = link.modifiers.new("Curb_Curve", "CURVE")
        curve_mod.object = curve_obj

        return link

    # ------------------------------------------------------------------
    # Pendant
    # ------------------------------------------------------------------

    def _build_pendant(self, pendant_cfg: dict, chain_length_mm: float) -> bpy.types.Object:
        radius = chain_length_mm / (2 * math.pi)
        pendant_z = -radius * 0.05   # Hangs at the bottom of the necklace

        ptype = pendant_cfg.get("type", "solitaire_bezel")
        stone_cfg = pendant_cfg.get("stone", {})
        stone_d = stone_cfg.get("diameter_mm", 5.0)
        stone_r = stone_d / 2.0

        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, -radius, pendant_z))
        pendant_root = bpy.context.active_object
        pendant_root.name = "Pendant_Root"

        # Bail (loop at top)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.5,
            minor_radius=0.5,
            major_segments=32,
            minor_segments=8,
            location=(0, 0, stone_r + 2.0)
        )
        bail = bpy.context.active_object
        bail.rotation_euler.x = math.radians(90)
        bail.parent = pendant_root
        bail["jewelry_role"] = "bail"
        bail["jewelry_metal"] = True

        # Bezel
        bpy.ops.mesh.primitive_cylinder_add(
            radius=stone_r + 0.5,
            depth=stone_r * 0.4,
            vertices=64,
            location=(0, 0, 0)
        )
        bezel_outer = bpy.context.active_object
        bezel_outer.parent = pendant_root
        bezel_outer["jewelry_role"] = "setting"
        bezel_outer["jewelry_metal"] = True

        # Stone in bezel
        gem = self._build_simple_stone(stone_r * 0.9)
        gem.location = (0, 0, 0)
        gem.parent = pendant_root
        gem["jewelry_role"] = "stone"
        gem["stone_type"] = stone_cfg.get("type", "diamond")

        return pendant_root
