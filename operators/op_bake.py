import bpy
import os
import re
import time

import numpy as np

from ..utilities import utilities_ui
from ..utilities import utilities_uv
from ..utilities import utilities_color
from ..utilities import paths
from .. import settings
from ..utilities import utilities_bake as ub
from ..utilities import utilities_cage

from ..settings import tt_settings, prefs


# Notes: https://docs.blender.org/manual/en/dev/render/blender_render/bake.html
modes = {
	# 'displacement':              ub.BakeMode(type='DISPLACEMENT', use_project=True, engine='CYCLES'),
	'normal_tangent_bevel':       ub.BakeMode('bake_bevel_normal', type='NORMAL', color=(0.5, 0.5, 1, 1), params=["bake_bevel_samples", "bake_bevel_size"]),
	'normal_object_bevel':        ub.BakeMode('bake_bevel_normal', type='NORMAL', color=(0.5, 0.5, 1, 1), normal_space='OBJECT', params=["bake_bevel_samples", "bake_bevel_size"]),
	'thickness':                  ub.BakeMode('bake_thickness',    params=["bake_samples", "bake_thickness_distance", "bake_thickness_contrast", "bake_thickness_local"]),
	'bevel_mask':                 ub.BakeMode('bake_bevel_mask',   params=["bake_bevel_samples", "bake_bevel_size"]),
	'wireframe':                  ub.BakeMode('bake_wireframe',    params=["bake_wireframe_size"]),
	'selection':                  ub.BakeMode('bake_vertex_color', setVColor=ub.setup_vertex_color_selection),
	'dust':                       ub.BakeMode('bake_dust',         setVColor=ub.setup_vertex_color_dirty),
	'id_element':                 ub.BakeMode('bake_vertex_color', setVColor=ub.setup_vertex_color_id_element),
	'id_material':                ub.BakeMode('bake_vertex_color', setVColor=ub.setup_vertex_color_id_material),
	'cavity':                     ub.BakeMode('bake_cavity',       setVColor=ub.setup_vertex_color_dirty),
	'position':                   ub.BakeMode('bake_position'),
	'paint_base':                 ub.BakeMode('bake_paint_base'),
	'base_color':                 ub.BakeMode(channel='Base Color'),
	'sss_color':                  ub.BakeMode(channel='Base Color'),
	'specular_tint':              ub.BakeMode(channel='Specular Tint'),
	'specular':                   ub.BakeMode(channel='Specular IOR Level'),
	'sss_strength':               ub.BakeMode(channel='Subsurface Weight'),
	'metallic':                   ub.BakeMode(channel='Metallic'),
	'anisotropic':                ub.BakeMode(channel='Anisotropic'),
	'anisotropic_rotation':       ub.BakeMode(channel='Anisotropic Rotation'),
	'sheen':                      ub.BakeMode(channel='Sheen Weight'),
	'sheen_tint':                 ub.BakeMode(channel='Sheen Tint'),
	'clearcoat':                  ub.BakeMode(channel='Coat Weight'),
	'clearcoat_roughness':        ub.BakeMode(channel='Coat Roughness'),
	'clearcoat_tint':             ub.BakeMode(channel='Coat Tint'),
	'transmission_roughness':     ub.BakeMode(channel='Roughness'),
	'emission_strength':          ub.BakeMode(channel='Emission Strength'),
	'alpha':                      ub.BakeMode(channel='Alpha'),
	'normal_object':              ub.BakeMode(type='NORMAL',       color=(0.5, 0.5, 1, 1), normal_space='OBJECT'),
	'normal_tangent':             ub.BakeMode(type='NORMAL',       color=(0.5, 0.5, 1, 1), use_project=True),
	'curvature':                  ub.BakeMode(type='NORMAL',       color=(0.5, 0.5, 1, 1), use_project=True, params=["bake_curvature_size"], composite=ub.normal_to_curvature),
	'ao':                         ub.BakeMode(type='AO',           params=["bake_samples"], engine='CYCLES'),
	'shadow':                     ub.BakeMode(type='SHADOW',       params=["bake_samples"]),
	'combined':                   ub.BakeMode(type='COMBINED',     params=["bake_samples"]),
	'glossiness':                 ub.BakeMode(type='ROUGHNESS',    invert=True),
	'roughness':                  ub.BakeMode(type='ROUGHNESS'),
	'diffuse':                    ub.BakeMode(type='DIFFUSE'),
	'environment':                ub.BakeMode(type='ENVIRONMENT'),
	'transmission':               ub.BakeMode(type='TRANSMISSION'),
	'uv':                         ub.BakeMode(type='UV'),
	'color_attribute':            ub.BakeMode(type='EMIT'),
	'emission':                   ub.BakeMode(type='EMIT'),
}

# Modes that can be baked without any material
material_free_modes = {'ao', 'normal_tangent', 'normal_object', 'curvature', 'environment', 'uv', 'shadow'}

# Types of bake whose alpha is the one of the material. In the other ones, it tells which pixels or corners were baked.
material_alpha_types = {'COMBINED', 'DIFFUSE', 'TRANSMISSION'}

# Columns in the lists of modes
mode_groups = {
	"Surface": (
		'normal_tangent', 'normal_object', 'normal_tangent_bevel', 'normal_object_bevel', 'curvature', 'bevel_mask', 'ao', 'thickness',
		'cavity', 'dust', 'paint_base', 'position', 'wireframe', 'id_element', 'id_material', 'selection', 'uv', 'color_attribute'),
	"Material": (
		'base_color', 'metallic', 'specular', 'specular_tint', 'anisotropic', 'anisotropic_rotation', 'sheen', 'sheen_tint', 'clearcoat',
		'clearcoat_roughness', 'clearcoat_tint', 'sss_color', 'sss_strength', 'transmission_roughness', 'emission_strength', 'alpha'),
	"Render": ('combined', 'diffuse', 'roughness', 'glossiness', 'emission', 'transmission', 'environment', 'shadow'),
}
mode_names = {
	'normal_tangent': "Tangent Normal", 'normal_object': "Object Normal", 'normal_tangent_bevel': "Tangent Bevel",
	'normal_object_bevel': "Object Bevel", 'ao': "AO", 'id_element': "Element ID", 'id_material': "Material ID",
	'selection': "Face Selection", 'uv': "UV", 'anisotropic_rotation': "Anisotropic Rot", 'clearcoat_roughness': "Clearcoat Rough",
	'sss_color': "SSS Color", 'sss_strength': "SSS Strength", 'transmission_roughness': "Transm Rough", 'emission_strength': "Emission Power",
}

# Modes whose three channels are different values, so that their brightness can't be used as a mask
color_only_modes = {
	'normal_tangent', 'normal_object', 'normal_tangent_bevel', 'normal_object_bevel', 'position', 'id_element', 'id_material', 'uv'}

# Takes the place of the bake mode in the name of an image that several modes share
packed_suffix = 'packed'


class op(bpy.types.Operator):
	bl_idname = "uv.textools_bake"
	bl_label = "Bake"
	bl_description = "Bake selected objects using the active TexTools bake mode"

	@classmethod
	def poll(cls, context):
		settings.bake_error = ""
		bake_mode = utilities_ui.get_bake_mode()
		if len(settings.sets) == 0 or bake_mode not in modes:
			return False
		try:
			settings.bake_error = get_passes_error(bake_mode)
		except ReferenceError:  # Some objects have been removed since the sets were defined
			if not ub.validate_sets():
				return False
			settings.bake_error = get_passes_error(bake_mode)
		return settings.bake_error == ""


	def execute(self, context):
		startTime = time.perf_counter()

		bake_mode = utilities_ui.get_bake_mode()
		if bake_mode not in modes:
			self.report({'ERROR_INVALID_INPUT'}, "Unknown mode '{}' only available: '{}'".format(bake_mode, ", ".join(modes.keys() )) )
			return {'CANCELLED'}

		sets = ub.validate_sets()
		issue = next((bset.get_issue() for bset in sets if bset.has_issues), "") if sets else "No objects to bake"
		if issue:
			self.report({'ERROR_INVALID_INPUT'}, issue)
			return {'CANCELLED'}

		# Store Selection
		active_object = bpy.context.view_layer.objects.active
		selected_objects = [obj for obj in bpy.context.selected_objects]
		pre_selection_mode = active_object.mode if active_object else 'OBJECT'
		bake_settings = ub.store_bake_settings()

		warnings = []
		passes = get_passes(bake_mode)
		place = ""
		try:
			# Disable edit mode
			if pre_selection_mode != 'OBJECT':
				bpy.ops.object.mode_set(mode='OBJECT')

			if prefs().bake_device != 'DEFAULT':
				bpy.context.scene.cycles.device = prefs().bake_device
			# Disable denoising until it is properly implemented for baking
			bpy.context.scene.cycles.use_denoising = False

			warnings.extend(text for _, _, text in utilities_cage.get_warnings(sets))
			results = {}
			for i, (channel, pass_mode) in enumerate(passes):
				if len(passes) > 1:
					place = f" in {channel}"
				bpy.context.scene.render.engine = modes[pass_mode].engine  # Switch render engine
				bake(
					sets=sets,
					bake_mode=pass_mode,
					channel=channel,
					size=tuple(tt_settings().size),
					is_single=tt_settings().bake_force == "Single",
					sampling_scale=int(tt_settings().bake_sampling),
					warnings=warnings,
					results=results,
					is_last=i == len(passes) - 1
				)

		except RuntimeError as error:  # Reported by the Blender operators
			self.report({'ERROR'}, f"Baking failed{place}: {str(error).strip()}")
			return {'CANCELLED'}

		finally:
			ub.restore_bake_settings(bake_settings)
			if bpy.context.object and bpy.context.object.mode != 'OBJECT':
				bpy.ops.object.mode_set(mode='OBJECT')
			bpy.ops.object.select_all(action='DESELECT')
			for obj in selected_objects:
				obj.select_set(True)
			bpy.context.view_layer.objects.active = active_object
			if pre_selection_mode != 'OBJECT':
				bpy.ops.object.mode_set(mode=pre_selection_mode)

		if ub.is_color_target() and bpy.ops.ed.undo_push.poll():
			bpy.ops.ed.undo_push(message="Bake")

		elapsed = round(time.perf_counter()-startTime, 2)
		self.report({'WARNING' if warnings else 'INFO'}, ". ".join((*dict.fromkeys(warnings), f"Baking finished in {elapsed}s")))
		return {'FINISHED'}



def get_mode(bake_mode):
	if bake_mode == 'transmission' and prefs().bool_clean_transmission:
		return ub.BakeMode(channel='Transmission Weight')
	if bake_mode in {'roughness', 'glossiness'} and prefs().bool_clean_roughness:
		return ub.BakeMode(channel='Roughness', invert=modes[bake_mode].invert)
	if bake_mode == 'curvature' and ub.is_color_target():
		# There are no pixels to compare. The shape of the low poly counts too, so it can be baked without a high poly.
		return ub.BakeMode(
			type='NORMAL', color=modes[bake_mode].color, normal_space='OBJECT', composite_colors=ub.normals_to_vertex_curvature)
	return modes[bake_mode]


def get_channels():
	"""Channels that can have a bake mode of their own. A mode for RGB takes the place of the ones for R, G, and B."""
	return ('RGB', 'A') if tt_settings().bake_mode_rgb != 'NONE' else ('RGB', 'R', 'G', 'B', 'A')


def get_passes(bake_mode):
	"""Channel and mode of each bake that has to be done. Without a channel, the image isn't shared by several modes."""
	if not tt_settings().bake_pack and not ub.is_color_target():
		return [(None, bake_mode)]
	if tt_settings().bake_channel != 'ALL':
		return [(tt_settings().bake_channel, bake_mode)]
	passes = [(channel, getattr(tt_settings(), f"bake_mode_{channel.lower()}")) for channel in get_channels()]
	return [(channel, mode) for channel, mode in passes if mode != 'NONE']


def get_mode_name(bake_mode):
	return mode_names.get(bake_mode, bake_mode.replace('_', ' ').title())


def get_stem(name):
	"""Name of an image without the extension of its file, or a number"""
	return re.sub(r'(\.([A-Za-z0-9]+|<UDIM>))+$', '', name)


def split_image_name(name):
	"""Name of the set and bake mode, or suffix, of a baked image"""
	stem = get_stem(name)
	mode = max((mode for mode in (*modes, packed_suffix) if stem.endswith(f"_{mode}")), key=len, default=None)
	return (stem[:-len(mode)-1], mode) if mode else (name, None)


def get_image_names(sets, bake_mode):
	"""Names of the images to bake into, one for each set, or a single one"""
	suffix = packed_suffix if tt_settings().bake_pack else bake_mode
	names = [f"{bset.name}_{suffix}" for bset in sets]
	if tt_settings().bake_force != 'Single' or not names:
		return names

	# Without clearing, other objects can be added to the images of the set that is shown in the UV Editor
	image = None if bpy.context.scene.render.bake.use_clear else ub.get_editor_image()
	if image:
		set_name, image_suffix = split_image_name(image.name)
		if image_suffix == suffix:
			return [image.name]
		if image_suffix:
			name = f"{set_name}_{suffix}"
			others = (other.name for other in bpy.data.images if other.name.startswith(name))
			return [next((other for other in others if split_image_name(other) == (set_name, suffix)), name)]
	return names[:1]


def get_passes_error(bake_mode):
	"""Requirements of the first bake that can't be done"""
	passes = get_passes(bake_mode)
	for channel, mode in passes:
		error = get_bake_error(mode)
		if error:
			return f"{channel}: {error}" if len(passes) > 1 else error
	return "" if passes else "Choose a mode for a channel"


def get_bake_error(bake_mode):
	"""Requirements of the bake mode that are not met by the bake sets"""
	if not hasattr(bpy.context.scene, 'cycles'):
		return "Cycles add-on needed"

	if bake_mode in material_free_modes:
		return ""

	if bake_mode == 'combined':
		bake_settings = bpy.context.scene.render.bake
		if not any((bake_settings.use_pass_direct, bake_settings.use_pass_indirect, bake_settings.use_pass_emit)):
			return "Lighting or Emit pass needed"
		return ""

	if bake_mode == 'color_attribute':
		for bset in settings.sets:
			for obj in bset.get_sources():
				colors = obj.data.color_attributes
				if colors.default_color_name not in colors:
					return "Color attributes needed"
		return ""

	mode = get_mode(bake_mode)
	if not mode.material:
		for bset in settings.sets:
			for obj in bset.get_sources():
				materials = [slot.material for slot in obj.material_slots if slot.material]
				if not materials:
					return "Materials needed"
				if mode.channel and not all(ub.get_bsdfs(material.node_tree) for material in materials):
					return "BSDF nodes needed"
	return ""


class BakeImage:
	"""Target of a bake, together with the previous image with the same name"""

	def __init__(self, image, name, size, previous=None, copy=None, keep_file=False):
		self.image = image
		self.name = name
		self.size = size
		self.channel = None         # RGB or a single one, if the image is shared by several bake modes
		self.color_space = None     # It can be different from the one needed for baking
		self.previous_pixels = None # Only if some of them have to stay the same
		self.is_kept = False        # Whether that includes the pixels that aren't baked now, in the same channels
		self.background = None
		self.previous = previous
		self.copy = copy
		self.keep_file = keep_file
		self.is_finished = False


	def merge(self, mode, is_last, pixels=None):
		"""Add the finished bake, or other pixels, to the pixels and the channels of the previous image that have to stay the same"""
		if pixels is None:
			pixels = ub.get_pixels(self.image)
		# A pixel comes from up to 4 x 4 samples. Blender isn't exact when it reduces them, so round to a number of samples.
		values, alpha = pixels[..., :3], np.round(pixels[..., 3] * 16) / 16
		background = np.array(self.background[:3], dtype=np.float32)
		channels = slice(0, 3)
		if self.channel in {'R', 'G', 'B', 'A'}:
			index = 'RGBA'.index(self.channel)
			channels = slice(index, index + 1)
			values = utilities_color.get_brightness(values)[..., np.newaxis]
			background = utilities_color.get_brightness(background)

		result = self.previous_pixels
		if result is None:
			result = np.zeros_like(pixels)
			result[..., 3] = 1
		if self.is_kept:
			ub.merge_values(values, alpha, result[..., channels], None if mode.composite else background)
		result[..., channels] = values
		if not self.channel:
			result[..., 3] = alpha + (1 - alpha) * result[..., 3]

		if not is_last:
			# The bakes for the other channels continue with them
			self.previous_pixels = result
			return
		if self.color_space and self.color_space != self.image.colorspace_settings.name:
			# This resets the pixels and the size of the image
			self.image.colorspace_settings.name = self.color_space
			self.image.scale(*self.size)
		ub.set_pixels(self.image, result)


	def finish(self):
		if self.copy:
			# Avoid Circular Dependency method A: the previous image was reused, while its users were reading a copy
			bpy.data.images.remove(self.copy)
			if not self.is_finished:
				self.image.reload()
		elif self.previous and self.keep_file and self.is_finished and self.image.source != 'TILED':
			# Avoid Circular Dependency method C: the previous image receives the result, which preserves its external linking
			pixels = np.empty(len(self.image.pixels), dtype=np.float32)
			self.image.pixels.foreach_get(pixels)
			self.previous.alpha_mode = self.image.alpha_mode
			self.previous.colorspace_settings.name = self.image.colorspace_settings.name
			self.previous.scale(*self.image.size)
			self.previous.pixels.foreach_set(pixels)
			self.previous.update()
			self.image.user_remap(self.previous)
			bpy.data.images.remove(self.image)
			self.image = self.previous
		elif self.previous:
			# Avoid Circular Dependency method B: the previous image has to be substituted for the new one
			unused, image = (self.previous, self.image) if self.is_finished else (self.image, self.previous)
			if self.keep_file and self.is_finished:
				image.file_format = unused.file_format
				image.filepath_raw = unused.filepath_raw
			unused.user_remap(image)
			bpy.data.images.remove(unused)
			# Always set the proper name to the newly baked image
			image.name = self.name
			self.image = image
		elif not self.is_finished:
			bpy.data.images.remove(self.image)


class BakeColors:
	"""Color attribute as the target of a bake. Blender bakes into a temporary one, whose colors are added at the end."""

	def __init__(self, obj, name):
		self.obj = obj
		self.mesh = obj.data
		self.baked = None
		self.channel = None
		attributes = self.mesh.color_attributes
		self.domain = attributes[name].domain if name in attributes else 'CORNER'
		attributes.new(utilities_color.bake_color_layer_name, 'FLOAT_COLOR', self.domain)
		attributes.active_color_name = utilities_color.bake_color_layer_name


	def collect(self, mode):
		"""Where a bake finds nothing, it leaves a transparent black, which must not replace the colors of the previous bake"""
		colors = utilities_color.get_colors(self.mesh.color_attributes[utilities_color.bake_color_layer_name])
		alpha = colors[:, 3:].copy()
		if mode.type not in material_alpha_types:
			# The color of a vertex is the average of its corners, and some of them may have found nothing
			np.divide(colors, alpha, out=colors, where=alpha > 0)
		self.baked = colors if self.baked is None else np.where(alpha > 0, colors, self.baked)


	def finish(self, mode, channel):
		"""Remove the temporary attribute, and keep the values for the chosen channel"""
		attributes = self.mesh.color_attributes
		attributes.remove(attributes[utilities_color.bake_color_layer_name])

		baked = self.baked[:, :3]
		if mode.invert:
			baked = 1 - baked
		if mode.composite_colors:
			if self.domain == 'POINT':
				vertices = np.arange(len(baked))
			else:
				vertices = np.empty(len(baked), dtype=np.int32)
				self.mesh.loops.foreach_get('vertex_index', vertices)
			baked = mode.composite_colors(self.obj, self.baked, vertices)
		else:
			baked[self.baked[:, 3] == 0] = get_background(mode)[:3]
		self.channel = channel
		self.baked = baked if channel == 'RGB' else utilities_color.get_brightness(baked)


	def write(self, name):
		"""Add the values to a color attribute, which is created if it doesn't exist. Returns its name."""
		attributes = self.mesh.color_attributes
		if name in attributes:
			colors = utilities_color.get_colors(attributes[name])
		else:
			data_type = 'FLOAT_COLOR' if prefs().bake_32bit_float == '32' else 'BYTE_COLOR'
			name = attributes.new(name, data_type, 'CORNER').name
			colors = np.zeros((len(self.baked), 4), dtype=np.float32)
			colors[:, 3] = 1
		if self.channel == 'RGB':
			colors[:, :3] = self.baked
		else:
			colors[:, 'RGBA'.index(self.channel)] = self.baked
		attributes[name].data.foreach_set('color', colors.ravel())
		self.mesh.update()
		return name


def bake(sets, bake_mode, channel, size, is_single, sampling_scale, warnings, results, is_last):
	"""Bake a mode, into a channel if there is one. The results aren't used until the last one of several bakes has finished:
	they have a target for each image name, or a list of them for each mesh with colors."""
	print(f"Bake '{bake_mode}'" + (f" into {channel}" if channel else ""))

	mode = get_mode(bake_mode)
	to_colors = ub.is_color_target()
	names = get_image_names(sets, bake_mode)
	materials = ub.TempMaterials()
	tuned_materials = set()
	previous_colors = {}    # Active color attributes of each mesh
	hide_render = {}
	images = []

	for bset in sets:
		for obj in bset.get_objects():
			hide_render[obj] = obj.hide_render
			if obj not in bset.objects_cage:
				materials.store(obj)
		if to_colors:
			for obj in bset.objects_low:
				colors = obj.data.color_attributes
				previous_colors[obj.data] = colors.active_color_name, colors.default_color_name

	# UDIM Tiles used by the original materials of each set
	tiles = [utilities_uv.get_UDIM_tiles(bset.get_sources()) for bset in sets]
	if is_single:
		tiles = [set().union(*tiles)] * len(sets)
	if mode.composite and any(tiles):
		warnings.append("This mode doesn't support UDIM Tiles, only the first one is baked")
		tiles = [set()] * len(sets)

	# Only the pixels of the first tile can be accessed from Python, and tiled images can't be copied
	for name, image_tiles in zip(names, () if to_colors else tiles):
		previous_image = bpy.data.images.get(name)
		if image_tiles or previous_image and previous_image.source == 'TILED':
			if channel:
				raise RuntimeError("UDIM Tiles can't share an image, turn off Pack Channels")
			if previous_image and not bpy.context.scene.render.bake.use_clear:
				raise RuntimeError(f"UDIM Tiles can't be kept, turn on Clear Image to replace '{name}'")

	# If baking Material ID, make sure the color for each material is consistent between bakes
	if bake_mode == 'id_material':
		ub.register_materials()

	# If baking Element ID, make sure the color for each element is consistent between bakes
	if bake_mode == 'id_element':
		ub.elementsCount = 0

	def setup_object(obj):
		"""Make the object display what has to be baked"""
		if mode.setVColor:
			colors = obj.data.color_attributes
			previous_colors.setdefault(obj.data, (colors.active_color_name, colors.default_color_name))
			if bake_mode == 'id_material':
				mode.setVColor(obj, materials.previous[obj])
			else:
				mode.setVColor(obj)

		if not materials.loaded:
			if mode.channel:
				materials.fill_slots(obj)
			for slot in obj.material_slots:
				if slot.material and slot.material not in tuned_materials:
					tuned_materials.add(slot.material)
					tune_material(bake_mode, slot.material)

	try:
		# Hide all cage objects in render, and show the ones to be baked
		for bset in sets:
			for obj in bset.get_objects():
				obj.hide_render = obj in bset.objects_cage

		# Get custom materials
		if mode.material:
			setup_material_loaded(bake_mode, materials.load(mode.material, get_material_path(bake_mode)))
		elif bake_mode == 'uv':
			# The UVs are only available for baking when the material makes use of them
			materials.load_attribute('ShaderNodeUVMap')
		elif bake_mode == 'color_attribute':
			# Without a name, the node reads the default color attribute of each mesh
			materials.load_attribute('ShaderNodeVertexColor')

		# Substitute original materials for temporary ones
		for bset in sets:
			sources = bset.get_sources()
			for obj in dict.fromkeys(sources + bset.objects_low):
				if materials.loaded and obj in sources:
					materials.use_loaded(obj)
				else:
					materials.use_copies(obj)

		for s, bset in enumerate(sets):
			# Setup the image to bake on. In Single mode, bake every set into the same texture
			if not to_colors and (s == 0 or not is_single):
				target = setup_image(warnings, mode, names[s], size, sampling_scale, tiles[s], channel, results.get(names[s]))
				images.append(target)
				if target.previous and materials.replace_image(target.previous, target.copy):
					warnings.append("Possible Circular Dependency: a previously baked image may have affected the new bake")

			# Assign Materials to Objects / tune the existing materials
			for obj in bset.get_sources():
				setup_object(obj)

			# Low poly requires any material to bake into image
			if not to_colors:
				for obj in bset.objects_low:
					materials.fill_slots(obj)
					materials.set_bake_image(obj, target.image)

			print("Bake", bset.name)

			# Bake each low poly object in this set
			for i, obj_low in enumerate(bset.objects_low):
				obj_cage = bset.objects_cage[i] if bset.objects_cage else None
				if to_colors:
					# The active attribute may be a temporary one now
					mesh = obj_low.data
					target = BakeColors(obj_low, ub.get_color_target(mesh, previous_colors[mesh][0]))

				select_objects(obj_low, bset.objects_high)
				cycles_bake(bake_mode, tt_settings().padding, sampling_scale, len(bset.objects_high) > 0, obj_cage)
				if to_colors:
					target.collect(mode)

				# Bake Floaters separate bake
				if bset.objects_float:
					select_objects(obj_low, bset.objects_float)
					cycles_bake(bake_mode, 0, sampling_scale, True, obj_cage)
					if to_colors:
						target.collect(mode)

				if to_colors:
					target.finish(mode, channel)
					results.setdefault(mesh, []).append(target)

			if to_colors:
				continue

			# Operations to be made only after the bake is -or the bakes are- finished
			if not is_single or s == len(sets)-1:
				if target.is_kept and mode.type in material_alpha_types:
					ub.fill_alpha(target.image)
				if mode.invert:
					ub.invert_image(target.image)
				if sampling_scale > 1:
					for i in range(max(1, len(target.image.tiles))):
						target.image.scale(*target.size, tile_index=i)
				if mode.composite:
					mode.composite(target.image)
				if target.is_kept or channel:
					target.merge(mode, is_last)
				target.is_finished = is_last
				results[target.name] = target

		if to_colors and is_last:
			for mesh, targets in results.items():
				for target in targets:
					active_name, default_name = previous_colors[mesh]
					name = target.write(ub.get_color_target(mesh, active_name))
					previous_colors[mesh] = name, default_name if default_name in mesh.color_attributes else name

	finally:
		# Restore the objects whether or not there is a problem during the baking
		for obj, state in hide_render.items():
			obj.hide_render = state
		for mesh, (active_name, default_name) in previous_colors.items():
			utilities_color.remove_color_layer(mesh, utilities_color.temp_color_layer_name)
			utilities_color.remove_color_layer(mesh, utilities_color.bake_color_layer_name)
			mesh.color_attributes.active_color_name = active_name
			mesh.color_attributes.default_color_name = default_name
		materials.restore()
		for target in images:
			target.finish()
		if tt_settings().bake_autosave:
			for target in images:
				if target.is_finished:
					autosave_image(target.image, warnings)


def autosave_image(image, warnings):
	"""Update the file of the image, or create one in the chosen folder if it has none"""
	try:
		if image.filepath:
			ub.check_format(image, image.file_format)
			ub.write_image(image)
			return
		folder = tt_settings().bake_autosave_path or "//"
		if folder.startswith("//") and not bpy.data.filepath:
			warnings.append("Images not saved: save the Blender file first, or choose a folder that isn't relative to it")
			return
		if not folder.endswith(("/", "\\")):
			folder += "/"
		ub.save_image(image, folder + ub.get_file_name(image))
	except RuntimeError as error:
		# The last line has the names of the image and the file
		warnings.append(str(error).strip().splitlines()[-1].removeprefix("Error: "))


def select_objects(active, objects):
	bpy.ops.object.select_all(action='DESELECT')
	for obj in (active, *objects):
		obj.select_set(True)
	bpy.context.view_layer.objects.active = active


def get_background(mode):
	if prefs().bool_bake_back_color == 'CUSTOM' and not mode.composite:
		return tuple(tt_settings().bake_back_color)
	return mode.color


def setup_image(warnings, mode, name, size, sampling_scale, tiles, channel=None, earlier=None, color_space=None, is_float=None):
	"""earlier: target of the previous bake, if there are several ones for the channels of the same image
	color_space, is_float: format of the image, if it isn't the one in the settings"""
	color = background = get_background(mode)
	if mode.invert:
		# The background is going to be inverted too with the finished image
		color = (*(1 - channel for channel in color[:3]), color[3])
	is_float_32 = prefs().bake_32bit_float == '32' if is_float is None else is_float
	wanted = color_space or tt_settings().bake_color_space

	alternatives = {
		'Non-Color': 'Utility - Linear - sRGB', 'sRGB': 'Utility - sRGB - Texture',
		'Utility - Linear - sRGB': 'Non-Color', 'Utility - sRGB - Texture': 'sRGB'
	}
	data_spaces = 'Non-Color', alternatives['Non-Color']

	is_data = channel in {'R', 'G', 'B', 'A'}   # A single channel stores the values as they are
	previous_image = bpy.data.images.get(name)
	is_file = bool(
		previous_image and previous_image.source == ('TILED' if tiles else 'FILE') and
		os.path.isfile(previous_image.filepath_from_user()))
	if is_file and previous_image.file_format == 'OPEN_EXR':
		# These files have no 8 bit version. If Blender saved one from an 8 bit image, the values in it are different.
		is_file = previous_image.is_float
		is_float_32 = is_float_32 or is_file
	if previous_image and previous_image.source == 'FILE' and (channel or not bpy.context.scene.render.bake.use_clear):
		is_internal = previous_image.packed_file is not None
		if previous_image.is_float and not earlier and ub.is_saved(previous_image):
			ub.load_values(previous_image)
		is_file = is_file or is_internal
	has_pixels = bool(previous_image and 0 not in previous_image.size)
	is_kept = has_pixels and not bpy.context.scene.render.bake.use_clear
	# Bakes for all the channels don't need the previous ones, so the image can have another size and depth
	is_shared = has_pixels and bool(channel) and tt_settings().bake_channel != 'ALL'
	previous_space = None
	if is_kept:
		# The image is baked apart, and the alpha tells which pixels have to replace those of the previous one
		color = (*color[:3], 0)
	if is_kept or is_shared:
		previous_size = tuple(previous_image.size)
		if is_kept or is_data:
			previous_space = previous_image.colorspace_settings.name
		if is_data:
			# The color space has no effect on the alpha
			expected_spaces = data_spaces if channel != 'A' else {previous_space}
		else:
			expected_spaces = {wanted, None}
		if (previous_size, previous_image.is_float) != (size, is_float_32) or previous_space not in expected_spaces:
			warnings.append("'{}' {}, so it keeps its format: {} x {}, {} bit{}".format(
				name, "has other channels" if is_shared else "isn't cleared", *previous_size,
				32 if previous_image.is_float else 8, f", {previous_space}" if previous_space else ""))
		size, is_float_32 = previous_size, previous_image.is_float
	if earlier:
		previous_space = earlier.color_space
	width, height = (sampling_scale * length for length in size)

	keep_file = is_file and previous_image.is_float == is_float_32
	# The result is going to take the place of the linear values of the file
	is_linear = keep_file and is_float_32 and (is_kept or bool(channel))

	def choose_color_space(image, names):
		for name in names:
			try:
				image.colorspace_settings.name = name
			except TypeError:
				continue
			return name

	def set_color_space(image):
		"""Returns the color space of the finished image, which can be different from the one needed for baking"""
		# This resets the pixels and the size of the image, so it has to be done before setting them
		if channel:
			image.alpha_mode = 'CHANNEL_PACKED'
		else:
			image.alpha_mode = previous_image.alpha_mode if is_kept else 'NONE'
		if previous_space or is_data:
			color_space = choose_color_space(image, (previous_space,) if previous_space else data_spaces)
		else:
			color_space = choose_color_space(image, (wanted, alternatives.get(wanted, wanted)))
			if color_space and color_space != wanted:
				warnings.append(f"Color Space '{wanted}' is not available, using '{color_space}'")
				tt_settings().bake_color_space = color_space
		if not color_space:
			warnings.append("No one of the known Color Space types is available")
		if is_data or is_linear:
			choose_color_space(image, data_spaces)
		return color_space

	def set_image_as_background(image):
		for area in bpy.context.screen.areas:
			if area.ui_type == 'UV':
				area.spaces[0].image = image

	def apply_color(image):
		# Set background color to a small version of the image for performance
		if tuple(image.size) != (2, 2):
			image.scale(2, 2)
		image.pixels = color[:image.channels] * 4
		image.scale(width, height)

	def image_create():
		if tiles:
			# Create a full size new tiled image
			image = bpy.data.images.new(name, width=width, height=height, alpha=True, float_buffer=is_float_32, tiled=True)
			color_space = set_color_space(image)
			image.tiles[0].generated_color = color
			for tile in sorted(tiles - {image.tiles[0].number}):
				with bpy.context.temp_override(edit_image=image):
					bpy.ops.image.tile_add(number=tile, count=1, width=width, height=height, float=is_float_32, color=color)
			image.tiles.active_index = 0
		else:
			# Create a small new image
			image = bpy.data.images.new(name, width=2, height=2, alpha=True, float_buffer=is_float_32)
			color_space = set_color_space(image)
			apply_color(image)
		return image, color_space


	# Blender 5.0 and 5.1 load the file again when they start to bake, which would discard the changes made here
	if keep_file and not tiles and not is_kept and not channel and bpy.app.version >= (5, 2):
		# Preserve the external linking of the existing image
		image = previous_image
		target = BakeImage(image, name, size, previous_image, previous_image.copy())
		set_color_space(image)
		apply_color(image)
	else:
		image, color_space = image_create()
		target = BakeImage(image, name, size, previous_image, keep_file=keep_file)
		target.channel = channel
		target.color_space = color_space
		target.is_kept = is_kept
		target.background = background
		if earlier:
			target.previous_pixels = earlier.previous_pixels
		elif is_kept or is_shared:
			with ub.exact_values(previous_image):
				target.previous_pixels = ub.get_pixels(previous_image)

	set_image_as_background(image)
	return target


def tune_material(bake_mode, material):
	mode = get_mode(bake_mode)
	ignore_alpha = prefs().bool_alpha_ignore

	for tree, bsdf in ub.get_bsdfs(material.node_tree):
		if mode.channel:
			ub.bake_channel(tree, bsdf, mode.channel, use_alpha=not ignore_alpha and bsdf.inputs[mode.channel].type == 'RGBA')
			continue

		if ignore_alpha and bake_mode not in {'ao', 'diffuse'}:
			ub.ignore_channel(tree, bsdf, 'Alpha')
		if prefs().bool_emission_ignore and bake_mode == 'emission':
			# By default the BSDF has a white color with no strength, which doesn't mean that it has to be baked
			strength = bsdf.inputs['Emission Strength']
			if strength.is_linked or strength.default_value > 0:
				ub.ignore_channel(tree, bsdf, 'Emission Strength')


def setup_material_loaded(mode, material):
	nodes = material.node_tree.nodes
	if mode in ('normal_tangent_bevel', 'normal_object_bevel', 'bevel_mask') and 'Bevel' in nodes:
		nodes["Bevel"].inputs[0].default_value = tt_settings().bake_bevel_size
		nodes["Bevel"].samples = tt_settings().bake_bevel_samples
	elif mode == 'wireframe' and 'Value' in nodes:
		nodes["Value"].outputs[0].default_value = tt_settings().bake_wireframe_size
	elif mode == 'thickness':
		if 'ao' in nodes:
			nodes["ao"].samples = tt_settings().bake_samples
			nodes["ao"].only_local = tt_settings().bake_thickness_local
		if "Distance" in nodes:
			nodes["Distance"].outputs[0].default_value = tt_settings().bake_thickness_distance
		if "Contrast" in nodes:
			nodes["Contrast"].outputs[0].default_value = tt_settings().bake_thickness_contrast


def get_material_path(mode):
	if "bevel" in mode or "thickness" in mode:
		return paths.resource_path("materials_2.80.blend")
	return paths.resource_path("materials.blend")


def cycles_bake(bake_mode, padding, sampling_scale, is_multi, obj_cage):
	mode = get_mode(bake_mode)
	bake_settings = bpy.context.scene.render.bake

	if mode.normal_space == 'OBJECT':
		# See: https://twitter.com/Linko_3D/status/963066705584054272
		bake_settings.normal_r = 'POS_X'
		bake_settings.normal_g = 'POS_Z'
		bake_settings.normal_b = 'NEG_Y'

	elif mode.normal_space == 'TANGENT':
		bake_settings.normal_r = 'POS_X'
		bake_settings.normal_b = 'POS_Z'
		# Adjust Y swizzle from Addon preferences, except for the maps that are only going to be used internally
		bake_settings.normal_g = 'NEG_Y' if (prefs().swizzle_y_coordinate == 'Y-' and not mode.composite) else 'POS_Y'

	# Set samples
	bpy.context.scene.cycles.samples = tt_settings().bake_samples

	# Speed up samples for simple render modes
	if mode.type in {'EMIT', 'DIFFUSE', 'ROUGHNESS', 'TRANSMISSION', 'ENVIRONMENT', 'UV'} and bake_mode != 'thickness':
		bpy.context.scene.cycles.samples = 1

	# Pixel Padding
	bake_settings.margin = padding * sampling_scale

	# Disable Direct and Indirect for all 'DIFFUSE' bake types
	if mode.type == 'DIFFUSE':
		bake_settings.use_pass_direct = False
		bake_settings.use_pass_indirect = False
		bake_settings.use_pass_color = True

	kwargs = {
		'type': mode.type,
		'use_clear': False,
		'use_selected_to_active': is_multi,
		# Without a cage object, Blender can make a cage from the low poly
		'use_cage': bool(obj_cage) or bake_settings.use_cage,
		'cage_extrusion': tt_settings().bake_cage_extrusion,
		'max_ray_distance': tt_settings().bake_ray_distance,
		'normal_space': mode.normal_space
	}
	if obj_cage:
		kwargs['cage_object'] = obj_cage.name

	bpy.ops.object.bake(**kwargs)
