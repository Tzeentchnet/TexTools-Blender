import math

from harness import *


class SyncMixin:
	"""Run the same checks with UV Sync Selection off and on."""
	sync = False

	def setUp(self):
		super().setUp()
		tool().use_uv_select_sync = self.sync


class LayoutTools(SyncMixin, TestCase):
	def test_align_islands(self):
		obj = patches(origins=((0.1, 0.1), (0.5, 0.4), (0.7, 0.7)))
		activate(obj)
		select_uv_faces(obj, range(8))
		before = uvs(obj)
		self.run_op('uv.textools_align', direction='left')
		self.assertClose(bounds(obj, range(4)), (0.1, 0.1, 0.3, 0.3))
		self.assertClose(bounds(obj, range(4, 8)), (0.1, 0.4, 0.3, 0.6))
		self.assertTrue(same_uvs(uvs(obj)[8:], before[8:]), "unselected island moved")

	def test_align_canvas(self):
		obj = patches(origins=((0.3, 0.3),))
		activate(obj)
		select_uv_faces(obj, range(4))
		tt().align_mode = 'CANVAS'
		self.run_op('uv.textools_align', direction='bottomright')
		self.assertClose(bounds(obj), (0.8, 0.0, 1.0, 0.2))

	def test_align_multi_object(self):
		a = patches("a", origins=((0.1, 0.1),))
		b = patches("b", origins=((0.5, 0.5),))
		activate(a, b)
		for obj in (a, b):
			select_uv_faces(obj, range(4)) if not self.sync else None
		self.run_op('uv.textools_align', direction='bottom')
		self.assertClose(bounds(b), (0.5, 0.1, 0.7, 0.3))

	def test_centralize(self):
		obj = patches(origins=((3.1, -2.3), (0.5, 0.5)))
		activate(obj)
		select_uv_faces(obj, range(4))
		self.run_op('uv.textools_island_centralize')
		self.assertClose(bounds(obj, range(4)), (0.1, 0.7, 0.3, 0.9))

	def test_sort(self):
		obj = patches(origins=((0.1, 0.1), (0.15, 0.12), (0.5, 0.5)))
		activate(obj)
		select_uv_faces(obj, range(8))
		self.run_op('uv.textools_island_align_sort', is_vertical=False, padding=0.05)
		a, b = sorted((bounds(obj, range(4)), bounds(obj, range(4, 8))))
		self.assertClose(b[0] - a[2], 0.05)
		self.assertClose(a[1], b[1])
		self.assertClose(bounds(obj, range(8, 12)), (0.5, 0.5, 0.7, 0.7))

	def test_sort_vertical(self):
		obj = patches(origins=((0.1, 0.1), (0.15, 0.12)))
		activate(obj)
		select_uv_faces(obj, range(8))
		self.run_op('uv.textools_island_align_sort', is_vertical=True, padding=0.05)
		a, b = sorted((bounds(obj, range(4)), bounds(obj, range(4, 8))), key=lambda i: i[1])
		self.assertClose(b[1] - a[3], 0.05)
		self.assertClose(a[0], b[0])

	def test_crop(self):
		obj = patches(origins=((0.1, 0.1), (0.5, 0.4)))
		activate(obj)
		select_uv_faces(obj, range(8))
		self.run_op('uv.textools_uv_crop')
		xmin, ymin, xmax, ymax = bounds(obj)
		self.assertClose(xmax - xmin, 1 - 4 / 512, 1e-3)
		self.assertClose(xmin, 2 / 512, 1e-3)
		self.assertLess(ymax, 1)

	def test_crop_only_moves_selection(self):
		obj = patches(origins=((0.1, 0.1), (0.5, 0.4)))
		activate(obj)
		select_uv_faces(obj, range(4))
		before = uvs(obj)
		self.run_op('uv.textools_uv_crop')
		self.assertTrue(same_uvs(uvs(obj)[4:], before[4:]))
		self.assertClose(bounds(obj, range(4)), (2 / 512, 2 / 512, 1 - 2 / 512, 1 - 2 / 512), 1e-3)

	def test_fill(self):
		obj = patches(origins=((0.1, 0.1),), scale=(1, 0.3))
		activate(obj)
		select_uv_faces(obj, range(4))
		self.run_op('uv.textools_uv_fill')
		self.assertClose(bounds(obj), (2 / 512, 2 / 512, 1 - 2 / 512, 1 - 2 / 512), 1e-3)

	def test_fill_aligned(self):
		obj = patches(origins=((0.4, 0.4),), scale=(1, 0.3), angle=math.radians(25))
		activate(obj)
		select_uv_faces(obj, range(4))
		self.run_op('uv.textools_uv_fill', align=True)
		self.assertClose(bounds(obj), (2 / 512, 2 / 512, 1 - 2 / 512, 1 - 2 / 512), 1e-3)
		for corners in uvs(obj):
			for p, q in zip(corners, corners[1:]):
				self.assertLess(min(abs(p.x - q.x), abs(p.y - q.y)), 1e-3)

	def test_randomize(self):
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		activate(obj)
		select_uv_faces(obj, range(4))
		before = uvs(obj)
		self.run_op('uv.textools_randomize', strength=(0.5, 0.5))
		self.assertFalse(same_uvs(uvs(obj)[:4], before[:4]))
		self.assertTrue(same_uvs(uvs(obj)[4:], before[4:]))

	def test_randomize_seed_is_reproducible(self):
		results = []
		for _ in range(2):
			reset()
			tool().use_uv_select_sync = self.sync
			obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
			filler = bpy.data.meshes.new("shifts memory addresses")
			activate(obj)
			select_uv_faces(obj, range(8))
			self.run_op('uv.textools_randomize', strength=(0.5, 0.5), rand_seed=3)
			results.append(uvs(obj))
		self.assertTrue(same_uvs(*results))

	def test_align_world(self):
		obj = patches(origins=((0.3, 0.3),), angle=math.radians(30))
		activate(obj)
		select_uv_faces(obj, range(4))
		self.run_op('uv.textools_island_align_world')
		xmin, ymin, xmax, ymax = bounds(obj)
		self.assertClose((xmax - xmin, ymax - ymin), (0.2, 0.2), 1e-3)

	def test_mirror_and_rotate(self):
		obj = patches(origins=((0.1, 0.1),), scale=(1, 0.5))
		activate(obj)
		select_uv_faces(obj, range(4))
		first = uvs(obj)[0][0]
		self.run_op('uv.textools_island_mirror', is_vertical=False)
		self.assertClose(uvs(obj)[0][0], (0.3, first.y))
		self.run_op('uv.textools_island_rotate_90', angle=math.pi / 2)
		xmin, ymin, xmax, ymax = bounds(obj)
		self.assertClose((xmax - xmin, ymax - ymin), (0.1, 0.2))


class LayoutToolsSync(LayoutTools):
	sync = True


class AlignSyncElements(TestCase):
	def test_align_mesh_vertices(self):
		"""With sync, selected mesh vertices can be aligned even if they don't form a face"""
		obj = patches(origins=((0.1, 0.1),), cells=1, angle=math.radians(10))
		tool().use_uv_select_sync = True
		activate(obj)
		tool().mesh_select_mode = (True, False, False)
		bpy.ops.mesh.select_all(action='DESELECT')
		bm = edit_bmesh(obj)
		for i in (0, 1):
			bm.verts[i].select_set(True)
		bmesh.update_edit_mesh(obj.data)
		before = uvs(obj)[0]
		self.run_op('uv.textools_align', direction='bottom')
		after = uvs(obj)[0]
		self.assertClose(after[0].y, after[1].y)
		self.assertClose(after[2], before[2])


class PartialSelection(TestCase):
	"""Tools that depend on which UV vertices or edges are selected (sync off)."""

	def test_surrounded_face_is_not_selected(self):
		"""In FACE mode all the UV vertices of a face may be selected through its neighbours"""
		uv = sub('utilities.utilities_uv')
		obj = patches(origins=((0.1, 0.1),), cells=3)
		ring = [0, 1, 2, 3, 5, 6, 7, 8]
		for mode, expected in (('FACE', set(ring)), ('VERTEX', set(range(9)))):
			with self.subTest(mode=mode):
				activate(obj)
				tool().uv_select_mode = mode
				bm = edit_bmesh(obj)
				uv.select_uv_faces(bm, [bm.faces[i] for i in ring])
				self.assertTrue(all(l.uv_select_vert for l in bm.faces[4].loops))
				layer = bm.loops.layers.uv.verify()
				self.assertEqual({f.index for f in uv.get_selected_uv_faces(bm, layer)}, expected)

	def test_selection_store_is_exact(self):
		uv = sub('utilities.utilities_uv')
		obj = patches(origins=((0.1, 0.1),), cells=3)
		activate(obj)

		def flags():
			bm = edit_bmesh(obj)
			return [(f.uv_select, [(l.uv_select_vert, l.uv_select_edge) for l in f.loops]) for f in bm.faces]
		for mode in ('VERTEX', 'EDGE', 'FACE'):
			with self.subTest(mode=mode), uv_editor() as space:
				bpy.ops.uv.select_all(action='DESELECT')
				tool().uv_select_mode = mode
				bm = edit_bmesh(obj)
				uv.select_uv_faces(bm, [bm.faces[4]])
				bm.faces[8].loops[2].uv_select_edge_set(True)
				bmesh.update_edit_mesh(obj.data)
				space.cursor_location = (0.3, 0.7)
				before = flags()
				uv.selection_store()
				bpy.ops.uv.select_all(action='SELECT')
				space.cursor_location = (0, 0)
				uv.selection_restore()
				self.assertEqual(flags(), before)
				self.assertClose(space.cursor_location, (0.3, 0.7))
				self.assertEqual(tool().uv_select_mode, mode)

	def test_straighten_around_a_corner(self):
		"""Two sides of a quad are selected, thus all its vertices but one"""
		obj = patches(origins=((0.1, 0.1),), cells=3, size=0.3, angle=math.radians(5))
		activate(obj)
		select_uv_edges(obj, [(0, 3), (0, 0), (1, 0), (2, 0)])
		self.run_op('uv.textools_island_straighten_edge_loops')
		after = uvs(obj)
		points = [after[0][3], after[0][0], after[1][0], after[2][0], after[2][1]]
		self.assertLess(min(max(p[i] for p in points) - min(p[i] for p in points) for i in (0, 1)), 1e-4)

	def test_align_vertices(self):
		obj = patches(origins=((0.1, 0.1),), cells=1, angle=math.radians(10))
		activate(obj)
		select_uv_edges(obj, [(0, 0)], mode='VERTEX')
		before = uvs(obj)[0]
		self.run_op('uv.textools_align', direction='bottom')
		after = uvs(obj)[0]
		self.assertClose(after[0].y, after[1].y)
		self.assertClose(after[2], before[2])
		self.assertClose(after[3], before[3])

	def test_align_cursor(self):
		obj = patches(origins=((0.1, 0.1),))
		activate(obj)
		select_uv_faces(obj, range(4))
		tt().align_mode = 'CURSOR'
		with uv_editor() as space:
			for pixels in (False, True):
				with self.subTest(show_pixel_coords=pixels):
					space.uv_editor.show_pixel_coords = False
					space.cursor_location = (0.5, 0.25)
					space.uv_editor.show_pixel_coords = pixels
					try:
						bpy.ops.uv.textools_align(direction='bottomleft')
					finally:
						space.uv_editor.show_pixel_coords = False
					self.assertClose(bounds(obj), (0.5, 0.25, 0.7, 0.45))
					bpy.ops.uv.textools_align(direction='topright')

	def test_align_edge(self):
		obj = patches(origins=((0.3, 0.3), (0.7, 0.3)), angle=math.radians(20))
		activate(obj)
		select_uv_edges(obj, [(0, 0)])
		before = uvs(obj)
		self.run_op('uv.textools_island_align_edge')
		a, b = uvs(obj)[0][:2]
		self.assertClose(a.y, b.y)
		self.assertTrue(same_uvs(uvs(obj)[4:], before[4:]), "island without a selected edge moved")

	def _bent_strip(self):
		"""A 6x2 strip, in UVs bent along a parabola."""
		obj = patches(origins=((0.1, 0.1),), cells=6, size=0.6)
		layer = obj.data.uv_layers.active.uv
		for item in layer:
			x, y = item.vector
			item.vector = (x, y + (x - 0.4) ** 2)
		return obj

	def test_straighten(self):
		obj = self._bent_strip()
		activate(obj)
		chain = [(f, 0) for f in range(6)]
		select_uv_edges(obj, chain)
		self.run_op('uv.textools_island_straighten_edge_loops')
		ys = [uvs(obj)[f][0].y for f, _ in chain] + [uvs(obj)[5][1].y]
		self.assertLess(max(ys) - min(ys), 1e-4)
		bm = edit_bmesh(obj)
		self.assertEqual({(f.index, i) for f in bm.faces for i, l in enumerate(f.loops) if l.uv_select_edge}, set(chain))
		self.assertEqual(tool().uv_select_mode, 'EDGE')
		self.assertFalse(any(l[bm.loops.layers.uv.verify()].pin_uv for f in bm.faces for l in f.loops))

	def test_rectify_faces(self):
		obj = patches(origins=((0.1, 0.1), (0.6, 0.6)), cells=3, size=0.3)
		layer = obj.data.uv_layers.active.uv
		for item in layer:
			x, y = item.vector
			item.vector = (x + 0.2 * y * y, y + 0.1 * x * x)
		activate(obj)
		select_uv_faces(obj, range(9))
		before = uvs(obj)
		self.run_op('uv.textools_rectify')
		for corners in uvs(obj)[:9]:
			self.assertClose(corners[0].y, corners[1].y)
			self.assertClose(corners[1].x, corners[2].x)
			self.assertGreater((corners[1] - corners[0]).length, 0.01)
		self.assertTrue(same_uvs(uvs(obj)[9:], before[9:]), "unselected island changed")
		self.assertEqual(selected_uv_faces(obj), set(range(9)))

	def test_rectify_partial_leaves_rest(self):
		obj = patches(origins=((0.1, 0.1),), cells=3, size=0.3, angle=math.radians(10))
		activate(obj)
		select_uv_faces(obj, [0])
		before = uvs(obj)
		self.run_op('uv.textools_rectify')
		self.assertTrue(same_uvs(uvs(obj)[8:], before[8:]))

	def test_relax(self):
		obj = patches(origins=((0.1, 0.1), (0.6, 0.6)), cells=4, size=0.3)
		layer = obj.data.uv_layers.active.uv
		center = Vector((0.25, 0.25))
		for item in layer:
			if (item.vector - center).length < 1e-4:
				item.vector += Vector((0.05, 0.05))
		activate(obj)
		select_uv_faces(obj, range(16))
		before = uvs(obj)
		meshes = len(bpy.data.meshes)
		self.run_op('uv.textools_relax')
		moved = uvs(obj)[5][2]
		self.assertLess((moved - center).length, 0.05)
		self.assertTrue(same_uvs(uvs(obj)[16:], before[16:]), "unselected island changed")
		self.assertEqual(len(bpy.data.meshes), meshes)
		self.assertEqual(len(bpy.data.objects), 1, "temporary object left behind")

	def test_unwrap_selected_only(self):
		obj = patches(origins=((0.1, 0.1), (0.6, 0.6)), scale=(1, 0.3))
		activate(obj)
		select_uv_faces(obj, range(4))
		before = uvs(obj)
		self.run_op('uv.textools_uv_unwrap')
		xmin, ymin, xmax, ymax = bounds(obj, range(4))
		self.assertClose((ymax - ymin) / (xmax - xmin), 1.0, 1e-2)
		self.assertTrue(same_uvs(uvs(obj)[4:], before[4:], 1e-4), "unselected island changed")
		self.assertEqual(selected_uv_faces(obj), set(range(4)))

	def test_unwrap_axis(self):
		obj = patches(origins=((0.1, 0.1),), scale=(1, 0.3))
		activate(obj)
		select_uv_faces(obj, range(4))
		before = uvs(obj)
		self.run_op('uv.textools_uv_unwrap', axis='x')
		for a, b in zip(before, uvs(obj)):
			for p, q in zip(a, b):
				self.assertClose(p.y, q.y)

	def test_stitch(self):
		# Two quads sharing a mesh edge, laid out as separate islands
		verts = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (2, 0, 0), (2, 1, 0)]
		faces = [(0, 1, 2, 3), (1, 4, 5, 2)]
		corners = [(0.1, 0.1), (0.3, 0.1), (0.3, 0.3), (0.1, 0.3), (0.6, 0.6), (0.8, 0.6), (0.8, 0.8), (0.6, 0.8)]
		obj = new_mesh_object("stitch", verts, faces, corners)
		activate(obj)
		select_uv_faces(obj, [0])
		before = uvs(obj)
		self.run_op('uv.textools_stitch')
		after = uvs(obj)
		self.assertTrue(same_uvs(after[:1], before[:1]), "the selected island should stay in place")
		self.assertClose(after[1][0], after[0][1])
		self.assertClose(after[1][3], after[0][2])


class ViewportUnwrap(TestCase):
	def _cylinder(self):
		with view_3d():
			bpy.ops.mesh.primitive_cylinder_add(vertices=12, depth=6, end_fill_type='NOTHING')
		obj = bpy.context.object
		bpy.ops.object.mode_set(mode='EDIT')
		bpy.ops.mesh.select_all(action='SELECT')
		with view_3d():
			bpy.ops.mesh.subdivide(number_cuts=1)
		return obj

	def test_edge_peel(self):
		for area in (uv_editor, view_3d):
			with self.subTest(area=area.__name__):
				reset()
				obj = self._cylinder()
				tool().mesh_select_mode = (False, True, False)
				bpy.ops.mesh.select_all(action='DESELECT')
				bm = edit_bmesh(obj)
				edge = next(e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1)
				edge.select_set(True)
				bmesh.update_edit_mesh(obj.data)
				with area():
					self.assertEqual(bpy.ops.uv.textools_unwrap_edge_peel(), {'FINISHED'})
				# A peeled tube is a rectangle: every quad is axis aligned, and none is degenerate
				for corners in uvs(obj):
					for p, q in zip(corners, corners[1:] + corners[:1]):
						self.assertLess(min(abs(p.x - q.x), abs(p.y - q.y)), 1e-3)
						self.assertGreater((p - q).length, 1e-3)
				xmin, ymin, xmax, ymax = bounds(obj)
				self.assertGreaterEqual(xmin, -1e-4)
				self.assertLessEqual(max(xmax, ymax), 1 + 1e-4)

	def test_iron(self):
		with view_3d():
			bpy.ops.mesh.primitive_cube_add()
		obj = bpy.context.object
		bpy.ops.object.mode_set(mode='EDIT')
		bpy.ops.mesh.select_all(action='DESELECT')
		bm = edit_bmesh(obj)
		neighbours = [bm.faces[0], bm.faces[0].edges[0].link_faces[0], bm.faces[0].edges[0].link_faces[1]]
		for face in neighbours:
			face.select_set(True)
		bmesh.update_edit_mesh(obj.data)
		with view_3d():
			self.assertEqual(bpy.ops.uv.textools_unwrap_faces_iron(), {'FINISHED'})
		self.assertEqual(tuple(tool().mesh_select_mode), (False, False, True))
		selected = [f.index for f in edit_bmesh(obj).faces if f.select]
		self.assertEqual(len(selected), 2)
		xmin, ymin, xmax, ymax = bounds(obj, selected)
		ratio = (xmax - xmin) / (ymax - ymin)
		self.assertClose(max(ratio, 1 / ratio), 2.0, 0.05)

	def test_smoothing(self):
		for soft in (False, True):
			with self.subTest(soft_self_border=soft):
				reset()
				with view_3d():
					bpy.ops.mesh.primitive_cylinder_add(vertices=8)
					bpy.ops.uv.textools_smoothing_uv_islands(soft_self_border=soft)
				mesh = bpy.context.object.data
				self.assertEqual(bpy.context.object.mode, 'OBJECT')
				sharp = sum(e.use_edge_sharp for e in mesh.edges)
				# 8 + 8 cap borders, plus the vertical seam of the side
				self.assertEqual(sharp, 16 if soft else 17)
