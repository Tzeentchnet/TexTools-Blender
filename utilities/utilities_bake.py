import bpy
import bmesh
import os
import numpy as np
from mathutils import Vector
from math import floor, pi
from contextlib import contextmanager

from . import utilities_color
from . import utilities_ui
from .. import settings
from ..settings import tt_settings, prefs


keywords_low = ['lowpoly', 'low', 'lowp', 'lp', 'lo']
keywords_high = ['highpoly', 'high', 'highp', 'hp', 'hi']
keywords_cage = ['cage']
keywords_float = ['floater', 'float']

split_chars = [' ', '_', '.', '-']

file_formats = {
	'.png': 'PNG',
	'.tga': 'TARGA',
	'.jpg': 'JPEG',
	'.jpeg': 'JPEG',
	'.tif': 'TIFF',
	'.tiff': 'TIFF',
	'.exr': 'OPEN_EXR'
}

# Index for the ID color of each material by session_uid, so the colors are consistent between bakes
material_ids = {}
elementsCount = 0

# Tone curve for the curvature, at regular intervals between 0 and 1
curvature_curve = (0.0, 0.0014, 0.0042, 0.0099, 0.0209, 0.0399, 0.0693, 0.1121, 0.1897, 0.3301, 0.4679, 0.5472, 0.6141, 0.6752, 0.7308, 0.7817, 0.8289, 0.8735, 0.9164, 0.9584, 1)

class BakeMode:
	def __init__(
		self,
		material="",
		type='EMIT',
		normal_space='TANGENT',
		setVColor=None,
		color=(0, 0, 0, 1),
		engine='CYCLES',
		params=[],
		composite=None,
		composite_colors=None,
		use_project=False,
		invert=False,
		channel=None
	):
		self.material = material        # Material name from external blend file
		self.type = type
		self.normal_space = normal_space
		self.setVColor = setVColor      # Set Vertex color method
		self.color = color              # Background color
		self.engine = engine            # render engine, by default CYCLES
		self.params = params            # UI Parameters from scene settings
		self.composite = composite      # function(image) to process the end result
		self.composite_colors = composite_colors    # function(obj, colors, vertices), if the target is a color attribute
		self.use_project = use_project  # Bake projected?
		self.invert = invert
		self.channel = channel          # Name of the Principled BSDF input to bake


def is_color_target():
	"""Blender has its own setting to bake into the active color attribute, and not into an image"""
	return bpy.context.scene.render.bake.target == 'VERTEX_COLORS'


def get_color_target(mesh, active_name):
	"""Name of the active color attribute, or of the one that a bake has to create"""
	return active_name if active_name in mesh.color_attributes else utilities_color.new_color_layer_name


def get_bsdfs(tree):
	"""Principled BSDF nodes, each one with the node tree it belongs to, including those inside of node groups"""
	bsdfs = []
	if tree:
		for node in tree.nodes:
			if node.bl_idname == 'ShaderNodeBsdfPrincipled':
				bsdfs.append((tree, node))
			elif node.bl_idname == 'ShaderNodeGroup':
				bsdfs.extend(get_bsdfs(node.node_tree))
	return bsdfs


def bake_channel(tree, bsdf, channel, use_alpha=False):
	"""Substitute a BSDF for the emission of the values of one of its inputs, so the other ones can't affect the bake"""
	def copy_input(source, target):
		link = source.links[0] if source.is_linked else None
		if link and not link.is_muted:
			tree.links.new(link.from_socket, target)
		elif target.type == 'RGBA' and source.type != 'RGBA':
			target.default_value = (*[source.default_value]*3, 1)
		else:
			target.default_value = source.default_value

	emission = tree.nodes.new('ShaderNodeEmission')
	copy_input(bsdf.inputs[channel], emission.inputs['Color'])
	if use_alpha:
		copy_input(bsdf.inputs['Alpha'], emission.inputs['Strength'])
	for socket in [link.to_socket for link in bsdf.outputs[0].links]:
		tree.links.new(emission.outputs[0], socket)


def ignore_channel(tree, bsdf, channel):
	"""The channels whose effect can be ignored have to be equal to 1"""
	for link in list(bsdf.inputs[channel].links):
		tree.links.remove(link)
	bsdf.inputs[channel].default_value = 1


class TempMaterials:
	"""Materials for the objects to be baked, so the original ones are never modified"""

	def __init__(self):
		self.previous = {}      # Object: original materials
		self.copies = {}        # Original material: temporary copy
		self.temp_groups = []   # Node groups are shared by the copies of a material, so they have to be copied too
		self.spare = None
		self.loaded = None


	def store(self, obj):
		if obj not in self.previous:
			self.previous[obj] = [slot.material for slot in obj.material_slots]


	def load(self, name, filepath):
		"""Material from an external blend file"""
		with bpy.data.libraries.load(filepath, link=False) as (_, data_to):
			data_to.materials = [name]
		self.loaded = data_to.materials[0]
		return self.loaded


	def load_attribute(self, node_type):
		"""Material that shows an attribute of the mesh"""
		self.loaded = bpy.data.materials.new("TT_bake_attribute")
		self.loaded.use_nodes = True
		tree = self.loaded.node_tree
		tree.nodes.clear()
		emission = tree.nodes.new('ShaderNodeEmission')
		tree.links.new(tree.nodes.new(node_type).outputs[0], emission.inputs['Color'])
		tree.links.new(emission.outputs[0], tree.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])


	def use_loaded(self, obj):
		if not obj.material_slots:
			obj.data.materials.append(self.loaded)
		for slot in obj.material_slots:
			slot.material = self.loaded


	def use_copies(self, obj):
		for slot in obj.material_slots:
			# Objects sharing a mesh share the slots too, so the material may be a copy already
			if slot.material and slot.material not in self.copies.values():
				if slot.material not in self.copies:
					material = slot.material.copy()
					self.copies[slot.material] = material
					self.copy_groups(material.node_tree, {})
				slot.material = self.copies[slot.material]


	def copy_groups(self, tree, copies):
		for node in (tree.nodes if tree else ()):
			if node.bl_idname == 'ShaderNodeGroup' and node.node_tree:
				if node.node_tree not in copies:
					group = node.node_tree.copy()
					copies[node.node_tree] = group
					self.temp_groups.append(group)
					self.copy_groups(group, copies)
				node.node_tree = copies[node.node_tree]


	def fill_slots(self, obj):
		"""A material is needed on every slot, for assigning the baking image to it"""
		if obj.material_slots and all(slot.material for slot in obj.material_slots):
			return
		if not self.spare:
			self.spare = bpy.data.materials.new("TT_bake_node")
		if not obj.material_slots:
			obj.data.materials.append(self.spare)
		for slot in obj.material_slots:
			if not slot.material:
				slot.material = self.spare


	def replace_image(self, image, replacement=None):
		"""Find, and optionally replace, an image in the materials used for baking"""
		found = False
		for tree in [material.node_tree for material in self.copies.values() if material.node_tree] + self.temp_groups:
			for node in tree.nodes:
				if node.bl_idname == 'ShaderNodeTexImage' and node.image == image and node.name != "TexTools_bake":
					found = True
					if replacement:
						node.image = replacement
		return found


	def set_bake_image(self, obj, image):
		"""The active image node of the materials is the target of the bake"""
		for slot in obj.material_slots:
			nodes = slot.material.node_tree.nodes
			node = nodes.get("TexTools_bake")
			if not node:
				node = nodes.new("ShaderNodeTexImage")
				node.name = "TexTools_bake"
			node.image = image
			node.select = True
			nodes.active = node


	def restore(self):
		for obj, materials in self.previous.items():
			if materials:
				for slot, material in zip(obj.material_slots, materials):
					slot.material = material
			elif obj.material_slots:
				obj.data.materials.clear()

		for material in (*self.copies.values(), self.spare, self.loaded):
			if material:
				bpy.data.materials.remove(material)
		for group in self.temp_groups:
			bpy.data.node_groups.remove(group)
		self.__init__()


def get_pixels(image):
	width, height = image.size
	pixels = np.empty(width * height * image.channels, dtype=np.float32)
	image.pixels.foreach_get(pixels)
	return pixels.reshape(height, width, image.channels)


def set_pixels(image, pixels):
	image.pixels.foreach_set(pixels.ravel())
	image.update()


def get_file_name(image):
	marker = '.<UDIM>' if image.source == 'TILED' else ''
	return bpy.path.clean_name(image.name) + marker + ('.exr' if image.is_float else '.png')


def check_format(image, file_format):
	"""Not every file can hold four channels that don't depend on each other"""
	has_alpha = file_format not in {'JPEG', 'HDR'}
	# In the other formats, Blender divides the color of a 32 bit image by its alpha
	is_exact = not image.is_float or file_format in {'TIFF', 'OPEN_EXR', 'OPEN_EXR_MULTILAYER'}
	if image.alpha_mode == 'CHANNEL_PACKED' and not (has_alpha and is_exact) and (get_pixels(image)[..., 3] < 1).any():
		raise RuntimeError(f"'{image.name}' has a map in the alpha, save it as {'.exr' if image.is_float else '.png'}")


def is_saved(image):
	"""Whether the image has the same content after loading it again"""
	if image.source not in {'FILE', 'TILED'} or image.is_dirty:
		return False
	if image.packed_file:
		# Blender 5.0 and 5.1 make a 32 bit image darker if it was packed without having a file
		return settings.bversion >= 5.2
	path = bpy.path.abspath(image.filepath_raw, library=image.library)
	return all(os.path.isfile(path.replace('<UDIM>', str(tile.number))) for tile in image.tiles)


def load_values(image):
	"""Make sure that a 32 bit image without unsaved changes holds linear values.
	Since Blender 5.2 they are in the color space of the image, until it's loaded from its file."""
	# This is enough to load it. The reload method would also replace an image packed in the Blender file with the external one.
	image.colorspace_settings.name = image.colorspace_settings.name
	# Read the files now, and not when they are needed, because the image may have another path by then
	for size in (image.size, *(tile.size for tile in image.tiles)):
		tuple(size)


@contextmanager
def exact_values(image):
	"""Get the values that a 32 bit image has in its file. Depending on the alpha mode, Blender loads other ones:
	the alpha becomes 1, although a bake may have stored the one of the material, or the color is multiplied by it."""
	alpha_mode = image.alpha_mode
	is_changed = alpha_mode != 'CHANNEL_PACKED' and image.is_float and not image.colorspace_settings.is_data and is_saved(image)
	if is_changed:
		image.alpha_mode = 'CHANNEL_PACKED'
		load_values(image)
	try:
		yield
	finally:
		if is_changed:
			image.alpha_mode = alpha_mode
			load_values(image)


def has_srgb_values(image):
	"""Whether the pixels hold the values of the sRGB color space, and not linear ones"""
	name = image.colorspace_settings.name
	if 'sRGB' not in name or 'Linear' in name:
		return False
	# With 32 bits, see load_values
	return not image.is_float or settings.bversion >= 5.2 and image.source == 'GENERATED'


def get_converted_pixels(image, size, use_srgb):
	"""Pixels of an image with the size and the kind of values of another one, and without transparency"""
	if image.is_float and is_saved(image):
		load_values(image)
	with exact_values(image):
		pixels = get_pixels(image)
	pixels[..., 3] = 1
	if has_srgb_values(image) != use_srgb:
		values = pixels[..., :3]
		if (values == values[..., :1]).all():
			values = values[..., :1]    # It's much faster for a mask
		pixels[..., :3] = (utilities_color.to_srgb if use_srgb else utilities_color.to_linear)(values)
	if tuple(image.size) == tuple(size):
		return pixels

	scaled = bpy.data.images.new("TT_scaled", *image.size, alpha=True, float_buffer=True, is_data=True)
	try:
		set_pixels(scaled, pixels)
		scaled.scale(*size)
		return get_pixels(scaled)
	finally:
		bpy.data.images.remove(scaled)


def convert_to_exr(image):
	"""Turn an 8 bit image into the 32 bit one of its .exr file. Blender itself saves darker values,
	because it converts them as if they were sRGB, whatever the color space is."""
	if image.source == 'TILED':
		# Only the pixels of the first tile can be accessed from Python
		raise RuntimeError(f"'{image.name}' has UDIM Tiles with 8 bits, save it as .png or bake it with 32 bits")

	copy = bpy.data.images.new(image.name, *image.size, alpha=True, float_buffer=True, is_data=True)
	try:
		set_pixels(copy, get_pixels(image))
		copy.file_format = image.file_format
		copy.filepath_raw = image.filepath_raw
		copy.save()
	finally:
		bpy.data.images.remove(copy)

	if image.packed_file:
		# It would be loaded instead of the file
		image.unpack(method='REMOVE')
	image.source = 'FILE'
	load_values(image)
	with exact_values(image):
		image.save()  # Again, to store the color space in the file


def write_image(image):
	"""Update the file of the image"""
	is_internal = image.packed_file is not None
	if image.file_format == 'OPEN_EXR' and not image.is_float:
		convert_to_exr(image)
	else:
		image.save()
		if is_internal:
			# Blender keeps the old copy in its own file, and would load it instead of the new one
			image.unpack(method='REMOVE')
	if is_internal:
		image.pack()
	if settings.bversion >= 5.2 and image.is_float:
		# Do it now, because there is no way to know what the image holds once it has new changes
		load_values(image)


def save_image(image, filepath):
	"""Save the image and link it to the file. The format depends on the extension."""
	root, extension = os.path.splitext(filepath)
	check_format(image, file_formats[extension.lower()])
	if image.source == 'TILED' and '<UDIM>' not in os.path.basename(root):
		# Each tile has its own file. If one of them has been chosen, the marker takes the place of its number.
		number = next((f".{tile.number}" for tile in image.tiles if root.endswith(f".{tile.number}")), "")
		filepath = f"{root.removesuffix(number)}.<UDIM>{extension}"

	pre_format, pre_path = image.file_format, image.filepath_raw
	with exact_values(image):
		image.file_format = file_formats[extension.lower()]
		image.filepath_raw = filepath
		try:
			write_image(image)
		except RuntimeError:
			image.file_format = pre_format
			image.filepath_raw = pre_path
			raise


def invert_image(image):
	if image.source != 'TILED':
		pixels = get_pixels(image)
		pixels[..., :3] = 1 - pixels[..., :3]
		set_pixels(image, pixels)
		return

	# Only the pixels of the first tile can be accessed from Python, and the operator crashes in background mode
	if bpy.app.background:
		raise RuntimeError("UDIM Tiles can't be inverted in background mode")
	for i in range(len(image.tiles)):
		image.tiles.active_index = i
		with bpy.context.temp_override(edit_image=image):
			bpy.ops.image.invert(invert_r=True, invert_g=True, invert_b=True, invert_a=False)
	image.tiles.active_index = 0


def fill_alpha(image):
	"""In some types of bake the alpha comes from the material, but it has to tell which pixels have been baked"""
	pixels = get_pixels(image)
	pixels[..., 3] = pixels[..., 3] > 0
	set_pixels(image, pixels)


def merge_values(values, alpha, kept_values, background=None):
	"""Restore the values of the pixels that haven't been baked, which are transparent, and mix those baked in part"""
	partial = (alpha > 0) & (alpha < 1)
	if partial.any():
		factor = 1 - alpha[partial, np.newaxis]
		mixed = values[partial]
		if background is None:
			mixed *= 1 - factor
		else:
			# These pixels are a mix with the background already, so substitute that part
			mixed -= factor * background
		values[partial] = mixed + factor * kept_values[partial]
	np.copyto(values, kept_values, where=(alpha == 0)[..., np.newaxis])


def increase_contrast(level):
	return np.where(level < 0.5, level * (6*level - 2), 1 - (4 - 6*level) * (1 - level))


def apply_curvature_curve(level):
	return np.interp(level, np.linspace(0, 1, len(curvature_curve)), curvature_curve).astype(np.float32)


def normal_to_curvature(image):
	"""Convert a baked tangent space normal map (Y+) into a curvature map"""
	pixels = get_pixels(image)
	red, green = pixels[..., 0], pixels[..., 1]

	def shift(values, offset, axis):
		"""Values at an offset in pixels, repeating those of the borders of the image"""
		last = values.shape[axis] - 1
		index = np.arange(last + 1) + floor(offset)
		factor = offset - floor(offset)
		result = values.take(np.clip(index, 0, last), axis=axis)
		if factor:
			result *= 1 - factor
			result += factor * values.take(np.clip(index + 1, 0, last), axis=axis)
		return result

	# Combine the slope variation at increasing distances
	size = tt_settings().bake_curvature_size
	curvature = None
	for distance, factor in ((0.1, 1), (0.2, 0.6), (0.4, 0.5), (0.6, 0.4), (0.8, 0.3), (1, 0.2)):
		offset = size * distance / 2
		level = shift(red, offset, 1) - shift(red, -offset, 1)
		level += shift(green, offset, 0) - shift(green, -offset, 0)
		level = increase_contrast(0.5 + level / 4)
		# Gaussian blur
		weights = np.exp(-4.5 * (np.arange(-2, 3) / 2) ** 2)
		weights /= weights.sum()
		for axis in (0, 1):
			level = sum(float(weight) * shift(level, i - 2, axis) for i, weight in enumerate(weights))
		level = apply_curvature_curve(level)
		curvature = level if curvature is None else curvature + (level - curvature) * factor

	pixels[..., :3] = curvature[..., np.newaxis]
	set_pixels(image, pixels)


def normals_to_vertex_curvature(obj, normals, vertices):
	"""Convert baked object space normals into the curvature at the vertices of a mesh, without depending on its UVs.
	This is what the function above does with the pixels, but between each vertex and the ones it has an edge with.
	vertices: index of the vertex that each normal belongs to"""
	mesh = obj.data
	to_world = np.array(obj.matrix_world.to_3x3().transposed())

	def get_positions(mesh):
		positions = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
		mesh.vertices.foreach_get('co', positions)
		return positions.reshape(-1, 3)

	# The faces can have their own vertices at the same place, for example along the sharp edges of an imported mesh
	positions = get_positions(mesh)
	firsts, places = np.unique(positions, axis=0, return_index=True, return_inverse=True)[1:]
	places = places.ravel()
	count = len(firsts)
	# The normals are the ones of the deformed mesh, for example if it is posed. Other modifiers can add vertices.
	deformed = get_positions(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
	if len(deformed) == len(positions):
		positions = deformed
	positions = positions[firsts] @ to_world

	def add_up(indices, values):
		return np.bincount(indices, values, count)

	# Mean normal of each place. Where the bake has found nothing, the alpha is 0.
	places_baked = places[vertices]
	red, green, blue = (normals[:, :3] * 2 - 1).T
	baked = np.stack((red, -blue, green), axis=1) @ to_world    # See the axes in cycles_bake
	baked /= np.maximum(np.linalg.norm(baked, axis=1, keepdims=True), 1e-9)
	mean = np.stack([add_up(places_baked, axis * (normals[:, 3] > 0)) for axis in baked.T], axis=1)
	length = np.linalg.norm(mean, axis=1, keepdims=True)
	mean /= np.maximum(length, 1e-9)

	edges = np.empty(len(mesh.edges) * 2, dtype=np.int32)
	mesh.edges.foreach_get('vertices', edges)
	edges = np.unique(np.sort(places[edges].reshape(-1, 2), axis=1), axis=0)
	has_normal = length[:, 0] > 1e-6
	start, end = edges[(edges[:, 0] != edges[:, 1]) & has_normal[edges].all(axis=1)].T

	# How much the normals open towards the neighbors, or close if the surface is concave
	directions = positions[end] - positions[start]
	directions /= np.maximum(np.linalg.norm(directions, axis=1, keepdims=True), 1e-9)
	slopes = ((mean[end] - mean[start]) * directions).sum(axis=1)
	slopes = add_up(start, slopes) + add_up(end, slopes)
	slopes /= np.maximum(add_up(start, None) + add_up(end, None), 1)

	level = increase_contrast(np.clip(0.5 + slopes / 2 * tt_settings().bake_curvature_size, 0, 1))
	return np.repeat(apply_curvature_curve(level)[places_baked, np.newaxis], 3, axis=1)



def on_select_bake_mode(mode, image_names):
	print(f"Mode changed {mode}")

	if image_names and image_names[0] in bpy.data.images:
		image = bpy.data.images[image_names[0]]

		# Set background image
		for area in bpy.context.screen.areas:
			if area.ui_type == 'UV':
				area.spaces[0].image = image


def get_editor_image():
	"""Image shown in the UV Editor. If there are several, the current one goes first."""
	areas = [bpy.context.area, *(bpy.context.screen.areas if bpy.context.screen else ())]
	images = (area.spaces.active.image for area in areas if area and area.ui_type == 'UV')
	return next((image for image in images if image and not image.library), None)


def store_bake_settings():
	scene = bpy.context.scene
	settings.bake_settings = [
		(owner, name, getattr(owner, name))
		for owner, names in (
			(scene.render, ('engine',)),
			(scene.cycles, ('device', 'samples', 'use_denoising')),
			(scene.render.bake, (
				'margin', 'normal_r', 'normal_g', 'normal_b', 'use_pass_direct', 'use_pass_indirect', 'use_pass_color'))
		)
		for name in names
	]


def restore_bake_settings():
	for owner, name, value in settings.bake_settings:
		setattr(owner, name, value)
	settings.bake_settings = []


def get_set_name_base(obj):
	def remove_digits(name):
		# Remove blender naming digits, e.g. cube.001, cube.002,...
		if len(name) > 4 and name[-4] == '.' and name[-3:].isdigit():
			return name[:-4]
		return name

	# Reference parent as base name
	if obj.parent and obj.parent in bpy.context.selected_objects:
		return remove_digits(obj.parent.name).lower()

	# Reference group name as base name
	elif len(obj.users_collection) == 2:
		return remove_digits(obj.users_collection[0].name).lower()

	# Use Object name
	else:
		return remove_digits(obj.name).lower()


def get_set_name(obj):

	if tt_settings().bake_force == "Multi":
		return obj.name

	# Get Basic name
	name = get_set_name_base(obj)

	# Split by ' ','_','.' etc.
	split = name.lower()
	for char in split_chars:
		split = split.replace(char,' ')
	strings = split.split(' ')

	# Remove all keys from name
	keys = keywords_cage + keywords_high + keywords_low + keywords_float
	new_strings = []
	for string in strings:
		is_found = False
		for key in keys:
			if string == key:
				is_found = True
				break
		if not is_found:
			new_strings.append(string)
		elif len(new_strings) > 0:
			# No more strings once key is found if we have already something
			break

	return "_".join(new_strings)



def get_object_type(obj):

	if tt_settings().bake_force == "Multi":
		return 'low'

	name = get_set_name_base(obj)

	# Detect by name pattern
	split = name.lower()
	for char in split_chars:
		split = split.replace(char,' ')
	strings = split.split(' ')

	# Detect float, more rare than low
	for string in strings:		
		for key in keywords_float:
			if key == string:
				return 'float'

	# Detect by modifiers (Only if more than 1 object selected)
	if prefs().bool_modifier_auto_high:
		if len(bpy.context.selected_objects) > 1:
			if obj.modifiers:
				for modifier in obj.modifiers:
					if modifier.type == 'SUBSURF' and modifier.render_levels > 0:
						return 'high'
					elif modifier.type == 'BEVEL':
						return 'high'

	# Detect High first, more rare
	for string in strings:
		for key in keywords_high:
			if key == string:
				return 'high'
	
	# Detect cage, more rare than low
	for string in strings:		
		for key in keywords_cage:
			if key == string:
				return 'cage'

	# Detect low
	for string in strings:
		for key in keywords_low:
			if key == string:
				return 'low'

	# if nothing was detected, assume it is low
	return 'low'



def get_baked_images(sets):
	names = tuple(f'{bset.name}_' for bset in sets)
	return [image for image in bpy.data.images if image.name.startswith(names)]



def get_bake_sets():
	filtered = {}
	if len(bpy.context.selected_objects) == 0:
		if bpy.context.active_object is not None:
			if bpy.context.active_object.mode == 'EDIT' and bpy.context.active_object.type == 'MESH':
				filtered[bpy.context.active_object] = get_object_type(bpy.context.active_object)
	else:
		for obj in bpy.context.selected_objects:
			if obj.type == 'MESH':
				filtered[obj] = get_object_type(obj)

	groups = []
	# Group by names
	for obj in filtered:
		name = get_set_name(obj)

		if not groups:
			groups.append([obj])
		else:
			isFound = False
			for group in groups:
				groupName = get_set_name(group[0])
				if name == groupName:
					group.append(obj)
					isFound = True
					break

			if not isFound:
				groups.append([obj])

	# Sort groups alphabetically
	keys = [get_set_name(group[0]) for group in groups]
	keys.sort()
	sorted_groups = []
	for key in keys:
		for group in groups:
			if key == get_set_name(group[0]):
				sorted_groups.append(group)
				break

	groups = sorted_groups			

	bake_sets = []
	for group in groups:
		low = []
		high = []
		cage = []
		float = []
		for obj in group:
			if filtered[obj] == 'low':
				low.append(obj)
			elif filtered[obj] == 'high':
				high.append(obj)
			elif filtered[obj] == 'cage':
				cage.append(obj)
			elif filtered[obj] == 'float':
				float.append(obj)

		name = get_set_name(group[0])
		bake_sets.append(BakeSet(name, low, cage, high, float))

	return bake_sets


def validate_sets():
	"""Bake sets can be locked, and then outlive their objects: forget the removed ones and recover those restored by undoing"""
	objects = {obj.session_uid: obj for obj in bpy.context.view_layer.objects}
	for bset in settings.sets:
		bset.refresh(objects)
	settings.sets = [bset for bset in settings.sets if bset.get_objects()]
	return settings.sets


class BakeSet:
	types = ('objects_low', 'objects_cage', 'objects_high', 'objects_float')

	def __init__(self, name, objects_low, objects_cage, objects_high, objects_float):
		self.name = name
		self.objects_low = objects_low      # low poly geometry
		self.objects_cage = objects_cage    # Cage low poly geometry
		self.objects_high = objects_high    # High poly geometry
		self.objects_float = objects_float  # Floating geometry
		self.uids = {name: [obj.session_uid for obj in getattr(self, name)] for name in self.types}
		self.has_issues = bool(self.get_issue())


	def get_objects(self):
		return [obj for name in self.types for obj in getattr(self, name)]


	def get_sources(self):
		"""Objects whose appearance is baked: without a high poly, the low poly is baked onto itself"""
		return (self.objects_high or self.objects_low) + self.objects_float


	def refresh(self, objects):
		for name in self.types:
			setattr(self, name, [objects[uid] for uid in self.uids[name] if uid in objects])
		self.has_issues = bool(self.get_issue())


	def get_issue(self):
		# Needs low poly objects to bake onto
		if len(self.objects_low) == 0:
			return f"No low poly object as part of the '{self.name}' set"

		# Check Cage Object count to low poly count
		if len(self.objects_cage) > 0 and len(self.objects_low) != len(self.objects_cage):
			return f"{len(self.objects_cage)}x cage objects do not match {len(self.objects_low)}x low poly objects for '{self.name}'"

		# Check for UV maps. Vertex colors don't need them, but without them Blender 5.0 crashes.
		if is_color_target() and settings.bversion >= 5.1:
			return ""
		for obj in self.objects_low:
			if len(obj.data.uv_layers) == 0:
				return f"No UV map available for '{obj.name}'"

		return ""



def assign_vertex_color(obj):
	return utilities_color.ensure_color_layer(obj.data, utilities_color.temp_color_layer_name)



def setup_vertex_color_selection(obj):
	layer = assign_vertex_color(obj)
	if not layer:
		print("This bake mode requires mesh color attributes.")
		return

	for polygon in obj.data.polygons:
		utilities_color.set_polygon_color(layer, polygon, (0, 0, 0, 1))
		if polygon.select and not polygon.hide:
			utilities_color.set_polygon_color(layer, polygon, (1, 1, 1, 1))
	obj.data.update()



def setup_vertex_color_dirty(obj):
	bpy.ops.object.select_all(action='DESELECT')
	obj.select_set(True)
	bpy.context.view_layer.objects.active = obj
	bpy.ops.object.mode_set(mode='OBJECT')

	layer = assign_vertex_color(obj)
	if not layer:
		print("This bake mode requires mesh color attributes.")
		return

	for polygon in obj.data.polygons:
		utilities_color.set_polygon_color(layer, polygon, (1, 1, 1, 1))

	obj.data.update()
	bpy.ops.paint.vertex_color_dirt(dirt_angle=pi/2)
	bpy.ops.paint.vertex_color_dirt()



def register_materials():
	if not any(material.session_uid in material_ids for material in bpy.data.materials):
		material_ids.clear()  # Another file has been loaded
	for material in bpy.data.materials:
		if material.users:
			material_ids.setdefault(material.session_uid, len(material_ids))



def setup_vertex_color_id_material(obj, materials):
	layer = assign_vertex_color(obj)
	if not layer:
		print("This bake mode requires mesh color attributes.")
		return

	if tt_settings().color_assign_mode == 'VERTEXCOLORS':
		color_id = utilities_color.get_color_layer(obj.data, utilities_color.color_id_layer_name)
		if color_id and color_id.domain == 'CORNER':
			layer.data.foreach_set('color', utilities_color.get_colors(color_id).ravel())
			obj.data.update()
			return

	colors = {
		i: utilities_color.get_color_id(material_ids[material.session_uid], 256, jitter=True)
		for i, material in enumerate(materials) if material
	}
	for polygon in obj.data.polygons:
		if polygon.material_index in colors:
			utilities_color.set_polygon_color(layer, polygon, colors[polygon.material_index])

	obj.data.update()



def setup_vertex_color_id_element(obj):
	layer = assign_vertex_color(obj)
	if not layer:
		print("This bake mode requires mesh color attributes.")
		return

	# Collect elements
	bm = bmesh.new()
	bm.from_mesh(obj.data)
	bm.faces.ensure_lookup_table()
	processed = set()
	groups = []
	for face in bm.faces:
		if face in processed:
			continue
		processed.add(face)
		group = [face]
		for linked in group:
			for edge in linked.edges:
				if edge.is_contiguous:  # The faces with flipped normals are considered as separate elements
					for f in edge.link_faces:
						if f not in processed:
							processed.add(f)
							group.append(f)
		groups.append([f.index for f in group])
	bm.free()

	global elementsCount

	# Color each group
	for i, group in enumerate(groups):
		color = utilities_color.safe_color(utilities_color.get_color_id(elementsCount + i, 256, jitter=True))
		for face_index in group:
			for loop_index in obj.data.polygons[face_index].loop_indices:
				layer.data[loop_index].color_srgb = color

	elementsCount += len(groups)
	obj.data.update()


def get_image_material(image):
	# Clear & Create new material
	if image.name in bpy.data.materials:
		# Incorrect existing material, delete first and create new for cycles
		bpy.data.materials.remove(bpy.data.materials[image.name], do_unlink=True)
	material = bpy.data.materials.new(image.name)
	material.use_nodes = True
	nodes, links = material.node_tree.nodes, material.node_tree.links

	# Image Node
	node_image = nodes.new("ShaderNodeTexImage")
	node_image.name = "image"
	node_image.select = True
	node_image.image = image
	nodes.active = node_image

	#Base Diffuse BSDF
	bsdf_node = get_bsdfs(material.node_tree)[0][1]

	if "_normal_" in image.name:
		# Add Normal Map Nodes
		node_normal_map = nodes.new("ShaderNodeNormalMap")
		node_normal_map.name = "normal_map"

		# Tangent or World space
		if image.name.endswith("normal_tangent"):
			node_normal_map.space = 'TANGENT'
		elif image.name.endswith("normal_object"):
			node_normal_map.space = 'WORLD'

		links.new(node_image.outputs["Color"], node_normal_map.inputs["Color"])
		links.new(node_normal_map.outputs["Normal"], bsdf_node.inputs["Normal"])

		node_normal_map.location = bsdf_node.location - Vector((200, 0))
		node_image.location = node_normal_map.location - Vector((200, 0))

	else:
		# Other images display as Color
		links.new(node_image.outputs["Color"], bsdf_node.inputs["Base Color"])

	return material
