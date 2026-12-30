import bpy

from bpy.types import Panel

from .common import draw_help
from .. import settings
from ..settings import tt_settings, prefs
from ..utilities import utilities_bake
from ..utilities import utilities_cage
from ..utilities import utilities_ui
from ..utilities.utilities_ui import icon_get

from ..operators import op_bake
from ..operators import op_bake_cage_extrusion
from ..operators import op_bake_explode
from ..operators import op_bake_organize_names
from ..operators import op_bake_pack
from ..operators import op_texture_open
from ..operators import op_texture_preview
from ..operators import op_texture_preview_cleanup
from ..operators import op_texture_remove
from ..operators import op_texture_save
from ..operators import op_texture_select


class UI_PT_Panel_Bake(Panel):
	bl_label = " "
	bl_space_type = 'IMAGE_EDITOR'
	bl_region_type = 'UI'
	bl_category = "TexTools"
	bl_options = {'DEFAULT_CLOSED'}

	def draw_header(self, _):
		layout = self.layout
		row = layout.row(align=True)
		draw_help(row, "baking")
		row.label(text ="Baking")

	def draw(self, context):
		layout = self.layout
		preferences = prefs()
		
		#----------- Baking -------------
		row = layout.row()
		box = row.box()
		col = box.column(align=True)

		if tt_settings().bake_freeze_selection and len(settings.sets) > 0:
			utilities_bake.validate_sets()
		else:
			# Update sets
			settings.sets = utilities_bake.get_bake_sets()


		# Bake Button
		count = 0
		to_colors = utilities_bake.is_color_target()
		if to_colors:
			count = sum(len(bset.objects_low) for bset in settings.sets)
		elif tt_settings().bake_force == "Single" and len(settings.sets) > 0:
			count = 1
		else:
			count = len(settings.sets)
		
		row = col.row(align=True)
		row.scale_y = 1.75
		row.operator(op_bake.op.bl_idname, text=f'Bake {count}x', icon_value=icon_get('op_bake'))

		bake_mode = utilities_ui.get_bake_mode()

		# Warning on material or Principled BSDF node need
		if settings.bake_error != "":
			col.label(text=settings.bake_error, icon='ERROR')

		# Image or color attribute
		col.separator()
		col.prop(context.scene.render.bake, "target", text="")
		if to_colors:
			meshes = [obj.data for bset in settings.sets for obj in bset.objects_low]
			target_names = [utilities_bake.get_color_target(mesh, mesh.color_attributes.active_color_name) for mesh in meshes]
		else:
			target_names = op_bake.get_image_names(settings.sets, bake_mode)
			col.prop(tt_settings(), "bake_pack")
		has_channel = to_colors or tt_settings().bake_pack
		# Each channel can have its own mode, which replaces the one in the picture
		has_modes = has_channel and tt_settings().bake_channel == 'ALL'
		passes = op_bake.get_passes(bake_mode)
		bake_modes = [mode for _, mode in passes if mode in op_bake.modes]
		# A single channel stores the values as they are
		has_color_space = not to_colors and any(channel in {None, 'RGB'} for channel, _ in passes)
		if has_channel:
			row = col.row(align=True)
			row.prop(tt_settings(), "bake_channel", expand=True)
			if has_modes:
				for channel in op_bake.get_channels():
					row = col.split(factor=0.2, align=True)
					row.label(text=f"{channel}:")
					row.prop(tt_settings(), f"bake_mode_{channel.lower()}", text="")
			if target_names:
				col.label(text=f"Into {', '.join(dict.fromkeys(target_names))}", icon='FORWARD')
			if not to_colors:
				col.operator(op_bake_pack.op.bl_idname, icon='RENDERLAYERS')

		col.separator()
		col_tr = col.column(align=True)
		row = col_tr.row(align=True)
		col = row.column(align=True)

		if not to_colors:
			col.label(text="AA:")
		if has_color_space:
			col.label(text="CS:")
		if preferences.bool_bake_back_color == 'CUSTOM':
			col.label(text="BG:")

		col = row.column(align=True)
		col.scale_x = 1.75

		if not to_colors:
			# anti aliasing
			col.prop(tt_settings(), "bake_sampling", text="", icon_value =icon_get("bake_anti_alias"))

		if has_color_space:
			# Color Space selector
			col.prop(tt_settings(), "bake_color_space", text="", icon_value =icon_get("bake_color_space"))

		# Background Color Picker
		if preferences.bool_bake_back_color == 'CUSTOM':
			col.prop(tt_settings(), "bake_back_color", text="")

		if not to_colors:
			# Keep the previous image
			col = box.column(align=True)
			col.prop(context.scene.render.bake, "use_clear", text="Clear Image")
			if tt_settings().bake_force == "Single" and not context.scene.render.bake.use_clear and target_names and not has_channel:
				col.label(text=f"Into {target_names[0]}", icon='FORWARD')

			# Automatic saving
			col.prop(tt_settings(), "bake_autosave")
			if tt_settings().bake_autosave:
				col.prop(tt_settings(), "bake_autosave_path", text="")
		
		col = box.column(align=True)

		# Collected Related Textures
		row = col.row(align=True)
		row.scale_y = 1.5
		row.operator(op_texture_preview.op.bl_idname, text = "Preview Texture", icon_value = icon_get("op_texture_preview"))
		row.operator(op_texture_preview_cleanup.op.bl_idname, text = "", icon = 'TRASH')

		images = utilities_bake.get_baked_images(settings.sets)
		if not to_colors:
			targets = (bpy.data.images.get(name) for name in target_names)
			images.extend(image for image in targets if image and image not in images)

		if len(images) > 0:

			image_background = None
			for area in bpy.context.screen.areas:
				if area.ui_type == 'UV':
					if area.spaces[0].image:
						image_background = area.spaces[0].image
						break

			box = col.box()
			col_box = box.column(align=True)
			for image in images:
				row = col_box.row(align=True)

				icon = 'RADIOBUT_OFF'
				if image == image_background:
					icon = 'RADIOBUT_ON'
				row.operator(op_texture_select.op.bl_idname, text=image.name, icon=icon).name = image.name
	
				row = row.row(align=True)
				row.alignment = 'RIGHT'
				if image.filepath != "":
					row.operator(op_texture_open.op.bl_idname, text="", icon_value=icon_get("op_texture_open") ).name = image.name
				else:
					row.operator(op_texture_save.op.bl_idname, text="", icon_value=icon_get("op_texture_save") ).name = image.name
				
				row.operator(op_texture_remove.op.bl_idname, text="", icon='X' ).name = image.name

				
			col.separator()


		# Bake Mode
		if not has_modes:
			col.template_icon_view(bpy.context.scene, "TT_bake_mode", scale=5.0, scale_popup=preferences.bake_mode_panel_scale)

		# Optional Parameters
		col.separator()
		projected_sets = [bset for bset in settings.sets if bset.objects_low and bset.objects_high]
		if projected_sets:
			if any(not bset.objects_cage for bset in projected_sets):
				col.prop(context.scene.render.bake, "use_cage")
			warnings = utilities_cage.get_warnings(projected_sets, find=False)
			row = col.split(factor=0.78, align=True)
			row.prop(tt_settings(), "bake_cage_extrusion")
			row.operator(op_bake_cage_extrusion.op.bl_idname, text="Auto")
			for kind, text, _ in warnings:
				if kind != 'distance':
					col.label(text=text, icon='ERROR')
			col.prop(tt_settings(), "bake_ray_distance")
			for kind, text, _ in warnings:
				if kind == 'distance':
					col.label(text=text, icon='ERROR')
			col.prop(tt_settings(), "bake_show_cage")
			if tt_settings().bake_show_cage:
				utilities_ui.redraw('VIEW_3D')
				utilities_cage.check_later(projected_sets)

		# Display Bake mode properties / parameters
		for param in dict.fromkeys(param for mode in bake_modes for param in op_bake.modes[mode].params):
			col.prop(tt_settings(), param)
		if 'combined' in bake_modes:
			bake_settings = bpy.context.scene.render.bake
			col.label(text="Lighting:")
			col.prop(bake_settings, "use_pass_direct")
			col.prop(bake_settings, "use_pass_indirect")
			col.label(text="Contributions:")
			col.prop(bake_settings, "use_pass_diffuse")
			col.prop(bake_settings, "use_pass_glossy")
			col.prop(bake_settings, "use_pass_transmission")
			col.prop(bake_settings, "use_pass_emit")

		# Warning about projection requirement
		if any(op_bake.get_mode(mode).use_project for mode in bake_modes) and len(settings.sets) > 0:
			if len(settings.sets[0].objects_high) == 0 or len(settings.sets[0].objects_low) == 0:
				col.label(text="Need high and low;", icon='ERROR')
				row = col.row()
				row.label(text="       use suffixes as _hp, _lp")


		box = layout.box()
		col = box.column(align=True)
		
		# Select by type
		if len(settings.sets) > 0:
			row = col.row(align=True)
			row.active = len(settings.sets) > 0

			count_types = {
				'low':0, 'high':0, 'cage':0, 'float':0, 'issue':0, 
			}
			for bset in settings.sets:
				if bset.has_issues:
					count_types['issue']+=1
				if len(bset.objects_low) > 0:
					count_types['low']+=1
				if len(bset.objects_high) > 0:
					count_types['high']+=1
				if len(bset.objects_cage) > 0:
					count_types['cage']+=1
				if len(bset.objects_float) > 0:
					count_types['float']+=1

			# Freeze Selection
			c = row.column(align=True)
			c.active = len(settings.sets) > 0 or tt_settings().bake_freeze_selection
			icon = 'LOCKED' if tt_settings().bake_freeze_selection else 'UNLOCKED'
			c.prop(tt_settings(), "bake_freeze_selection", text=f'Lock {len(settings.sets)}x', icon=icon)

			# Select by type
			if count_types['issue'] > 0:
				row.operator("uv.op_select_bake_type", text='', icon='ERROR').select_type = 'issue'

			row.operator("uv.op_select_bake_type", text='', icon_value=icon_get("bake_obj_low")).select_type = 'low'
			row.operator("uv.op_select_bake_type", text='', icon_value=icon_get("bake_obj_high")).select_type = 'high'
			
			if count_types['float'] > 0:
				row.operator("uv.op_select_bake_type", text='', icon_value=icon_get("bake_obj_float")).select_type = 'float'
			
			if count_types['cage'] > 0:
				row.operator("uv.op_select_bake_type", text='', icon_value=icon_get("bake_obj_cage")).select_type = 'cage'

			# List bake sets
			box2 = box.box()
			row = box2.row()
			split = None

			countTypes = (0 if count_types['low'] == 0 else 1) + (0 if count_types['high'] == 0 else 1) + (0 if count_types['cage'] == 0 else 1) + (0 if count_types['float'] == 0 else 1)
			if countTypes > 2:
				# More than 3 types, use less space for label
				split = row.split(factor=0.45)
			else:
				# Only 2 or less types, use more space for label
				split = row.split(factor=0.55)

			c = split.column(align=True)
			for s,bset in enumerate(settings.sets):
				r = c.row(align=True)
				r.active = not (tt_settings().bake_force == "Single" and s > 0)

				if bset.has_issues:
					r.operator("uv.op_select_bake_set", text=bset.name, icon='ERROR').select_set = bset.name 
				else:
					r.operator("uv.op_select_bake_set", text=bset.name).select_set = bset.name 


			c = split.column(align=True)
			for bset in settings.sets:
				r = c.row(align=True)
				r.alignment = "LEFT"

				if len(bset.objects_low) > 0:
					r.label(text=f'{len(bset.objects_low)}', icon_value=icon_get("bake_obj_low"))
				elif count_types['low'] > 0:
					r.label(text="")

				if len(bset.objects_high) > 0:
					r.label(text=f'{len(bset.objects_high)}', icon_value=icon_get("bake_obj_high"))
				elif count_types['high'] > 0:
					r.label(text="")

				if len(bset.objects_float) > 0:
					r.label(text=f'{len(bset.objects_float)}', icon_value=icon_get("bake_obj_float"))
				elif count_types['float'] > 0:
					r.label(text="")

				if len(bset.objects_cage) > 0:
					r.label(text=f'{len(bset.objects_cage)}', icon_value=icon_get("bake_obj_cage"))
				elif count_types['cage'] > 0:
					r.label(text="")

			# Force single or multi texture baking
			col = box2.column(align=True)
			col.prop(tt_settings(), "bake_force", text="Force")
			if tt_settings().bake_force == "Single" and len(settings.sets) > 0:
				row.label(text=f"'{settings.sets[0].name}'")


		col = box.column(align=True)
		col.operator(op_bake_organize_names.op.bl_idname, text=f'Match Names {len(bpy.context.selected_objects)}x', icon='BOOKMARKS')
		col.operator(op_bake_explode.op.bl_idname, text="Explode", icon_value=icon_get("op_bake_explode"))
