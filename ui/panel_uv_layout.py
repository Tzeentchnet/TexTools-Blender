import math

from bpy.types import Panel

from .common import draw_help
from ..settings import tt_settings
from ..utilities import utilities_ui
from ..utilities.utilities_ui import icon_get

from ..operators import op_align
from ..operators import op_edge_split_bevel
from ..operators import op_island_align_edge
from ..operators import op_island_align_sort
from ..operators import op_island_align_world
from ..operators import op_island_centralize
from ..operators import op_island_mirror
from ..operators import op_island_rotate_90
from ..operators import op_island_straighten_edge_loops
from ..operators import op_randomize
from ..operators import op_rectify
from ..operators import op_relax
from ..operators import op_select_islands_flipped
from ..operators import op_select_islands_identical
from ..operators import op_select_islands_outline
from ..operators import op_select_islands_overlap
from ..operators import op_select_zero
from ..operators import op_stitch
from ..operators import op_texel_density_get
from ..operators import op_texel_density_set
from ..operators import op_unwrap_edge_peel
from ..operators import op_unwrap_faces_iron
from ..operators import op_uv_crop
from ..operators import op_uv_fill
from ..operators import op_uv_unwrap


class UI_PT_Panel_Layout(Panel):
	bl_label = " "
	bl_space_type = 'IMAGE_EDITOR'
	bl_region_type = 'UI'
	bl_category = "TexTools"
	bl_options = {'DEFAULT_CLOSED'}

	def draw_header(self, _):
		layout = self.layout
		row = layout.row(align=True)
		draw_help(row, "uv-layout")
		row.label(text ="UV Layout")

	def draw(self, context):
		for name, draw_tools in (
				("Align", self.draw_align),
				("Arrange", self.draw_arrange),
				("Unwrap", self.draw_unwrap),
				("Shape", self.draw_shape),
				("Texel Density", self.draw_texel_density),
				("Select", self.draw_select)):
			header, body = self.layout.panel("textools_layout_" + name.lower().replace(' ', '_'))
			header.label(text=name)
			if body:	# None if the group is closed
				draw_tools(body.column(align=True))


	def draw_align(self, col):
		row = col.row(align=True)
		row.operator(op_align.op.bl_idname, text="↖", icon_value = icon_get("op_align_topleft")).direction = "topleft"
		row.operator(op_align.op.bl_idname, text="↑", icon_value = icon_get("op_align_top")).direction = "top"
		row.operator(op_align.op.bl_idname, text="↗", icon_value = icon_get("op_align_topright")).direction = "topright"
		row = col.row(align=True)
		row.operator(op_align.op.bl_idname, text="← ", icon_value = icon_get("op_align_left")).direction = "left"
		row.operator(op_align.op.bl_idname, text="+", icon_value = icon_get("op_align_center")).direction = "center"
		row.operator(op_align.op.bl_idname, text=" →", icon_value = icon_get("op_align_right")).direction = "right"
		row = col.row(align=True)
		row.operator(op_align.op.bl_idname, text="↙", icon_value = icon_get("op_align_bottomleft")).direction = "bottomleft"
		row.operator(op_align.op.bl_idname, text="↓", icon_value = icon_get("op_align_bottom")).direction = "bottom"
		row.operator(op_align.op.bl_idname, text="↘", icon_value = icon_get("op_align_bottomright")).direction = "bottomright"
		row = col.row(align=True)
		row.operator(op_align.op.bl_idname, text="—", icon_value = icon_get("op_align_horizontal")).direction = "horizontal"
		row.operator(op_align.op.bl_idname, text="|", icon_value = icon_get("op_align_vertical")).direction = "vertical"
		row.prop(tt_settings(), "align_mode", expand=True, icon_only=True)

		col.separator()
		row = col.row(align=True)
		row.operator(op_island_align_edge.op.bl_idname, text="Align Edge", icon_value = icon_get("op_island_align_edge"))
		row.operator(op_island_align_world.op.bl_idname, text="Align World", icon_value = icon_get("op_island_align_world"))
		row = col.row(align=True)
		row.operator(op_island_rotate_90.op.bl_idname, text="90° CCW", icon_value = icon_get("op_island_rotate_90_left")).angle = -math.pi / 2
		row.operator(op_island_rotate_90.op.bl_idname, text="90° CW", icon_value = icon_get("op_island_rotate_90_right")).angle = math.pi / 2
		row = col.row(align=True)
		row.operator(op_island_mirror.op.bl_idname, text="Mirror H", icon_value = icon_get("op_island_mirror_H")).is_vertical = False
		row.operator(op_island_mirror.op.bl_idname, text="Mirror V", icon_value = icon_get("op_island_mirror_V")).is_vertical = True


	def draw_arrange(self, col):
		row = col.row(align=True)
		row.operator(op_uv_crop.op.bl_idname, text="Crop", icon_value = icon_get("op_uv_crop"))
		row.operator(op_uv_fill.op.bl_idname, text="Fill", icon_value = icon_get("op_uv_fill"))
		row = col.row(align=True)
		op = row.operator(op_island_align_sort.op.bl_idname, text="Sort H", icon_value = icon_get("op_island_align_sort_h"))
		op.is_vertical = False
		op.padding = utilities_ui.get_padding()
		op = row.operator(op_island_align_sort.op.bl_idname, text="Sort V", icon_value = icon_get("op_island_align_sort_v"))
		op.is_vertical = True
		op.padding = utilities_ui.get_padding()
		row = col.row(align=True)
		row.operator(op_island_centralize.op.bl_idname, text="Centralize", icon_value = icon_get("op_island_centralize"))
		row.operator(op_randomize.op.bl_idname, text="Randomize", icon_value = icon_get("op_randomize"))

		row = col.row(align=True)
		row.label(text="Move 1 Tile")
		for icon, axis, distance in (('TRIA_LEFT', 'X', -1), ('TRIA_DOWN', 'Y', -1), ('TRIA_UP', 'Y', 1), ('TRIA_RIGHT', 'X', 1)):
			op = row.operator("uv.move_on_axis", text="", icon=icon)
			op.type = 'UDIM'
			op.axis = axis
			op.distance = distance


	def draw_unwrap(self, col):
		split = col.split(factor=0.75, align=True)
		split.operator(op_uv_unwrap.op.bl_idname, text="Unwrap", icon_value = icon_get("op_uv_unwrap")).axis = ''
		row = split.row(align=True)
		row.operator(op_uv_unwrap.op.bl_idname, text="U").axis = "x"
		row.operator(op_uv_unwrap.op.bl_idname, text="V").axis = "y"
		row = col.row(align=True)
		row.operator(op_unwrap_edge_peel.op.bl_idname, text="Edge Peel", icon_value = icon_get("op_unwrap_edge_peel"))
		row.operator(op_unwrap_faces_iron.op.bl_idname, text="Iron Faces", icon_value = icon_get("op_unwrap_faces_iron"))


	def draw_shape(self, col):
		row = col.row(align=True)
		row.operator(op_island_straighten_edge_loops.op.bl_idname, text="Straighten", icon_value = icon_get("op_island_straighten_edge_loops"))
		row.operator(op_rectify.op.bl_idname, text="Rectify", icon_value = icon_get("op_rectify"))
		row = col.row(align=True)
		row.operator(op_relax.op.bl_idname, text="Relax", icon_value = icon_get("op_relax"))
		row.operator(op_stitch.op.bl_idname, text="Stitch", icon_value = icon_get("op_meshtex_trim_collapse"))
		col.operator(op_edge_split_bevel.op.bl_idname, text="Split Sharp Edges", icon = 'MOD_EDGESPLIT')


	def draw_texel_density(self, col):
		row = col.row(align=True)
		row.label(text="" , icon_value = icon_get("texel_density"))
		row.separator()
		row.prop(tt_settings(), "texel_density", text="")
		row = col.row(align=True)
		row.operator(op_texel_density_get.op.bl_idname, text="Pick", icon = 'EYEDROPPER')
		row.prop(tt_settings(), "texel_get_mode", text = "", expand=False)
		row = col.row(align=True)
		row.operator(op_texel_density_set.op.bl_idname, text="Apply", icon = 'FACESEL')
		row.prop(tt_settings(), "texel_set_mode", text = "", expand=False)


	def draw_select(self, col):
		row = col.row(align=True)
		row.operator(op_select_islands_identical.op.bl_idname, text="Similar", icon_value = icon_get("op_select_islands_identical"))
		row.operator(op_select_islands_overlap.op.bl_idname, text="Overlap", icon_value = icon_get("op_select_islands_overlap"))
		row = col.row(align=True)
		row.operator(op_select_zero.op.bl_idname, text="Zero Area", icon_value = icon_get("op_select_zero"))
		row.operator(op_select_islands_flipped.op.bl_idname, text="Flipped", icon_value = icon_get('op_select_islands_flipped'))
		col.operator(op_select_islands_outline.op.bl_idname, text="Outline", icon_value = icon_get("op_select_islands_outline"))
