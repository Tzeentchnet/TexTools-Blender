"""What TexTools adds to the menus of Blender"""
import bpy

from bpy.types import Menu

from ..utilities import utilities_ui
from ..utilities.utilities_ui import icon_get

from ..operators import op_align
from ..operators import op_island_align_edge
from ..operators import op_island_align_sort
from ..operators import op_island_align_world
from ..operators import op_island_centralize
from ..operators import op_mark_seams
from ..operators import op_meshtex_create
from ..operators import op_meshtex_pattern
from ..operators import op_randomize
from ..operators import op_rectify
from ..operators import op_relax
from ..operators import op_select_islands_flipped
from ..operators import op_select_islands_identical
from ..operators import op_select_islands_outline
from ..operators import op_select_islands_overlap
from ..operators import op_select_zero
from ..operators import op_smoothing_uv_islands
from ..operators import op_texel_checker_map
from ..operators import op_texel_checker_map_cleanup
from ..operators import op_texture_preview
from ..operators import op_texture_preview_cleanup
from ..operators import op_texture_reload_all
from ..operators import op_unwrap_edge_peel
from ..operators import op_unwrap_faces_iron
from ..operators import op_uv_crop
from ..operators import op_uv_fill
from ..operators import op_uv_resize
from ..operators import op_uv_unwrap


def menu_IMAGE_uvs(self, context):
	layout = self.layout
	layout.separator()
	layout.operator(op_uv_resize.op.bl_idname, text="Resize", icon_value = icon_get("op_extend_canvas_open"))
	layout.operator(op_rectify.op.bl_idname, text="Rectify", icon_value = icon_get("op_rectify"))
	layout.operator(op_uv_crop.op.bl_idname, text="Crop", icon_value = icon_get("op_uv_crop"))
	layout.operator(op_uv_fill.op.bl_idname, text="Fill", icon_value = icon_get("op_uv_fill"))
	layout.operator(op_uv_unwrap.op.bl_idname, text="Unwrap", icon_value = icon_get("op_uv_unwrap"))
	layout.operator(op_relax.op.bl_idname, text="Relax", icon_value = icon_get("op_relax"))

	layout.separator()
	for text, is_vertical, icon in (("Sort H", False, "op_island_align_sort_h"), ("Sort V", True, "op_island_align_sort_v")):
		op = layout.operator(op_island_align_sort.op.bl_idname, text=text, icon_value = icon_get(icon))
		op.is_vertical = is_vertical
		op.padding = utilities_ui.get_padding()
		
	layout.separator()
	layout.menu("VIEW3D_MT_submenu_align")
	layout.operator(op_island_align_edge.op.bl_idname, text="Align Edge", icon_value = icon_get("op_island_align_edge"))
	layout.operator(op_island_align_world.op.bl_idname, text="Align World", icon_value = icon_get("op_island_align_world"))

	layout.separator()
	layout.operator(op_island_centralize.op.bl_idname, text="Centralize", icon_value = icon_get("op_island_centralize"))
	layout.operator(op_randomize.op.bl_idname, text="Randomize", icon_value = icon_get("op_randomize"))



class VIEW3D_MT_submenu_align(Menu):
	bl_label="Align"
	bl_idname="VIEW3D_MT_submenu_align"
	bl_description="Align selected UVs to cardinal directions"
	def draw(self, context):
		layout = self.layout
		layout.operator(op_align.op.bl_idname, text="←", icon_value = icon_get("op_align_left")).direction = "left"
		layout.operator(op_align.op.bl_idname, text="↑", icon_value = icon_get("op_align_top")).direction = "top"
		layout.operator(op_align.op.bl_idname, text="↓", icon_value = icon_get("op_align_bottom")).direction = "bottom"
		layout.operator(op_align.op.bl_idname, text="→", icon_value = icon_get("op_align_right")).direction = "right"



def menu_IMAGE_select(self, context):
	layout = self.layout
	layout.separator()
	layout.operator(op_select_islands_identical.op.bl_idname, text="Similar", icon_value = icon_get("op_select_islands_identical"))
	layout.operator(op_select_islands_overlap.op.bl_idname, text="Overlap", icon_value = icon_get("op_select_islands_overlap"))
	layout.operator(op_select_zero.op.bl_idname, text="Zero Area", icon_value = icon_get("op_select_zero"))
	layout.operator(op_select_islands_flipped.op.bl_idname, text="Flipped", icon_value = icon_get('op_select_islands_flipped'))
	layout.operator(op_select_islands_outline.op.bl_idname, text="Outline", icon_value = icon_get("op_select_islands_outline"))

def menu_IMAGE_MT_image(self, context):
	layout = self.layout
	layout.separator()
	layout.operator(op_texture_reload_all.op.bl_idname, text="Reload Textures", icon_value = icon_get("op_texture_reload_all"))
	layout.operator(op_texel_checker_map.op.bl_idname, text ="Checker Map", icon_value = icon_get("op_texel_checker_map"))
	layout.operator(op_texel_checker_map_cleanup.op.bl_idname, text ="Checker Map Cleanup", icon = 'TRASH')
	layout.operator(op_texture_preview.op.bl_idname, text = "Preview Texture", icon_value = icon_get("op_texture_preview"))
	layout.operator(op_texture_preview_cleanup.op.bl_idname, text = "Preview Texture Cleanup", icon = 'TRASH')

def menu_VIEW3D_MT_object(self, context):
	self.layout.separator()
	self.layout.operator(op_texel_checker_map.op.bl_idname, text ="Checker Map", icon_value = icon_get("op_texel_checker_map"))
	self.layout.operator(op_texel_checker_map_cleanup.op.bl_idname, text ="Checker Map Cleanup", icon = 'TRASH')
	self.layout.operator(op_meshtex_create.op.bl_idname, text="Create UV Mesh", icon_value = icon_get("op_meshtex_create"))
	self.layout.operator(op_smoothing_uv_islands.op.bl_idname, text="Smooth by UV Islands", icon_value = icon_get("op_smoothing_uv_islands"))

def menu_VIEW3D_MT_mesh_add(self, context):
	self.layout.operator(op_meshtex_pattern.op.bl_idname, text="Create Pattern", icon_value = icon_get("op_meshtex_pattern"))

def menu_VIEW3D_MT_uv_map(self, context):
	layout = self.layout
	layout.separator()
	layout.operator(op_mark_seams.op.bl_idname, text="Mark Seams", icon = 'EDGE_SEAM')
	layout.operator(op_unwrap_edge_peel.op.bl_idname, text="Edge Peel", icon_value = icon_get("op_unwrap_edge_peel"))
	layout.operator(op_unwrap_faces_iron.op.bl_idname, text="Iron Faces", icon_value = icon_get("op_unwrap_faces_iron"))

def menu_VIEW3D_MT_object_context_menu(self, context):
	layout = self.layout
	layout.separator()
	layout.operator(op_meshtex_create.op.bl_idname, text="Create UV Mesh", icon_value = icon_get("op_meshtex_create"))
	layout.operator(op_smoothing_uv_islands.op.bl_idname, text="Smooth by UV Islands", icon_value = icon_get("op_smoothing_uv_islands"))


menus = (
	('IMAGE_MT_uvs', menu_IMAGE_uvs),
	('IMAGE_MT_select', menu_IMAGE_select),
	('IMAGE_MT_image', menu_IMAGE_MT_image),
	('VIEW3D_MT_object', menu_VIEW3D_MT_object),
	('VIEW3D_MT_add', menu_VIEW3D_MT_mesh_add),
	('VIEW3D_MT_uv_map', menu_VIEW3D_MT_uv_map),
	('VIEW3D_MT_object_context_menu', menu_VIEW3D_MT_object_context_menu),
)


def register():
	for name, draw in menus:
		getattr(bpy.types, name).append(draw)


def unregister():
	for name, draw in menus:
		try:
			getattr(bpy.types, name).remove(draw)
		except (AttributeError, ValueError):
			pass
