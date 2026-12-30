import bpy
import bpy.utils.previews
import os

from . import utilities_bake
from . import paths
from .. import settings
from ..operators import op_bake
from ..settings import tt_settings, prefs

from bpy.props import StringProperty

class op_popup(bpy.types.Operator):
	bl_idname = "ui.textools_popup"
	bl_label = "Message"
	bl_description = "Show a popup message and report it in Blender"

	message: StringProperty()

	def execute(self, context):
		self.report({'INFO'}, self.message)
		print(self.message)
		return {'FINISHED'}

	def invoke(self, context, event):
		wm = context.window_manager
		return wm.invoke_popup(self, width=200)

	def draw(self, context):
		self.layout.label(text=self.message)


size_textures = [
	('32', '32', ''),
	('64', '64', ''),
	('128', '128', ''),
	('256', '256', ''),
	('512', '512', ''),
	('1024', '1024', ''),
	('2048', '2048', ''),
	('4096', '4096', ''),
	('8192', '8192', '')
]

# Preview collections created in the register function.
preview_icons: 'bpy.utils.previews.ImagePreviewCollection | None' = None
thumbnail_previews: 'bpy.utils.previews.ImagePreviewCollection | None' = None


def load_previews(folder):
	"""Returns the PNG images of a folder by their name. Blender reads each one when it's drawn for the first time."""
	previews = bpy.utils.previews.new()
	for file in os.listdir(folder):
		name, extension = os.path.splitext(file)
		if extension == '.png':
			previews.load(name, os.path.join(folder, file), 'IMAGE')
	return previews


def redraw(*area_types):
	"""Draw these editors again. Blender only does it by itself if data changes or a button is clicked, but not for the settings
	of the add-on when an operator runs from a shortcut."""
	for window in bpy.context.window_manager.windows:
		for area in window.screen.areas:
			if area.type in area_types:
				area.tag_redraw()


def icon_get(name):
	return preview_icons[name].icon_id


def get_mode_numbers():
	# Scenes store the number of the mode, so it can't change: "displacement" keeps its place, although it isn't available,
	# and new modes have to be added at the end of this list.
	added = ["clearcoat_tint", "color_attribute"]
	return {mode: i for i, mode in enumerate(sorted({*op_bake.modes, "displacement"}.difference(added)) + added)}


def generate_bake_mode_previews():
	numbers = get_mode_numbers()
	# The identifiers end in ".bip" since the images had that format. Scripts can depend on them.
	return [(f"{mode}.bip", mode, "", thumbnail_previews[mode].icon_id, numbers[mode]) for mode in sorted(op_bake.modes)]


def get_channel_modes(channel):
	"""Items of the list of modes for a channel, in columns with a heading. The names are the ones in the thumbnails."""
	numbers = get_mode_numbers()
	items = [('NONE', "None", "Don't bake this channel. If the image is cleared, it becomes black, or white in the alpha", 0, 0)]
	for heading, modes in op_bake.mode_groups.items():
		# The brightness of the other ones has no meaning
		modes = [mode for mode in modes if channel == 'RGB' or mode not in op_bake.color_only_modes]
		items.append(('', heading, "", 0, 0))
		items.extend((mode, op_bake.get_mode_name(mode), "", 0, numbers[mode] + 1) for mode in modes)
	return items


def GetContextView3D():
	for window in bpy.context.window_manager.windows:
		screen = window.screen
		for area in screen.areas:
			if area.type == 'VIEW_3D': 
				for region in area.regions:
					if region.type == 'WINDOW':
						# Stuff the override context with very common requests by operators.  MORE COULD BE NEEDED!
						override = {'window': window, 'screen': screen, 'area': area, 'region': region, 'scene': bpy.context.scene,
									'edit_object': bpy.context.edit_object, 'active_object': bpy.context.active_object,
									'selected_objects': bpy.context.selected_objects}
						return override					
	return None


def GetContextViewUV():
	for window in bpy.context.window_manager.windows:
		screen = window.screen
		for area in screen.areas:
			if area.ui_type == 'UV':
				for region in area.regions:
					if region.type == 'WINDOW':
						# Stuff the override context with very common requests by operators.  MORE COULD BE NEEDED!
						override = {'window': window, 'screen': screen, 'area': area, 'region': region, 'scene': bpy.context.scene,
									'edit_object': bpy.context.edit_object, 'active_object': bpy.context.active_object,
									'selected_objects': bpy.context.selected_objects}
						return override			
	return None


def get_padding():
	return tt_settings().padding / min(tt_settings().size)


def get_bake_mode():
	return str(bpy.context.scene.TT_bake_mode).replace('.bip', '').lower()


def set_bake_color_space_int(bake_mode):
	color_space = prefs().bake_color_space_def
	if "normal_" in bake_mode:
		return 3 if color_space in ('ASTANDARD', 'APBR') else 1
	elif color_space == 'STANDARD':
		return 0
	elif color_space == 'ASTANDARD':
		return 2
	elif color_space in ('PBR', 'APBR'):
		if (op_bake.modes[bake_mode].material != "") or (bake_mode == 'transmission' and not prefs().bool_clean_transmission) or \
				bake_mode in {'diffuse', 'base_color', 'sss_color', 'emission', 'environment', 'combined', 'color_attribute'}:
			return 0 if color_space == 'PBR' else 2
		return 1 if color_space == 'PBR' else 3

	if color_space not in {'PBR', 'APBR', 'STANDARD', 'ASTANDARD'}:
		raise NotImplementedError(f'{color_space=} not implement for set_bake_color_space_int()')
	raise NotImplementedError(f'{bake_mode=} is an invalid keyword argument for set_bake_color_space_int()')


def get_color_mode():
	"""The bake mode whose result needs a color space"""
	if tt_settings().bake_pack and tt_settings().bake_channel == 'ALL' and tt_settings().bake_mode_rgb != 'NONE':
		return tt_settings().bake_mode_rgb
	return get_bake_mode()


def reset_color_space():
	"""Choose the default color space of the bake mode"""
	bake_mode = get_color_mode()
	color_spaces = 'sRGB', 'Non-Color', 'Utility - sRGB - Texture', 'Utility - Linear - sRGB'
	tt_settings().bake_color_space = color_spaces[set_bake_color_space_int(bake_mode)]
	tt_settings().bake_color_mode = bake_mode


def on_channel_set(self, context):
	"""Another mode may give the color now. If it's still the same one, keep the color space that the user has chosen."""
	if (tt_settings().bake_color_mode or get_bake_mode()) != get_color_mode():
		reset_color_space()


def on_bakemode_set(self, context):
	bake_mode = get_bake_mode()
	reset_color_space()
	utilities_bake.on_select_bake_mode(bake_mode, op_bake.get_image_names(settings.sets, bake_mode))




def register():
	global preview_icons, thumbnail_previews
	preview_icons = load_previews(paths.ICONS_ROOT)
	thumbnail_previews = load_previews(paths.BAKE_MODE_PREVIEWS_ROOT)

	# This is an EnumProperty for storing all images
	# You really can save it anywhere in bpy.types.*  Just make sure the location makes sense
	bpy.types.Scene.TT_bake_mode = bpy.props.EnumProperty(
		items=generate_bake_mode_previews(),
		update=on_bakemode_set,
		default='normal_tangent.bip'
	)


def unregister():
	global preview_icons, thumbnail_previews
	del bpy.types.Scene.TT_bake_mode	# Its items refer to the thumbnails
	for collection in (thumbnail_previews, preview_icons):
		if collection is not None:
			bpy.utils.previews.remove(collection)
	preview_icons = thumbnail_previews = None

