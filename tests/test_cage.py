import math
import types

import gpu
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

from harness import *


class CageCase(TestCase):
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


class CageShape(CageCase):
	"""The surfaces have to be where the rays of Blender really start and end."""
	SIZE = 40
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
		"""World space positions that the rays of the pixels find"""
		image = bpy.data.images.new("positions", self.SIZE, self.SIZE, alpha=True, float_buffer=True, is_data=True)
		image.pixels = [0] * (self.SIZE ** 2 * 4)
		material = new_material("positions")
		node = material.node_tree.nodes.new('ShaderNodeTexImage')
		node.image = image
		material.node_tree.nodes.active = node
		low.data.materials.clear()
		low.data.materials.append(material)
		activate(low, high, mode='OBJECT')
		bpy.context.view_layer.objects.active = low
		bpy.ops.object.bake(type='POSITION', use_selected_to_active=True, use_clear=False, margin=0, **options)
		pixels = np.array(image.pixels).reshape(-1, 4)
		bpy.data.images.remove(image)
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
	"""The colors in the 3D View. It needs a version of Blender that draws in background mode."""
	SIZE = 64

	def setUp(self):
		super().setUp()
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
