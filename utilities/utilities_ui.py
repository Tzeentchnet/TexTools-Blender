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


def icon_get(name):
	return preview_icons[name].icon_id


def generate_bake_mode_previews():
	# Scenes store the number of the mode, so it can't change: "displacement" keeps its place, although it isn't available,
	# and new modes have to be added at the end of this list.
	added = ["clearcoat_tint", "color_attribute"]
	numbers = {mode: i for i, mode in enumerate(sorted({*op_bake.modes, "displacement"}.difference(added)) + added)}
	# The identifiers end in ".bip" since the images had that format. Scripts can depend on them.
	return [(f"{mode}.bip", mode, "", thumbnail_previews[mode].icon_id, numbers[mode]) for mode in sorted(op_bake.modes)]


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


def on_bakemode_set(self, context):
	bake_mode = get_bake_mode()
	if set_bake_color_space_int(bake_mode) == 1:
		tt_settings().bake_color_space = 'Non-Color'
	elif set_bake_color_space_int(bake_mode) == 0:
		tt_settings().bake_color_space = 'sRGB'
	elif set_bake_color_space_int(bake_mode) == 3:
		tt_settings().bake_color_space = 'Utility - Linear - sRGB'
	else:
		tt_settings().bake_color_space = 'Utility - sRGB - Texture'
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

