from contextlib import contextmanager

import bpy
import bmesh
import numpy as np
from mathutils import Color
from ..settings import tt_settings, prefs

material_prefix = "TT_color_"
color_id_layer_name = "TexTools_colorID"
temp_color_layer_name = "TexTools_temp"
bake_color_layer_name = "TexTools_bake"
new_color_layer_name = "Color"
luminance = 0.2126, 0.7152, 0.0722
gamma = 2.2


def get_brightness(colors):
	"""Value to store when a color goes into a single channel"""
	return colors[..., :3] @ np.array(luminance, dtype=np.float32)


def to_linear(values):
	"""Decode sRGB values"""
	return np.where(values <= 0.04045, values / 12.92, ((np.maximum(values, 0) + 0.055) / 1.055) ** 2.4)


def to_srgb(values):
	"""Encode linear values"""
	return np.where(values <= 0.0031308, values * 12.92, 1.055 * np.maximum(values, 0) ** (1 / 2.4) - 0.055)


def get_color_layers(mesh):
	if hasattr(mesh, "color_attributes"):
		return mesh.color_attributes
	if hasattr(mesh, "vertex_colors"):
		return mesh.vertex_colors
	return None


def get_color_layer(mesh, name):
	layers = get_color_layers(mesh)
	if layers is None:
		return None
	return layers.get(name)


def color_layer_names(mesh):
	layers = get_color_layers(mesh)
	if layers is None:
		return []
	return [layer.name for layer in layers]


def color_layer_count(mesh):
	layers = get_color_layers(mesh)
	if layers is None:
		return 0
	return len(layers)


def set_active_color_layer(mesh, layer):
	layers = get_color_layers(mesh)
	if layers is None or layer is None:
		return

	if hasattr(mesh, "color_attributes"):
		index = layers.find(layer.name) if hasattr(layers, "find") else -1
		if index >= 0:
			for attr_name in ("active_color_index", "active_index", "render_color_index"):
				if hasattr(layers, attr_name):
					try:
						setattr(layers, attr_name, index)
					except (AttributeError, TypeError):
						pass
	else:
		if hasattr(layer, "active"):
			layer.active = True
		if hasattr(layer, "active_render"):
			layer.active_render = True


def get_active_color_layer(mesh, fallback_name=None):
	if fallback_name:
		layer = get_color_layer(mesh, fallback_name)
		if layer:
			return layer

	layers = get_color_layers(mesh)
	if layers is None or len(layers) == 0:
		return None

	if hasattr(mesh, "color_attributes"):
		layer = getattr(layers, "active_color", None)
		if layer:
			return layer
		layer = getattr(layers, "active", None)
		if layer:
			return layer
		index = getattr(layers, "active_color_index", -1)
		if 0 <= index < len(layers):
			return layers[index]
	elif hasattr(layers, "active"):
		return layers.active

	return layers[0]


def ensure_color_layer(mesh, name, layer_type='BYTE_COLOR', domain='CORNER'):
	layers = get_color_layers(mesh)
	if layers is None:
		return None

	layer = layers.get(name)
	if hasattr(mesh, "color_attributes"):
		if layer and getattr(layer, "domain", domain) != domain:
			layers.remove(layer)
			layer = None
		if not layer:
			layer = layers.new(name=name, type=layer_type, domain=domain)
	else:
		if not layer:
			layer = layers.new(name=name)

	set_active_color_layer(mesh, layer)
	return layer


def remove_color_layer(mesh, name):
	layers = get_color_layers(mesh)
	if layers is None:
		return False

	layer = layers.get(name)
	if not layer:
		return False

	layers.remove(layer)
	return True


def get_colors(layer):
	colors = np.empty(len(layer.data) * 4, dtype=np.float32)
	layer.data.foreach_get('color', colors)
	return colors.reshape(-1, 4)


def assign_slot(obj, index):
	if index < len(obj.material_slots):
		obj.material_slots[index].material = get_material(index)
		assign_color(index)  # Verify color


def safe_color(color):
	if len(color) == 3:
		return *color, 1
	return color


def set_polygon_color(layer, polygon, color):
	rgba = safe_color(color)
	for loop_index in polygon.loop_indices:
		layer.data[loop_index].color = rgba


def set_polygon_colors(mesh, layer, polygons, color):
	for polygon in polygons:
		set_polygon_color(layer, polygon, color)
	mesh.update()


def is_color_id_object(obj):
	return obj.type == 'MESH' and any(slot.material and slot.material.name.startswith(material_prefix) for slot in obj.material_slots)


def refresh_materials():
	"""Apply the palette to the Color ID materials that already exist"""
	for index in range(tt_settings().color_ID_count):
		if get_name(index) in bpy.data.materials:
			assign_color(index)


def assign_color(index):
	material = get_material(index)
	if material:
		rgba = (*get_color(index), 1)
		for n in material.node_tree.nodes:
			if n.bl_idname == "ShaderNodeBsdfPrincipled":
				base_color = n.inputs.get("Base Color") or n.inputs[0]
				base_color.default_value = rgba
		material.diffuse_color = rgba


def get_material(index):
	name = get_name(index)
	# Material already exists?
	if name in bpy.data.materials:
		material = bpy.data.materials[name]
		return material
	material = create_material(index)
	assign_color(index)
	return material


def create_material(index):
	name = get_name(index)
	material = bpy.data.materials.new(name)
	material.preview_render_type = 'FLAT'
	return material


def get_name(index):
	return f"{material_prefix}{index:02d}"


def get_color(index):
	if index < tt_settings().color_ID_count:
		return getattr(tt_settings(), f"color_ID_color_{index}")
	return 0, 0, 0  # Default return (Black)


def get_vertex_color(index):
	"""The color as it is stored in the color attribute"""
	color = get_color(index)
	if prefs().bool_color_id_vertex_color_gamma:
		return tuple(pow(channel, 1/gamma) for channel in color)
	return tuple(color)


def set_color(index, color):
	if index < tt_settings().color_ID_count:
		setattr(tt_settings(), f"color_ID_color_{index}", color)


@contextmanager
def face_selection(obj):
	"""Edit Mode with face selection, for tools that select faces themselves. Restores the mode and the selection at the end."""
	tool_settings = bpy.context.scene.tool_settings
	previous_mode, select_mode = obj.mode, tuple(tool_settings.mesh_select_mode)
	bpy.ops.object.mode_set(mode='EDIT')

	def get_elements():
		bm = bmesh.from_edit_mesh(obj.data)
		for elements in (bm.verts, bm.edges, bm.faces):
			elements.ensure_lookup_table()
			elements.index_update()
		return bm, {bmesh.types.BMVert: bm.verts, bmesh.types.BMEdge: bm.edges, bmesh.types.BMFace: bm.faces}

	bm, elements_by_type = get_elements()
	selected = {kind: [element.index for element in elements if element.select] for kind, elements in elements_by_type.items()}
	history = [(type(element), element.index) for element in bm.select_history]
	bpy.ops.mesh.select_mode(use_extend=False, use_expand=False, type='FACE')
	try:
		yield
	finally:
		bpy.ops.object.mode_set(mode='EDIT')
		bpy.ops.mesh.select_all(action='DESELECT')
		tool_settings.mesh_select_mode = select_mode
		bm, elements_by_type = get_elements()
		for kind, indices in selected.items():
			for index in indices:
				elements_by_type[kind][index].select_set(True)
		bm.select_flush_mode()
		for kind, index in history:
			bm.select_history.add(elements_by_type[kind][index])
		bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
		bpy.ops.object.mode_set(mode=previous_mode)


def validate_face_colors(obj):
	# Validate face colors and material slots
	previous_mode = bpy.context.object.mode
	count = tt_settings().color_ID_count

	# Verify enough material slots
	if len(obj.material_slots) < count:
		for i in range(count):
			if len(obj.material_slots) < count:
				bpy.ops.object.material_slot_add()
				assign_slot(obj, len(obj.material_slots)-1)
			else:
				break


	# TODO: Check face.material_index
	bpy.ops.object.mode_set(mode='EDIT')
	bm = bmesh.from_edit_mesh(obj.data)
	for face in bm.faces:
		face.material_index %= count
	obj.data.update()

	# Remove material slots that are not used
	if len(obj.material_slots) > count:
		bpy.ops.object.mode_set(mode='OBJECT')
		for i in range(len(obj.material_slots) - count):
			if len(obj.material_slots) > count:
				# Remove last
				bpy.context.object.active_material_index = len(obj.material_slots)-1
				bpy.ops.object.material_slot_remove()

	# Restore previous mode
	bpy.ops.object.mode_set(mode=previous_mode)


def hex_to_color(hex):
	hex = hex.strip('#')
	lv = len(hex)
	fin = list(int(hex[i:i + lv // 3], 16) for i in range(0, lv, lv // 3))
	r = pow(fin[0] / 255, gamma)
	g = pow(fin[1] / 255, gamma)
	b = pow(fin[2] / 255, gamma)
	fin.clear()
	fin.append(r)
	fin.append(g)
	fin.append(b)
	return tuple(fin)


def color_to_hex(color):
	rgb = []
	for i in range(3):
		rgb.append(pow(color[i], 1.0/gamma))

	r = round(rgb[0]*255)
	g = round(rgb[1]*255)
	b = round(rgb[2]*255)

	return f"#{r:02X}{g:02X}{b:02X}"



def get_color_id(index, count, jitter=False):
	# Get unique color
	color = Color()
	indexList = [0, 171, 64, 213, 32, 96, 160, 224, 16, 48, 80, 112, 144, 176, 208, 240, 8, 24, 40, 56, 72, 88, 104,
		120, 136, 152, 168, 184, 200, 216, 232, 248, 4, 12, 20, 28, 36, 44, 52, 60, 68, 76, 84, 92, 100, 108, 116, 124,
		132, 140, 148, 156, 164, 172, 180, 188, 196, 204, 212, 220, 228, 236, 244, 252, 2, 6, 10, 14, 18, 22, 26, 30, 34,
		38, 42, 46, 50, 54, 58, 62, 66, 70, 74, 78, 82, 86, 90, 94, 98, 102, 106, 110, 114, 118, 122, 126, 130, 134, 138,
		142, 146, 150, 154, 158, 162, 166, 170, 174, 178, 182, 186, 190, 194, 198, 202, 206, 210, 214, 218, 222, 226, 230,
		234, 238, 242, 246, 250, 254, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41, 43,
		45, 47, 49, 51, 53, 55, 57, 59, 61, 63, 65, 67, 69, 71, 73, 75, 77, 79, 81, 83, 85, 87, 89, 91, 93, 95, 97, 99, 101,
		103, 105, 107, 109, 111, 113, 115, 117, 119, 121, 123, 125, 127, 129, 131, 133, 135, 137, 139, 141, 143, 145, 147,
		149, 151, 153, 155, 157, 159, 161, 163, 165, 167, 169, 128, 173, 175, 177, 179, 181, 183, 185, 187, 189, 191, 193,
		195, 197, 199, 201, 203, 205, 207, 209, 211, 192, 215, 217, 219, 221, 223, 225, 227, 229, 231, 233, 235, 237, 239,
		241, 243, 245, 247, 249, 251, 253, 255]

	i = 0
	if index > 255:
		while index > 255:
			index -= 256
			i += 1
	
	if jitter:
		color.hsv = ( ( indexList[index] + 1/(2**i) ) / 256 ), 0.9, 1.0
	else:
		color.hsv = ( index / (count) ), 0.9, 1.0
	
	return color


def update_properties_tab():
	for area in bpy.context.screen.areas:
		if area.type == 'PROPERTIES':
			for space in area.spaces:
				if space.type == 'PROPERTIES':
					if tt_settings().color_assign_mode == 'MATERIALS':
						space.context = 'MATERIAL'
					else:	#mode == VERTEXCOLORS
						space.context = 'DATA'


def update_view_mode():
	for area in bpy.context.screen.areas:
		if area.type == 'VIEW_3D':
			for space in area.spaces:
				if space.type == 'VIEW_3D':
					if space.shading.type == 'RENDERED':
						continue
					elif space.shading.type == 'MATERIAL' and tt_settings().color_assign_mode == 'MATERIALS':
						continue
					space.shading.type = 'SOLID'
					if tt_settings().color_assign_mode == 'MATERIALS':
						if space.shading.color_type != 'TEXTURE':
							space.shading.color_type = 'MATERIAL'
					else:	#mode == VERTEXCOLORS
						space.shading.color_type = 'VERTEX'
