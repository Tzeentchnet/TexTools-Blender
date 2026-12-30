import bpy
import bmesh

from itertools import combinations
from mathutils import Vector
from ..settings import tt_settings
from ..utilities import utilities_uv

LONGEST_MOVE = 6.0	# At a pointed corner, as a multiple of the distance that an edge moves
SMALLEST_FACE = 0.25	# A face keeps at least this part of its size


class op(bpy.types.Operator):
	bl_idname = "uv.textools_edge_split_bevel"
	bl_label = "Split Sharp Edges"
	bl_description = "Open a gap in the UVs at the selected sharp edges, as wide as the Padding"
	bl_options = {'REGISTER', 'UNDO'}

	padding: bpy.props.IntProperty(
		name="Padding", description="Width of the gap in pixels. It starts with the Padding of the TexTools panel", default=4, min=1, max=256)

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
		return True

	def execute(self, context):
		if not self.properties.is_property_set('padding'):
			self.padding = tt_settings().padding

		if context.scene.tool_settings.use_uv_select_sync:
			is_selected = lambda loop: loop.edge.select
		else:
			is_selected = lambda loop: loop.uv_select_edge and loop.face.select

		split = narrow = 0
		for obj in utilities_uv.selected_unique_objects_in_mode_with_uv():
			bm = bmesh.from_edit_mesh(obj.data)
			edges, narrow_edges = split_sharp_edges(bm, bm.loops.layers.uv.verify(), tt_settings().size, self.padding, is_selected)
			if edges:
				bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
			split += len(edges)
			narrow += len(narrow_edges)

		if not split:
			self.report({'INFO'}, "Nothing to split: select edges that are marked as sharp and joined in the UVs")
			return {'CANCELLED'}
		if narrow:
			self.report({'WARNING'}, f"The gap is narrower at {narrow} of {split} edges, because their faces are too small")
		return {'FINISHED'}



def split_sharp_edges(bm, uv_layer, size, padding, is_selected):
	"""Move the UVs on both sides of the sharp edges apart, by half of the padding each.
	Returns the edges that are split now, and the ones among them with a narrower gap."""
	def get_uv(loop):
		uv = loop[uv_layer].uv
		return Vector((uv.x * size[0], uv.y * size[1]))	# In pixels, for the same gap in all directions

	sharp = {edge for edge in bm.edges if not edge.smooth and any(is_selected(loop) for loop in edge.link_loops)}
	split = {edge for edge in sharp if is_joined(edge, uv_layer, get_uv)}

	# The corners on one side of an edge move together
	side_of, moves = {}, []
	for vert in {vert for edge in split for vert in edge.verts}:
		for side in get_sides(vert, sharp, uv_layer):
			move = get_move(side, split, get_uv)
			if move:
				side_of.update(dict.fromkeys(side, len(moves)))
				moves.append(move * padding / 2)

	# Move less where a face would become too small or flip
	scales = [1.0] * len(moves)
	uvs = {loop: get_uv(loop) for face in {loop.face for loop in side_of} for loop in face.loops}
	new_uvs = dict(uvs)
	faces = {loop.face for loop in side_of}
	for _ in range(30):
		for face in faces:
			for loop in face.loops:
				if loop in side_of:
					new_uvs[loop] = uvs[loop] + moves[side_of[loop]] * scales[side_of[loop]]
		sides = {side_of[loop] for face in faces if is_too_small(face, uvs, new_uvs) for loop in face.loops if loop in side_of}
		if not sides:
			break
		for side in sides:
			scales[side] *= 0.8
		faces = {loop.face for loop, side in side_of.items() if side in sides}

	for loop in side_of:
		loop[uv_layer].uv = new_uvs[loop].x / size[0], new_uvs[loop].y / size[1]

	narrow_corners = {loop for loop, side in side_of.items() if scales[side] < 1}
	narrow = {edge for edge in split for loop in edge.link_loops if loop in narrow_corners or loop.link_loop_next in narrow_corners}
	return split, narrow


def get_corner(loop, vert):
	"""The corner of the loop's face at one of the two ends of the loop's edge"""
	return loop if loop.vert == vert else loop.link_loop_next


def is_same_uv(a, b, uv_layer):
	a, b = a[uv_layer].uv, b[uv_layer].uv
	return max(abs(a.x - b.x), abs(a.y - b.y)) < utilities_uv.UV_CONNECT_LIMIT


def is_joined(edge, uv_layer, get_uv):
	"""Whether two faces lie on different sides of the edge in the UVs"""
	return any(
		all(is_same_uv(get_corner(a, vert), get_corner(b, vert), uv_layer) for vert in edge.verts)
		and get_normal(a, get_uv).dot(get_normal(b, get_uv)) < 0
		for a, b in combinations(edge.link_loops, 2))


def get_normal(loop, get_uv):
	"""Direction from the loop's edge into its face. Zero if there is none."""
	corners = [get_uv(corner) for corner in loop.face.loops]
	area = sum(a.cross(b) for a, b in zip(corners, corners[1:] + corners[:1]))
	along = get_uv(loop.link_loop_next) - get_uv(loop)
	return Vector((-along.y, along.x)).normalized() * ((area > 0) - (area < 0))


def get_sides(vert, sharp, uv_layer):
	"""Groups of corners at a vertex that are joined in the UVs, without crossing a sharp edge"""
	remaining = dict.fromkeys(vert.link_loops)
	while remaining:
		stack = [remaining.popitem()[0]]
		side = []
		while stack:
			corner = stack.pop()
			side.append(corner)
			for edge in {corner.edge, corner.link_loop_prev.edge} - sharp:
				for loop in edge.link_loops:
					other = get_corner(loop, vert)
					if other in remaining and is_same_uv(corner, other, uv_layer):
						del remaining[other]
						stack.append(other)
		yield side


def get_move(side, split, get_uv):
	"""Direction and distance in which a side of a vertex moves, for its edges to move by 1. None if it stays in place."""
	normals = []
	borders = []	# Directions of the other edges where the side ends
	for corner in side:
		for loop, end in ((corner, corner.link_loop_next), (corner.link_loop_prev, corner.link_loop_prev)):
			if loop.edge in split:
				normals.append(get_normal(loop, get_uv))
			elif sum(other in side for other in corner.vert.link_loops if loop.edge in (other.edge, other.link_loop_prev.edge)) == 1:
				borders.append((get_uv(end) - get_uv(corner)).normalized())

	direction = sum(normals, Vector((0, 0)))
	if direction.length < 0.01:
		return None	# No edge here, or the end of a line: both sides of the same edge
	direction.normalize()
	if len(normals) == 1 and len(borders) == 1 and borders[0].dot(direction) > 0.3:
		direction = borders[0]	# Slide along the outline of the island, to keep its shape
	return direction * min(1 / max(direction.dot(normals[0]), 0.01), LONGEST_MOVE)


def is_too_small(face, uvs, new_uvs):
	"""Whether a corner of the face lost too much of its area or flipped"""
	for loop in face.loops:
		(area, reference), (new_area, _) = (get_corner_area(loop, positions) for positions in (uvs, new_uvs))
		if abs(area) > 0.05 * reference and new_area / area < SMALLEST_FACE:
			return True
	return False


def get_corner_area(loop, positions):
	"""Signed area of the corner, and its largest value for edges of this length"""
	a = positions[loop.link_loop_next] - positions[loop]
	b = positions[loop.link_loop_prev] - positions[loop]
	return a.cross(b), a.length * b.length
