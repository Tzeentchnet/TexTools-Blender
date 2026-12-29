import bpy
import bmesh
import numpy as np

from collections import defaultdict
from ..utilities import utilities_uv


class op(bpy.types.Operator):
	bl_idname = "uv.textools_stitch"
	bl_label = "Stitch"
	bl_description = "Stitch other Islands to the selection"
	bl_options = {'REGISTER', 'UNDO'}

	@classmethod
	def poll(cls, context):
		if not bpy.context.area or bpy.context.area.ui_type != 'UV':
			return False
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object.mode != 'EDIT':
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		if context.scene.tool_settings.use_uv_select_sync:
			return False
		if not bpy.context.object.data.uv_layers:
			return False
		return True

	def execute(self, context):
		utilities_uv.multi_object_loop(main, self, context)
		return {'FINISHED'}


def main(self, context):
	me = bpy.context.active_object.data
	bm = bmesh.from_edit_mesh(me)
	uv_layers = bm.loops.layers.uv.verify()

	loops = [loop for face in bm.faces for loop in face.loops]
	selected = np.array([loop.uv_select_edge and loop.face.select for loop in loops], bool)
	if not selected.any():
		return

	corners = utilities_uv.Corners(bm, uv_layers)
	island = utilities_uv.get_linked_groups(bm, corners)[corners.face]

	# Mesh edges between two islands that are selected in one of them at least. The first side is the one of the lower island.
	a, b = corners.edge_sides(np.flatnonzero(island >= 0))
	is_border = (island[a] != island[b]) & (selected[a] | selected[b])
	a, b = a[is_border], b[is_border]
	if not len(a):
		return
	a, b = np.where(island[a] < island[b], (a, b), (b, a))
	start, end = corners.edge_ends(a, b)
	selected_islands = np.unique(np.concatenate((island[a[selected[a]]], island[b[selected[b]]]))).tolist()

	# Pairs of corners that have to meet, for each pair of islands
	corners_a, corners_b = np.concatenate((start[0], end[0])), np.concatenate((start[1], end[1]))
	borders, neighbours = {}, defaultdict(list)
	pairs, index = np.unique((island[corners_a], island[corners_b]), axis=1, return_inverse=True)
	for (i, j), rows in zip(pairs.T.tolist(), split_by_index(index.ravel())):
		borders[i, j] = corners_a[rows], corners_b[rows]
		neighbours[i].append(j)
		neighbours[j].append(i)

	groups = JoinedIslands(corners, island, selected_islands)
	for i in selected_islands:
		# Stitch the selected islands to each other before the rest
		for j in sorted(neighbours[i], key=lambda j: (j not in groups.priority, j)):
			border = borders.pop((min(i, j), max(i, j)), None)
			if border:
				groups.join(*(border if i < j else reversed(border)))

	uv = groups.uv
	for corner in groups.moved_corners().tolist():
		loops[corner][uv_layers].uv = uv[corner].real, uv[corner].imag

	is_joined = np.abs((uv[start[0]] - uv[start[1]], uv[end[0]] - uv[end[1]])).max(axis=0) < utilities_uv.UV_CONNECT_LIMIT
	joined_edges = [loops[corner] for corner in np.unique((a[is_joined], b[is_joined])).tolist()]
	for loop in joined_edges:
		loop.edge.seam = False

	# Select the joined edges on both sides. Otherwise, moving the selection would open them again.
	utilities_uv.uv_select(bm, loop_edges=[loop for loop in joined_edges if loop.uv_select_edge])

	bmesh.update_edit_mesh(me, loop_triangles=False, destructive=False)


def split_by_index(index):
	"""Returns an array with the positions of each index"""
	return np.split(np.argsort(index, kind='stable'), np.cumsum(np.bincount(index))[:-1])


class JoinedIslands:
	"""Moves islands next to each other. The joined ones then move as a group."""

	def __init__(self, corners, island, selected_islands):
		self.uv = corners.uv[:, 0] + 1j * corners.uv[:, 1].astype(float)	# Complex numbers are easy to rotate
		self.vert = corners.vert
		self.island = island
		self.sorted_by_vert = np.argsort(corners.vert, kind='stable')
		self.vert_start = np.concatenate(([0], np.cumsum(np.bincount(corners.vert))))

		visible = np.flatnonzero(island >= 0)
		ids, index = np.unique(island[visible], return_inverse=True)
		self.corners_by_island = {i: visible[rows] for i, rows in zip(ids.tolist(), split_by_index(index))}

		self.group = {i: i for i in self.corners_by_island}		# Group of each island
		self.islands = {i: [i] for i in self.corners_by_island}	# Islands of each group
		self.priority = {i: n for n, i in enumerate(selected_islands)}
		self.moved = set()

	def join(self, corners_a, corners_b):
		"""Join the islands of the given corners, so that both lists have the same coordinates"""
		group_a, group_b = (self.group[int(self.island[c[0]])] for c in (corners_a, corners_b))
		if group_a == group_b:
			return	# Already joined at another border. Joining this one too would distort them.

		# The group with the first selected island stays in place
		last = len(self.priority)
		if self.priority.get(group_b, last) < self.priority.get(group_a, last):
			group_a, group_b, corners_a, corners_b = group_b, group_a, corners_b, corners_a

		# Rotate and move the other one to where its border fits best
		uv = self.uv
		target, border = uv[corners_a], uv[corners_b]
		target_center, border_center = target.mean(), border.mean()
		rotation = np.vdot(border - border_center, target - target_center)
		rotation = rotation / abs(rotation) if abs(rotation) > 1e-14 else 1
		moving = np.concatenate([self.corners_by_island[i] for i in self.islands[group_b]])
		uv[moving] = (uv[moving] - border_center) * rotation + target_center

		# Close the remaining gaps, along with the islands that were already joined at the same UV vertices
		for a, b in dict.fromkeys(zip(corners_a.tolist(), corners_b.tolist())):
			vert = self.vert[b]
			at_vert = self.sorted_by_vert[self.vert_start[vert]:self.vert_start[vert + 1]]
			near = at_vert[np.abs(uv[at_vert] - uv[b]) < utilities_uv.UV_CONNECT_LIMIT]
			for corner in near.tolist():
				if self.group.get(int(self.island[corner])) == group_b:
					uv[corner] = uv[a]

		joined = self.islands.pop(group_b)
		self.moved.update(joined)
		self.islands[group_a] += joined
		for i in joined:
			self.group[i] = group_a

	def moved_corners(self):
		return np.concatenate([self.corners_by_island[i] for i in self.moved] or [np.empty(0, int)])
