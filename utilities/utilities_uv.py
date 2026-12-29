import bpy
import bmesh
import math
import mathutils

from mathutils import Vector
from .. import settings
from . import utilities_ui


precision = 5
multi_object_loop_stop = False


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
	sync_valid = bm.uv_select_sync_valid
	bm.uv_select_sync_valid = True	# Requirement of uv_select_foreach_set(), even if UV Sync Selection is disabled
	bm.uv_select_foreach_set(True, faces=faces, sticky_select_mode=bpy.context.scene.tool_settings.uv_sticky_select_mode)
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
		global multi_object_loop_stop
		multi_object_loop_stop = False
		premode = bpy.context.active_object.mode

		bpy.ops.object.mode_set(mode='EDIT', toggle=False)
		unique_selected_obs = [ob for ob in bpy.context.objects_in_mode_unique_data if ob.type == 'MESH' and ob.select_get()]
		bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
		bpy.ops.object.select_all(action='DESELECT')

		if need_results:
			results = []

		for ob in unique_selected_obs:
			if multi_object_loop_stop:
				break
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
		bpy.ops.mesh.select_all(action='SELECT')
		bpy.ops.mesh.mark_seam(clear=True)
		for edge in settings.seam_edges:
			edge.seam = True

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
					if slot.material.use_nodes:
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
				if slot.material.use_nodes:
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


def is_uv_connected(uv_a, uv_b):
	# Same limit as Blender's (STD_UV_CONNECT_LIMIT)
	return uv_a == uv_b or (abs(uv_a.x - uv_b.x) < 0.0001 and abs(uv_a.y - uv_b.y) < 0.0001)


def get_islands(bm, uv_layers, faces):
	"""Returns the groups of faces, among the given ones, that are joined by UV edges"""
	for face in bm.faces:
		face.tag = False
	faces = list(faces)
	for face in faces:
		face.tag = True

	islands = []
	for face in faces:
		if not face.tag:
			continue

		# Tag first element in island (don`t add again)
		face.tag = False
		island = {face}

		# Container collector of island elements
		parts_of_island = [face]

		# Blank list == all faces of the island taken
		while parts_of_island:
			temp = []
			for f in parts_of_island:
				# Running through all the neighboring faces
				for l in f.loops:
					link_face = l.link_loop_radial_next.face
					if not link_face.tag:  # Skip appended
						continue

					for ll in link_face.loops:
						if not ll.face.tag:
							continue
						# If the coordinates of the vertices of adjacent faces on the uv match,
						# then this is part of the island, and we append face to the list
						if not is_uv_connected(ll[uv_layers].uv, l[uv_layers].uv):
							continue
						if is_uv_connected(l.link_loop_next[uv_layers].uv, ll.link_loop_prev[uv_layers].uv) or \
							is_uv_connected(ll.link_loop_next[uv_layers].uv, l.link_loop_prev[uv_layers].uv):  # Skip non-manifold
							temp.append(ll.face)
							ll.face.tag = False

			island.update(temp)
			parts_of_island = temp

		islands.append(island)
	return islands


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


def getLinkedFaces(bm):
	"""Extend the UV selection to entire islands and return their faces"""
	bpy.ops.uv.select_linked()
	return {f for f in bm.faces if f.select and f.loops[0].uv_select_vert}


def getFacesIslands(bm, uv_layers, faces, islands, disordered_island_faces):
	for face in faces:
		if face in disordered_island_faces:
			bpy.ops.uv.select_all(action='DESELECT')
			face.loops[0].uv_select_vert_set(True)

			islandFaces = getLinkedFaces(bm).intersection(disordered_island_faces)
			disordered_island_faces.difference_update(islandFaces)

			islands.append(islandFaces)
			if not disordered_island_faces:
				break


def getSelectionIslands(bm, uv_layers, extend_selection_to_islands=False, selected_faces=None):
	if selected_faces is None:
		selected_faces = get_selected_uv_faces(bm, uv_layers, rtype=set)
	if not selected_faces:
		return []

	# Select islands
	if extend_selection_to_islands:
		disordered_island_faces = getLinkedFaces(bm)
	else:
		disordered_island_faces = selected_faces.copy()

	# Collect UV islands
	islands = []

	getFacesIslands(bm, uv_layers, selected_faces, islands, disordered_island_faces)

	# Restore selection
	bpy.ops.uv.select_all(action='DESELECT')
	set_selected_faces(selected_faces)
	
	return islands


def getSelectedUnselectedIslands(bm, uv_layers, selected_faces, target_faces):
	# Collect selected UV islands
	selected_islands = []
	disordered_islands_selected = getLinkedFaces(bm)
	target_faces.difference_update(disordered_islands_selected)

	getFacesIslands(bm, uv_layers, selected_faces, selected_islands, disordered_islands_selected)

	# Collect target UV islands
	target_islands = []
	bpy.ops.uv.select_all(action='DESELECT')
	for f in target_faces:
		f.loops[0].uv_select_vert_set(True)
	disordered_islands_targets = getLinkedFaces(bm)

	getFacesIslands(bm, uv_layers, target_faces, target_islands, disordered_islands_targets)

	return selected_islands, target_islands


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
