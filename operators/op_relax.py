import bpy
import bmesh
import numpy as np

from ..utilities import utilities_uv



class op(bpy.types.Operator):
	bl_idname = "uv.textools_relax"
	bl_label = "Relax"
	bl_description = "Relax selected UVs"
	bl_options = {'REGISTER', 'UNDO'}

	iterations : bpy.props.IntProperty(name="Iterations", min=1, max=10, soft_max=4, default=1, description="Repeat Smooth the specified number of times.")
	area_preservation : bpy.props.FloatProperty(name="Area Preservation", min=0.0, max=1.0, default=0.95, description="Factor of rectification of the area shrink caused by the Smooth operator.")

	@classmethod
	def poll(cls, context):
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object.mode != 'EDIT':
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		if not bpy.context.active_object.data.uv_layers:
			return False
		if context.scene.tool_settings.use_uv_select_sync:
			return False
		return True


	def execute(self, context):
		utilities_uv.multi_object_loop(relax, self, context)	
		return {'FINISHED'}



def relax(self, context):
	me = bpy.context.active_object.data
	bm = bmesh.from_edit_mesh(me)
	uv_layers = bm.loops.layers.uv.verify()

	faces = utilities_uv.get_selected_uv_faces(bm, uv_layers)
	if not faces:
		return

	corners = utilities_uv.Corners(bm, uv_layers)
	selected = corners.of_faces(faces)
	start, end = corners.uv_edge_ends(selected)

	# The parts of the selection, as an index for each corner. Each part keeps its size and position.
	part = utilities_uv.connected_groups(corners.face_count, corners.face[start[0]], corners.face[start[1]])
	part = np.unique(part[corners.face[selected]], return_inverse=True)[1]

	# The UV vertices of the selected faces, as an index for each corner
	shared = np.concatenate((start[0], end[0])), np.concatenate((start[1], end[1]))
	first_corner = utilities_uv.connected_groups(len(corners.uv), *shared)
	unique, vert = np.unique(first_corner[selected], return_inverse=True)
	next_vert = np.searchsorted(unique, first_corner[corners.next[selected]])

	uv = corners.uv[selected].astype(float)
	position = average(vert, uv)
	relaxed = smooth(position, vert, next_vert, self.iterations)

	def edge_length(position):
		return np.bincount(part, np.linalg.norm(position[next_vert] - position[vert], axis=1))

	uv = relaxed[vert]
	if self.area_preservation > 0:
		before, after = edge_length(position), edge_length(relaxed)
		scale = np.ones(len(before))
		valid = (before > 0) & (after > 0)
		scale[valid] += (before[valid] / after[valid] - 1) * self.area_preservation
		center = average(part, position[vert])[part]
		uv = center + (uv - center) * scale[part, None]

	coordinates = iter(uv.tolist())
	for face in faces:	# In the order of their indices, like the corners
		for loop in face.loops:
			loop[uv_layers].uv = next(coordinates)
	bmesh.update_edit_mesh(me, loop_triangles=False, destructive=False)


def average(index, coordinates):
	"""Average of the coordinates that have the same index"""
	return np.column_stack([np.bincount(index, axis) for axis in coordinates.T]) / np.bincount(index)[:, None]


def smooth(position, a, b, iterations):
	"""Move each vertex halfway to the average of the vertices connected by the edges a-b, like Blender's Smooth Vertices"""
	a, b = np.unique(np.sort((a, b), axis=0), axis=1)	# Only once per edge
	a, b = np.concatenate((a, b)), np.concatenate((b, a))
	for _ in range(iterations):
		position = (position + average(a, position[b])) / 2
	return position
