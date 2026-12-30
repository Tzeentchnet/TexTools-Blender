import bpy

from bpy.types import Panel

from ..settings import tt_settings
from ..utilities.utilities_ui import icon_get

from ..operators import op_texel_checker_map
from ..operators import op_texel_checker_map_cleanup
from ..operators import op_texture_reload_all
from ..operators import op_uv_channel_add
from ..operators import op_uv_channel_remove
from ..operators import op_uv_channel_swap
from ..operators import op_uv_resize
from ..operators import op_uv_size_get


class UI_PT_Panel_Units(Panel):
	bl_label = " "
	bl_space_type = 'IMAGE_EDITOR'
	bl_region_type = 'UI'
	bl_category = "TexTools"

	def draw_header(self, _):
		layout = self.layout
		row = layout.row(align=True)
		row.label(text ="TexTools")

	def draw(self, context):
		layout = self.layout
		
		#---------- Settings ------------
		col = layout.column(align=True)
		r = col.row(align=True)
		r.prop(tt_settings(), "size_dropdown", text="Size")
		r.operator(op_uv_size_get.op.bl_idname, text="", icon = 'EYEDROPPER')

		r = col.row(align=True)
		r.prop(tt_settings(), "size", text="")

		r = col.row(align=True)
		r.prop(tt_settings(), "padding", text="Padding")
		r.operator(op_uv_resize.op.bl_idname, text="Resize", icon_value = icon_get("op_extend_canvas_open"))

		obj = bpy.context.active_object
		if obj and (obj.mode == 'EDIT' or (bpy.context.selected_objects and obj in bpy.context.selected_objects)):
			if obj.type == 'MESH':

				row = layout.row()

				if not obj.data.uv_layers:
					row.operator(op_uv_channel_add.op.bl_idname, text="Add", icon = 'ADD')

				else:
					# UV Channel

					group = row.row(align=True)
					group.prop(tt_settings(), "uv_channel", text="")
					group.operator(op_uv_channel_add.op.bl_idname, text="", icon = 'ADD')
					group.operator(op_uv_channel_remove.op.bl_idname, text="", icon = 'REMOVE')

					r = group.column(align=True)
					r.active = obj.data.uv_layers.active_index > 0
					r.operator(op_uv_channel_swap.op.bl_idname, text="", icon = 'TRIA_UP_BAR').is_down = False
					
					r = group.column(align=True)
					r.active = obj.data.uv_layers.active_index < (len(obj.data.uv_layers)-1)
					r.operator(op_uv_channel_swap.op.bl_idname, text="", icon = 'TRIA_DOWN_BAR').is_down = True

					# UDIM Tiles

					row = layout.row()
					row.prop(tt_settings(), "UDIMs_source", text="Tiles")

					def get_UDIM_image():
						for i in range(len(obj.material_slots)):
							slot = obj.material_slots[i]
							if slot.material:
								tree = slot.material.node_tree
								if tree:
									nodes = tree.nodes
									if nodes:
										for node in nodes:
											if node.type == 'TEX_IMAGE' and node.image and node.image.source =='TILED':
												return node.image
						return None

					if tt_settings().UDIMs_source == 'OBJECT':
						image = get_UDIM_image()
					else:  # 'EDITOR'
						image = context.space_data.image

					if image:
						row = layout.row(align=True)
						col = row.column()
						col.template_list("IMAGE_UL_udim_tiles", "", image, "tiles", image.tiles, "active_index", rows=3, maxrows=3)


		col = layout.column(align=True)
		row = col.row(align = True)
		row.operator(op_texture_reload_all.op.bl_idname, text="Reload Textures", icon_value = icon_get("op_texture_reload_all"))

		row = col.row(align=True)
		row.scale_y = 1.75
		row.operator(op_texel_checker_map.op.bl_idname, text ="Checker Map", icon_value = icon_get("op_texel_checker_map"))
		row.operator(op_texel_checker_map_cleanup.op.bl_idname, text ="", icon = 'TRASH')
		if context.active_object and op_texel_checker_map.has_tiling(context.active_object):
			row = col.row(align = True)
			row.prop(context.active_object, "TT_CM_Scale", text="Tiling")
