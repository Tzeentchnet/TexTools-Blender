import bpy
import numpy as np

from ..utilities import utilities_uv



class op(bpy.types.Operator):
	bl_idname = "uv.textools_uv_channel_swap"
	bl_label = "Move UV Channel"
	bl_description = "Move active UV channel up or down in all the selected Objects"
	bl_options = {'REGISTER', 'UNDO'}

	is_down : bpy.props.BoolProperty(default=False, options={'HIDDEN'})

	@classmethod
	def poll(cls, context):
		if bpy.context.active_object == None:
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		return True


	def execute(self, context):
		premode = bpy.context.active_object.mode
		utilities_uv.multi_object_loop(swapuvs, self, context)
		bpy.ops.object.mode_set(mode=premode)
		return {'FINISHED'}


def swapuvs(self, context):
	# The UV layers data isn't accessible in Edit Mode
	bpy.ops.object.mode_set(mode='OBJECT')

	mesh = bpy.context.object.data
	uv_layers = mesh.uv_layers
	index_A = uv_layers.active_index
	index_B = index_A + (1 if self.is_down else -1)
	if not 0 <= index_B < len(uv_layers):
		return

	# Blender can't reorder the UV layers, so swap everything that they contain
	names = uv_layers[index_A].name, uv_layers[index_B].name
	coords = [get_values(uv_layers[name].uv, "vector", 2, np.float32) for name in names]
	pins = [get_values(mesh.attributes[f".pn.{name}"].data, "value", 1, bool) if f".pn.{name}" in mesh.attributes else None for name in names]
	render = next((layer.name for layer in uv_layers if layer.active_render), None)
	clone = next((layer.name for layer in uv_layers if layer.active_clone), None)

	uv_layers[index_A].name = "TT_swap"
	uv_layers[index_B].name = names[0]
	uv_layers[index_A].name = names[1]
	for name, uv_coords, uv_pins in zip(names, coords, pins):
		uv_layers[name].uv.foreach_set("vector", uv_coords)
		# Renaming a layer renames its pins as well, so they also have to be swapped
		if uv_pins is not None or f".pn.{name}" in mesh.attributes:
			uv_layers[name].pin_ensure().data.foreach_set("value", np.zeros(len(mesh.loops), dtype=bool) if uv_pins is None else uv_pins)

	uv_layers.active_index = index_B
	mesh.update()

	# Updating the selector sets the first UV channel as the one for render
	bpy.context.scene.texToolsSettings.uv_channel = str(index_B)
	if render:
		uv_layers[render].active_render = True
	if clone:
		uv_layers[clone].active_clone = True


def get_values(collection, attribute, size, dtype):
	values = np.empty(len(collection) * size, dtype=dtype)
	collection.foreach_get(attribute, values)
	return values
