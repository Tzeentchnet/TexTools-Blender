import bpy

from bpy.props import FloatProperty, PointerProperty

from . import preferences
from . import properties
from .utilities import utilities_ui
from .utilities import utilities_cage

from .operators import op_align
from .operators import op_bake
from .operators import op_bake_cage_extrusion
from .operators import op_bake_explode
from .operators import op_bake_organize_names
from .operators import op_bake_pack
from .operators import op_texture_preview
from .operators import op_texture_preview_cleanup
from .operators import op_color_assign
from .operators import op_color_clear
from .operators import op_color_convert_texture
from .operators import op_color_convert_vertex_colors
from .operators import op_color_from_elements
from .operators import op_color_from_materials
from .operators import op_color_from_directions
from .operators import op_edge_split_bevel
from .operators import op_mark_seams
from .operators import op_color_io_export
from .operators import op_color_io_import
from .operators import op_color_select
from .operators import op_color_select_vertex
from .operators import op_island_align_edge
from .operators import op_island_align_sort
from .operators import op_island_align_world
from .operators import op_island_mirror
from .operators import op_island_rotate_90
from .operators import op_island_straighten_edge_loops
from .operators import op_island_centralize
from .operators import op_randomize
from .operators import op_rectify
from .operators import op_select_bake_set
from .operators import op_select_bake_type
from .operators import op_select_islands_identical
from .operators import op_select_islands_outline
from .operators import op_select_islands_overlap
from .operators import op_select_islands_flipped
from .operators import op_select_zero
from .operators import op_relax
from .operators import op_smoothing_uv_islands
from .operators import op_meshtex_create
from .operators import op_meshtex_wrap
from .operators import op_meshtex_trim
from .operators import op_meshtex_trim_collapse
from .operators import op_meshtex_pattern
from .operators import op_texel_checker_map
from .operators import op_texel_checker_map_cleanup
from .operators import op_texel_density_get
from .operators import op_texel_density_set
from .operators import op_texture_reload_all
from .operators import op_texture_save
from .operators import op_texture_open
from .operators import op_texture_select
from .operators import op_texture_remove
from .operators import op_unwrap_faces_iron
from .operators import op_stitch
from .operators import op_unwrap_edge_peel
from .operators import op_uv_channel_add
from .operators import op_uv_channel_remove
from .operators import op_uv_channel_swap
from .operators import op_uv_crop
from .operators import op_uv_fill
from .operators import op_uv_resize
from .operators import op_uv_size_get
from .operators import op_uv_unwrap

from .ui import menus
from .ui import panel_textools
from .ui import panel_uv_layout
from .ui import panel_baking
from .ui import panel_color_id
from .ui import panel_mesh_uv_tools


classes = (
			op_align.op,
			op_bake.op,
			op_bake_explode.op,
			op_bake_organize_names.op,
			op_bake_pack.op,
			op_bake_cage_extrusion.op,
			op_texture_preview.op,
			op_texture_preview_cleanup.op,
			op_color_assign.op,
			op_color_clear.op,
			op_color_convert_texture.op,
			op_color_convert_vertex_colors.op,
			op_color_from_elements.op,
			op_color_from_materials.op,
			op_color_from_directions.op,
			op_edge_split_bevel.op,
			op_mark_seams.op,
			op_color_io_export.op,
			op_color_io_import.op,
			op_color_select.op,
			op_color_select_vertex.op,
			op_island_align_edge.op,
			op_island_align_sort.op,
			op_island_align_world.op,
			op_island_mirror.op,
			op_island_rotate_90.op,
			op_island_straighten_edge_loops.op,
			op_island_centralize.op,
			op_randomize.op,
			op_rectify.op,
			op_select_islands_identical.op,
			op_select_islands_outline.op,
			op_select_islands_overlap.op,
			op_select_islands_flipped.op,
			op_select_zero.op,
			op_relax.op,
			op_smoothing_uv_islands.op,
			op_meshtex_create.op,
			op_meshtex_wrap.op,
			op_meshtex_trim.op,
			op_meshtex_trim_collapse.op,
			op_meshtex_pattern.op,
			op_texel_checker_map.op,
			op_texel_checker_map_cleanup.op,
			op_texel_density_get.op,
			op_texel_density_set.op,
			op_texture_reload_all.op,
			op_texture_save.op,
			op_texture_open.op,
			op_texture_select.op,
			op_texture_remove.op,
			op_unwrap_faces_iron.op,
			op_stitch.op,
			op_unwrap_edge_peel.op,
			op_uv_channel_add.op,
			op_uv_channel_remove.op,
			op_uv_channel_swap.op,
			op_uv_crop.op,
			op_uv_fill.op,
			op_uv_resize.op,
			op_uv_size_get.op,
			op_uv_unwrap.op,
			utilities_ui.op_popup,
			op_select_bake_set.op,
			op_select_bake_type.op,
			properties.TexToolsSettings,
			panel_textools.UI_PT_Panel_Units,
			panel_uv_layout.UI_PT_Panel_Layout,
			panel_baking.UI_PT_Panel_Bake,
			panel_color_id.UI_MT_op_color_dropdown_io,
			panel_color_id.UI_MT_op_color_dropdown_convert_from,
			panel_color_id.UI_MT_op_color_dropdown_convert_to,
			panel_color_id.UI_PT_Panel_Colors,
			panel_mesh_uv_tools.UI_PT_Panel_MeshTexture,
			menus.VIEW3D_MT_submenu_align,
			preferences.Panel_Preferences
)


def register():
	for c in classes:
		bpy.utils.register_class(c)

	# Register settings
	bpy.types.Scene.texToolsSettings = PointerProperty(type=properties.TexToolsSettings)
	bpy.types.Object.TT_CM_Scale = FloatProperty(name="Tiling", description="Checker Map scale for the Active Object", default=1, min=0.0001, max=1000)

	# Icons and bake modes
	utilities_ui.register()
	utilities_cage.register()
	menus.register()


def unregister():
	utilities_cage.unregister()
	for c in reversed(classes):
		try:
			bpy.utils.unregister_class(c)
		except (RuntimeError, ValueError):
			pass

	menus.unregister()

	# Icons are removed once nothing can draw them
	utilities_ui.unregister()

	for owner, name in ((bpy.types.Scene, "texToolsSettings"), (bpy.types.Object, "TT_CM_Scale")):
		try:
			if hasattr(owner, name):
				delattr(owner, name)
		except AttributeError:
			pass
