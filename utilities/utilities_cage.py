"""Shows in the 3D View where the rays of a bake start, which is the cage, and where they end if their distance is limited.
It also finds out whether the cage has the right size."""

from collections import namedtuple
from contextlib import contextmanager
from functools import lru_cache
from math import ceil, floor, inf, log10, radians

import bpy
import gpu
import numpy as np
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import utilities_bake
from .. import settings
from ..settings import tt_settings


color_cage = 0.1, 0.5, 1, 0.35
color_limit = 1, 0.15, 0.05, 0.45
line_opacity = 0.6

# The normals change the most between them, before a face or an edge of the cage has to be divided to show its real shape
max_angle = radians(10)

max_points = 200000    # More of the high poly takes longer to check, and only matters for a detail with very few vertices
sample_count = 10000    # Points to check that are spread over a surface
max_overlap = 0.01    # Part of a low poly that may be behind other parts, before it counts as a problem
check_delay = 0.3    # Seconds without changes, before the sets are checked

# needed: smallest extrusion with which nothing of the high poly sticks out of the cage
# limit: largest one with which no rays start behind other parts of the low poly
# needs_option: this is only going to work with the Cage option, whose faces have no gaps at the edges and don't cross in grooves
# margin: what has to be added to be safe
# For cage objects, these values are relative to their size, so the present one is 1.
Check = namedtuple('Check', ('needed', 'limit', 'needs_option', 'margin'))

# Text for the panel, below the option, and for the message after a bake
warning_texts = {
	'small': ("Too small for {name}: {value}", "The cage of '{name}' is too small: set Cage Extrusion to {value} or more"),
	'large': ("Too large for {name}: {value}", "The cage of '{name}' reaches other parts: set Cage Extrusion to less than {value}"),
	'conflict': ("{name} needs a cage object", "No Cage Extrusion is right for all of '{name}', because some parts are too close to each other: use a cage object"),
	'option': ("Turn on Cage for {name}", "The flat faces of '{name}' miss some parts: turn on Cage"),
	'object_small': ("{name} sticks out of its cage", "Parts of '{name}' stick out of its cage object"),
	'object_large': ("Cage of {name} is too large", "The cage object of '{name}' reaches other parts"),
	'distance': ("Too short for {name}", "The rays of '{name}' end before the low poly: raise Ray Distance"),
}

batches = {}    # Settings and state of the objects: what has to be drawn for them
checks = {}    # The same for the objects of each bake set: result of the check
selection = None    # Selected objects, and the bake sets that they make
pending = None    # State of the bake sets that are going to be checked, and the sets
handler = None


@contextmanager
def evaluated_mesh(obj):
	evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
	mesh = evaluated.to_mesh()
	try:
		mesh.calc_loop_triangles()
		yield mesh
	finally:
		evaluated.to_mesh_clear()


def get(items, name, size=1, dtype=np.float32):
	values = np.empty(len(items) * size, dtype=dtype)
	items.foreach_get(name, values)
	return values.reshape(-1, size) if size > 1 else values


def read_mesh(obj, use_flat):
	"""Local positions and normals of the corners of each triangle, and of each side of each face"""
	with evaluated_mesh(obj) as mesh:
		vertices = get(mesh.loops, 'vertex_index', dtype=np.int32)
		positions = get(mesh.vertices, 'co', 3)[vertices]
		normals = get(mesh.vertex_normals, 'vector', 3)[vertices]
		triangles = get(mesh.loop_triangles, 'loops', 3, np.int32)

		starts = get(mesh.polygons, 'loop_start', dtype=np.int32)
		totals = get(mesh.polygons, 'loop_total', dtype=np.int32)
		if use_flat:
			is_flat = np.repeat(~get(mesh.polygons, 'use_smooth', dtype=bool), totals)
			normals = np.where(is_flat[:, np.newaxis], np.repeat(get(mesh.polygon_normals, 'vector', 3), totals, axis=0), normals)
		sides = np.stack((np.arange(len(vertices)), np.arange(1, len(vertices) + 1)), axis=1)
		sides[starts + totals - 1, 1] = starts
	return [(positions[corners], normals[corners]) for corners in (triangles, sides)]


def to_world(obj, positions):
	matrix = np.array(obj.matrix_world, dtype=np.float32)
	return positions @ matrix[:3, :3].T + matrix[:3, 3]


def normalize(vectors):
	return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-12)


@lru_cache(maxsize=None)
def divide(corners, count):
	"""Weights of the corners in each point of a divided triangle, or line, and the points of each one of the parts"""
	if corners == 2:
		second = np.arange(count + 1, dtype=np.float32) / count
		return np.stack((1 - second, second), axis=1), np.stack((np.arange(count), np.arange(1, count + 1)), axis=1)

	points = [(i, j) for i in range(count + 1) for j in range(count + 1 - i)]
	numbers = {point: number for number, point in enumerate(points)}
	parts = [((i, j), (i + 1, j), (i, j + 1)) for i, j in points if i + j < count]
	parts += [((i + 1, j), (i + 1, j + 1), (i, j + 1)) for i, j in points if i + j < count - 1]
	weights = np.array([(1 - (i + j) / count, i / count, j / count) for i, j in points], dtype=np.float32)
	return weights, np.array([[numbers[point] for point in part] for part in parts])


def get_rays(corners, directions, get_points):
	"""Start and direction of the rays in the points of each divided triangle or line, and the points of each one of the parts.
	corners, directions: the ones of the corners, and get_points gets the same ones between them"""
	amount = corners.shape[1]
	cosine = np.ones(len(corners), dtype=np.float32)
	for i in range(amount):
		cosine = np.minimum(cosine, (directions[:, i] * directions[:, i - 1]).sum(axis=1))
	counts = np.clip(np.ceil(np.arccos(np.clip(cosine, -1, 1)) / max_angle - 1e-3), 1, 18).astype(int)

	starts, ways, parts, total = [], [], [], 0
	for count in np.unique(counts):
		weights, numbers = divide(amount, int(count))
		start, way = get_points(counts == count, weights)
		parts.append((np.arange(len(start))[:, np.newaxis, np.newaxis] * len(weights) + numbers + total).reshape(-1, amount))
		starts.append(start.reshape(-1, 3))
		ways.append(way.reshape(-1, 3))
		total += len(starts[-1])
	return np.concatenate(starts), np.concatenate(ways), np.concatenate(parts)


def get_cage(obj_low, obj_cage, use_cage, extrusion, ray_distance):
	"""Points, triangles, points of the lines, and lines, of the surface where the rays start, and of the one where they end, or None.
	Blender doesn't tell where they are, so this follows its rules:
	- The rays start at the cage object, and go to the same place of the low poly. The extrusion makes no difference.
	- Without one, the low poly is extruded before its scale is applied. The faces with flat shading move along their own normal,
	unless Blender makes a cage, and the other ones along those of the vertices, without taking sharp edges into account."""
	low = read_mesh(obj_low, not use_cage)
	cage = read_mesh(obj_cage, False) if obj_cage else None
	# Blender refuses to bake with a cage that has other faces, and then there is no place for the rays to go
	is_match = not cage or all(len(first[0]) == len(second[0]) for first, second in zip(cage, low))
	if cage and not is_match:
		low = cage

	surfaces = ([], []) if ray_distance > 0 and is_match else ([],)
	for i, (positions, normals) in enumerate(low):
		if cage:
			goals, corners = to_world(obj_low if is_match else obj_cage, positions), to_world(obj_cage, cage[i][0])

			def get_points(chosen, weights):
				start = weights @ corners[chosen]
				return start, normalize(weights @ goals[chosen] - start)
			# The cage itself has no curves between its corners, only the surface where the rays end does
			directions = normalize(goals - corners) if len(surfaces) > 1 else np.ones_like(corners)
		else:
			corners, directions = positions, normals
			to_normal = np.array(obj_low.matrix_world.to_3x3().inverted_safe(), dtype=np.float32)

			def get_points(chosen, weights):
				way = normalize(weights @ normals[chosen])
				start = to_world(obj_low, weights @ positions[chosen] + way * extrusion)
				return start, -normalize(way @ to_normal)

		if not len(corners):
			return None
		starts, ways, parts = get_rays(corners, directions, get_points)
		if i == 0 and (obj_cage or obj_low).matrix_world.is_negative:
			parts = parts[:, ::-1]
		for surface, distance in zip(surfaces, (0, ray_distance)):
			surface.extend((starts + ways * distance, parts))
	return surfaces


def dot(first, second):
	return (first * second).sum(axis=-1)


def mix(weights, values):
	"""Values between the corners of triangles, with one point for each"""
	return (weights[:, np.newaxis] @ values)[:, 0]


def scatter(corners, count):
	"""Triangles of points that are spread evenly over a surface, and the weights of the corners"""
	areas = np.cumsum(np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1), dtype=np.float64)
	if not len(areas) or not areas[-1] > 0:
		return np.empty(0, dtype=int), np.empty((0, 3), dtype=np.float32)
	places, first, second = np.random.default_rng(0).random((3, count))
	first = np.sqrt(first)
	weights = np.stack((1 - first, first * (1 - second), first * second), axis=1)
	return np.searchsorted(areas, places * areas[-1]), weights.astype(np.float32)


def get_weights(points, corners):
	"""Weights of the corners in a point of each triangle"""
	first, second, way = corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0], points - corners[:, 0]
	a, b, c, d, e = dot(first, first), dot(first, second), dot(second, second), dot(way, first), dot(way, second)
	scale = np.maximum(a * c - b * b, 1e-30)
	weights = np.stack((scale - (c * d - b * e) - (a * e - b * d), c * d - b * e, a * e - b * d), axis=1).clip(0)
	return weights / np.maximum(weights.sum(axis=1, keepdims=True), 1e-30)


def read_points(objects):
	"""World space positions and normals of the vertices of the high poly, and of some points of its faces"""
	points, normals = [], []
	for obj in objects:
		with evaluated_mesh(obj) as mesh:
			positions = to_world(obj, get(mesh.vertices, 'co', 3))
			directions = get(mesh.vertex_normals, 'vector', 3) @ np.array(obj.matrix_world.to_3x3().inverted_safe(), dtype=np.float32)
			corners = get(mesh.loop_triangles, 'vertices', 3, np.int32)
		used = np.zeros(len(positions), dtype=bool)
		used[corners] = True
		triangles, weights = scatter(positions[corners], sample_count // len(objects) + 1)
		for values, results in ((positions, points), (directions, normals)):
			results += values[used], mix(weights, values[corners[triangles]])
	points, normals = np.concatenate(points), np.concatenate(normals)
	step = max(1, ceil(len(points) / max_points))
	return points[::step], normals[::step]


def read_surfaces(objects, use_flat):
	"""World space corners of the triangles of several objects, whose front sides look outwards, and the local corners and normals"""
	surfaces = []
	for obj in objects:
		corners, normals = read_mesh(obj, use_flat)[0]
		if obj.matrix_world.is_negative:
			corners, normals = corners[:, ::-1], normals[:, ::-1]
		surfaces.append((to_world(obj, corners), corners, normals))
	return surfaces


def make_tree(corners):
	return BVHTree.FromPolygons(corners.reshape(-1, 3).tolist(), np.arange(len(corners) * 3).reshape(-1, 3).tolist())


def find_outside(corners, tree, points, normals, tolerance):
	"""Points in front of a surface: their numbers, the nearest place of the surface for each one, its triangle, and its distance.
	The last value tells if there are points on the surface."""
	found = [tree.find_nearest(point) for point in points.tolist()]
	triangles = np.array([place[2] for place in found], dtype=int)
	distances = np.array([place[3] for place in found], dtype=np.float32)
	fronts = normalize(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]))[triangles]
	heights = dot(points - corners[triangles, 0], fronts)
	numbers = np.flatnonzero((distances > tolerance) & (heights > 0.001 * distances))
	places = np.array([found[i][0] for i in numbers], dtype=np.float32).reshape(-1, 3)
	is_touching = bool((distances <= tolerance).any())
	triangles, distances = triangles[numbers], distances[numbers]

	# A detail between two parts can be closer to the other one. If it looks away from that, it belongs to what is behind it.
	for i in np.flatnonzero(dot(points[numbers] - places, normals[numbers]) < 0):
		way = Vector(-normals[numbers[i]])
		place, front, triangle, distance = tree.ray_cast(points[numbers[i]], way, 3 * distances[i])
		if place and front.dot(way) < 0:
			places[i], triangles[i], distances[i] = place, triangle, distance
	return numbers, places, triangles, distances, is_touching


def get_needed(obj_low, use_cage, places, moves, ways, distances):
	"""Smallest extrusion with which the cage gets to all the points, and the numbers of the points where it never does
	places, moves: positions on the low poly, and how far they move with an extrusion of 1
	ways, distances: directions and distances from there to the points"""
	reach = np.linalg.norm(np.array(obj_low.matrix_world.to_3x3()), 2)
	speeds = np.maximum(dot(moves, ways), 0.1 * reach)
	# This would be right if the cage was flat around the points, so the largest ones have to be compared with its real shape
	estimates = distances / speeds
	for _ in range(20):
		extrusion = estimates.max(initial=0)
		if not extrusion:
			break
		points, triangles = get_cage(obj_low, None, use_cage, extrusion, 0)[0][:2]
		tree = BVHTree.FromPolygons(points.tolist(), triangles.tolist())
		chosen = np.flatnonzero(estimates > 0.7 * extrusion)
		heights = 0.8 * extrusion * speeds[chosen]
		starts = places[chosen] + ways[chosen] * heights[:, np.newaxis]
		for i, start, way, height in zip(chosen, starts.tolist(), ways[chosen].tolist(), heights.tolist()):
			distance = tree.ray_cast(start, way, 1.05 * reach * extrusion - height)[3]
			estimates[i] = 0 if distance is None else extrusion * distances[i] / (height + distance)
		if abs(estimates.max() - extrusion) < 0.005 * extrusion:
			break
	return estimates.max(initial=0), np.flatnonzero(estimates == 0)


def get_limit(corners, get_moves, tree, tolerance, count):
	"""Part of the way from a low poly to its cage where other parts begin
	get_moves: returns how far some points move to get there, from their triangles and weights"""
	triangles, weights = scatter(corners, count)
	if not len(triangles):
		return inf
	starts, moves = mix(weights, corners[triangles]), get_moves(triangles, weights)
	lengths = np.maximum(np.linalg.norm(moves, axis=1), 1e-12)
	ways = moves / lengths[:, np.newaxis]
	limits = np.full(len(starts), inf)
	for i, (start, way) in enumerate(zip((starts + tolerance * ways).tolist(), ways.tolist())):
		_, front, _, distance = tree.ray_cast(start, way)
		# If the first thing is a back side, this place is inside of another part, and nobody sees it
		if front and front.dot(way) < 0:
			limits[i] = distance / lengths[i]
	return np.sort(limits)[int(max_overlap * len(limits))]


def check_set(bset, use_cage):
	"""Compare the size of the cage of a bake set with the high poly and the low poly"""
	points, normals = read_points(bset.objects_high + bset.objects_float)
	lows = read_surfaces(bset.objects_low, not use_cage and not bset.objects_cage)
	corners = np.concatenate([low[0] for low in lows])
	if not len(points) or not len(corners):
		return Check(0, inf, False, 0)
	tree = make_tree(corners)
	size = np.ptp(points, axis=0).max()
	tolerance = 1e-5 * size
	count = max(200, sample_count // len(lows))
	numbers, places, triangles, distances, is_touching = find_outside(corners, tree, points, normals, tolerance)
	ends = np.cumsum([len(low[0]) for low in lows])
	owners = np.searchsorted(ends, triangles, side='right')    # The low poly that each point belongs to

	if bset.objects_cage:
		cages = [cage[0] for cage in read_surfaces(bset.objects_cage, False)]
		if [len(cage) for cage in cages] != [len(low[0]) for low in lows]:
			return Check(0, inf, False, 0)    # Blender refuses to bake with it
		needed, limit = 0, inf
		for i, ((low, _, _), cage) in enumerate(zip(lows, cages)):
			chosen = numbers[owners == i]
			if len(chosen) and len(find_outside(cage, make_tree(cage), points[chosen], normals[chosen], tolerance)[0]):
				needed = inf
			limit = min(limit, get_limit(low, lambda triangles, weights: mix(weights, (cage - low)[triangles]), tree, tolerance, count))
		return Check(needed, limit, False, 0)

	ways = (points[numbers] - places) / distances[:, np.newaxis]
	weights = get_weights(places, corners[triangles])
	needed, limit, needs_option, margin = 0, inf, False, 0
	for i, (obj, (low, _, directions)) in enumerate(zip(bset.objects_low, lows)):
		matrix = np.array(obj.matrix_world.to_3x3(), dtype=np.float32).T

		def get_moves(numbers, weights):
			return normalize(mix(weights, directions[numbers])) @ matrix
		chosen = np.flatnonzero(owners == i)
		moves = get_moves(triangles[chosen] - ends[i] + len(low), weights[chosen])
		extrusion, missed = get_needed(obj, use_cage, places[chosen], moves, ways[chosen], distances[chosen])
		if is_touching:
			# Rays that start exactly on the high poly can miss it
			extrusion = max(extrusion, tolerance / max(np.linalg.norm(matrix, 2), 1e-12))
		available = get_limit(low, get_moves, tree, tolerance, count)
		if not use_cage and (available < extrusion or (distances[chosen[missed]] > 0.001 * size).any()):
			# The option makes no difference for smooth faces
			needs_option = needs_option or not np.allclose(directions, read_surfaces([obj], False)[0][2], atol=1e-3)
		needed, limit = max(needed, extrusion), min(limit, available)
		margin = max(margin, 0.0005 * size / max(np.linalg.norm(matrix, 2), 1e-12))
	return Check(needed, limit, needs_option, margin)


def get_check(bset, find=True):
	"""The sets are only checked again when something changes. If find is off, this returns None in that case."""
	use_cage = bpy.context.scene.render.bake.use_cage
	if find:
		# Pending changes would clear the results otherwise, and change the key
		bpy.context.evaluated_depsgraph_get()
	key = get_key(bset, use_cage)
	if key not in checks and find:
		checks[key] = check_set(bset, use_cage)
	return checks.get(key)


def get_key(bset, use_cage):
	return use_cage, *(tuple((obj.session_uid, *(tuple(row) for row in obj.matrix_world)) for obj in getattr(bset, name)) for name in bset.types)


def round_up(value):
	"""With three digits"""
	if not 0 < value < inf:
		return value
	digits = 2 - floor(log10(value))
	return round(ceil(value * 10 ** digits - 1e-6) / 10 ** digits, max(0, digits))


def get_extrusion(check):
	"""Smallest one that is safe"""
	extrusion = check.needed * 1.02 + check.margin
	return round_up(min(extrusion, (check.needed + check.limit) / 2) if check.limit > check.needed else extrusion)


def get_warnings(sets, find=True):
	"""Problems of the present settings: the kind, and the texts for the panel and for a message"""
	extrusion, ray_distance = tt_settings().bake_cage_extrusion, tt_settings().bake_ray_distance
	warnings = []

	def add(kind, value=0):
		warnings.append((kind, *(text.format(name=bset.name, value=f"{value:.3g}") for text in warning_texts[kind])))

	for bset in sets:
		if not bset.objects_low or not bset.objects_high:
			continue
		check = get_check(bset, find)
		if not check:
			continue
		if bset.objects_cage:
			if check.needed > 1:
				add('object_small')
			if check.limit < 1:
				add('object_large')
			continue
		if check.needs_option:
			add('option')
		elif check.limit < check.needed:
			add('conflict')
		if extrusion < check.needed:
			add('small', get_extrusion(check))
		elif extrusion > check.limit >= check.needed:
			add('large', check.limit)
		if 0 < ray_distance < extrusion * min(abs(scale) for obj in bset.objects_low for scale in obj.matrix_world.to_scale()):
			add('distance')
	return warnings


def check_later(sets):
	"""Check the sets when nothing has changed for a moment, because it takes too long to do it each time that something is drawn"""
	global pending
	use_cage = bpy.context.scene.render.bake.use_cage
	keys = [get_key(bset, use_cage) for bset in sets]
	if all(key in checks for key in keys) or pending and pending[0] == keys:
		return
	cancel_check()
	pending = keys, list(sets)
	bpy.app.timers.register(check_pending, first_interval=check_delay)


def cancel_check():
	global pending
	pending = None
	if bpy.app.timers.is_registered(check_pending):
		bpy.app.timers.unregister(check_pending)


def check_pending():
	"""Only one set at a time, so that Blender can respond in between"""
	global pending
	sets = pending[1] if pending else []
	try:
		if sets:
			get_check(sets.pop(0))
	except ReferenceError:  # Some objects have been removed in the meantime
		pass
	redraw('IMAGE_EDITOR')
	# A change can cancel this at any time
	if pending and sets:
		return 0.01
	pending = None


def get_sets():
	"""The selected bake sets that are projected"""
	global selection
	if tt_settings().bake_freeze_selection and settings.sets:
		sets = utilities_bake.validate_sets()
	else:
		key = tt_settings().bake_force, [(obj.session_uid, obj.name) for obj in (*bpy.context.selected_objects, bpy.context.active_object) if obj]
		if not selection or selection[0] != key:
			selection = key, utilities_bake.get_bake_sets()
		sets = selection[1]
	return [bset for bset in sets if bset.objects_low and bset.objects_high]


def get_pairs():
	"""Low poly and cage, if there is one, of the selected bake sets"""
	for bset in get_sets():
		for i, obj_low in enumerate(bset.objects_low):
			yield obj_low, bset.objects_cage[i] if i < len(bset.objects_cage) else None


def get_batches():
	"""The surfaces are only made again when something changes"""
	global batches
	use_cage, extrusion, ray_distance = bpy.context.scene.render.bake.use_cage, tt_settings().bake_cage_extrusion, tt_settings().bake_ray_distance
	previous, batches = batches, {}
	shader = gpu.shader.from_builtin('UNIFORM_COLOR')
	for pair in get_pairs():
		key = use_cage, extrusion, ray_distance, *((obj.session_uid, *(tuple(row) for row in obj.matrix_world)) for obj in pair if obj)
		if key in previous:
			batches[key] = previous[key]
			continue
		batches[key] = [
			[batch_for_shader(shader, kind, {"pos": points.astype(np.float32)}, indices=parts.astype(np.int32)) for kind, points, parts in (
				('TRIS', *surface[:2]), ('LINES', *surface[2:]))]
			for surface in get_cage(*pair, *key[:3]) or ()]
	return batches.values()


def draw():
	if not tt_settings().bake_show_cage or not bpy.context.space_data.overlay.show_overlays:
		return
	surfaces = list(get_batches())
	if not surfaces:
		return
	check_later(get_sets())

	shader = gpu.shader.from_builtin('UNIFORM_COLOR')
	shader.bind()
	gpu.state.blend_set('ALPHA')
	gpu.state.depth_test_set('LESS_EQUAL')
	gpu.state.depth_mask_set(False)
	try:
		# The surface at the back has to be the first one
		for i, color in ((1, color_limit), (0, color_cage)):
			for surface in surfaces:
				if i < len(surface):
					triangles, lines = surface[i]
					gpu.state.face_culling_set('BACK')
					shader.uniform_float("color", color)
					triangles.draw(shader)
					gpu.state.face_culling_set('NONE')
					shader.uniform_float("color", (*color[:3], line_opacity))
					lines.draw(shader)
	finally:
		gpu.state.face_culling_set('NONE')
		gpu.state.depth_mask_set(True)
		gpu.state.depth_test_set('NONE')
		gpu.state.blend_set('NONE')


def redraw(area_type='VIEW_3D'):
	"""Blender doesn't draw the 3D View again when a bake setting changes, or the panel after a check"""
	for window in bpy.context.window_manager.windows:
		for area in window.screen.areas:
			if area.type == area_type:
				area.tag_redraw()


def clear():
	global selection
	batches.clear()
	checks.clear()
	selection = None
	cancel_check()


@persistent
def on_change(_, depsgraph):
	if batches or checks or selection or pending:
		if any(update.is_updated_geometry and isinstance(update.id, (bpy.types.Object, bpy.types.Mesh)) for update in depsgraph.updates):
			clear()


@persistent
def on_load(*_):
	clear()


def register():
	global handler
	handler = bpy.types.SpaceView3D.draw_handler_add(draw, (), 'WINDOW', 'POST_VIEW')
	bpy.app.handlers.depsgraph_update_post.append(on_change)
	for handlers in (bpy.app.handlers.load_pre, bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
		handlers.append(on_load)


def unregister():
	global handler
	if handler:
		bpy.types.SpaceView3D.draw_handler_remove(handler, 'WINDOW')
		handler = None
	for handlers in (
			bpy.app.handlers.depsgraph_update_post, bpy.app.handlers.load_pre, bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
		for function in (on_change, on_load):
			if function in handlers:
				handlers.remove(function)
	clear()
