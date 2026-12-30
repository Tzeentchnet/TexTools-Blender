import bpy
import math

from bpy.types import Menu, Panel

from .common import draw_help
from ..settings import tt_settings
from ..utilities.utilities_ui import icon_get

from ..operators import op_color_assign
from ..operators import op_color_clear
from ..operators import op_color_convert_texture
from ..operators import op_color_convert_vertex_colors
from ..operators import op_color_from_directions
from ..operators import op_color_from_elements
from ..operators import op_color_from_materials
from ..operators import op_color_io_export
from ..operators import op_color_io_import
from ..operators import op_color_select
from ..operators import op_color_select_vertex


class UI_MT_op_color_dropdown_io(Menu):
	bl_idname = "UI_MT_op_color_dropdown_io"
	bl_label = "IO"
	bl_description = "Import or export the Color ID palette"

	def draw(self, context):
		layout = self.layout

		layout.operator(op_color_io_export.op.bl_idname, text="Export Colors", icon = 'EXPORT')
		layout.operator(op_color_io_import.op.bl_idname, text="Import Colors", icon = 'IMPORT')




class UI_MT_op_color_dropdown_convert_from(Menu):
	bl_idname = "UI_MT_op_color_dropdown_convert_from"
	bl_label = "From"
	bl_description = "Create Color IDs from mesh elements, material slots, or face directions"

	def draw(self, context):
		layout = self.layout
		layout.operator(op_color_from_elements.op.bl_idname, text="Mesh Elements", icon_value = icon_get('op_color_from_elements'))
		layout.operator(op_color_from_materials.op.bl_idname, text="Materials", icon_value = icon_get('op_color_from_materials'))
		layout.operator(op_color_from_directions.op.bl_idname, text="Directions", icon_value = icon_get('op_color_from_directions'))
			



class UI_MT_op_color_dropdown_convert_to(Menu):
	bl_idname = "UI_MT_op_color_dropdown_convert_to"
	bl_label = "To"
	bl_description = "Convert Color IDs into a texture atlas or vertex colors"

	def draw(self, context):
		layout = self.layout
		layout.operator(op_color_convert_texture.op.bl_idname, text="Texture Atlas", icon_value = icon_get('op_color_convert_texture'))
		layout.operator(op_color_convert_vertex_colors.op.bl_idname, text="Vertex Colors", icon_value = icon_get("op_color_convert_vertex_colors"))






class UI_PT_Panel_Colors(Panel):
	bl_label = " "
	bl_space_type = 'IMAGE_EDITOR'
	bl_region_type = 'UI'
	bl_category = "TexTools"
	bl_options = {'DEFAULT_CLOSED'}

	def draw_header(self, _):
		layout = self.layout
		row = layout.row(align=True)
		draw_help(row, "color-id")
		row.label(text ="Color ID")

	def draw(self, context):
		layout = self.layout

		box = layout.box()
		col = box.column(align=True)

		def color_mode_icon():
			if tt_settings().color_assign_mode == 'MATERIALS':
				return icon_get("op_color_from_materials")
			else:
				return icon_get("op_color_convert_vertex_colors")

		row = col.row(align=True)
		split = row.split(factor=0.25, align=True)
		c = split.column(align=True)
		c.label(text="Mode:")
		c = split.column(align=True)
		c.prop(tt_settings(), "color_assign_mode", text="", icon_value = color_mode_icon())
		col.separator()

		row = col.row(align=True)
		split = row.split(factor=0.60, align=True)
		c = split.column(align=True)
		c.prop(tt_settings(), "color_ID_templates", text="")
		c = split.column(align=True)
		c.prop(tt_settings(), "color_ID_count", text="", expand=False)

		row = box.row(align=True)
		row.operator(op_color_clear.op.bl_idname, text="Clear", icon = 'X')
		row.menu(UI_MT_op_color_dropdown_io.bl_idname, icon='COLOR')


		max_columns = 5
		if tt_settings().color_ID_count < max_columns:
			max_columns = tt_settings().color_ID_count

		count = math.ceil(tt_settings().color_ID_count / max_columns)*max_columns

		# TODO: Simplify

		for i in range(count):

			if i%max_columns == 0:
				row = box.row(align=True)

			col = row.column(align=True)
			if i < tt_settings().color_ID_count:
				col.prop(tt_settings(), f"color_ID_color_{i}", text='')
				col.operator(op_color_assign.op.bl_idname, text='', icon="FILE_TICK").index = i
	
				if bpy.context.active_object:
					if bpy.context.active_object in bpy.context.selected_objects:
						if len(bpy.context.selected_objects) == 1:
							if bpy.context.active_object.type == 'MESH' and context.scene.texToolsSettings.color_assign_mode == 'MATERIALS':
								col.operator(op_color_select.op.bl_idname, text="", icon = "FACESEL").index = i
							else:
								col.operator(op_color_select_vertex.op.bl_idname, text="", icon = "FACESEL").index = i
			else:
				col.label(text=" ")

		if context.scene.texToolsSettings.color_assign_mode != "MATERIALS":
			row = box.row(align=True)
			row.prop(context.scene.texToolsSettings, "vertex_color_threshold", text="Threshold", expand=True)

		col = box.column(align=True)
		col.label(text="Convert:")
		row = col.row(align=True)
		row.menu(UI_MT_op_color_dropdown_convert_from.bl_idname)
		row.menu(UI_MT_op_color_dropdown_convert_to.bl_idname)
