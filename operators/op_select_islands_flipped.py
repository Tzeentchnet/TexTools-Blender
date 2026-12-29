import bpy
import bmesh

from ..utilities import utilities_uv


class op(bpy.types.Operator):
	bl_idname = "uv.textools_select_islands_flipped"
	bl_label = "Select Flipped"
	bl_description = "Detect flipped UV faces across all polygons (even hidden) of the selected objects"
	bl_options = {'REGISTER', 'UNDO'}

	@classmethod
	def poll(cls, context):
		if not bpy.context.area or bpy.context.area.ui_type != 'UV':
			return False
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		if bpy.context.active_object.mode != 'EDIT':
			return False
		if not bpy.context.object.data.uv_layers:
			return False
		return True

	def execute(self, context):
		return select_flipped(self)

def select_flipped(self):
	bpy.ops.uv.select_all(action='DESELECT')
	sync = bpy.context.scene.tool_settings.use_uv_select_sync

	selected_objs = utilities_uv.selected_unique_objects_in_mode_with_uv()
	counter = 0
	for obj in selected_objs:
		bm = bmesh.from_edit_mesh(obj.data)
		uv_layer = bm.loops.layers.uv.verify()
		flipped = []
		for f in bm.faces:
			area = 0.0
			uvs = [l[uv_layer].uv for l in f.loops]
			for i in range(len(uvs)):
				area += uvs[i - 1].cross(uvs[i])
			if area < 0:
				flipped.append(f)

		if flipped:
			counter += len(flipped)
			if sync:
				for f in flipped:
					f.select_set(True)
			else:
				utilities_uv.select_uv_faces(bm, flipped)
			bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)

	if not counter:
		self.report({'INFO'}, 'Flipped faces not found')
		return {'FINISHED'}

	self.report({'WARNING'}, f'Detected {counter} flipped UV faces (THE AFFECTED MESH POLYGONS MAY BE HIDDEN OR UNSELECTED!)')
	return {'FINISHED'}
