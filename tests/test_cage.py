import math
import os
import types
from unittest import mock

import gpu
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

from harness import *


class CageCase(TestCase):
	SIZE = 40

	def setUp(self):
		super().setUp()
		self.cage = sub('utilities.utilities_cage')
		self.cage.clear()
		scene = bpy.context.scene
		scene.render.engine = 'CYCLES'
		scene.cycles.device = 'CPU'
		scene.cycles.samples = 1
		self.addCleanup(setattr, scene.render.bake, 'use_cage', False)

	def cube(self, name="thing_low", size=1.0, smooth=False, matrix=None):
		bpy.ops.mesh.primitive_cube_add(size=size)
		obj = bpy.context.object
		obj.name = name
		obj.data.polygons.foreach_set('use_smooth', [smooth] * 6)
		if matrix:
			obj.matrix_world = matrix
		bpy.context.view_layer.update()
		return obj

	def link(self, name, verts, faces):
		obj = new_mesh_object(name, verts, faces, [(0, 0)] * sum(len(face) for face in faces))
		bpy.context.view_layer.update()
		return obj

	def bake_pixels(self, low, *high, **options):
		"""World space positions that the rays of the pixels find, with an alpha"""
		image = bpy.data.images.new("positions", self.SIZE, self.SIZE, alpha=True, float_buffer=True, is_data=True)
		image.pixels = [0] * (self.SIZE ** 2 * 4)
		material = new_material("positions")
		node = material.node_tree.nodes.new('ShaderNodeTexImage')
		node.image = image
		material.node_tree.nodes.active = node
		low.data.materials.clear()
		low.data.materials.append(material)
		activate(low, *high, mode='OBJECT')
		bpy.context.view_layer.objects.active = low
		bpy.ops.object.bake(type='POSITION', use_selected_to_active=True, use_clear=False, margin=0, **options)
		pixels = np.array(image.pixels).reshape(-1, 4)
		bpy.data.images.remove(image)
		return pixels

	def ball(self, radius, location, name="thing_high", segments=64):
		points = [(0, 0, 1), (0, 0, -1)] + [
			(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a))
			for a in (math.tau * i / segments for i in range(1, segments // 2)) for b in (math.tau * j / segments for j in range(segments))]
		rings = segments // 2 - 2
		faces = [(0, 2 + j, 2 + (j + 1) % segments) for j in range(segments)]
		faces += [(1, 2 + rings * segments + (j + 1) % segments, 2 + rings * segments + j) for j in range(segments)]
		faces += [tuple(2 + r * segments + j % segments for r, j in ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))) for i in range(rings) for k in range(segments)]
		return self.link(name, [Vector(point) * radius + Vector(location) for point in points], faces)

	def join(self, *objects):
		activate(*objects, mode='OBJECT')
		bpy.context.view_layer.objects.active = objects[0]
		bpy.ops.object.join()
		bpy.context.view_layer.update()
		return objects[0]

	def get_set(self, low, *high, cage=(), floating=()):
		bpy.context.view_layer.update()
		lists = [list(objects) if isinstance(objects, (list, tuple)) else [objects] for objects in (low, cage, high, floating)]
		return sub('utilities.utilities_bake').BakeSet("thing", *lists)


class CageShape(CageCase):
	"""The surfaces have to be where the rays of Blender really start and end."""
	STEP = 0.02

	def shells(self):
		"""Spheres inside each other. Rays towards the center find the first one right after they start."""
		rings, segments = 24, 48
		points = [(0, 0, 1), (0, 0, -1)] + [
			(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a))
			for a in (math.pi * i / rings for i in range(1, rings)) for b in (math.tau * j / segments for j in range(segments))]
		faces = []
		for j in range(segments):
			following = (j + 1) % segments
			faces += [(0, 2 + j, 2 + following), (1, 2 + (rings - 2) * segments + following, 2 + (rings - 2) * segments + j)]
			faces += [tuple(2 + ring * segments + i for ring, i in ((r, j), (r + 1, j), (r + 1, following), (r, following))) for r in range(rings - 2)]
		points = np.array(points)
		radii = np.arange(0.1, 2.2, self.STEP)
		verts = np.concatenate([points * radius for radius in radii])
		return self.link("shells_high", verts.tolist(), [tuple(i + len(points) * shell for i in face) for shell in range(len(radii)) for face in faces])

	def bake(self, low, high, **options):
		pixels = self.bake_pixels(low, high, **options)
		return pixels[pixels[:, 3] > 0][:, :3]

	def check(self, low, extrusion=0.25, use_cage=False, cage=None):
		options = {'cage_object': cage.name} if cage else {}
		found = self.bake(low, self.shells(), use_cage=use_cage or bool(cage), cage_extrusion=extrusion, **options)
		self.assertGreater(len(found), self.SIZE ** 2 / 4)
		points, triangles = self.cage.get_cage(low, cage, use_cage, extrusion, 0)[0][:2]
		tree = BVHTree.FromPolygons(points.tolist(), triangles.tolist())
		distances = np.array([tree.find_nearest(Vector(point))[3] for point in found])
		self.assertLess(np.median(distances), self.STEP)
		# The rays aren't exactly perpendicular to the shells
		self.assertLess(np.quantile(distances, 0.98), 2 * self.STEP)

	def test_shading_and_cage_option(self):
		for smooth in (False, True):
			for use_cage in (False, True):
				with self.subTest(smooth=smooth, use_cage=use_cage):
					self.setUp()
					self.check(self.cube(smooth=smooth), use_cage=use_cage)

	def test_transformed_objects(self):
		"""The extrusion is in the units of the low poly."""
		turn = Euler((0.3, 0.2, 0.5))
		for name, scale, smooth in (('scaled', (1, 0.6, 1.4), False), ('smooth', (1, 0.6, 1.4), True), ('mirrored', (-1.2, 1, 0.7), True)):
			with self.subTest(name=name):
				self.setUp()
				self.check(self.cube(smooth=smooth, matrix=Matrix.LocRotScale((0.05, 0, 0.1), turn, scale)))

	def test_other_meshes(self):
		for name, use_cage in (('modifier', True), ('modifier', False), ('uneven faces', False), ('uneven faces', True), ('sharp edges', False), ('mixed shading', False)):
			with self.subTest(name=name, use_cage=use_cage):
				self.setUp()
				low = self.cube(smooth=name == 'sharp edges')
				if name == 'modifier':
					low.modifiers.new("m", 'BEVEL').width = 0.1
				elif name == 'sharp edges':
					low.data.edges.foreach_set('use_edge_sharp', [True] * 12)
				elif name == 'mixed shading':
					low.data.polygons.foreach_set('use_smooth', [True, False] * 3)
				else:
					for vertex in low.data.vertices:
						vertex.co *= 1 + 0.15 * (vertex.index % 3)
				low.data.update()
				self.check(low, use_cage=use_cage)

	def test_cage_object(self):
		"""It replaces the extrusion."""
		low = self.cube()
		cage = self.cube("thing_cage", matrix=Matrix.LocRotScale((0.05, 0, 0), None, (1.3, 1.6, 1.4)))
		cage.data.vertices[0].co *= 1.2
		cage.data.update()
		for extrusion in (0, 0.3):
			with self.subTest(extrusion=extrusion):
				self.check(low, extrusion, cage=cage)

	def test_ray_distance(self):
		"""A slope shows how far the rays go. The distance is in world units."""
		for scale, with_cage in ((1, False), (2, False), (1, True)):
			with self.subTest(scale=scale, with_cage=with_cage):
				self.setUp()
				bpy.ops.mesh.primitive_plane_add(size=1)
				low = bpy.context.object
				low.scale = [scale] * 3
				cage = None
				if with_cage:
					cage = low.copy()
					cage.data = low.data.copy()
					cage.location.z = 0.4
					bpy.context.scene.collection.objects.link(cage)
				size = scale * 0.6
				slope = self.link("slope", [(-size, -size, 0), (size, -size, 1), (size, size, 1), (-size, size, 0)], [(0, 1, 2, 3)])
				options = {'cage_object': cage.name, 'use_cage': True} if cage else {}
				found = self.bake(low, slope, cage_extrusion=0.4, max_ray_distance=0.25, **options)[:, 2]
				start, end = (surface[0][:, 2] for surface in self.cage.get_cage(low, cage, False, 0.4, 0.25))
				self.assertClose([start.min(), start.max()], [0.4 * scale] * 2, 1e-5)
				self.assertClose([found.max(), found.min()], (start[0], end[0]), 0.04)
				self.assertClose([end.min(), end.max()], [0.4 * scale - 0.25] * 2, 1e-5)

	def test_front_side(self):
		"""Only the side towards the viewer is drawn, also if the object is mirrored."""
		for scale in ((1, 1, 1), (-1, 1, 1), (-1, -1, -1), (1, -2, -1)):
			for with_cage in (False, True):
				with self.subTest(scale=scale, with_cage=with_cage):
					self.setUp()
					low = self.cube(matrix=Matrix.Diagonal((*scale, 1)))
					cage = self.cube("thing_cage", 1.5, matrix=low.matrix_world) if with_cage else None
					for points, triangles, _, _ in self.cage.get_cage(low, cage, True, 0.1, 0.05):
						corners = points[triangles]
						volume = (np.cross(corners[:, 0], corners[:, 1]) * corners[:, 2]).sum() / 6
						self.assertGreater(volume, 0.5)

	def test_lines(self):
		"""They follow the edges of the faces, and also the bulge between the corners."""
		low = self.cube()
		points, _, line_points, lines = self.cage.get_cage(low, None, False, 0.1, 0)[0]
		self.assertEqual(lines.shape, (24, 2))    # Each face has its own sides
		self.assertClose(np.linalg.norm(line_points[lines[:, 0]] - line_points[lines[:, 1]], axis=1), [1] * 24, 1e-5)
		points, _, line_points, lines = self.cage.get_cage(low, None, True, 0.1, 0)[0]
		self.assertGreater(len(lines), 100)
		self.assertClose(abs(points).max(), 0.6, 2e-3)    # In the middle of the faces
		self.assertClose(abs(line_points).max(), 0.5 + 0.1 / math.sqrt(2), 1e-3)    # In the middle of the edges

	def test_other_faces_in_the_cage(self):
		"""Blender doesn't bake with it, but it is shown anyway, without an end for the rays."""
		low = self.cube()
		cage = self.cube("thing_cage", 2)
		cage.modifiers.new("m", 'SUBSURF')
		bpy.context.view_layer.update()
		surfaces = self.cage.get_cage(low, cage, False, 0.1, 0.1)
		self.assertEqual(len(surfaces), 1)
		self.assertEqual(len(surfaces[0][1]), 48)

	def test_empty_mesh(self):
		self.assertIsNone(self.cage.get_cage(self.link("thing_low", [], []), None, False, 0.1, 0.1))
		self.assertIsNone(self.cage.get_cage(self.link("thing_low", [(0, 0, 0), (1, 0, 0)], []), None, True, 0.1, 0))

	def test_edit_mode(self):
		low = self.cube()
		expected = self.cage.get_cage(low, None, True, 0.1, 0)[0][0]
		bpy.ops.object.mode_set(mode='EDIT')
		self.assertClose(self.cage.get_cage(low, None, True, 0.1, 0)[0][0].ravel(), expected.ravel(), 1e-6)


class CageSize(CageCase):
	"""The size that the cage needs, compared with what real bakes find"""
	SIZE = 128

	def check(self, *args, use_cage=True, **options):
		return self.cage.check_set(self.get_set(*args, **options), use_cage)

	def count_changes(self, low, high, first, second, use_cage=True):
		"""Pixels that find something else with another extrusion. At the edges of the low poly, small changes are normal."""
		pixels = [self.bake_pixels(low, *high, use_cage=use_cage, cage_extrusion=extrusion) for extrusion in (first, second)]
		found = (pixels[0][:, 3] > 0) & (pixels[1][:, 3] > 0)
		return int((np.linalg.norm(pixels[0] - pixels[1], axis=1)[found] > 0.1 * abs(low.scale.x)).sum())

	def test_needed(self):
		"""Slightly more is enough, and with slightly less some detail is missing."""
		turned = Matrix.LocRotScale((3, 1, 2), Euler((0.3, 0.2, 0.5)), (0.5, -0.5, 0.5))
		for name, use_cage, smooth, matrix, expected in (
				('flat', False, False, None, 0.15), ('cage', True, False, None, None), ('smooth', False, True, None, None),
				('smaller and mirrored', False, False, turned, 0.15), ('smaller and mirrored cage', True, False, turned, None)):
			with self.subTest(name=name):
				self.setUp()
				low, high = self.cube(size=2, smooth=smooth), self.cube("thing_high", 2)
				bump = self.ball(0.15, (1, 0.2, 0.1))
				for obj in (low, high, bump):
					obj.matrix_world = (matrix or Matrix()) @ obj.matrix_world
				result = self.check(low, high, bump, use_cage=use_cage)
				if expected:
					self.assertAlmostEqual(result.needed, expected, 3)
				self.assertEqual((result.limit, result.needs_option), (math.inf, False))
				for factor, is_enough in ((1.02, True), (0.9, False)):
					changes = self.count_changes(low, (high, bump), result.needed * factor, result.needed * 1.3, use_cage)
					self.assertEqual(changes == 0, is_enough, (factor, changes))
				self.assertGreater(self.cage.get_extrusion(result), result.needed * 1.01)
				self.assertLess(self.cage.get_extrusion(result), result.needed * 1.05)

	def test_corner(self):
		"""There, the cage grows the most slowly away from the faces."""
		low, high, bump = self.cube(size=2), self.cube("thing_high", 2), self.ball(0.1, (1, 0.85, 0.85))
		result = self.check(low, high, bump)
		self.assertTrue(0.13 < result.needed < 0.1 * math.sqrt(3), result)
		self.assertEqual(self.count_changes(low, (high, bump), result.needed * 1.02, result.needed * 1.3), 0)
		self.assertGreater(self.count_changes(low, (high, bump), result.needed * 0.7, result.needed * 1.3), 0)

	def test_uneven_faces(self):
		"""The high poly can be between its vertices, or behind faces with very different normals."""
		low, high = self.cube(size=2), self.cube("thing_high", 2.2)
		result = self.check(low, high)
		self.assertEqual(self.count_changes(low, [high], result.needed * 1.02, result.needed * 1.3), 0)
		self.assertGreater(self.count_changes(low, [high], result.needed * 0.9, result.needed * 1.3), 10)
		self.assertAlmostEqual(result.needed, 0.1 * math.sqrt(3), delta=0.012)

		self.setUp()
		verts = [(x, y, -0.3 if (x, y) == (0, 0) else 0) for x in (-1, 0, 1) for y in (-1, 0, 1)]
		hollow = self.link("thing_low", verts, [(i, i + 3, i + 4, i + 1) for i in (0, 1, 3, 4)])
		high = self.link("thing_high", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)])
		self.assertAlmostEqual(self.check(hollow, high).needed, 0.3, delta=0.02)

	def test_other_parts(self):
		"""The rays must not start inside of the part on the other side of a gap."""
		def make():
			self.setUp()
			parts = [[self.cube(name, matrix=Matrix.Translation((x, 0, 0))) for x in (-0.6, 0.6)] for name in ("thing_low", "thing_high")]
			return parts
		for joined in (True, False):
			with self.subTest(joined=joined):
				lows, highs = make()
				if joined:
					lows = [self.join(*lows)]
				result = self.check(lows, *highs)
				self.assertAlmostEqual(result.limit, 0.2, delta=0.015)
				for low in lows:
					self.assertEqual(self.count_changes(low, highs, 0.05, 0.19), 0)
					self.assertGreater(self.count_changes(low, highs, 0.05, 0.24), 20)

		# The bump is closer to the part on the other side
		lows, highs = make()
		result = self.check(lows, *highs, self.ball(0.15, (-0.1, 0.1, 0.1)))
		self.assertAlmostEqual(result.needed, 0.15, delta=0.005)
		self.assertGreater(result.limit, result.needed)
		# It has no room
		self.assertLess(self.check(lows, *highs, self.ball(0.3, (-0.1, 0, 0))).limit, 0.22)

	def test_hidden_places(self):
		"""Inside of another part, it makes no difference what the rays find."""
		def make(name):
			return self.join(self.cube(name, 2), self.cube(name, 0.8, matrix=Matrix.Translation((0, 0, 0.65))))
		result = self.check(make("thing_low"), make("thing_high"), self.ball(0.2, (1, 0, 0)))
		self.assertGreater(result.needed, 0.19)
		self.assertEqual(result.limit, math.inf)

	def test_cage_option(self):
		"""It's needed when something is between the flat faces of the cage, or when they get too close to each other."""
		groove = [(x, y, z) for y in (-1, 1) for x, z in ((-2, 1), (-0.2, 1), (0, 0), (0.2, 1), (2, 1))]
		faces = [(i, i + 1, i + 6, i + 5) for i in range(4)]
		for name, use_cage, smooth, expected in (
				('flat', False, False, True), ('cage', True, False, False), ('smooth', False, True, False)):
			with self.subTest(name=name):
				self.setUp()
				self.assertEqual(self.check(self.cube(smooth=smooth), self.cube("thing_high", 1.1), use_cage=use_cage).needs_option, expected)
				self.assertFalse(self.check(self.cube(smooth=smooth), self.ball(0.55, (0, 0, 0)), use_cage=use_cage).needs_option)
				lows = [self.link(name, groove, faces) for name in ("thing_low", "thing_high")]
				lows[0].data.polygons.foreach_set('use_smooth', [smooth] * 4)
				lows[0].data.update()
				self.assertEqual(self.check(*lows, self.ball(0.1, (1.3, 0, 1)), use_cage=use_cage).needs_option, expected)

	def test_same_surface(self):
		"""Rays that start exactly on the high poly can miss it, and any distance is enough."""
		low, high = self.cube(size=2), self.cube("thing_high", 2)
		result = self.check(low, high)
		self.assertTrue(0 < result.needed < 1e-4)
		self.assertTrue(1e-4 < self.cage.get_extrusion(result) < 0.01)
		self.assertEqual(self.count_changes(low, [high], result.needed, 0.01), 0)
		self.assertEqual(self.check(low, self.cube("thing_high", 1.9)).needed, 0)

	def test_outside_of_the_low_poly(self):
		"""No ray goes to what is behind an open mesh, or next to it."""
		plane = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
		low = self.link("thing_low", plane, [(0, 1, 2, 3)])
		result = self.check(low, self.ball(0.2, (3, 0, 0.5)), self.ball(0.2, (0, 0, -0.6)), self.ball(0.1, (0, 0, 0)))
		self.assertAlmostEqual(result.needed, 0.1, 3)

	def test_cage_objects(self):
		low, high = self.cube(size=2), self.ball(0.2, (1, 0, 0))
		small, large = self.cube("thing_cage", 2.2), self.cube("thing_cage", 2.6)
		self.assertGreater(self.check(low, high, cage=small).needed, 1)
		self.assertEqual(self.check(low, high, cage=large)[:3], (0, math.inf, False))
		# Blender doesn't bake with it
		large.modifiers.new("m", 'SUBSURF')
		self.assertEqual(self.check(low, high, cage=large)[:3], (0, math.inf, False))

		# The other part is in the middle of the way
		lows = [self.cube(matrix=Matrix.Translation((x, 0, 0))) for x in (-0.6, 0.6)]
		cages = [self.cube("thing_cage", 1.8, matrix=Matrix.Translation((x, 0, 0))) for x in (-0.6, 0.6)]
		self.assertAlmostEqual(self.check(lows, self.cube("thing_high", 0.5), cage=cages).limit, 0.5, delta=0.05)
		# Some points are closer to the outside of the wrong cage, whatever the order of the objects is
		highs = [self.cube("thing_high", 1.1, matrix=low.matrix_world) for low in lows]
		for options in ((lows, *highs), (lows, highs[0]), (lows, highs[1])):
			self.assertEqual(self.check(*options, cage=cages).needed, 0)
		cages[1].scale *= 0.6
		self.assertEqual(self.check(lows, highs[0], cage=cages).needed, 0)
		self.assertGreater(self.check(lows, highs[1], cage=cages).needed, 1)

	def test_all_objects_count(self):
		low, high = self.cube(size=2), self.cube("thing_high", 2)
		self.assertAlmostEqual(self.check(low, high, floating=[self.ball(0.1, (1, 0, 0.3), "thing_float")], use_cage=False).needed, 0.1, 3)
		modifier = high.modifiers.new("m", 'SOLIDIFY')
		modifier.offset, modifier.thickness, modifier.use_even_offset = 1, 0.3, True
		self.assertAlmostEqual(self.check(low, high, use_cage=False).needed, 0.3, 2)

	def test_dense_high_poly(self):
		self.addCleanup(setattr, self.cage, 'max_points', self.cage.max_points)
		self.cage.max_points = 3000
		low, high = self.cube(size=2), self.ball(0.2, (1, 0, 0), segments=256)
		self.assertEqual(len(self.cage.read_points([high])[0]) <= 3000, True)
		self.assertAlmostEqual(self.check(low, high, use_cage=False).needed, 0.2, delta=0.003)

	def test_empty_meshes(self):
		empty = self.link("thing_empty", [(0, 0, 2)], [])
		for low, high in ((self.cube(), empty), (empty, self.cube("thing_high")), (empty, empty)):
			self.assertEqual(self.check(low, high)[:3], (0, math.inf, False))
		# Points without faces can't be baked
		self.assertLess(self.check(self.cube(), self.cube("thing_high"), empty).needed, 1e-4)


class CageWarnings(CageCase):
	"""What the panel and the bake tell about the size of the cage, and the button that sets it"""

	def run_operator(self, name):
		"""Returns the kind of the message, and the text"""
		reports = []
		operator = types.SimpleNamespace(report=lambda kind, text: reports.append((kind, text)))
		self.assertEqual(sub(f'operators.{name}').op.execute(operator, bpy.context), {'FINISHED'})
		(kind, text), = reports
		return *kind, text

	def add_set(self, name="thing", bump=0.15, x=0, scale=1):
		"""Cube with a bump that sticks out"""
		matrix = Matrix.Translation((x, 0, 0)) @ Matrix.Scale(scale, 4)
		low, high = self.cube(f"{name}_low", 2, matrix=matrix), self.cube(f"{name}_high", 2, matrix=matrix)
		detail = self.ball(bump * scale, (x + scale, 0, 0), f"{name}_high")
		return low, high, detail

	def select(self, *objects):
		activate(*objects, mode='OBJECT')
		bpy.context.view_layer.update()
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		return sub('settings').sets

	def get_kinds(self, sets, **options):
		return [kind for kind, _, _ in self.cage.get_warnings(sets, **options)]

	def test_kinds(self):
		sets = self.select(*self.add_set())
		for extrusion, distance, expected in (
				(0, 0, ['small']), (0.14, 0, ['small']), (0.16, 0, []), (5, 0, []), (0.16, 0.1, ['distance']), (0.16, 0.2, [])):
			with self.subTest(extrusion=extrusion, distance=distance):
				tt().bake_cage_extrusion = extrusion
				tt().bake_ray_distance = distance
				self.assertEqual(self.get_kinds(sets), expected)
		tt().bake_cage_extrusion = 0
		tt().bake_ray_distance = 0
		(_, short, text), = self.cage.get_warnings(sets)
		self.assertEqual(short, "Too small for thing: 0.155")
		self.assertIn("'thing' is too small: set Cage Extrusion to 0.155 or more", text)

		# The other side of a gap of 0.2
		def add_wall(name):
			return self.cube(name, 2, matrix=Matrix.Translation((2.2, 0, 0)))
		for bump, extrusion, expected in ((0.05, 0.1, []), (0.05, 0.3, ['large']), (0.05, 0.01, ['small'])):
			with self.subTest(bump=bump, extrusion=extrusion):
				self.setUp()
				bpy.context.scene.render.bake.use_cage = True
				sets = self.select(*self.add_set(bump=bump), add_wall("thing_low"), add_wall("thing_high"))
				tt().bake_cage_extrusion = extrusion
				self.assertEqual(self.get_kinds(sets), expected)

		# No extrusion is right
		floating = self.ball(0.1, (0, 1.3, 0), "thing_high")
		sets = self.select(*bpy.data.objects)
		self.assertEqual(self.get_kinds(sets), ['conflict', 'small'])
		tt().bake_cage_extrusion = 0.5
		self.assertEqual(self.get_kinds(sets), ['conflict'])
		self.assertTrue(floating)

	def test_kinds_of_cages(self):
		low, high = self.cube(size=2), self.cube("thing_high", 2.2)
		tt().bake_cage_extrusion = 0.2
		sets = self.select(low, high)
		self.assertEqual(self.get_kinds(sets), ['option'])
		bpy.context.scene.render.bake.use_cage = True
		self.assertEqual(self.get_kinds(sets), [])
		cage = self.cube("thing_cage", 2.1)
		self.assertEqual(self.get_kinds(self.select(low, high, cage)), ['object_small'])
		cage.scale *= 1.2
		self.assertEqual(self.get_kinds(self.select(low, high, cage)), [])
		others = [self.cube(f"thing_{name}", size, matrix=Matrix.Translation((2.3, 0, 0))) for name, size in (("low", 2), ("cage", 2.6))]
		self.assertEqual(self.get_kinds(self.select(low, high, cage, *others)), ['object_large'])

	def test_without_high_poly(self):
		low, high, _ = self.add_set()
		for objects in ((low,), (high,)):
			sets = self.select(*objects)
			self.assertEqual(self.get_kinds(sets), [])
			self.assertFalse(bpy.ops.uv.textools_bake_cage_extrusion.poll())

	def test_button(self):
		"""One value for all the sets"""
		first, second = self.add_set("first"), self.add_set("second", bump=0.3, x=5, scale=0.5)
		self.select(*first)
		self.assertEqual(self.run_operator('op_bake_cage_extrusion'), ('INFO', "Cage Extrusion: 0.155"))
		self.assertAlmostEqual(tt().bake_cage_extrusion, 0.155, delta=0.001)
		sets = self.select(*first, *second)
		self.assertEqual(self.get_kinds(sets), ['small'])
		bpy.ops.uv.textools_bake_cage_extrusion()
		self.assertAlmostEqual(tt().bake_cage_extrusion, 0.308, delta=0.002)
		self.assertEqual(self.get_kinds(sets), [])
		# It gets smaller, too
		self.select(*first)
		bpy.ops.uv.textools_bake_cage_extrusion()
		self.assertAlmostEqual(tt().bake_cage_extrusion, 0.155, delta=0.001)

		tt().bake_ray_distance = 0.05
		kind, text = self.run_operator('op_bake_cage_extrusion')
		self.assertEqual(kind, 'WARNING')
		self.assertTrue(text.startswith("Cage Extrusion: 0.155. ") and text.endswith("raise Ray Distance"), text)

	def test_button_by_shortcut(self):
		"""Blender doesn't draw the panel and the 3D View again by itself."""
		self.select(*self.add_set())
		drawn = []
		redraw = lambda *area_types: drawn.append((area_types, tt().bake_cage_extrusion > 0.1))
		with mock.patch.object(sub('utilities.utilities_ui'), 'redraw', redraw):
			self.run_operator('op_bake_cage_extrusion')
		self.assertEqual(drawn, [(('IMAGE_EDITOR', 'VIEW_3D'), True)])

	def test_button_with_cage_objects(self):
		"""They have no extrusion."""
		low, high, detail = self.add_set()
		cage = self.cube("thing_cage", 2.1)
		self.select(low, high, detail, cage)
		self.assertFalse(bpy.ops.uv.textools_bake_cage_extrusion.poll())
		self.select(low, high, detail, cage, *self.add_set("other", bump=0.05, x=5))
		bpy.ops.uv.textools_bake_cage_extrusion()
		self.assertAlmostEqual(tt().bake_cage_extrusion, 0.052, delta=0.001)

	def test_bake(self):
		"""The message has the warnings, and they don't stop the bake."""
		objects = self.add_set()
		tt().size = (32, 32)
		bpy.context.scene.TT_bake_mode = 'normal_object.bip'
		for extrusion, expected in ((0.1, 'WARNING'), (0.16, 'INFO')):
			with self.subTest(extrusion=extrusion):
				tt().bake_cage_extrusion = extrusion
				self.select(*objects)
				kind, text = self.run_operator('op_bake')
				self.assertEqual(kind, expected)
				self.assertEqual("The cage of 'thing' is too small: set Cage Extrusion to 0.155 or more. " in text, expected == 'WARNING')
				self.assertIn("Baking finished", text)
		self.assertIn("thing_normal_object", bpy.data.images)

	def test_panel(self):
		"""It doesn't check anything itself. The result comes later, and then it follows the settings."""
		names, icons = [], {}

		class Layout:
			def label(self, text="", icon=None, **_):
				names.append(text)
				icons[text] = icon

			def prop(self, _, name, **__):
				names.append(name)

			def operator(self, name, **_):
				names.append(name)
				return types.SimpleNamespace()

			def __getattr__(self, _):
				return lambda *_, **__: Layout()

		def draw():
			names.clear()
			with uv_editor():
				sub('ui.panel_baking').UI_PT_Panel_Bake.draw(types.SimpleNamespace(layout=Layout()), bpy.context)
			first = names.index('bake_cage_extrusion')
			return names[first:names.index('bake_show_cage') + 1]
		options = ['bake_cage_extrusion', 'uv.textools_bake_cage_extrusion', 'bake_ray_distance', 'bake_show_cage']
		self.select(*self.add_set())
		self.assertEqual(draw(), options)
		self.assertIsNone(self.cage.pending)
		tt().bake_show_cage = True
		self.assertEqual(draw(), options)
		self.assertTrue(bpy.app.timers.is_registered(self.cage.check_pending))
		self.assertIsNone(self.cage.check_pending())
		text = "Too small for thing: 0.155"
		self.assertEqual(draw(), [*options[:2], text, *options[2:]])
		self.assertEqual(icons[text], 'ERROR')
		tt().bake_cage_extrusion = 0.2
		self.assertEqual(draw(), options)
		tt().bake_ray_distance = 0.1
		self.assertEqual(draw(), [*options[:3], "Too short for thing", options[3]])

	def test_later(self):
		"""One set at a time, and only when there is no result yet"""
		first, second = self.add_set("first"), self.add_set("second", x=5)
		sets = self.select(*first, *second)
		is_registered = lambda: bpy.app.timers.is_registered(self.cage.check_pending)
		self.cage.check_later(sets)
		pending = self.cage.pending
		self.cage.check_later(sets)
		self.assertIs(self.cage.pending, pending)
		self.assertGreater(self.cage.check_pending(), 0)
		self.assertEqual(self.get_kinds(sets, find=False), ['small'])
		self.assertIsNone(self.cage.check_pending())
		self.assertEqual(self.get_kinds(sets, find=False), ['small'] * 2)
		self.assertEqual(len(sets), 2)
		self.assertIs(self.cage.get_check(sets[0]), self.cage.get_check(sets[0]))
		self.cage.cancel_check()
		self.cage.check_later(sets)
		self.assertFalse(is_registered())

		# After a change, it starts again
		first[0].location.x = -1
		bpy.context.view_layer.update()
		self.assertEqual(self.get_kinds(sets, find=False), ['small'])
		self.cage.check_later(sets)
		self.assertTrue(is_registered())
		first[1].data.vertices[0].co.x = 5
		first[1].data.update()
		bpy.context.view_layer.update()
		self.assertEqual((is_registered(), self.cage.pending, self.cage.checks), (False, None, {}))

		# Objects can be removed before the check
		self.cage.check_later(sets)
		bpy.data.objects.remove(first[0])
		self.cage.pending = [], list(sets)
		self.cage.check_pending()
		self.cage.check_pending()
		self.assertIsNone(self.cage.pending)
		self.assertIsNone(self.cage.check_pending())


class CageDisplay(CageCase):
	"""What is drawn, and when it is made again"""

	def setUp(self):
		super().setUp()
		self.made = []

		def batch(shader, kind, content, indices):
			self.assertEqual((content["pos"].dtype, indices.dtype), (np.float32, np.int32))
			self.made.append(kind)
			return kind
		stand_in = types.SimpleNamespace(shader=types.SimpleNamespace(from_builtin=lambda name: name))
		for name, value in (('gpu', stand_in), ('batch_for_shader', batch)):
			self.addCleanup(setattr, self.cage, name, getattr(self.cage, name))
			setattr(self.cage, name, value)

	def update(self):
		"""Returns the number of low poly objects that are drawn, and the one of those that had to be made again"""
		self.made.clear()
		bpy.context.view_layer.update()
		amount = len(self.cage.get_batches())
		return amount, len(self.made) // (4 if tt().bake_ray_distance else 2)

	def test_updates(self):
		low, high = self.cube(), self.cube("thing_high")
		activate(low, high, mode='OBJECT')
		self.assertEqual(self.update(), (1, 1))
		self.assertEqual(self.update(), (1, 0))

		def set_distance():
			tt().bake_ray_distance = 0.1

		def set_extrusion():
			tt().bake_cage_extrusion = 0.1

		def set_option():
			bpy.context.scene.render.bake.use_cage = True

		def move():
			low.location.x = 1

		def edit():
			low.data.vertices[0].co.x = 3
			low.data.update()

		def add_modifier():
			low.modifiers.new("m", 'TRIANGULATE')
		for change in (set_distance, set_extrusion, set_option, move, edit, add_modifier):
			with self.subTest(change.__name__):
				change()
				self.assertEqual(self.update(), (1, 1))
				self.assertEqual(self.update(), (1, 0))
		# Neither of these has an effect on it
		high.location.x = 2
		bpy.context.scene.frame_current += 1
		self.assertEqual(self.update(), (1, 0))

	def test_selection(self):
		"""The selected sets that have a high poly, or the locked ones"""
		lows = [self.cube(name) for name in ("one_low", "two_low", "three_low")]
		highs = [self.cube(name) for name in ("one_high", "two_high")]
		cages = [self.cube("two_cage")]

		def get_names():
			return [tuple(obj and obj.name for obj in pair) for pair in self.cage.get_pairs()]
		activate(*lows, *highs, *cages, mode='OBJECT')
		self.assertEqual(sorted(get_names()), [("one_low", None), ("two_low", "two_cage")])
		activate(lows[0], highs[0], mode='OBJECT')
		self.assertEqual(get_names(), [("one_low", None)])
		highs[0].name = "other_high"
		self.assertEqual(get_names(), [])
		highs[0].name = "one_high"
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		tt().bake_freeze_selection = True
		activate(lows[1], highs[1], mode='OBJECT')
		self.assertEqual(get_names(), [("one_low", None)])
		bpy.data.objects.remove(highs[0])
		bpy.context.view_layer.update()
		self.assertEqual(get_names(), [])
		tt().bake_freeze_selection = False
		self.assertEqual(get_names(), [("two_low", None)])

	def test_undo(self):
		"""The objects of the previous state can't be used any more."""
		low, high = self.cube(), self.cube("thing_high")
		activate(low, high, mode='OBJECT')
		self.addCleanup(bpy.ops.ed.undo_push, message="End of the test")
		with view_3d():
			bpy.ops.ed.undo_push(message="Before")
			self.assertEqual(self.update()[0], 1)
			bpy.context.view_layer.objects["thing_low"].location.x = 5
			bpy.ops.ed.undo_push(message="Moved")
			self.assertEqual(self.update()[0], 1)
			bpy.ops.ed.undo()
			self.assertIsNone(self.cage.selection)
			self.assertEqual(self.update(), (1, 1))


class CagePicture(CageCase):
	"""The colors in the 3D View. It needs a graphics card, and a version of Blender that draws in background mode."""
	SIZE = 64

	def setUp(self):
		super().setUp()
		if os.environ.get("TEXTOOLS_TEST_NO_GPU"):
			self.skipTest("TEXTOOLS_TEST_NO_GPU is set")
		try:
			gpu.init()
		except (AttributeError, SystemError, RuntimeError):
			self.skipTest("Blender can't draw here")

	def draw(self):
		"""Colors of the 3D View from above, where 1 unit has 16 pixels"""
		view = Matrix.Translation((0, 0, -5))
		projection = Matrix.Diagonal((0.5, 0.5, -0.1, 1))
		offscreen = gpu.types.GPUOffScreen(self.SIZE, self.SIZE)
		scene, layer = bpy.context.scene, bpy.context.view_layer
		layer.update()
		try:
			with view_3d() as space:
				for name in ('show_floor', 'show_axis_x', 'show_axis_y', 'show_cursor', 'show_outline_selected', 'show_object_origins'):
					setattr(space.overlay, name, False)
				offscreen.draw_view3d(scene, layer, space, bpy.context.region, view, projection, do_color_management=False)
				with offscreen.bind(), gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
					gpu.matrix.load_matrix(view)
					gpu.matrix.load_projection_matrix(projection)
					self.cage.draw()
					self.assertEqual((gpu.state.blend_get(), gpu.state.depth_test_get()), ('NONE', 'NONE'))
					content = gpu.state.active_framebuffer_get().read_color(0, 0, self.SIZE, self.SIZE, 4, 0, 'FLOAT')
			content.dimensions = self.SIZE ** 2 * 4
			return np.array(content, dtype=np.float32).reshape(self.SIZE, self.SIZE, 4)[..., :3]
		finally:
			offscreen.free()

	def get_tint(self, before, after, x):
		"""Which color has been added at a position in the middle of the view"""
		column = int((x + 2) * self.SIZE / 4)
		red, _, blue = after[self.SIZE // 2 + 3, column] - before[self.SIZE // 2 + 3, column]
		if max(abs(red), abs(blue)) < 0.01:
			return "none"
		return "blue" if red < 0.02 else "red"

	def test_colors(self):
		"""The high poly has steps: one sticks out of the cage, one is inside, and one is too far."""
		bpy.ops.mesh.primitive_plane_add(size=3)
		low = bpy.context.object
		low.name = "steps_low"
		heights = 0.5, 0.1, -0.5
		verts = [(x + i - 1.5, y, z) for i, z in enumerate(heights) for x, y in ((0, -1.5), (1, -1.5), (1, 1.5), (0, 1.5))]
		high = self.link("steps_high", verts, [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)])
		activate(low, high, mode='OBJECT')
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		tt().bake_freeze_selection = True
		bpy.ops.object.select_all(action='DESELECT')
		low.hide_set(True)    # It covers the lower parts
		tt().bake_cage_extrusion = 0.2
		before = self.draw()
		places = [-1.15, -0.15, 0.85]
		self.assertEqual([self.get_tint(before, self.draw(), x) for x in places], ["none"] * 3)
		for distance, expected in ((0, ["none", "blue", "blue"]), (0.4, ["none", "blue", "red"]), (0.8, ["none", "blue", "blue"])):
			with self.subTest(distance=distance):
				tt().bake_show_cage = True
				tt().bake_ray_distance = distance
				self.assertEqual([self.get_tint(before, self.draw(), x) for x in places], expected)
		with view_3d() as space:
			space.overlay.show_overlays = False
			try:
				self.cage.clear()
				self.cage.draw()
				self.assertFalse(self.cage.batches)
			finally:
				space.overlay.show_overlays = True
