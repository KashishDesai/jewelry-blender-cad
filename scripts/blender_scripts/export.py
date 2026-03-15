"""
export.py
=========
CAD export for jewelry pieces.
Supports STL (3D printing), OBJ (universal), FBX (game/VFX), and GLTF/GLB (web).
All exports are scaled to real-world millimeter units.
"""

import bpy
import os
import math


class JewelryExporter:
    """
    Export a jewelry object hierarchy to various CAD/mesh formats.
    """

    # ------------------------------------------------------------------
    # STL (3D printing)
    # ------------------------------------------------------------------

    def export_stl(self, obj: bpy.types.Object, output_path: str,
                   apply_modifiers: bool = True, ascii_format: bool = False):
        """
        Export object as STL for jeweler CAM software (Matrix, RhinoGold, ZBrush).

        Args:
            obj:              Root jewelry object
            output_path:      .stl file path
            apply_modifiers:  Apply subdivision + other modifiers before export
            ascii_format:     ASCII STL (larger but human-readable); default binary
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self._select_hierarchy(obj)

        # Apply modifiers to get clean printable mesh
        if apply_modifiers:
            self._apply_all_modifiers()

        bpy.ops.export_mesh.stl(
            filepath=output_path,
            use_selection=True,
            ascii=ascii_format,
            use_mesh_modifiers=True,
            axis_forward="Y",
            axis_up="Z",
            global_scale=1.0,       # 1 Blender unit = 1 mm
        )
        print(f"[export] STL written: {output_path}")

    # ------------------------------------------------------------------
    # OBJ (universal)
    # ------------------------------------------------------------------

    def export_obj(self, obj: bpy.types.Object, output_path: str,
                   include_materials: bool = True):
        """
        Export as OBJ + MTL. Compatible with all major 3D applications.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self._select_hierarchy(obj)

        bpy.ops.wm.obj_export(
            filepath=output_path,
            export_selected_objects=True,
            apply_modifiers=True,
            export_materials=include_materials,
            export_uv=True,
            export_normals=True,
            forward_axis="Y",
            up_axis="Z",
            global_scale=1.0,
        )
        print(f"[export] OBJ written: {output_path}")

    # ------------------------------------------------------------------
    # FBX (game engines / DCC)
    # ------------------------------------------------------------------

    def export_fbx(self, obj: bpy.types.Object, output_path: str):
        """
        Export as FBX for Maya, 3ds Max, Unity, Unreal Engine.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self._select_hierarchy(obj)

        bpy.ops.export_scene.fbx(
            filepath=output_path,
            use_selection=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Z",
            axis_up="Y",
            apply_unit_scale=True,
            global_scale=0.001,     # mm → meters for FBX convention
            add_leaf_bones=False,
            bake_anim=False,
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
        )
        print(f"[export] FBX written: {output_path}")

    # ------------------------------------------------------------------
    # GLTF/GLB (web / AR / Sketchfab)
    # ------------------------------------------------------------------

    def export_gltf(self, obj: bpy.types.Object, output_path: str,
                    binary: bool = True, draco: bool = False):
        """
        Export as GLTF 2.0 / GLB for web, AR Quick Look, and Sketchfab.

        Args:
            binary:  True = .glb (single file), False = .gltf + bin + textures
            draco:   Apply Draco mesh compression (requires Draco addon)
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self._select_hierarchy(obj)

        export_format = "GLB" if binary else "GLTF_SEPARATE"

        bpy.ops.export_scene.gltf(
            filepath=output_path,
            export_format=export_format,
            use_selection=True,
            export_apply=True,
            export_materials="EXPORT",
            export_normals=True,
            export_tangents=True,
            export_texcoords=True,
            export_draco_mesh_compression_enable=draco,
            export_yup=True,
        )
        print(f"[export] {'GLB' if binary else 'GLTF'} written: {output_path}")

    # ------------------------------------------------------------------
    # Blend file save
    # ------------------------------------------------------------------

    def save_blend(self, output_path: str):
        """Save the current Blender scene as a .blend file."""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=output_path, copy=True)
        print(f"[export] .blend saved: {output_path}")

    # ------------------------------------------------------------------
    # Export all formats
    # ------------------------------------------------------------------

    def export_all(self, obj: bpy.types.Object, output_dir: str, name: str):
        """
        Export to all formats in one call.
        Creates: {name}.stl, {name}.obj, {name}.fbx, {name}.glb
        """
        self.export_stl(obj,  os.path.join(output_dir, "stl",     f"{name}.stl"))
        self.export_obj(obj,  os.path.join(output_dir, "exports",  f"{name}.obj"))
        self.export_fbx(obj,  os.path.join(output_dir, "exports",  f"{name}.fbx"))
        self.export_gltf(obj, os.path.join(output_dir, "exports",  f"{name}.glb"))
        self.save_blend(      os.path.join(output_dir, "exports",  f"{name}.blend"))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _select_hierarchy(obj: bpy.types.Object):
        """Select root and all descendant objects."""
        bpy.ops.object.select_all(action="DESELECT")
        JewelryExporter._select_recursive(obj)
        bpy.context.view_layer.objects.active = obj

    @staticmethod
    def _select_recursive(obj: bpy.types.Object):
        obj.select_set(True)
        for child in obj.children:
            JewelryExporter._select_recursive(child)

    @staticmethod
    def _apply_all_modifiers():
        """Apply all modifiers on all selected mesh objects."""
        for obj in bpy.context.selected_objects:
            if obj.type != "MESH":
                continue
            bpy.context.view_layer.objects.active = obj
            for mod in obj.modifiers[:]:
                try:
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                except RuntimeError:
                    pass
