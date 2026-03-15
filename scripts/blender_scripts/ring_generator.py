"""
ring_generator.py
=================
Parametric ring CAD builder using Blender's Python API (bpy).
Generates band geometry, prong/bezel/pave settings, and gemstone placeholders.

All dimensions are in millimeters (scene unit = 1 mm).
"""

import bpy
import bmesh
import math
from mathutils import Vector, Matrix


class RingGenerator:
    """Builds a full ring from a preset dict."""

    def build(self, preset: dict) -> bpy.types.Object:
        """
        Entry point. Returns the root ring Empty that parents all components.

        Args:
            preset: Dict from jewelry_presets.json → ring → <preset_name>

        Returns:
            Root bpy.types.Object (Empty) named 'Ring_Root'
        """
        # Create root empty to parent everything
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
        root = bpy.context.active_object
        root.name = "Ring_Root"

        # Dimensions
        inner_r = preset["band_inner_diameter_mm"] / 2.0
        band_w  = preset["band_width_mm"]
        band_t  = preset["band_thickness_mm"]
        profile = preset.get("band_profile", "comfort_fit")

        # 1. Band
        band_obj = self._build_band(inner_r, band_w, band_t, profile)
        band_obj.parent = root

        # 2. Setting + stones
        setting_type = preset.get("setting_type", "")
        if setting_type == "solitaire_prong":
            self._build_solitaire_prong_setting(root, preset, inner_r, band_t)
        elif setting_type == "halo_prong":
            self._build_halo_setting(root, preset, inner_r, band_t)
        elif setting_type == "three_stone_prong":
            self._build_three_stone_setting(root, preset, inner_r, band_t)
        elif setting_type == "pave":
            self._build_pave_setting(root, preset, inner_r, band_w, band_t)
        elif setting_type == "channel":
            self._build_channel_setting(root, preset, inner_r, band_w, band_t)
        elif setting_type == "engraved_signet":
            self._build_signet_face(root, preset, inner_r, band_t)

        return root

    # ------------------------------------------------------------------
    # Band geometry
    # ------------------------------------------------------------------

    def _build_band(self, inner_r: float, width: float, thickness: float,
                    profile: str) -> bpy.types.Object:
        """Build the ring band using a swept profile curve."""
        outer_r = inner_r + thickness

        # Create band via screw modifier on a profile curve
        if profile == "comfort_fit":
            verts = self._comfort_fit_profile(inner_r, outer_r, width)
        elif profile == "flat":
            verts = self._flat_profile(inner_r, outer_r, width)
        elif profile == "court":
            verts = self._court_profile(inner_r, outer_r, width)
        elif profile == "knife_edge":
            verts = self._knife_edge_profile(inner_r, outer_r, width)
        else:
            verts = self._comfort_fit_profile(inner_r, outer_r, width)

        mesh = bpy.data.meshes.new("Band_Mesh")
        obj = bpy.data.objects.new("Band", mesh)
        bpy.context.collection.objects.link(obj)

        bm = bmesh.new()

        # Build profile vertices
        profile_verts = [bm.verts.new(v) for v in verts]
        bm.verts.ensure_lookup_table()

        # Close the profile loop
        for i in range(len(profile_verts)):
            bm.edges.new([profile_verts[i], profile_verts[(i + 1) % len(profile_verts)]])

        # Revolve around Z axis to create the band
        segments = 128
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        result = bmesh.ops.spin(
            bm,
            geom=geom,
            axis=(0, 0, 1),
            cent=(0, 0, 0),
            angle=math.radians(360),
            steps=segments,
            use_merge=True,
        )

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()

        mesh.update()

        # Smooth shading
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()
        obj["jewelry_role"] = "band"
        obj["jewelry_metal"] = True

        return obj

    def _comfort_fit_profile(self, inner_r, outer_r, width):
        """D-shaped comfort fit profile — domed on the outside, flat on the inner face."""
        hw = width / 2.0
        t = outer_r - inner_r
        verts = []
        # Inner flat face
        verts.append(Vector((inner_r, -hw, 0)))
        verts.append(Vector((inner_r,  hw, 0)))
        # Outer curved (dome) using a semicircle arc
        arc_segs = 12
        for i in range(arc_segs + 1):
            angle = math.radians(i * 180.0 / arc_segs)
            x = outer_r - t * 0.3 + t * 0.3 * math.cos(angle)
            y = hw - width * math.sin(angle)
            verts.append(Vector((x, y, 0)))
        return verts

    def _flat_profile(self, inner_r, outer_r, width):
        hw = width / 2.0
        return [
            Vector((inner_r, -hw, 0)),
            Vector((inner_r,  hw, 0)),
            Vector((outer_r,  hw, 0)),
            Vector((outer_r, -hw, 0)),
        ]

    def _court_profile(self, inner_r, outer_r, width):
        """Court profile: curved both inside and outside."""
        hw = width / 2.0
        t = outer_r - inner_r
        verts = []
        segs = 10
        # Inner dome
        for i in range(segs + 1):
            angle = math.radians(i * 180.0 / segs)
            r = inner_r + t * 0.1 * math.sin(angle)
            y = -hw + width * (i / segs)
            verts.append(Vector((r, y, 0)))
        # Outer dome (reverse)
        for i in range(segs, -1, -1):
            angle = math.radians(i * 180.0 / segs)
            r = outer_r - t * 0.15 * math.sin(angle)
            y = -hw + width * (i / segs)
            verts.append(Vector((r, y, 0)))
        return verts

    def _knife_edge_profile(self, inner_r, outer_r, width):
        hw = width / 2.0
        mid_r = (inner_r + outer_r) / 2.0
        return [
            Vector((inner_r,  0,    0)),
            Vector((mid_r,   -hw,   0)),
            Vector((outer_r,  0,    0)),
            Vector((mid_r,    hw,   0)),
        ]

    # ------------------------------------------------------------------
    # Solitaire prong setting
    # ------------------------------------------------------------------

    def _build_solitaire_prong_setting(self, root, preset, inner_r, band_t):
        stone_cfg = preset.get("stone", {})
        prong_count = preset.get("prong_count", 6)
        prong_h = preset.get("prong_height_mm", 3.5)
        stone_d = stone_cfg.get("diameter_mm", 6.5)
        stone_depth = stone_cfg.get("depth_mm", 4.0)
        stone_r = stone_d / 2.0
        top_z = inner_r + band_t + prong_h * 0.2    # base of prong above band

        # Head / basket
        basket = self._build_prong_basket(stone_r, prong_count, prong_h, top_z)
        basket.parent = root

        # Gemstone
        gem = self._build_round_brilliant_stone(stone_r, stone_depth)
        gem.location = (0, 0, top_z + stone_depth * 0.6)
        gem.parent = root
        gem["jewelry_role"] = "stone"
        gem["stone_type"] = stone_cfg.get("type", "diamond")

    def _build_prong_basket(self, stone_r: float, prong_count: int,
                             prong_h: float, base_z: float) -> bpy.types.Object:
        """Create individual prongs arranged around a stone."""
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, base_z))
        basket_root = bpy.context.active_object
        basket_root.name = "Prong_Basket"
        basket_root["jewelry_role"] = "setting"
        basket_root["jewelry_metal"] = True

        prong_radius = stone_r * 1.05
        prong_wire = stone_r * 0.18
        tip_taper = 0.4

        for i in range(prong_count):
            angle = math.radians(i * 360.0 / prong_count)
            px = prong_radius * math.cos(angle)
            py = prong_radius * math.sin(angle)

            bpy.ops.mesh.primitive_cylinder_add(
                radius=prong_wire,
                depth=prong_h,
                vertices=16,
                location=(px, py, prong_h / 2.0)
            )
            prong = bpy.context.active_object
            prong.name = f"Prong_{i:02d}"
            # Taper prong tip using a taper object would need more setup;
            # for now apply slight scale on top
            prong.scale = (1.0, 1.0, 1.0)
            prong.parent = basket_root
            prong["jewelry_role"] = "prong"
            prong["jewelry_metal"] = True

        # Collet ring at base of prongs
        collet = self._build_collet_ring(stone_r * 0.95, prong_wire * 0.8, 0.0)
        collet.parent = basket_root

        return basket_root

    def _build_collet_ring(self, radius: float, wire_r: float, z: float) -> bpy.types.Object:
        """Build a small torus ring at the base of a prong basket."""
        bpy.ops.mesh.primitive_torus_add(
            major_radius=radius,
            minor_radius=wire_r,
            major_segments=64,
            minor_segments=12,
            location=(0, 0, z)
        )
        collet = bpy.context.active_object
        collet.name = "Collet_Ring"
        collet["jewelry_role"] = "setting"
        collet["jewelry_metal"] = True
        return collet

    # ------------------------------------------------------------------
    # Gemstone geometry
    # ------------------------------------------------------------------

    def _build_round_brilliant_stone(self, radius: float, depth: float) -> bpy.types.Object:
        """
        Approximate round brilliant cut using a cone + upper dome.
        For highest accuracy, import a pre-modeled brilliant OBJ.
        """
        bm = bmesh.new()

        # Crown (upper dome)
        crown_segs = 32
        crown_h = depth * 0.35
        for lat in range(6):
            lat_angle = math.radians(lat * 90.0 / 5.0)
            r = radius * math.cos(lat_angle)
            z = crown_h * math.sin(lat_angle)
            for lon in range(crown_segs):
                lon_angle = math.radians(lon * 360.0 / crown_segs)
                bm.verts.new((r * math.cos(lon_angle), r * math.sin(lon_angle), z))

        # Pavilion (lower cone)
        pavilion_segs = 32
        pavilion_h = depth * 0.65
        for lat in range(5):
            r = radius * (1 - lat / 4.0)
            z = -(lat / 4.0) * pavilion_h
            for lon in range(pavilion_segs):
                lon_angle = math.radians(lon * 360.0 / pavilion_segs)
                bm.verts.new((r * math.cos(lon_angle), r * math.sin(lon_angle), z))

        # Culet (tip)
        bm.verts.new((0, 0, -pavilion_h))
        bm.verts.ensure_lookup_table()

        # Face generation (simplified convex hull for visual approximation)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        mesh = bpy.data.meshes.new("Stone_Mesh")
        bm.to_mesh(mesh)
        bm.free()

        obj = bpy.data.objects.new("Stone_RoundBrilliant", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()
        return obj

    # ------------------------------------------------------------------
    # Halo setting
    # ------------------------------------------------------------------

    def _build_halo_setting(self, root, preset, inner_r, band_t):
        center_cfg = preset.get("center_stone", {})
        halo_cfg = preset.get("halo_stone", {})
        prong_h = 3.0
        top_z = inner_r + band_t + 0.5

        # Center stone + 4-prong setting
        c_r = center_cfg.get("diameter_mm", 5.0) / 2.0
        basket = self._build_prong_basket(c_r, 4, prong_h, top_z)
        basket.parent = root

        gem = self._build_round_brilliant_stone(c_r, c_r * 0.62)
        gem.location = (0, 0, top_z + c_r * 0.62 * 0.6)
        gem.parent = root
        gem["jewelry_role"] = "stone"
        gem["stone_type"] = center_cfg.get("type", "diamond")

        # Halo stones in a ring around center
        halo_r_mm = halo_cfg.get("diameter_mm", 1.2) / 2.0
        halo_count = halo_cfg.get("count", 16)
        orbit_r = c_r + halo_r_mm * 3.0
        halo_z = top_z + halo_r_mm

        for i in range(halo_count):
            angle = math.radians(i * 360.0 / halo_count)
            x = orbit_r * math.cos(angle)
            y = orbit_r * math.sin(angle)

            h_gem = self._build_round_brilliant_stone(halo_r_mm, halo_r_mm * 0.62)
            h_gem.location = (x, y, halo_z)
            h_gem.parent = root
            h_gem["jewelry_role"] = "stone"
            h_gem["stone_type"] = halo_cfg.get("type", "diamond")

    # ------------------------------------------------------------------
    # Three-stone setting
    # ------------------------------------------------------------------

    def _build_three_stone_setting(self, root, preset, inner_r, band_t):
        stones = preset.get("stones", [])
        top_z = inner_r + band_t + 0.5
        offsets = {"center": 0.0, "left": -7.0, "right": 7.0}

        for stone_def in stones:
            pos_name = stone_def.get("position", "center")
            d = stone_def.get("diameter_mm", 5.0)
            r = d / 2.0
            x_offset = offsets.get(pos_name, 0.0)
            z = top_z if pos_name == "center" else top_z - 0.5

            basket = self._build_prong_basket(r, 4, r * 0.7, z)
            basket.location.x = x_offset
            basket.parent = root

            gem = self._build_round_brilliant_stone(r, r * 0.62)
            gem.location = (x_offset, 0, z + r * 0.62 * 0.6)
            gem.parent = root
            gem["jewelry_role"] = "stone"
            gem["stone_type"] = stone_def.get("type", "diamond")

    # ------------------------------------------------------------------
    # Pavé setting
    # ------------------------------------------------------------------

    def _build_pave_setting(self, root, preset, inner_r, band_w, band_t):
        stone_cfg = preset.get("stone", {})
        stone_count = preset.get("stone_count", 24)
        stone_r = stone_cfg.get("diameter_mm", 1.3) / 2.0
        outer_r = inner_r + band_t
        pave_r = outer_r + stone_r * 0.8

        rows = 3
        per_row = stone_count // rows

        for row in range(rows):
            row_angle_offset = math.radians(row * (360.0 / per_row) * 0.3)
            z_offset = (row - rows // 2) * (stone_r * 2.2)

            for j in range(per_row):
                angle = math.radians(j * 360.0 / per_row) + row_angle_offset
                x = pave_r * math.cos(angle)
                y = pave_r * math.sin(angle)
                z = z_offset

                gem = self._build_round_brilliant_stone(stone_r, stone_r * 0.62)
                gem.location = (x, y, z)
                # Orient stone normal outward from ring center
                rot_z = angle
                gem.rotation_euler = (math.radians(90), 0, rot_z)
                gem.parent = root
                gem["jewelry_role"] = "stone"
                gem["stone_type"] = stone_cfg.get("type", "diamond")

    # ------------------------------------------------------------------
    # Channel setting
    # ------------------------------------------------------------------

    def _build_channel_setting(self, root, preset, inner_r, band_w, band_t):
        stone_cfg = preset.get("stone", {})
        stone_count = preset.get("stone_count", 18)
        stone_size = stone_cfg.get("diameter_mm", 2.5)
        stone_r = stone_size / 2.0
        outer_r = inner_r + band_t

        # Channel walls (two parallel rails)
        for side in [-1, 1]:
            bpy.ops.mesh.primitive_torus_add(
                major_radius=outer_r - stone_r * 0.2,
                minor_radius=stone_r * 0.15,
                major_segments=128,
                minor_segments=8,
                location=(0, 0, side * stone_size * 0.45)
            )
            rail = bpy.context.active_object
            rail.name = f"Channel_Rail_{'L' if side < 0 else 'R'}"
            rail.parent = root
            rail["jewelry_role"] = "setting"
            rail["jewelry_metal"] = True

        # Stones in channel
        for j in range(stone_count):
            angle = math.radians(j * 360.0 / stone_count)
            x = outer_r * math.cos(angle)
            y = outer_r * math.sin(angle)

            gem = self._build_round_brilliant_stone(stone_r, stone_r * 0.62)
            gem.location = (x, y, 0)
            gem.parent = root
            gem["jewelry_role"] = "stone"
            gem["stone_type"] = stone_cfg.get("type", "diamond")

    # ------------------------------------------------------------------
    # Signet face
    # ------------------------------------------------------------------

    def _build_signet_face(self, root, preset, inner_r, band_t):
        face_w = preset.get("face_width_mm", 12.0)
        face_h = preset.get("face_height_mm", 14.0)
        face_shape = preset.get("face_shape", "oval")
        top_z = inner_r + band_t

        bm = bmesh.new()
        if face_shape == "oval":
            segs = 64
            for i in range(segs):
                angle = math.radians(i * 360.0 / segs)
                x = (face_w / 2.0) * math.cos(angle)
                y = (face_h / 2.0) * math.sin(angle)
                bm.verts.new((x, y, 0))
            bm.verts.ensure_lookup_table()
            for i in range(segs):
                bm.edges.new([bm.verts[i], bm.verts[(i + 1) % segs]])
            bmesh.ops.contextual_create(bm, geom=bm.edges[:])
        else:
            # Default rectangular
            bm.verts.new((-face_w / 2, -face_h / 2, 0))
            bm.verts.new(( face_w / 2, -face_h / 2, 0))
            bm.verts.new(( face_w / 2,  face_h / 2, 0))
            bm.verts.new((-face_w / 2,  face_h / 2, 0))
            bm.verts.ensure_lookup_table()
            bm.faces.new(bm.verts[:4])

        bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        bmesh.ops.translate(bm, vec=(0, 0, 1.5), verts=bm.verts[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        mesh = bpy.data.meshes.new("Signet_Face_Mesh")
        bm.to_mesh(mesh)
        bm.free()

        face_obj = bpy.data.objects.new("Signet_Face", mesh)
        face_obj.location = (0, 0, top_z)
        bpy.context.collection.objects.link(face_obj)
        face_obj.parent = root
        face_obj["jewelry_role"] = "signet_face"
        face_obj["jewelry_metal"] = True
        return face_obj
