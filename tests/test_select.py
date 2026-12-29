import math

from harness import *


class SelectTools(TestCase):
	sync = False

	def setUp(self):
		super().setUp()
		tool().use_uv_select_sync = self.sync

	def test_similar(self):
		a = patches("a", origins=((0.1, 0.1), (0.4, 0.4)))
		other = patches("other", origins=((0.7, 0.7),), cells=3)
		activate(a, other, mode='OBJECT')
		bpy.ops.object.join()
		activate(a)
		select_uv_faces(a, range(4))
		self.run_op('uv.textools_select_islands_identical')
		self.assertEqual(selected_uv_faces(a), set(range(8)))

	def test_outline(self):
		obj = patches(origins=((0.1, 0.1),), cells=3)
		activate(obj)
		select_uv_faces(obj, range(9))
		bm = edit_bmesh(obj)
		bm.edges[0].seam = True
		seams = [e.seam for e in bm.edges]
		self.run_op('uv.textools_select_islands_outline')
		bm = edit_bmesh(obj)
		if self.sync:
			selected = {e.index for e in bm.edges if e.select}
		else:
			selected = {l.edge.index for f in bm.faces for l in f.loops if l.uv_select_edge}
			self.assertEqual(tool().uv_select_mode, 'EDGE')
		self.assertEqual(selected, {e.index for e in bm.edges if e.is_boundary})
		self.assertEqual([e.seam for e in bm.edges], seams, "seams were modified")

	def test_overlap(self):
		obj = patches(origins=((0.1, 0.1), (0.15, 0.15), (0.6, 0.6)))
		activate(obj)
		self.run_op('uv.textools_select_islands_overlap')
		self.assertEqual(selected_uv_faces(obj), {4, 5, 6, 7})

	def _overlapping_islands(self, *objects):
		"""Run the tool, and return the selected islands of each object: islands have 4 faces"""
		activate(*objects)
		mode = tuple(tool().mesh_select_mode)
		self.run_op('uv.textools_select_islands_overlap')
		self.assertEqual(tuple(tool().mesh_select_mode), mode)
		result = []
		for obj in objects:
			faces = selected_uv_faces(obj)
			islands = {f // 4 for f in faces}
			self.assertEqual(faces, {i * 4 + j for i in islands for j in range(4)}, "partially selected island")
			result.append(islands)
		return result

	def test_overlap_stacks(self):
		"""One island of each stack stays unselected"""
		a, b, c, free = (0.1, 0.1), (0.5, 0.5), (0.1, 0.6), (0.7, 0.1)
		for name, origins, expected in (
				("two stacks", (a, a, b, b), {1, 3}),
				("mixed", (a, b, free, c, b, a, b), {4, 5, 6}),
				("four in a stack", (a, a, a, a, free), {1, 2, 3}),
				("no overlap", (a, b, c), set())):
			with self.subTest(name):
				self.assertEqual(self._overlapping_islands(patches(name, origins=origins)), [expected])

	def test_overlap_chain(self):
		"""The islands that stay unselected don't overlap each other"""
		obj = patches(origins=((0.1, 0.1), (0.25, 0.1), (0.4, 0.1)))
		self.assertEqual(self._overlapping_islands(obj), [{1}])

	def test_overlap_neighbours(self):
		"""Islands that only touch don't overlap, also when they are inside of the bounds of another one"""
		self.assertEqual(self._overlapping_islands(patches(origins=((0.1, 0.1), (0.3, 0.1), (0.1, 0.3)))), [set()])
		tilted = patches("tilted", origins=((0.3, 0.1), (0.36, 0.1)), size=0.2, angle=math.radians(45), scale=(1, 0.2))
		self.assertEqual(self._overlapping_islands(tilted), [set()])

	def test_overlap_objects(self):
		"""Stacks can be spread over several objects"""
		a = patches("a", origins=((0.1, 0.1), (0.5, 0.5)))
		b = patches("b", origins=((0.7, 0.1), (0.1, 0.1), (0.5, 0.5), (0.5, 0.5)))
		self.assertEqual(self._overlapping_islands(a, b), [set(), {1, 2, 3}])

	def test_overlap_different_sizes(self):
		"""Small islands on a large one, and an island without area"""
		obj = patches(origins=((0.1, 0.1), (0.12, 0.12), (0.2, 0.2)))
		layer = obj.data.uv_layers.active.uv
		for i in range(16, 48):		# scaled down, and far from the edges of the large faces
			origin = Vector((0.12, 0.12)) if i < 32 else Vector((0.21, 0.21))
			layer[i].vector = origin + (layer[i].vector - origin) * 0.1
		self.assertEqual(self._overlapping_islands(obj), [{1, 2}])

	def test_overlap_self(self):
		"""An island that only overlaps itself is still found"""
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		layer = obj.data.uv_layers.active.uv
		for corner in layer:
			if corner.vector.x < 0.12:
				corner.vector.x = 0.28		# folded over
		self.assertEqual(self._overlapping_islands(obj), [{0}])

	def test_flipped(self):
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		layer = obj.data.uv_layers.active.uv
		for i in range(16, 32):
			layer[i].vector = (1 - layer[i].vector.x, layer[i].vector.y)
		for mode in ('VERTEX', 'EDGE', 'FACE'):
			with self.subTest(mode=mode):
				activate(obj)
				tool().uv_select_mode = mode
				self.run_op('uv.textools_select_islands_flipped')
				self.assertEqual(selected_uv_faces(obj), set(range(4, 8)))

	def test_flipped_unselected_mesh_faces(self):
		"""With sync off, faces that aren't selected in the mesh are checked too, as documented"""
		if self.sync:
			self.skipTest("Selecting UVs selects the mesh")
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		layer = obj.data.uv_layers.active.uv
		for i in range(16, 32):
			layer[i].vector = (1 - layer[i].vector.x, layer[i].vector.y)
		activate(obj)
		bpy.ops.mesh.select_all(action='DESELECT')
		self.run_op('uv.textools_select_islands_flipped')
		self.assertEqual({f.index for f in edit_bmesh(obj).faces if f.uv_select}, set(range(4, 8)))

	def test_outline_restores_other_seams(self):
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)), cells=3)
		activate(obj)
		select_uv_faces(obj, range(9))
		bm = edit_bmesh(obj)
		bm.edges[-1].seam = bm.edges[3].seam = True
		seams = [e.seam for e in bm.edges]
		self.run_op('uv.textools_select_islands_outline')
		self.assertEqual([e.seam for e in edit_bmesh(obj).edges], seams)

	def test_zero(self):
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		layer = obj.data.uv_layers.active.uv
		for i in range(4):      # collapsed to a line
			layer[i].vector.y = 0.1
		for i in range(16, 20):  # collapsed to a point
			layer[i].vector = (0.5, 0.5)
		for mode in ('VERTEX', 'EDGE', 'FACE'):
			with self.subTest(mode=mode):
				activate(obj)
				tool().uv_select_mode = mode
				self.run_op('uv.textools_select_zero')
				self.assertEqual(selected_uv_faces(obj), {0, 4})
				if not self.sync:
					self.assertEqual(tool().uv_select_mode, mode)


class SelectToolsSync(SelectTools):
	sync = True
