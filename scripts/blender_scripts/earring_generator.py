"""
earring_generator.py
====================
Parametric earring builder: studs, hoops, drops, and chandeliers.
"""

import bpy
import bmesh
import math


class EarringGenerator:

    def build(self, preset: dict) -> bpy.types.Object:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
        root = bpy.context.active_object
        root.name = "Earring_Root"

        earring_type = preset.get("type", "stud")

        if earring_type == "stud":
            self._build_stud(root, preset)
        elif earring_type == "hoop":
            self._build_hoop(root, preset)
        elif earring_type == "drop":
            self._build_drop(root, preset)
        else:
            self._build_stud(root, preset)

        return root

    # ------------------------------------------------------------------
    # Stud
    # ------------------------------------------------------------------

    def _build_stud(self, root, preset):
        stone_cfg = preset.get("stone", {})
        stone_d = stone_cfg.get("diameter_mm", 4.0)
        stone_r = stone_d / 2.0
        setting = preset.get("setting", "four_prong")

        # Cup / collet
        bpy.ops.mesh.primitive_cylinder_add(
            radius=stone_r + 0.4,
            depth=stone_r * 0.3,
            vertices=64,
            location=(0, 0, 0)
        )
        cup = bpy.context.active_object
        cup.name = "Stud_Cup"
        cup.parent = root
        cup["jewelry_role"] = "setting"
        cup["jewelry_metal"] = True

        # Prongs
        if setting in ("four_prong", "six_prong"):
            prong_count = 4 if setting == "four_prong" else 6
            self._add_prongs(root, stone_r, prong_count, height=stone_r * 0.8)

        # Stone
        gem = self._simple_round_stone(stone_r)
        gem.location = (0, 0, stone_r * 0.2)
        gem.parent = root
        gem["jewelry_role"] = "stone"
        gem["stone_type"] = stone_cfg.get("type", "diamond")

        # Post (earring pin)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.4,
            depth=10.0,
            vertices=8,
            location=(0, 0, -5.2)
        )
        post = bpy.context.active_object
        post.name = "Earring_Post"
        post.parent = root
        post["jewelry_role"] = "post"
        post["jewelry_metal"] = True

    def _add_prongs(self, root, stone_r, count, height):
        ring_r = stone_r * 1.05
        wire_r = stone_r * 0.12
        for i in range(count):
            angle = math.radians(i * 360.0 / count)
            x = ring_r * math.cos(angle)
            y = ring_r * math.sin(angle)
            bpy.ops.mesh.primitive_cylinder_add(
                radius=wire_r,
                depth=height,
                vertices=8,
                location=(x, y, height / 2.0)
            )
            prong = bpy.context.active_object
            prong.name = f"Stud_Prong_{i}"
            prong.parent = root
            prong["jewelry_role"] = "prong"
            prong["jewelry_metal"] = True

    # ------------------------------------------------------------------
    # Hoop
    # ------------------------------------------------------------------

    def _build_hoop(self, root, preset):
        inner_d = preset.get("inner_diameter_mm", 25)
        tube_d = preset.get("tube_diameter_mm", 2.5)
        major_r = inner_d / 2.0 + tube_d / 2.0
        minor_r = tube_d / 2.0

        bpy.ops.mesh.primitive_torus_add(
            major_radius=major_r,
            minor_radius=minor_r,
            major_segments=128,
            minor_segments=24,
            location=(0, 0, 0)
        )
        hoop = bpy.context.active_object
        hoop.name = "Hoop"
        hoop.parent = root
        hoop["jewelry_role"] = "hoop"
        hoop["jewelry_metal"] = True

        # Hinge point — small sphere
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=minor_r * 1.5,
            location=(0, -(major_r), 0)
        )
        hinge = bpy.context.active_object
        hinge.name = "Hoop_Hinge"
        hinge.parent = root
        hinge["jewelry_role"] = "finding"
        hinge["jewelry_metal"] = True

    # ------------------------------------------------------------------
    # Drop earring
    # ------------------------------------------------------------------

    def _build_drop(self, root, preset):
        drop_length = preset.get("drop_length_mm", 35)
        top_stone_cfg = preset.get("top_stone", {})
        bottom_stone_cfg = preset.get("bottom_stone", {})
        wire_style = preset.get("wire_style", "french_hook")

        # French hook wire
        if wire_style == "french_hook":
            self._build_french_hook(root, drop_length)

        # Top connector
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(0, 0, -2))
        connector = bpy.context.active_object
        connector.parent = root
        connector["jewelry_role"] = "connector"
        connector["jewelry_metal"] = True

        # Top stone
        top_d = top_stone_cfg.get("diameter_mm", 3.0)
        top_r = top_d / 2.0
        top_gem = self._simple_round_stone(top_r)
        top_gem.location = (0, 0, -2 - top_r)
        top_gem.parent = root
        top_gem["jewelry_role"] = "stone"
        top_gem["stone_type"] = top_stone_cfg.get("type", "diamond")

        # Bar connector
        bar_z = -2 - top_d - 3
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.4, depth=4,
            vertices=8, location=(0, 0, bar_z)
        )
        bar = bpy.context.active_object
        bar.parent = root
        bar["jewelry_role"] = "connector"
        bar["jewelry_metal"] = True

        # Bottom stone (pear or teardrop shape)
        bottom_l = bottom_stone_cfg.get("length_mm", 8.0)
        bottom_w = bottom_stone_cfg.get("width_mm", 5.0)
        bottom_z = bar_z - 4 - bottom_l / 2.0
        bottom_gem = self._build_pear_stone(bottom_w / 2.0, bottom_l)
        bottom_gem.location = (0, 0, bottom_z)
        bottom_gem.parent = root
        bottom_gem["jewelry_role"] = "stone"
        bottom_gem["stone_type"] = bottom_stone_cfg.get("type", "sapphire")

    def _build_french_hook(self, root, drop_length):
        """Build a french hook wire using a bezier curve."""
        curve_data = bpy.data.curves.new("French_Hook", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.bevel_depth = 0.4
        curve_data.bevel_resolution = 4
        curve_data.fill_mode = "FULL"

        spline = curve_data.splines.new("BEZIER")
        spline.bezier_points.add(3)
        pts = spline.bezier_points

        # Hook shape: goes up, curves over the ear, comes down
        pts[0].co = (0, 0, 0)
        pts[0].handle_left = (-1, 0, 0)
        pts[0].handle_right = (1, 0, 0)

        pts[1].co = (5, 0, 8)
        pts[1].handle_left = (0, 0, 8)
        pts[1].handle_right = (8, 0, 8)

        pts[2].co = (8, 0, 4)
        pts[2].handle_left = (8, 0, 8)
        pts[2].handle_right = (8, 0, 0)

        pts[3].co = (5, 0, 0)
        pts[3].handle_left = (8, 0, 0)
        pts[3].handle_right = (2, 0, 0)

        hook_obj = bpy.data.objects.new("French_Hook", curve_data)
        bpy.context.collection.objects.link(hook_obj)
        hook_obj.parent = root
        hook_obj["jewelry_role"] = "finding"
        hook_obj["jewelry_metal"] = True

    # ------------------------------------------------------------------
    # Stone helpers
    # ------------------------------------------------------------------

    def _simple_round_stone(self, radius: float) -> bpy.types.Object:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=radius)
        for v in bm.verts:
            if v.co.z < -radius * 0.2:
                v.co.z = -radius * 0.2 + (v.co.z + radius * 0.2) * 0.6
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new("Round_Stone")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new("Round_Stone", mesh)
        bpy.context.collection.objects.link(obj)
        return obj

    def _build_pear_stone(self, max_r: float, length: float) -> bpy.types.Object:
        """Approximate pear/teardrop shape."""
        bm = bmesh.new()
        segs = 24
        layers = 8
        for lay in range(layers):
            t = lay / (layers - 1)
            # Pear narrows toward top
            taper = math.sin(t * math.pi)
            z = -length / 2.0 + t * length
            r = max_r * taper
            for s in range(segs):
                angle = math.radians(s * 360.0 / segs)
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                bm.verts.new((x, y, z))

        bm.verts.new((0, 0, -length / 2.0))  # Bottom tip
        bm.verts.new((0, 0,  length / 2.0))  # Top tip
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        mesh = bpy.data.meshes.new("Pear_Stone")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new("Pear_Stone", mesh)
        bpy.context.collection.objects.link(obj)
        return obj
