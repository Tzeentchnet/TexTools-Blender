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
		self.assertIn(selected_uv_faces(obj), ({0, 1, 2, 3}, {4, 5, 6, 7}))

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
