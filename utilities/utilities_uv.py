import bpy
import bmesh
import math
import mathutils
import numpy as np

from collections import defaultdict
from contextlib import contextmanager
from mathutils import Vector
from .. import settings
from . import utilities_ui


precision = 5


# With UV Sync Selection disabled, the UV selection lives in three flags that have to agree with each other:
# BMLoop.uv_select_vert, BMLoop.uv_select_edge and BMFace.uv_select.
# Use BMFace.uv_select_set() and BMLoop.uv_select_edge_set() to select, as they also set the flags of the parts.


def face_selection_test():
	"""Returns a function that tells if a UV face is entirely selected, with UV Sync Selection disabled"""
	mode = bpy.context.scene.tool_settings.uv_select_mode
	if mode == 'VERTEX':
		return lambda face: face.uv_select or all(l.uv_select_vert for l in face.loops)
	if mode == 'EDGE':
		return lambda face: face.uv_select or all(l.uv_select_edge for l in face.loops)
	# All the UV vertices of an unselected face may be selected here, as it shares them with its selected neighbours
	return lambda face: face.uv_select


def set_selected_faces(faces):
	"""Select the UVs of the faces, but not the ones of the neighbours that are in the same place"""
	for face in faces:
		face.uv_select_set(True)


def select_uv_faces(bm, faces):
	"""Select the UVs of the faces as if they had been picked in the UV Editor, thus respecting its Sticky Selection Mode"""
	uv_select(bm, faces=faces)


def uv_select(bm, **elements):
	"""Select UV elements like the UV Editor. Accepts loop_verts, loop_edges and faces.

	Don't use uv_select_flush_shared() to add the UVs at the same place: it gives wrong results in Blender 5.2 and 5.3."""
	sync_valid = bm.uv_select_sync_valid
	bm.uv_select_sync_valid = True	# Requirement of uv_select_foreach_set(), even if UV Sync Selection is disabled
	bm.uv_select_foreach_set(True, sticky_select_mode=bpy.context.scene.tool_settings.uv_sticky_select_mode, **elements)
	bm.uv_select_sync_valid = sync_valid


def get_cursor_location(space):
	"""Returns the 2D Cursor location in UV units, also when the editor is set to display Pixel Coordinates"""
	location = Vector(space.cursor_location)
	if not space.uv_editor.show_pixel_coords:
		return location
	size = tuple(space.image.size) if space.image else (0, 0)
	if 0 in size:
		size = (256, 256)	# Blender's fallback when there's no image
	return Vector((location.x / size[0], location.y / size[1]))


def multi_object_loop(func, *args, need_results=False, **kwargs):
	selected_obs = [ob for ob in bpy.context.selected_objects if ob.type == 'MESH']
	preactiv_name = None
	if bpy.context.view_layer.objects.active:
		preactiv_name = bpy.context.view_layer.objects.active.name
	if not selected_obs:
		if bpy.data.objects[preactiv_name] not in selected_obs:
			selected_obs.append(bpy.data.objects[preactiv_name])

	if len(selected_obs) == 1:
		bpy.context.view_layer.objects.active = selected_obs[0]
		if not need_results:
			func(*args, **kwargs)
			if bpy.data.objects[preactiv_name]:
				bpy.context.view_layer.objects.active = bpy.data.objects[preactiv_name]
		else:
			result = func(*args, **kwargs)
			results = [result]
			if bpy.data.objects[preactiv_name]:
				bpy.context.view_layer.objects.active = bpy.data.objects[preactiv_name]
			return results

	else:
		premode = bpy.context.active_object.mode

		bpy.ops.object.mode_set(mode='EDIT', toggle=False)
		unique_selected_obs = [ob for ob in bpy.context.objects_in_mode_unique_data if ob.type == 'MESH' and ob.select_get()]
		bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
		bpy.ops.object.select_all(action='DESELECT')

		if need_results:
			results = []

		for ob in unique_selected_obs:
			bpy.context.view_layer.objects.active = ob
			bpy.ops.object.mode_set(mode='EDIT', toggle=False)
			if "ob_num" in kwargs:
				print("Operating on object " + str(kwargs["ob_num"]))
			if need_results:
				result = func(*args, **kwargs)
				# if result:
				results.append(result)
			else:
				func(*args, **kwargs)
			if "ob_num" in kwargs:
				kwargs["ob_num"] += 1
			bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
			bpy.ops.object.select_all(action='DESELECT')

		for ob in selected_obs:
			ob.select_set(True)

		bpy.context.view_layer.objects.active = bpy.data.objects[preactiv_name]
		bpy.ops.object.mode_set(mode=premode)

		if need_results:
			return results


def selection_store(bm=None, uv_layers=None, return_selected_UV_faces=False, return_selected_faces_loops=False):
	if bm is None:
		bm = bmesh.from_edit_mesh(bpy.context.active_object.data)

	settings.use_uv_sync = bpy.context.scene.tool_settings.use_uv_select_sync
	settings.selection_uv_mode = bpy.context.scene.tool_settings.uv_select_mode

	contextViewUV = utilities_ui.GetContextViewUV()
	if contextViewUV:
		settings.selection_uv_pivot = contextViewUV['area'].spaces[0].pivot_point
		settings.selection_uv_pivot_pos = contextViewUV['area'].spaces[0].cursor_location.copy()

	# Clear previous selection
	settings.selection_vert_indexies.clear()
	settings.selection_edge_indexies.clear()
	settings.selection_face_indexies.clear()
	settings.selection_uv_verts.clear()
	settings.selection_uv_edges.clear()
	settings.selection_uv_faces.clear()
	settings.seam_edges.clear()

	settings.selection_mode = tuple(bpy.context.scene.tool_settings.mesh_select_mode)

	if settings.selection_mode[0]:
		for vert in bm.verts:
			if vert.select:
				settings.selection_vert_indexies.add(vert.index)
	if settings.selection_mode[1]:
		for edge in bm.edges:
			if edge.select:
				settings.selection_edge_indexies.add(edge.index)

	is_face_selected = face_selection_test()
	selected_faces = set()
	selected_faces_loops = {}

	for face in bm.faces:
		if face.select:
			settings.selection_face_indexies.add(face.index)
		if face.uv_select:
			settings.selection_uv_faces.add(face.index)

		face_selected_loops = []
		for i, loop in enumerate(face.loops):
			if loop.edge.seam:
				settings.seam_edges.add(loop.edge)
			if loop.uv_select_edge:
				settings.selection_uv_edges.add((face.index, i))
			if loop.uv_select_vert:
				settings.selection_uv_verts.add((face.index, i))
				face_selected_loops.append(loop)

		if face.select:
			if is_face_selected(face):
				selected_faces.add(face)
			if face_selected_loops:
				selected_faces_loops[face] = face_selected_loops

	if return_selected_UV_faces:
		return selected_faces
	elif return_selected_faces_loops:
		return selected_faces_loops


def selection_restore(bm=None, uv_layers=None, restore_seams=False):
	mode = bpy.context.object.mode
	if mode != 'EDIT':
		bpy.ops.object.mode_set(mode='EDIT')
	if bm is None:
		bm = bmesh.from_edit_mesh(bpy.context.active_object.data)

	bpy.context.scene.tool_settings.use_uv_select_sync = settings.use_uv_sync
	bpy.context.scene.tool_settings.uv_select_mode = settings.selection_uv_mode

	contextViewUV = utilities_ui.GetContextViewUV()
	if contextViewUV:
		contextViewUV['area'].spaces[0].pivot_point = settings.selection_uv_pivot
		contextViewUV['area'].spaces[0].cursor_location = settings.selection_uv_pivot_pos

	# Restore seams
	if restore_seams:
		set_seams(bm, settings.seam_edges)

	bpy.ops.mesh.select_all(action='DESELECT')

	# Selection Mode
	bpy.context.scene.tool_settings.mesh_select_mode = settings.selection_mode
	
	if settings.selection_mode[0]:
		bm.verts.ensure_lookup_table()
		for index in settings.selection_vert_indexies:
			if index < len(bm.verts):
				bm.verts[index].select = True
	if settings.selection_mode[1]:
		bm.edges.ensure_lookup_table()
		for index in settings.selection_edge_indexies:
			if index < len(bm.edges):
				bm.edges[index].select = True
	bm.faces.ensure_lookup_table()
	for index in settings.selection_face_indexies:
		if index < len(bm.faces):
			bm.faces[index].select = True

	# UV selection
	for face in bm.faces:
		face.uv_select = face.index in settings.selection_uv_faces
		for i, loop in enumerate(face.loops):
			loop.uv_select_vert = (face.index, i) in settings.selection_uv_verts
			loop.uv_select_edge = (face.index, i) in settings.selection_uv_edges

	bpy.context.view_layer.update()
	bpy.ops.object.mode_set(mode=mode)


@contextmanager
def mesh_selection(select_type, *objects):
	"""Edit Mode with vertex, edge, or face selection, for tools that select parts of the mesh themselves.
	Restores the mode and the selection at the end. Needs all the objects that are in Edit Mode."""
	tool_settings = bpy.context.scene.tool_settings
	previous_mode, select_mode = objects[0].mode, tuple(tool_settings.mesh_select_mode)
	bpy.ops.object.mode_set(mode='EDIT')

	def get_elements(obj):
		bm = bmesh.from_edit_mesh(obj.data)
		for elements in (bm.verts, bm.edges, bm.faces):
			elements.ensure_lookup_table()
			elements.index_update()
		return bm, {bmesh.types.BMVert: bm.verts, bmesh.types.BMEdge: bm.edges, bmesh.types.BMFace: bm.faces}

	selections = []
	for obj in objects:
		bm, elements_by_type = get_elements(obj)
		selected = {kind: [element.index for element in elements if element.select] for kind, elements in elements_by_type.items()}
		selections.append((obj, selected, [(type(element), element.index) for element in bm.select_history]))
	bpy.ops.mesh.select_mode(use_extend=False, use_expand=False, type=select_type)
	try:
		yield
	finally:
		bpy.ops.object.mode_set(mode='EDIT')
		bpy.ops.mesh.select_all(action='DESELECT')
		tool_settings.mesh_select_mode = select_mode
		for obj, selected, history in selections:
			bm, elements_by_type = get_elements(obj)
			for kind, indices in selected.items():
				for index in indices:
					elements_by_type[kind][index].select_set(True)
			bm.select_flush_mode()
			for kind, index in history:
				bm.select_history.add(elements_by_type[kind][index])
			bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
		bpy.ops.object.mode_set(mode=previous_mode)


def set_seams(bm, seam_edges):
	"""Mark the given edges as seams, and only them.

	Blender's Mark Seam operator would unwrap all the islands again if Live Unwrap is enabled in the 3D View."""
	for edge in bm.edges:
		edge.seam = edge in seam_edges


def selected_unique_objects_in_mode_with_uv():
	return [obj for obj in bpy.context.objects_in_mode_unique_data if obj.type == 'MESH' and obj.data.uv_layers]


def get_UDIM_tile_coords(obj):
	udim_tile = 1001
	column = row = 0

	if bpy.context.scene.texToolsSettings.UDIMs_source == 'OBJECT':
		if obj and obj.type == 'MESH' and obj.data.uv_layers:
			for i in range(len(obj.material_slots)):
				slot = obj.material_slots[i]
				if slot.material:
					nodes = slot.material.node_tree.nodes
					if nodes:
						for node in nodes:
							if (node.type == 'TEX_IMAGE') and node.image and (node.image.source == 'TILED'):
								udim_tile = node.image.tiles.active.number
								break
				else:
					continue
				break
	else:
		image = getattr(bpy.context.space_data, 'image', None)	# There's none when launched from the 3D View
		if image and image.tiles.active:
			udim_tile = image.tiles.active.number

	if udim_tile != 1001:
		column = int(str(udim_tile - 1)[-1])
		if udim_tile > 1010:
			row = int(str(udim_tile - 1001)[0:-1])

	return udim_tile, column, row


def get_UDIM_tiles(objs):
	tiles = set()
	for obj in objs:
		for i in range(len(obj.material_slots)):
			slot = obj.material_slots[i]
			if slot.material:
				nodes = slot.material.node_tree.nodes
				if nodes:
					for node in nodes:
						if node.type == 'TEX_IMAGE' and node.image and node.image.source == 'TILED':
							tiles.update({tile.number for tile in node.image.tiles})
	return tiles


def translate_island(island, uv_layer, delta):
	for face in island:
		for loop in face.loops:
			loop[uv_layer].uv += delta


def rotate_island(island, uv_layer=None, angle=0, pivot=None):
	"""Rotate a list of faces by angle (in radians) around a center"""
	if abs(angle) < 1e-05:
		return False

	rot_matrix = mathutils.Matrix.Rotation(-angle, 2)
	if uv_layer is None:
		me = bpy.context.active_object.data
		bm = bmesh.from_edit_mesh(me)
		uv_layer = bm.loops.layers.uv.verify()
	if pivot:
		for face in island:
			for loop in face.loops:
				uv = loop[uv_layer]
				uv.uv = rot_matrix @ (uv.uv - pivot) + pivot
		return True

	for face in island:
		for loop in face.loops:
			uv = loop[uv_layer]
			uv.uv = uv.uv @ rot_matrix
	return True

def scale_island(island, uv_layer, scale, pivot):
	"""Scale a list of faces by 'scale_x, scale_y'. """
	for face in island:
		for loop in face.loops:
			loop[uv_layer].uv = (loop[uv_layer].uv - pivot) * scale + pivot


def get_selected_uv_faces(bm, uv_layers, rtype: 'list | set | iter' = list):
	"""Returns selected mesh faces of selected UV's"""
	if bpy.context.scene.tool_settings.use_uv_select_sync:
		faces = (f for f in bm.faces if f.select)
	else:
		is_face_selected = face_selection_test()
		faces = (f for f in bm.faces if f.select and is_face_selected(f))
	if rtype is iter:
		return faces
	if rtype in (list, set):
		return rtype(faces)

	raise NotImplementedError(f'{rtype} is an invalid keyword argument for get_selected_uv_faces(), expect: list, set, iter')


def get_vert_to_uv(bm, uv_layers):
	vert_to_uv = {}
	for face in bm.faces:
		for loop in face.loops:
			vert = loop.vert
			uv = loop[uv_layers]
			if vert not in vert_to_uv:
				vert_to_uv[vert] = [uv]
			else:
				vert_to_uv[vert].append(uv)
	return vert_to_uv


def get_uv_to_vert(bm, uv_layers):
	uv_to_vert = {}
	for face in bm.faces:
		for loop in face.loops:
			vert = loop.vert
			uv = loop[uv_layers]
			if uv not in uv_to_vert:
				uv_to_vert[uv] = vert
	return uv_to_vert


def get_center(group, bm, uv_layers, are_loops=False):
	n = 0
	total = Vector((0.0, 0.0))

	if not are_loops:
		for face in group:
			for loop in face.loops:
				total += loop[uv_layers].uv
				n += 1
	else:
		for loop in group:
			total += loop[uv_layers].uv
			n += 1

	return total / n


UV_CONNECT_LIMIT = 0.0001	# Same limit as Blender's (STD_UV_CONNECT_LIMIT)


class Corners:
	"""The face corners (loops) of a BMesh as NumPy arrays, in the order of its faces.

	In Edit Mode, UVs can't be read in bulk. Going through a temporary mesh is still many times faster than a Python loop."""

	def __init__(self, bm, uv_layers, triangles=False):
		bm.faces.index_update()
		mesh = bpy.data.meshes.new("TexTools Corners")
		try:
			bm.to_mesh(mesh)
			count = len(mesh.loops)
			self.uv = np.empty((count, 2), np.float32)
			mesh.uv_layers[uv_layers.name].uv.foreach_get("vector", self.uv.ravel())
			self.vert = np.empty(count, np.int32)
			mesh.attributes[".corner_vert"].data.foreach_get("value", self.vert)
			self.edge = np.empty(count, np.int32)
			mesh.attributes[".corner_edge"].data.foreach_get("value", self.edge)
			start = np.empty(len(mesh.polygons), np.int32)
			mesh.polygons.foreach_get("loop_start", start)
			if triangles:
				mesh.calc_loop_triangles()
				self.triangles = np.empty((len(mesh.loop_triangles), 3), np.int32)
				mesh.loop_triangles.foreach_get("loops", self.triangles.ravel())
		finally:
			bpy.data.meshes.remove(mesh)

		self.face_count = len(start)
		# Face of each corner, and the corner that follows it in that face
		self.face = np.repeat(np.arange(self.face_count), np.diff(start, append=count))
		self.next = np.arange(1, count + 1)
		self.next[start[1:] - 1] = start[:-1]
		if count:
			self.next[-1] = start[-1]

	def of_faces(self, faces):
		"""Corners of the given faces"""
		chosen = np.zeros(self.face_count, bool)
		chosen[[face.index for face in faces]] = True
		return np.flatnonzero(chosen[self.face])

	def is_connected(self, a, b):
		"""Tell which pairs of corners have the same UV coordinates"""
		return (np.abs(self.uv[a] - self.uv[b]) < UV_CONNECT_LIMIT).all(axis=1)

	def edge_sides(self, corners):
		"""Find the mesh edges between the faces of the given corners.

		A corner stands for the edge that leads to the next corner. Returns the corners on both sides of the edges."""
		a, b = pairs_with_same_value(self.edge[corners])
		return corners[a], corners[b]

	def edge_ends(self, a, b):
		"""For the corners on both sides of mesh edges, returns the pairs of corners at the first and at the second end"""
		a_end, b_end = self.next[a], self.next[b]
		opposite = self.vert[a] != self.vert[b]		# The usual case, unless one of the faces is flipped
		return (a, np.where(opposite, b_end, b)), (a_end, np.where(opposite, b, b_end))

	def uv_edge_ends(self, corners):
		"""The edge_ends() of the given corners, only where the faces are connected in the UV map too"""
		start, end = self.edge_ends(*self.edge_sides(corners))
		connected = self.is_connected(*start) & self.is_connected(*end)
		return tuple(a[connected] for a in start), tuple(a[connected] for a in end)

	def uv_verts(self, corners):
		"""Pairs of the given corners that share a UV vertex. All of them can be reached through these pairs."""
		u, v = self.uv[corners].T
		corners = corners[np.lexsort((v, u, self.vert[corners]))]
		same_vert = self.vert[corners[:-1]] == self.vert[corners[1:]]
		same = same_vert & (self.uv[corners[:-1]] == self.uv[corners[1:]]).all(axis=1)
		pairs = [(corners[:-1][same], corners[1:][same])]

		# Different coordinates within the limit: compare each one with those that follow it
		unique = corners[np.concatenate(([True], ~same))] if len(corners) else corners
		first, step = np.arange(len(unique)), 1
		while True:
			first = first[first + step < len(unique)]
			a, b = unique[first], unique[first + step]
			near = (self.vert[a] == self.vert[b]) & (self.uv[b, 0] - self.uv[a, 0] < UV_CONNECT_LIMIT)
			if not near.any():
				break
			first, a, b = first[near], a[near], b[near]
			connected = self.is_connected(a, b)
			pairs.append((a[connected], b[connected]))
			step += 1
		return tuple(np.concatenate(side) for side in zip(*pairs))


def pairs_with_same_value(values):
	"""Returns the index pairs of all the elements that have the same value"""
	order = np.argsort(values, kind='stable')
	values = values[order]
	pairs = [(order[:0], order[:0])]
	first, step = np.arange(len(values)), 1
	while True:
		first = first[first + step < len(values)]
		first = first[values[first] == values[first + step]]
		if not len(first):
			break
		pairs.append((order[first], order[first + step]))
		step += 1
	return tuple(np.concatenate(side) for side in zip(*pairs))


def connected_groups(count, a, b):
	"""Join the elements 0 to count-1 through the pairs (a, b). Returns the lowest element of its group for each one."""
	group = np.arange(count)
	while True:
		group_a, group_b = group[a], group[b]
		apart = group_a != group_b
		if not apart.any():
			return group
		a, b, group_a, group_b = a[apart], b[apart], group_a[apart], group_b[apart]
		np.minimum.at(group, np.maximum(group_a, group_b), np.minimum(group_a, group_b))
		while True:		# Lead every element directly to the lowest one
			lowest = group[group]
			if np.array_equal(lowest, group):
				break
			group = lowest


def group_faces(faces, groups):
	"""Returns a set of faces per group, sorted by the first face of each one"""
	islands = defaultdict(set)
	groups = groups.tolist()
	for face in faces:
		islands[groups[face.index]].add(face)
	return [islands[group] for group in sorted(islands)]


def get_islands(bm, uv_layers, faces):
	"""Returns the groups of faces, among the given ones, that are joined by UV edges"""
	faces = list(faces)
	if not faces:
		return []
	corners = Corners(bm, uv_layers)
	(a, b), _ = corners.uv_edge_ends(corners.of_faces(faces))
	return group_faces(faces, connected_groups(corners.face_count, corners.face[a], corners.face[b]))


def get_linked_groups(bm, corners):
	"""Returns the lowest face of its entire UV island for each face, and -1 for the faces that the UV Editor doesn't show.

	The islands are the same as in Blender's Select Linked, which also joins faces that only share a UV vertex."""
	sync = bpy.context.scene.tool_settings.use_uv_select_sync
	visible = [f for f in bm.faces if not f.hide and (sync or f.select)]
	a, b = corners.uv_verts(corners.of_faces(visible))
	groups = np.full(corners.face_count, -1)
	indices = [f.index for f in visible]
	groups[indices] = connected_groups(corners.face_count, corners.face[a], corners.face[b])[indices]
	return groups


def getSelectionIslands(bm, uv_layers, extend_selection_to_islands=False, selected_faces=None):
	"""Returns the selected faces grouped by the UV island they belong to, or all the faces of these islands"""
	if selected_faces is None:
		selected_faces = get_selected_uv_faces(bm, uv_layers, rtype=set)
	if not selected_faces:
		return []

	groups = get_linked_groups(bm, Corners(bm, uv_layers))
	if extend_selection_to_islands:
		selected_groups = np.unique(groups[[f.index for f in selected_faces]])
		included = (np.isin(groups, selected_groups) & (groups >= 0)).tolist()
		selected_faces = [f for f in bm.faces if included[f.index]]
	return group_faces(selected_faces, groups)


def get_selected_islands(bm, uv_layers, selected=True, extend_selection_to_islands=False):
	sync = bpy.context.scene.tool_settings.use_uv_select_sync

	if selected:
		return get_islands(bm, uv_layers, get_selected_uv_faces(bm, uv_layers))

	islands = get_islands(bm, uv_layers, (f for f in bm.faces if not f.hide and (sync or f.select)))
	if extend_selection_to_islands:
		# Skip the islands that don't have a single selected face.
		selected_faces = get_selected_uv_faces(bm, uv_layers, rtype=set)
		islands = [island for island in islands if not selected_faces.isdisjoint(island)]
	return islands


def find_min_rotate_angle(angle):
	angle = math.degrees(angle)
	x = math.fmod(angle, 90)
	if angle > 45:
		y = 90 - x
		angle = -y if y < x else x
	elif angle < -45:
		y = -90 - x
		angle = -y if y > x else x

	return math.radians(angle)

def calc_min_align_angle(selected_faces, uv_layers):
	points = [l[uv_layers].uv for f in selected_faces for l in f.loops]
	align_angle_pre = mathutils.geometry.box_fit_2d(points)
	return find_min_rotate_angle(align_angle_pre)

def calc_min_align_angle_pt(points):
	align_angle_pre = mathutils.geometry.box_fit_2d(points)
	return find_min_rotate_angle(align_angle_pre)
