import bpy

from bpy.types import Panel

from .common import draw_help
from ..settings import tt_settings
from ..utilities import utilities_meshtex
from ..utilities.utilities_ui import icon_get

from ..operators import op_mark_seams
from ..operators import op_meshtex_create
from ..operators import op_meshtex_pattern
from ..operators import op_meshtex_trim
from ..operators import op_meshtex_trim_collapse
from ..operators import op_meshtex_wrap
from ..operators import op_smoothing_uv_islands


class UI_PT_Panel_MeshTexture(Panel):
	bl_label = " "
	bl_space_type = 'IMAGE_EDITOR'
	bl_region_type = 'UI'
	bl_category = "TexTools"
	bl_options = {'DEFAULT_CLOSED'}

	def draw_header(self, _):
		layout = self.layout
		row = layout.row(align=True)
		draw_help(row, "mesh-uv-tools")
		row.label(text ="Mesh UV Tools")

	def draw(self, context):
		layout = self.layout
		box = layout.box()

		col = box.column(align=True)
		row = col.row(align=True)
		row.scale_y = 1.5
		row.operator(op_meshtex_create.op.bl_idname, text="Create UV Mesh", icon_value = icon_get("op_meshtex_create"))

		row = col.row(align=True)
		row.operator(op_meshtex_trim.op.bl_idname, text="Trim", icon_value = icon_get("op_meshtex_trim"))

		# Warning about trimmed mesh
		if op_meshtex_trim_collapse.is_available():
			row.operator(op_meshtex_trim_collapse.op.bl_idname, text="Collapse Trim", icon_value=icon_get("op_meshtex_trim_collapse"))

		col = box.column(align=True)
		row = col.row(align = True)
		row.operator(op_meshtex_wrap.op.bl_idname, text="Wrap", icon_value = icon_get("op_meshtex_wrap"))

		row = col.row(align = True)
		if not utilities_meshtex.find_uv_mesh(bpy.context.selected_objects):
			row.enabled = False
		row.prop(tt_settings(), "meshtexture_wrap", text="Wrap")

		col = box.column(align=True)
		row = col.row(align=True)
		row.scale_y = 1.5
		row.operator(op_meshtex_pattern.op.bl_idname, text="Create Pattern", icon_value = icon_get("op_meshtex_pattern"))

		col = box.column(align=True)
		col.operator(op_mark_seams.op.bl_idname, text="Mark Seams", icon = 'EDGE_SEAM')
		row = col.row(align=True)
		row.scale_y = 1.5
		row.operator(op_smoothing_uv_islands.op.bl_idname, text="Smooth by UV Islands", icon_value = icon_get("op_smoothing_uv_islands"))
