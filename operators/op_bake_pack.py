import bpy
import time

from . import op_bake
from .. import settings
from ..settings import tt_settings
from ..utilities import utilities_bake as ub
from ..utilities import utilities_ui



class op(bpy.types.Operator):
	bl_idname = "uv.textools_bake_pack"
	bl_label = "Pack Baked Images"
	bl_description = "Copy images that are already baked into the channels of a single one, without baking them again"

	@classmethod
	def poll(cls, context):
		if not settings.sets or not tt_settings().bake_pack or ub.is_color_target() or utilities_ui.get_bake_mode() not in op_bake.modes:
			return False
		error = get_pack_error(get_sources())
		if error:
			cls.poll_message_set(error)
		return not error


	def execute(self, context):
		start_time = time.perf_counter()
		warnings = []
		try:
			pack(get_sources(), warnings)
		except RuntimeError as error:
			self.report({'ERROR'}, f"Packing failed: {str(error).strip()}")
			return {'CANCELLED'}

		elapsed = round(time.perf_counter() - start_time, 2)
		self.report({'WARNING' if warnings else 'INFO'}, ". ".join((*dict.fromkeys(warnings), f"Packing finished in {elapsed}s")))
		return {'FINISHED'}



def get_sources():
	"""Channel, bake mode, name, and image, if there is one, of each map that goes into each packed image"""
	bake_mode = utilities_ui.get_bake_mode()
	sources = {}
	for target_name in op_bake.get_image_names(settings.sets, bake_mode):
		set_name, _ = op_bake.split_image_name(target_name)
		sources[target_name] = [(channel, mode, f"{set_name}_{mode}") for channel, mode in op_bake.get_passes(bake_mode)]

	images = find_images({name for maps in sources.values() for _, _, name in maps})
	return {target_name: [(*source, images[source[2]]) for source in maps] for target_name, maps in sources.items()}


def find_images(names):
	"""Images opened from a file have its extension in their name, and the file can have other characters"""
	images = {name: bpy.data.images.get(name) for name in names}
	if not all(images.values()):
		others = {}
		for image in bpy.data.images:
			others.setdefault(bpy.path.clean_name(op_bake.get_stem(image.name)), image)
		for name, image in images.items():
			images[name] = image or others.get(bpy.path.clean_name(name))
	return images


def get_pack_error(sources):
	if not any(sources.values()):
		return "Choose a mode for a channel"
	missing = dict.fromkeys(name for maps in sources.values() for _, _, name, image in maps if not image)
	return f"Not baked yet: {', '.join(missing)}" if missing else ""


def pack(sources, warnings):
	for target_name, maps in sources.items():
		for image in (bpy.data.images.get(target_name), *(image for *_, image in maps)):
			if image and image.source == 'TILED':
				# Only the pixels of the first tile can be accessed from Python
				raise RuntimeError(f"UDIM Tiles can't share an image, but '{image.name}' has them")
		for *_, image in maps:
			if 0 in image.size:
				raise RuntimeError(f"'{image.name}' has no pixels, its file may be missing")

	for target_name, maps in sources.items():
		images = [image for *_, image in maps]
		size = tuple(max(image.size[axis] for image in images) for axis in (0, 1))
		is_float = any(image.is_float for image in images)
		target = None
		for i, (channel, bake_mode, _, image) in enumerate(maps):
			mode = op_bake.modes[bake_mode]
			target = op_bake.setup_image(
				warnings, mode, target_name, size, 1, set(), channel, target,
				color_space=image.colorspace_settings.name, is_float=is_float)
			try:
				if tuple(image.size) != tuple(target.image.size):
					warnings.append("'{}' has been scaled from {} x {} to {} x {}".format(image.name, *image.size, *target.image.size))
				is_last = i == len(maps) - 1
				target.merge(mode, is_last, ub.get_converted_pixels(image, target.image.size, ub.has_srgb_values(target.image)))
				target.is_finished = is_last
			finally:
				target.finish()
		if tt_settings().bake_autosave:
			op_bake.autosave_image(target.image, warnings)
