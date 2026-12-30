import bpy
import bmesh
import numpy as np

from collections import defaultdict
from ..utilities import utilities_uv


precision = 3



class op(bpy.types.Operator):
	bl_idname = "uv.textools_rectify"
	bl_label = "Rectify"
	bl_description = "Align selected UV faces or vertices to rectangular distribution"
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
		if not bpy.context.active_object.data.uv_layers:
			return False
		if context.scene.tool_settings.use_uv_select_sync:
			return False
		return True


	def execute(self, context):
		utilities_uv.multi_object_loop(rectify, self, context)
		return {'FINISHED'}



def rectify(self, context, me=None, bm=None, uv_layers=None):
	if me is None:
		me = bpy.context.active_object.data
		bm = bmesh.from_edit_mesh(me)
		uv_layers = bm.loops.layers.uv.verify()

	faces_loops = {}
	for face in bm.faces:
		if face.select:
			loops = [loop for loop in face.loops if loop.uv_select_vert]
			if loops:
				faces_loops[face] = loops

	# Find selection islands
	islands = utilities_uv.getSelectionIslands(bm, uv_layers, selected_faces=faces_loops.keys())

	for island in islands:
		main(bm, uv_layers, island, faces_loops)

	bmesh.update_edit_mesh(me, loop_triangles=False, destructive=False)



def main(bm, uv_layers, island, faces_loops):
	"""Turn the selected quads into a grid, or align the selected vertices if there is no selected face.

	Returns the selected faces with more or less than four sides, which stay as they are."""
	quads, others, line = [], set(), []
	for face in sorted(island, key=lambda face: face.index):
		loops = faces_loops[face]
		if len(loops) < len(face.loops):
			line.extend(loop[uv_layers] for loop in loops)
		elif len(loops) == 4:
			quads.append(face)
		else:
			others.add(face)

	if quads:
		make_grids(bm, uv_layers, quads)
	elif not others and len(line) > 1:
		align_line(line)
	return others



def align_line(verts):
	vertsDict = defaultdict(list)
	for luv in verts:
		x = round(luv.uv.x, precision)
		y = round(luv.uv.y, precision)
		if luv not in vertsDict[(x, y)]:
			vertsDict[(x, y)].append(luv)

	areLinedX = True
	areLinedY = True
	allowedError = 0.00001
	valX = verts[0].uv.x
	valY = verts[0].uv.y
	for v in verts:
		if abs(valX - v.uv.x) > allowedError:
			areLinedX = False
		if abs(valY - v.uv.y) > allowedError:
			areLinedY = False

	if not (areLinedX or areLinedY):
		verts.sort(key=lambda x: x.uv[0])	#sort by .x
		first = verts[0]
		last = verts[len(verts)-1]

		horizontal = True
		if ((last.uv.x - first.uv.x) > 0.0009):
			slope = (last.uv.y - first.uv.y)/(last.uv.x - first.uv.x)
			if (slope > 1) or (slope <-1):
				horizontal = False
		else:
			horizontal = False

		if horizontal == True:
			#scale to 0 on Y
			for v in verts:
				x = round(v.uv.x, precision)
				y = round(v.uv.y, precision)
				for luv in vertsDict[(x, y)]:
					luv.uv.y = first.uv.y
		else:
			#scale to 0 on X
			verts.sort(key=lambda x: x.uv[1])	#sort by .y
			verts.reverse()	#reverse because y values drop from up to down
			first = verts[0]
			last = verts[len(verts)-1]

			for v in verts:
				x = round(v.uv.x, precision)
				y = round(v.uv.y, precision)
				for luv in vertsDict[(x, y)]:
					luv.uv.x = first.uv.x



def make_grids(bm, uv_layers, quads):
	links = get_links(uv_layers, quads)
	lengths = get_lengths(links)
	remaining = dict.fromkeys(quads)
	while remaining:		# More than once if the quads are only connected through other faces
		start = bm.faces.active if bm.faces.active in remaining else next(iter(remaining))
		loops, grid, directions = get_grid(start, links, lengths)
		uvs = np.array([complex(*loop[uv_layers].uv) for loop in loops]).reshape(-1, 4)
		for loop, uv in zip(loops, fit_grid(grid, directions, uvs).ravel().tolist()):
			loop[uv_layers].uv = uv.real, uv.imag
			remaining.pop(loop.face, None)



def get_links(uv_layers, quads):
	"""For the edge that starts at each corner, find the corner of the next quad that stands for the same edge, or None if the UVs end there"""
	def is_same_uv(a, b):
		a, b = a[uv_layers].uv, b[uv_layers].uv
		return max(abs(a.x - b.x), abs(a.y - b.y)) < utilities_uv.UV_CONNECT_LIMIT

	links = dict.fromkeys(loop for quad in quads for loop in quad.loops)
	for loop in links:
		other = loop.link_loop_radial_next
		if loop.edge.is_manifold and other in links:
			start, end = other, other.link_loop_next
			if start.vert != loop.vert:
				start, end = end, start
			if is_same_uv(loop, start) and is_same_uv(loop.link_loop_next, end):
				links[loop] = other
	return links



def get_lengths(links):
	"""For the edge that starts at each corner, get the average length of all the edges next to each other in its row or column"""
	lengths = {}
	for first in links:
		if first in lengths:
			continue
		row = {first: None}
		waiting = [first]
		while waiting:
			loop = waiting.pop()
			for other in (loop.link_loop_next.link_loop_next, links[loop]):
				if other is not None and other not in row:
					row[other] = None
					waiting.append(other)
		lengths.update(dict.fromkeys(row, sum(loop.edge.calc_length() for loop in row) / len(row)))
	return lengths



def get_grid(start, links, lengths):
	"""Place all the quads that can be reached from the first one next to each other, as rectangles.

	Returns the corners, their positions, and the directions of the edges that start there. The last two are arrays of complex
	numbers with a row for each quad."""
	positions, directions = {}, {}

	def place(loop, position, along, across):
		for direction in (along, across, -along, -across):
			positions[loop], directions[loop] = position, direction
			position += direction * lengths[loop]
			loop = loop.link_loop_next

	place(start.loops[0], 0j, 1 + 0j, 1j)
	quads = [start]
	for quad in quads:		# It gets longer on the way
		for loop in quad.loops:
			other = links[loop]
			if other is None or other in positions:
				continue
			along, across = directions[loop], directions[loop.link_loop_prev]
			if other.vert == loop.vert:		# Only if one of the faces is flipped
				place(other, positions[loop], along, across)
			else:
				place(other, positions[loop.link_loop_next], -along, across)
			quads.append(other.face)
	return list(positions), *(np.array(list(values.values())).reshape(-1, 4) for values in (positions, directions))



def fit_grid(grid, directions, uvs):
	"""Give the grid the size, proportions, position, and direction that the UVs have as a whole, so that no single quad decides about them"""
	def get_edge_lengths(quads):
		return np.abs(np.roll(quads, -1, axis=1) - quads)

	def get_areas(quads):
		return ((quads[:, 2] - quads[:, 0]).conj() * (quads[:, 3] - quads[:, 1])).imag

	# The total length of the edges stays the same in both directions
	is_horizontal = directions.real != 0
	width, height = (
		get_edge_lengths(uvs)[edges].sum() / (get_edge_lengths(grid)[edges].sum() or 1) for edges in (is_horizontal, ~is_horizontal))
	grid = grid.real * width + 1j * grid.imag * height

	# Mirrored UVs stay mirrored
	if (get_areas(grid) * get_areas(uvs)).sum() < 0:
		grid = grid.conj()

	# Turn as little as possible. The small angle makes sure that islands turned by exactly 45 degrees always go the same way.
	center = uvs.mean()
	grid = grid - grid.mean()
	fit = ((uvs - center) * grid.conj()).sum() * complex(1, -0.0001)
	return center + grid * max((1, 1j, -1, -1j), key=lambda turn: (fit * turn.conjugate()).real)
