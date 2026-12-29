"""Shows in the 3D View where the rays of a bake start, which is the cage, and where they end if their distance is limited"""

from functools import lru_cache
from math import radians

import bpy
import gpu
import numpy as np
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader

from . import utilities_bake
from .. import settings
from ..settings import tt_settings


color_cage = 0.1, 0.5, 1, 0.35
color_limit = 1, 0.15, 0.05, 0.45
line_opacity = 0.6

# The normals change the most between them, before a face or an edge of the cage has to be divided to show its real shape
max_angle = radians(10)

batches = {}    # Settings and state of the objects: what has to be drawn for them
selection = None    # Selected objects, and the bake sets that they make
handler = None


def read_mesh(obj, use_flat):
	"""World space positions, and local ones and normals of the corners of each triangle, and of each side of each face"""
	evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
	mesh = evaluated.to_mesh()
	try:
		def get(items, name, size=1, dtype=np.float32):
			values = np.empty(len(items) * size, dtype=dtype)
			items.foreach_get(name, values)
			return values.reshape(-1, size) if size > 1 else values

		mesh.calc_loop_triangles()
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
	finally:
		evaluated.to_mesh_clear()
	return [(positions[corners], normals[corners]) for corners in (triangles, sides)]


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
	def to_world(obj, positions):
		matrix = np.array(obj.matrix_world, dtype=np.float32)
		return positions @ matrix[:3, :3].T + matrix[:3, 3]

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


def get_pairs():
	"""Low poly and cage, if there is one, of the selected bake sets that are projected"""
	global selection
	if tt_settings().bake_freeze_selection and settings.sets:
		sets = utilities_bake.validate_sets()
	else:
		key = tt_settings().bake_force, [(obj.session_uid, obj.name) for obj in (*bpy.context.selected_objects, bpy.context.active_object) if obj]
		if not selection or selection[0] != key:
			selection = key, utilities_bake.get_bake_sets()
		sets = selection[1]
	for bset in sets:
		if bset.objects_high:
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


def redraw():
	"""Blender doesn't draw the 3D View again when a bake setting changes"""
	for window in bpy.context.window_manager.windows:
		for area in window.screen.areas:
			if area.type == 'VIEW_3D':
				area.tag_redraw()


def clear():
	global selection
	batches.clear()
	selection = None


@persistent
def on_change(_, depsgraph):
	if batches or selection:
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
