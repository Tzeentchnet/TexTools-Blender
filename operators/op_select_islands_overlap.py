import bpy
import bmesh
import numpy as np

from ..utilities import utilities_uv



class op(bpy.types.Operator):
	bl_idname = "uv.textools_select_islands_overlap"
	bl_label = "Select Overlap"
	bl_description = "Select overlapping UV islands, except one of each stack"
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
		bpy.ops.uv.select_overlap()
		bpy.ops.uv.select_linked()
		deselect_one_per_stack(context)
		return {'FINISHED'}



def deselect_one_per_stack(context):
	islands = []
	bmeshes = []	# Their faces are only valid as long as these exist
	for obj in utilities_uv.selected_unique_objects_in_mode_with_uv():
		bm = bmesh.from_edit_mesh(obj.data)
		bmeshes.append(bm)
		uv_layers = bm.loops.layers.uv.verify()
		selected_islands = utilities_uv.getSelectionIslands(bm, uv_layers)
		if not selected_islands:
			continue

		corners = utilities_uv.Corners(bm, uv_layers, triangles=True)
		island_by_face = np.full(corners.face_count, -1)
		for i, faces in enumerate(selected_islands):
			island_by_face[[f.index for f in faces]] = i
		uv = corners.uv[corners.triangles].astype(float)
		island_by_triangle = island_by_face[corners.face[corners.triangles[:, 0]]]
		order = np.argsort(island_by_triangle, kind='stable')
		limits = np.searchsorted(island_by_triangle[order], np.arange(len(selected_islands) + 1))
		for faces, first, last in zip(selected_islands, limits, limits[1:]):
			islands.append((obj, faces, uv[order[first:last]]))

	kept = find_unstacked([triangles for _, _, triangles in islands])
	if not kept:
		return

	sync = context.scene.tool_settings.use_uv_select_sync
	if sync:
		selection_mode = tuple(context.scene.tool_settings.mesh_select_mode)
		bpy.ops.mesh.select_mode(use_extend=False, use_expand=False, type='FACE')
	for i in kept:
		for face in islands[i][1]:
			if sync:
				face.select_set(False)
			else:
				face.uv_select_set(False)
	if sync:
		context.scene.tool_settings.mesh_select_mode = selection_mode
	for obj in {islands[i][0] for i in kept}:
		bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)


def find_unstacked(islands):
	"""Choose the islands that can stay where they are, because they don't overlap each other. The first of a stack has priority.

	An island that only overlaps itself isn't among them, as it still needs attention."""
	low = np.array([triangles.min(axis=(0, 1)) for triangles in islands]).reshape(-1, 2)
	high = np.array([triangles.max(axis=(0, 1)) for triangles in islands]).reshape(-1, 2)

	def overlaps(i, others):
		"""Find the first one of the other islands that overlaps this one"""
		near = np.flatnonzero(others & ~is_separated(low[i], high[i], low, high))
		return next((j for j in near.tolist() if triangles_overlap(islands[i], islands[j])), None)

	kept = np.zeros(len(islands), bool)
	stacked = kept.copy()
	for i in range(len(islands)):
		below = overlaps(i, kept)
		if below is None:
			kept[i] = True
		else:
			stacked[[i, below]] = True
	return [i for i in np.flatnonzero(kept).tolist() if stacked[i] or overlaps(i, ~kept) is not None]


OVERLAP_LIMIT = 1e-05	# Less than this is only a touch


def is_separated(low_a, high_a, low_b, high_b):
	"""Tell if there is a gap between two bounds in any direction"""
	return ((high_a <= low_b + OVERLAP_LIMIT) | (high_b <= low_a + OVERLAP_LIMIT)).any(axis=-1)


def triangles_overlap(a, b):
	"""Tell if any of the triangles a overlaps any of b. Both are arrays with the coordinates of n triangles: n x 3 x 2."""
	a, b = (
		t[~is_separated(t.min(axis=1), t.max(axis=1), other.min(axis=(0, 1)), other.max(axis=(0, 1)))]
		for t, other in ((a, b), (b, a)))
	if not len(a) or not len(b):
		return False

	# For each triangle of b, the range of those of a that could be next to it, along the longest side of the area
	axis = np.argmax(np.ptp(b, axis=(0, 1)))
	low = a[:, :, axis].min(axis=1)
	order = np.argsort(low)
	a, low = a[order], low[order]
	width = np.ptp(a[:, :, axis], axis=1).max()
	first = np.searchsorted(low, b[:, :, axis].min(axis=1) - width)
	last = np.searchsorted(low, b[:, :, axis].max(axis=1))
	pair_end = np.cumsum(last - first)

	# Most overlaps are found among the first pairs, so begin with a few
	start, count = 0, 256
	while start < pair_end[-1]:
		pair = np.arange(start, min(start + count, pair_end[-1]))
		in_b = np.searchsorted(pair_end, pair, side='right')
		in_a = last[in_b] - (pair_end[in_b] - pair)
		t, u = a[in_a], b[in_b]
		near = ~is_separated(t.min(axis=1), t.max(axis=1), u.min(axis=1), u.max(axis=1))
		if pairs_overlap(t[near], u[near]).any():
			return True
		start, count = start + count, min(count * 8, 1 << 16)
	return False


def pairs_overlap(a, b):
	"""Tell which pairs of triangles overlap: those that can't be separated along any of their edges"""
	overlap = np.ones(len(a), bool)
	for triangles in (a, b):
		for i in range(3):
			edge = triangles[:, i] - triangles[:, i - 1]
			length = np.hypot(*edge.T)
			normal = np.column_stack((-edge[:, 1], edge[:, 0])) / np.where(length > 0, length, 1)[:, None]
			along_a, along_b = (np.einsum('ij,ikj->ik', normal, t) for t in (a, b))
			overlap &= (length == 0) | ~is_separated(*(
				limit(axis=1, keepdims=True) for along in (along_a, along_b) for limit in (along.min, along.max)))
	return overlap
