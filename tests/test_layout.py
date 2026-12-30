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

	def test_randomize_within_bounds(self):
		"""Rounding the movement must not take the islands out of the image"""
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		for mode, steps in (('OFF', 0), ('INT', 0), ('STEPS', 0.1), ('STEPS', 0.3), ('STEPS', 0.5), ('STEPS', 0.7)):
			with self.subTest(mode=mode, steps=steps):
				moved = set()
				for seed in range(15):
					activate(obj)
					select_uv_faces(obj, range(8))
					self.run_op(
						'uv.textools_randomize', bool_bounds=True, round_mode=mode, steps=(steps, steps), rand_seed=seed)
					for faces in (range(4), range(4, 8)):
						xmin, ymin, xmax, ymax = bounds(obj, faces)
						self.assertGreaterEqual(min(xmin, ymin), -1e-5, seed)
						self.assertLessEqual(max(xmax, ymax), 1 + 1e-5, seed)
						offset = (xmin + xmax) / 2 - 0.5
						moved.add(round(offset, 3))
						if steps:
							self.assertClose(offset / steps, round(offset / steps), 1e-3)
				if mode == 'OFF' or 0 < steps < 0.4:
					self.assertGreater(len(moved), 2, "the islands should still move")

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

	def test_rotate_direction(self):
		"""The panel uses a negative angle for CCW, and a positive one for CW"""
		for label, angle, direction in (('CCW', -math.pi / 2, 1), ('CW', math.pi / 2, -1)):
			with self.subTest(label):
				obj = patches(origins=((0.4, 0.4),))
				activate(obj)
				select_uv_faces(obj, range(4))
				self.run_op('uv.textools_island_rotate_90', angle=angle)
				corners = uvs(obj)[0]
				self.assertClose(corners[1] - corners[0], (0, direction * 0.1))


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
				selection = uv.selection_store()
				bpy.ops.uv.select_all(action='SELECT')
				space.cursor_location = (0, 0)
				uv.selection_restore(selection)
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

	def test_relax_parts_and_borders(self):
		"""Selected faces smooth among themselves, and keep their size and center"""
		obj = patches(origins=((0.1, 0.1),), cells=6, size=0.6)
		activate(obj)
		faces = [0, 1, 2, 6, 7, 8, 12, 13, 14]
		select_uv_faces(obj, faces)
		before = uvs(obj)
		self.run_op('uv.textools_relax', iterations=2)
		after = uvs(obj)
		rest = [i for i in range(36) if i not in faces]
		self.assertTrue(same_uvs([after[i] for i in rest], [before[i] for i in rest]), "unselected faces changed")
		self.assertFalse(same_uvs([after[i] for i in faces], [before[i] for i in faces]))
		self.assertClose(bounds(obj, faces), (0.1, 0.1, 0.4, 0.4), 0.02)
		self.assertClose(after[0][2], after[7][0], 1e-6, "the relaxed faces should stay joined")
		self.assertEqual(selected_uv_faces(obj), set(faces))

	def test_relax_keeps_mode_and_selection(self):
		a, b = patches('a', cells=3), patches('b', cells=3)
		for active_selected in (True, False):
			for objects in ((a,), (a, b)):
				with self.subTest(active_selected=active_selected, objects=len(objects)):
					activate(*objects)
					for obj in objects:
						select_uv_faces(obj, range(9))
					bpy.context.view_layer.objects.active.select_set(active_selected)
					selected = {o.name for o in bpy.context.selected_objects}
					before = {o.name: uvs(o) for o in objects}
					self.run_op('uv.textools_relax')
					self.assertEqual({o.name for o in bpy.context.objects_in_mode}, {o.name for o in objects})
					self.assertEqual({o.name for o in bpy.context.selected_objects}, selected)
					self.assertEqual(bpy.context.view_layer.objects.active, a)
					self.assertEqual({o.name for o in bpy.data.objects}, {'a', 'b'})
					for obj in objects:
						if obj.select_get() or len(objects) == 1:
							self.assertFalse(same_uvs(uvs(obj), before[obj.name]), obj.name)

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

	def _strip(self, places, warp=0.0, angle=0.0):
		"""Quads in a row that share their mesh edges. Each one is a UV island at the given place."""
		n = len(places)
		verts = [(x, y, 0) for x in range(n + 1) for y in range(2)]
		faces = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)]
		corners = []
		for i, (x, y) in enumerate(places):
			c, s = math.cos(angle * i), math.sin(angle * i)
			for u, v in ((0, 0), (0.1, warp * i), (0.1, 0.1), (0, 0.1 - warp * i)):
				corners.append((x + u * c - v * s, y + u * s + v * c))
		return new_mesh_object("strip", verts, faces, corners)

	def test_stitch_keeps_selected_island(self):
		"""Borders that don't match are adapted on the neighbours only"""
		obj = self._strip(((0.6, 0.6), (0.1, 0.1), (0.4, 0.7), (0.8, 0.1)), warp=0.02, angle=0.7)
		for i in (1, 2):
			with self.subTest(island=i):
				activate(obj)
				select_uv_faces(obj, [i])
				before = uvs(obj)
				self.run_op('uv.textools_stitch')
				after = uvs(obj)
				self.assertTrue(same_uvs([after[i]], [before[i]], 1e-6), "the selected island changed")
				for left, right in ((i - 1, i), (i, i + 1)):
					self.assertClose(after[left][1], after[right][0], 1e-6)
					self.assertClose(after[left][2], after[right][3], 1e-6)
				self.assertEqual(selected_uv_faces(obj), {i})

	def test_stitch_stays_joined_when_moved(self):
		for mode in ('VERTEX', 'EDGE', 'FACE'):
			with self.subTest(mode=mode):
				obj = self._strip(((0.6, 0.6), (0.1, 0.1), (0.4, 0.7)))
				activate(obj)
				tool().uv_select_mode = mode
				bm = edit_bmesh(obj)
				sub('utilities.utilities_uv').select_uv_faces(bm, [bm.faces[1]])
				self.run_op('uv.textools_stitch')
				self.assertEqual(tool().uv_select_mode, mode)
				self.assertEqual({f.index for f in edit_bmesh(obj).faces if f.uv_select}, {1})
				self.run_op('transform.translate', value=(0.05, 0.02, 0))
				after = uvs(obj)
				self.assertClose(after[1][0], (0.15, 0.12))
				self.assertClose(after[0][1], after[1][0])
				self.assertClose(after[1][1], after[2][0])

	def test_stitch_all(self):
		obj = self._strip(((0.6, 0.6), (0.1, 0.1), (0.4, 0.7), (0.8, 0.1), (0.3, 0.3)), angle=1.1)
		activate(obj)
		for edge in edit_bmesh(obj).edges:
			edge.seam = True
		select_uv_faces(obj, range(5))
		before = uvs(obj)
		self.run_op('uv.textools_stitch')
		after = uvs(obj)
		self.assertTrue(same_uvs(after[:1], before[:1], 1e-6), "the first island should stay in place")
		for i in range(4):
			self.assertClose(after[i][1], after[i + 1][0], 1e-6)
			self.assertClose(after[i][2], after[i + 1][3], 1e-6)
			self.assertClose((after[i + 1][1] - after[i + 1][0]).length, 0.1)
		for edge in edit_bmesh(obj).edges:
			self.assertEqual(edge.seam, edge.is_boundary, "seams should be removed where islands were joined")

	def test_stitch_selected_edge(self):
		obj = self._strip(((0.6, 0.6), (0.1, 0.1), (0.4, 0.7)))
		activate(obj)
		select_uv_edges(obj, [(1, 1)])
		before = uvs(obj)
		self.run_op('uv.textools_stitch')
		after = uvs(obj)
		self.assertTrue(same_uvs(after[:2], before[:2]), "only the island across the selected edge should move")
		self.assertClose(after[1][1], after[2][0])
		self.assertClose(after[1][2], after[2][3])

	def test_stitch_three_faces_on_an_edge(self):
		verts = [(0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 0), (-1, 0, 0), (-1, 1, 0), (0, 0, 1), (0, 1, 1)]
		faces = [(0, 2, 3, 1), (0, 4, 5, 1), (0, 6, 7, 1)]
		corners = [(x + u, y + v) for x, y in ((0.1, 0.1), (0.4, 0.4), (0.7, 0.1)) for u, v in ((0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1))]
		obj = new_mesh_object("fin", verts, faces, corners)
		activate(obj)
		select_uv_faces(obj, [0])
		before = uvs(obj)
		self.run_op('uv.textools_stitch')
		after = uvs(obj)
		self.assertTrue(same_uvs(after[:1], before[:1]))
		for i in (1, 2):
			self.assertClose(after[i][0], after[0][0])
			self.assertClose(after[i][3], after[0][3])

	def test_stitch_closed_shape(self):
		"""The faces of a cube can't all be joined without distortion: they form a cross"""
		with view_3d():
			bpy.ops.mesh.primitive_cube_add()
		obj = bpy.context.object
		layer = obj.data.uv_layers.active.uv
		for polygon in obj.data.polygons:
			for i, corner in zip(polygon.loop_indices, ((0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1))):
				layer[i].vector = Vector(corner) + Vector((0.15 * polygon.index, 0.1))
		activate(obj)
		select_uv_faces(obj, range(6))
		self.run_op('uv.textools_stitch')
		faces = uvs(obj)
		for corners in faces:
			for p, q in zip(corners, corners[1:] + corners[:1]):
				self.assertClose((q - p).length, 0.1)
		islands = sub('utilities.utilities_uv').get_islands(
			edit_bmesh(obj), edit_bmesh(obj).loops.layers.uv.verify(), edit_bmesh(obj).faces)
		self.assertEqual(len(islands), 1)


class Rectify(TestCase):
	# A strip that is bent by 130 degrees, with short and long faces
	angles = 0, 0.1, 0.5, 0.6, 1.2, 1.5, 2.3

	def curve(self, x, y):
		radius = 0.1 + 0.08 * y
		return 0.5 + radius * math.cos(self.angles[x]), 0.5 + radius * math.sin(self.angles[x])

	def grid(self, nx, ny, uv, shape=None, flipped=()):
		"""Quads whose vertices are at uv(x, y) in the UVs, and in the mesh too unless there is a shape(x, y)"""
		shape = shape or uv
		row = nx + 1
		verts = [(*shape(x, y), 0) for y in range(ny + 1) for x in range(row)]
		faces = [(i, i + 1, i + row + 1, i + row) for y in range(ny) for i in range(y * row, y * row + nx)]
		faces = [face[::-1] if i in flipped else face for i, face in enumerate(faces)]
		return new_mesh_object('grid', verts, faces, [uv(i % row, i // row) for face in faces for i in face])

	def rectify(self, obj, faces=None, active=None, cursor=(0, 0)):
		activate(obj)
		bm = edit_bmesh(obj)
		select_uv_faces(obj, range(len(bm.faces)) if faces is None else faces)
		bm.faces.active = None if active is None else bm.faces[active]
		area_context('UV')['area'].spaces.active.cursor_location = cursor
		self.run_op('uv.textools_rectify')
		return uvs(obj)

	def assertRectangle(self, corners):
		sides = [b - a for a, b in zip(corners, corners[1:] + corners[:1])]
		for side in sides:
			self.assertLess(min(abs(side.x), abs(side.y)), 1e-5, corners)
			self.assertGreater(side.length, 1e-5, corners)
		self.assertClose(sides[0], -sides[2], 1e-5)
		self.assertClose(sides[1], -sides[3], 1e-5)
		self.assertClose(sides[0].dot(sides[1]), 0, 1e-7)

	def joined_edges(self, obj):
		bm = edit_bmesh(obj)
		layer = bm.loops.layers.uv.verify()
		return {
			edge.index for edge in bm.edges
			if all(len({tuple(round(i, 4) for i in loop[layer].uv) for loop in vert.link_loops if edge in loop.face.edges}) == 1 for vert in edge.verts)}

	def test_start_face(self):
		"""The active face and the 2D cursor don't change the result, and no face decides about the size alone"""
		before = uvs(self.grid(6, 2, self.curve))

		results = []
		for active in (None, *range(12)):
			for cursor in ((0, 0), (1, 0.4)):
				reset()
				results.append(self.rectify(self.grid(6, 2, self.curve), active=active, cursor=cursor))
				self.assertTrue(same_uvs(results[0], results[-1]), (active, cursor))
		after = results[0]
		for corners in after:
			self.assertRectangle(corners)

		for side in (0, 1):
			sides = [[sum((corners[(i + 1) % 4] - corners[i]).length for i in (side, side + 2)) for corners in faces] for faces in (before, after)]
			self.assertClose(sum(sides[0]), sum(sides[1]), 1e-4, "different size")
		center = [sum((uv for corners in faces for uv in corners), Vector((0, 0))) / 48 for faces in (before, after)]
		self.assertClose(*center)

		# Each column is as wide as it is long in the mesh
		widths = [(corners[1] - corners[0]).length for corners in after]
		spans = [b - a for a, b in zip(self.angles, self.angles[1:])]
		for i, width in enumerate(widths):
			self.assertClose(width / widths[0], math.sin(spans[i % 6] / 2) / math.sin(spans[0] / 2), 1e-2)

	def test_mirrored_halves(self):
		"""Both get the same size, although only one of them can have the active face"""
		obj = self.grid(6, 2, self.curve)
		mesh = obj.data
		uv = [tuple(item.vector) for item in mesh.uv_layers.active.uv]
		verts = [tuple(vert.co) for vert in mesh.vertices]
		faces = [tuple(polygon.vertices) for polygon in mesh.polygons]
		mirror = lambda point: (1.2 - point[0], *point[1:])
		both = (
			verts + [mirror(co) for co in verts], faces + [tuple(i + len(verts) for i in face) for face in faces],
			uv + [mirror(co) for co in uv])
		for active in (None, 0, 7, 20):
			reset()
			after = self.rectify(new_mesh_object('both', *both), active=active)
			for first, second in zip(after[:12], after[12:]):
				for a, b in zip(first, second):
					self.assertClose(a, mirror(b), 1e-4, active)

	def test_direction(self):
		"""Islands turn by 45 degrees at most, and mirrored ones stay mirrored"""
		for degrees in (0, 30, 60, 100, 200, 310):
			for mirrored in (1, -1):
				with self.subTest(degrees=degrees, mirrored=mirrored):
					reset()
					angle = math.radians(degrees)
					obj = patches(origins=((0.5, 0.5),), cells=3, size=0.3, angle=angle, scale=(1, 0.5 * mirrored))
					after = self.rectify(obj)
					turn = round(degrees / 90) * math.pi / 2
					self.assertClose((after[0][1] - after[0][0]).normalized(), (math.cos(turn), math.sin(turn)))
					self.assertClose((after[0][3] - after[0][0]).normalized(), (-math.sin(turn) * mirrored, math.cos(turn) * mirrored))
					self.assertClose((after[0][1] - after[0][0]).length, 0.1)
					self.assertClose((after[0][3] - after[0][0]).length, 0.05)

	def test_diagonal_islands(self):
		"""At exactly 45 degrees, all the islands turn to the same side"""
		origins = [(x / 5, y / 5) for x in range(5) for y in range(4)]
		after = self.rectify(patches(origins=origins, cells=2, size=0.1, angle=math.pi / 4), active=50)
		directions = {tuple(round(i, 3) + 0.0 for i in (corners[1] - corners[0]).normalized()) for corners in after}
		self.assertEqual(len(directions), 1)

	def test_clean_grid_stays(self):
		for angle in (0, math.pi / 2, math.pi):
			for scale in ((1, 1), (1, 0.2), (-1, 1)):
				with self.subTest(angle=angle, scale=scale):
					reset()
					obj = patches(origins=((0.5, 0.5),), cells=3, size=0.3, angle=angle, scale=scale)
					before = uvs(obj)
					self.assertTrue(same_uvs(before, self.rectify(obj, active=4)))

	def test_uv_borders(self):
		"""The UVs are cut where they were cut before, wherever the seams are"""
		verts = [(math.cos(i * math.pi / 4), math.sin(i * math.pi / 4), z) for z in (0, 1, 2) for i in range(8)]
		faces = [(z * 8 + i, z * 8 + (i + 1) % 8, z * 8 + 8 + (i + 1) % 8, z * 8 + 8 + i) for z in (0, 1) for i in range(8)]
		uv = [
			(0.1 + x / 10, 0.1 + y / 10 + (x - 4) ** 2 / 200)
			for z in (0, 1) for i in range(8) for x, y in ((i, z), (i + 1, z), (i + 1, z + 1), (i, z + 1))]
		for seam in (None, 3):
			with self.subTest(seam=seam):
				reset()
				obj = new_mesh_object('pipe', verts, faces, uv)
				activate(obj)
				for edge in edit_bmesh(obj).edges:
					edge.seam = {vert.index % 8 for vert in edge.verts} == {seam}
				before = self.joined_edges(obj)
				after = self.rectify(obj, active=5)
				for corners in after:
					self.assertRectangle(corners)
				self.assertEqual(self.joined_edges(obj), before)

	def test_small_faces(self):
		"""Faces that are smaller than a thousandth of the UV space"""
		uv = lambda x, y: (0.5 + 0.0004 * x, 0.5 + 0.0004 * y + 0.00002 * x * x)
		after = self.rectify(self.grid(5, 3, uv, lambda x, y: (x, y)))
		for corners in after:
			self.assertRectangle(corners)
			self.assertClose((corners[2] - corners[0]).length, 0.0004 * math.sqrt(2), 0.00003)

	def test_uneven_face(self):
		"""The two highest and the two lowest corners of this face aren't the ends of opposite sides"""
		obj = new_mesh_object('face', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)], [(0.84, 0.22), (0, 0.93), (0.11, 0.43), (0.25, 0.14)])
		corners = self.rectify(obj)[0]
		self.assertRectangle(corners)
		self.assertGreater((corners[1] - corners[0]).cross(corners[2] - corners[1]), 0.1)

	def test_unselected_rows(self):
		"""Only the selected faces decide about the distances"""
		uv = lambda x, y: (0.1 + 0.1 * x, 0.1 + 0.1 * y + 0.01 * x * x)
		shape = lambda x, y: (x if y < 2 else x + 9 * (x // 2), y)
		obj = self.grid(6, 4, uv, shape)
		before = uvs(obj)
		after = self.rectify(obj, faces=range(6))
		for corners in after[:6]:
			self.assertRectangle(corners)
			self.assertClose((corners[1] - corners[0]).length, (after[0][1] - after[0][0]).length, 1e-5)
		self.assertTrue(same_uvs(before[6:], after[6:]))

	def test_quads_beside_triangle(self):
		"""Quads on both sides of a triangle become grids, and the triangle stays"""
		points = [(0.1, 0.1), (0.3, 0.13), (0.3, 0.3), (0.12, 0.3), (0.5, 0.1), (0.7, 0.32), (0.5, 0.5)]
		faces = [(0, 1, 2, 3), (1, 4, 2), (4, 5, 6, 2)]
		for active in (None, 0, 2):
			with self.subTest(active=active):
				reset()
				obj = new_mesh_object('faces', [(*point, 0) for point in points], faces, [points[i] for face in faces for i in face])
				before = uvs(obj)
				after = self.rectify(obj, active=active)
				self.assertRectangle(after[0])
				self.assertRectangle(after[2])
				self.assertTrue(same_uvs(before[1:2], after[1:2]))

	def test_row_without_size(self):
		"""A row whose vertices lie on each other in the mesh doesn't take the size from the next rows"""
		heights = 0, 1, 1, 2, 3
		uv = lambda x, y: (0.1 + 0.1 * x, 0.1 + 0.1 * y + 0.01 * x * x)
		after = self.rectify(self.grid(3, 4, uv, lambda x, y: (x, heights[y])))
		sizes = [round((after[row * 3][3] - after[row * 3][0]).length, 4) for row in range(4)]
		self.assertEqual(sizes[1], 0)
		self.assertGreater(sizes[0], 0.05)
		self.assertEqual(sizes[0], sizes[2])
		self.assertEqual(sizes[0], sizes[3])

	def test_mesh_without_height(self):
		"""If all the rows have no size in the mesh, the UVs are still valid"""
		after = self.rectify(self.grid(3, 2, lambda x, y: (0.1 + 0.1 * x, 0.1 + 0.1 * y), lambda x, y: (x, 0)))
		self.assertTrue(all(math.isfinite(i) for corners in after for uv in corners for i in uv))
		self.assertClose((after[0][1] - after[0][0]).length, 0.1)

	def test_faces_around_corner(self):
		"""Three faces around a vertex can't become a grid: the active one stays connected to its neighbors in the UVs"""
		points = [(0.5, 0.5), (0.7, 0.5), (0.65, 0.75), (0.4, 0.7), (0.25, 0.55), (0.35, 0.3), (0.6, 0.25)]
		faces = [(0, 1, 2, 3), (0, 3, 4, 5), (0, 5, 6, 1)]
		uv = [points[i] for face in faces for i in face]
		opened = list(uv)
		opened[7] = 0.33, 0.35		# Between the last two faces, only the end in the middle is connected
		for name, coordinates, active, expected in (
				('first', uv, 0, {(0, 1), (0, 2)}), ('second', uv, 1, {(0, 1), (1, 2)}), ('third', uv, 2, {(0, 2), (1, 2)}),
				('opened, second', opened, 1, {(0, 1), (0, 2)}), ('opened, third', opened, 2, {(0, 1), (0, 2)})):
			with self.subTest(name):
				reset()
				obj = new_mesh_object('corner', [(*point, 0) for point in points], faces, coordinates)
				self.rectify(obj, active=active)
				joined = self.joined_edges(obj)
				self.assertEqual({
					tuple(sorted(face.index for face in edge.link_faces)) for edge in edit_bmesh(obj).edges
					if len(edge.link_faces) == 2 and edge.index in joined}, expected)

	def test_other_faces_are_returned(self):
		"""Edge Peel unwraps the faces that Rectify can't use"""
		points = [(0.1, 0.1), (0.3, 0.1), (0.3, 0.3), (0.1, 0.3), (0.5, 0.2)]
		faces = [(0, 1, 2, 3), (1, 4, 2)]
		obj = new_mesh_object('faces', [(*point, 0) for point in points], faces, [points[i] for face in faces for i in face])
		activate(obj)
		bm = edit_bmesh(obj)
		others = sub('operators.op_rectify').main(bm, bm.loops.layers.uv.verify(), set(bm.faces), {face: list(face.loops) for face in bm.faces})
		self.assertEqual(others, {bm.faces[1]})

	def test_flipped_normals(self):
		"""Faces that point the other way are still part of the grid"""
		results = []
		for flipped in ((), (0, 3, 8), range(12)):
			reset()
			obj = self.grid(6, 2, self.curve, flipped=flipped)
			after = self.rectify(obj, active=3)
			results.append([corners[::-1] if i in flipped else corners for i, corners in enumerate(after)])
		self.assertTrue(same_uvs(results[0], results[1]))
		self.assertTrue(same_uvs(results[0], results[2]))

	def test_neighbor_at_one_corner(self):
		"""In the UV Editor, selecting a face also selects the corner of a neighbor that only touches it there"""
		points = [(0.1, 0.1), (0.3, 0.13), (0.3, 0.3), (0.12, 0.3), (0.5, 0.33), (0.5, 0.5), (0.32, 0.5)]
		faces = [(0, 1, 2, 3), (2, 4, 5, 6)]
		obj = new_mesh_object('faces', [(*point, 0) for point in points], faces, [points[i] for face in faces for i in face])
		activate(obj)
		tool().uv_select_mode = 'FACE'
		bm = edit_bmesh(obj)
		bm.faces[0].uv_select_set(True)
		bm.faces[1].loops[0].uv_select_vert = True
		bmesh.update_edit_mesh(obj.data)
		self.run_op('uv.textools_rectify')
		self.assertRectangle(uvs(obj)[0])

	def test_vertices(self):
		"""Without a selected face, the vertices are aligned in the direction they mostly have"""
		uv = lambda x, y: (0.1 + 0.1 * x + 0.02 * y, 0.1 + 0.1 * y + 0.01 * x)
		for line, axis in (([(face, corner) for face in range(4) for corner in (0, 1)], 1), ([(face, corner) for face in (0, 4, 8) for corner in (0, 3)], 0)):
			with self.subTest(axis=axis):
				reset()
				obj = self.grid(4, 3, uv)
				activate(obj)
				tool().uv_select_mode = 'VERTEX'
				bm = edit_bmesh(obj)
				for face, corner in line:
					bm.faces[face].loops[corner].uv_select_vert = True
				bmesh.update_edit_mesh(obj.data)
				before = uvs(obj)
				self.run_op('uv.textools_rectify')
				after = uvs(obj)
				self.assertEqual(len({round(after[face][corner][axis], 5) for face, corner in line}), 1)
				for i, corners in enumerate(after):
					for j, corner in enumerate(corners):
						if (i, j) in line:
							self.assertClose(corner[1 - axis], before[i][j][1 - axis])
						else:
							self.assertClose(corner, before[i][j])


class SplitSharpEdges(TestCase):
	def setUp(self):
		super().setUp()
		tt().size = 1024, 1024

	def build(self, is_sharp, obj=None, **options):
		"""A grid of 4 x 4 faces with 128 pixels each. is_sharp gets the positions of the two vertices of an edge."""
		obj = obj or patches(**{'origins': ((0.1, 0.1),), 'cells': 4, 'size': 0.5, **options})
		activate(obj)
		for edge in edit_bmesh(obj).edges:
			edge.smooth = not is_sharp(*(vert.co.to_2d() for vert in edge.verts))
		bmesh.update_edit_mesh(obj.data)
		return obj

	def split(self, expect='FINISHED', **options):
		with uv_editor():
			bpy.ops.uv.select_all(action='SELECT')
		self.run_op('uv.textools_edge_split_bevel', expect=expect, **options)

	def gaps(self, obj):
		"""Pixels between both sides of each sharp edge, at its two ends"""
		bm = edit_bmesh(obj)
		layer = bm.loops.layers.uv.verify()

		def position(loop, vert):
			loop = loop if loop.vert == vert else loop.link_loop_next
			return Vector(loop[layer].uv[i] * tt().size[i] for i in (0, 1))

		gaps = []
		for edge in bm.edges:
			if not edge.smooth and len(edge.link_loops) == 2:
				a, b = edge.link_loops
				along = (position(a, edge.verts[1]) - position(a, edge.verts[0])).normalized()
				self.assertClose(along, (position(b, edge.verts[1]) - position(b, edge.verts[0])).normalized(), 1e-3, "sides aren't parallel")
				gaps.append(tuple(round(abs((position(a, vert) - position(b, vert)).cross(along)), 1) for vert in edge.verts))
		return gaps

	def areas(self, obj):
		return [sum(a.cross(b) for a, b in zip(corners, corners[1:] + corners[:1])) / 2 for corners in uvs(obj)]

	def test_line(self):
		"""The gap has the same width in all directions, also in a texture that isn't square"""
		for angle, size in ((0, (1024, 1024)), (0.3, (1024, 1024)), (0.3, (2048, 512)), (math.pi / 2, (2048, 512))):
			with self.subTest(angle=angle, size=size):
				reset()
				tt().size = size
				obj = self.build(lambda a, b: a.y == b.y == 2, angle=angle)
				before = uvs(obj)
				self.split(padding=16)
				self.assertEqual(self.gaps(obj), [(16, 16)] * 4)
				self.assertTrue(same_uvs(uvs(obj)[:4] + uvs(obj)[12:], before[:4] + before[12:]), "faces without a sharp edge changed")
				self.assertTrue(same_uvs(uvs(obj), before, 16 / min(size)), "corners moved too far")

	def test_corner_and_crossing(self):
		corner = lambda a, b: (a.y == b.y == 2 and min(a.x, b.x) >= 2) or (a.x == b.x == 2 and min(a.y, b.y) >= 2)
		crossing = lambda a, b: a.y == b.y == 2 or a.x == b.x == 2
		for is_sharp, count in ((corner, 4), (crossing, 8)):
			with self.subTest(count=count):
				reset()
				obj = self.build(is_sharp)
				self.split(padding=16)
				self.assertEqual(self.gaps(obj), [(16, 16)] * count)

	def test_line_that_ends_inside(self):
		"""The UVs stay joined at the end of the line"""
		obj = self.build(lambda a, b: a.y == b.y == 2 and max(a.x, b.x) <= 2)
		self.split(padding=16)
		for face, corner in ((5, 2), (6, 3), (9, 1), (10, 0)):
			self.assertClose(uvs(obj)[face][corner], (0.35, 0.35))
		self.assertClose(uvs(obj)[4][3], (0.1, 0.35 - 8 / 1024))
		self.assertClose(uvs(obj)[8][0], (0.1, 0.35 + 8 / 1024))

	def test_cube(self):
		"""Only the edges that are joined in the UVs move. The other sides of the faces stay in place."""
		bpy.ops.mesh.primitive_cube_add()
		obj = self.build(lambda a, b: True, bpy.context.object)
		before = bounds(obj)
		areas = self.areas(obj)
		self.split(padding=16)
		self.assertClose(bounds(obj), before)
		side = 256
		expected = sorted([(side - 16) ** 2, (side - 8) * side, (side - 8) * side, (side - 8) * side, (side - 8) * side, (side - 16) * side])
		self.assertClose([area * 1024 ** 2 for area in areas], [side ** 2] * 6, 1)
		self.assertClose(sorted(area * 1024 ** 2 for area in self.areas(obj)), expected, 1)

	def test_split_twice(self):
		"""Edges that are already apart don't move again"""
		obj = self.build(lambda a, b: a.y == b.y == 2)
		self.split(padding=16)
		before = uvs(obj)
		self.split(expect='CANCELLED', padding=16)
		self.assertTrue(same_uvs(uvs(obj), before, 0))

	def test_nothing_sharp(self):
		obj = self.build(lambda a, b: False)
		before = uvs(obj)
		self.split(expect='CANCELLED')
		self.assertTrue(same_uvs(uvs(obj), before, 0))

	def test_selection(self):
		"""Only the selected edges are split, and the selection stays the same"""
		for sync in (False, True):
			with self.subTest(sync=sync):
				reset()
				tt().size = 1024, 1024
				tool().use_uv_select_sync = sync
				obj = self.build(lambda a, b: a.y == b.y and a.y in (1, 3))
				if sync:
					bpy.ops.mesh.select_all(action='DESELECT')
					bpy.ops.mesh.select_mode(type='EDGE')
					for edge in edit_bmesh(obj).edges:
						if all(vert.co.y == 1 for vert in edge.verts):
							edge.select_set(True)
					bmesh.update_edit_mesh(obj.data)
					get_selection = lambda: [edge.select for edge in edit_bmesh(obj).edges]
				else:
					select_uv_edges(obj, [(face, 2) for face in range(4)])	# The upper edges of the first row, on one side only
					get_selection = lambda: [loop.uv_select_edge for face in edit_bmesh(obj).faces for loop in face.loops]
				selection = get_selection()
				self.run_op('uv.textools_edge_split_bevel', padding=16)
				self.assertEqual(sorted(self.gaps(obj)), [(0, 0)] * 4 + [(16, 16)] * 4)
				self.assertEqual(get_selection(), selection)

	def test_several_objects(self):
		objects = [self.build(lambda a, b: a.y == b.y == 2, patches(name, origins=((0.1, 0.1),), cells=4, size=0.5)) for name in 'ab']
		activate(*objects)
		self.split(padding=16)
		for obj in objects:
			self.assertEqual(self.gaps(obj), [(16, 16)] * 4)

	def test_small_faces(self):
		"""The gap gets narrower before a face flips"""
		is_sharp = lambda a, b: a.y == b.y and a.y in (1, 2, 3)
		obj = self.build(is_sharp)
		areas = self.areas(obj)
		self.split(padding=256)
		for area, before in zip(self.areas(obj), areas):
			self.assertGreater(area, before * 0.2)
		for gap in self.gaps(obj):
			self.assertGreater(min(gap), 32)
			self.assertLess(max(gap), 128)

		# The message only counts the edges with a narrower gap
		function = sub('operators.op_edge_split_bevel').split_sharp_edges
		for padding, count in ((16, 0), (256, 12)):
			reset()
			obj = self.build(is_sharp)
			bm = edit_bmesh(obj)
			split, narrow = function(bm, bm.loops.layers.uv.verify(), (1024, 1024), padding, lambda loop: True)
			self.assertEqual((len(split), len(narrow)), (12, count))

	def test_outline(self):
		"""The ends of a line slide along the outline of the island"""
		verts = [(0, 0, 0), (4, 0, 0), (1, 1, 0), (3, 1, 0), (0, 2, 0), (4, 2, 0)]
		faces = [(0, 1, 3, 2), (2, 3, 5, 4)]
		obj = new_mesh_object("hourglass", verts, faces, [(0.1 + verts[i][0] / 8, 0.1 + verts[i][1] / 8) for face in faces for i in face])
		self.build(lambda a, b: a.y == b.y == 1, obj)
		self.split(padding=16)
		self.assertEqual(self.gaps(obj), [(16, 16)])
		half = 8 / 1024
		self.assertClose(uvs(obj)[0][3], (0.1 + 1 / 8 - half, 0.1 + 1 / 8 - half))
		self.assertClose(uvs(obj)[1][1], (0.1 + 3 / 8 + half, 0.1 + 1 / 8 + half))

	def test_mirrored_halves(self):
		"""Faces that lie on top of each other have no space between them to open"""
		verts = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)]
		corners = [(0.1, 0.1), (0.3, 0.1), (0.3, 0.3), (0.1, 0.3), (0.3, 0.1), (0.1, 0.1), (0.1, 0.3), (0.3, 0.3)]
		obj = self.build(lambda a, b: a.x == b.x == 1, new_mesh_object("halves", verts, [(0, 1, 4, 3), (1, 2, 5, 4)], corners))
		self.split(expect='CANCELLED')
		self.assertClose(uvs(obj)[0][1], (0.3, 0.1))

	def test_padding_of_the_panel(self):
		"""It's the default each time, also after another value was used"""
		for panel, options, gap in ((10, {}, 10), (10, {'padding': 20}, 20), (6, {}, 6)):
			tt().padding = panel
			obj = self.build(lambda a, b: a.y == b.y == 2)
			self.split(**options)
			self.assertEqual(self.gaps(obj), [(gap, gap)] * 4)


class UnusualMeshes(TestCase):
	"""The tools read the UVs through a temporary mesh, so every kind of data has to survive that"""

	def _run(self, obj):
		for name in ('relax', 'rectify', 'stitch', 'island_align_world', 'select_islands_overlap', 'select_islands_outline'):
			with self.subTest(name):
				activate(obj)
				select_uv_faces(obj, range(4))
				meshes = set(bpy.data.meshes.keys())
				self.run_op('uv.textools_' + name)
				self.assertEqual(obj.mode, 'EDIT')
				self.assertEqual(set(bpy.data.meshes.keys()), meshes)

	def test_shape_keys(self):
		obj = patches()
		obj.shape_key_add(name="Basis")
		key = obj.shape_key_add(name="Key")
		key.data[0].co.z = 1
		self._run(obj)
		bpy.ops.object.mode_set(mode='OBJECT')
		self.assertEqual([k.name for k in obj.data.shape_keys.key_blocks], ["Basis", "Key"])
		self.assertClose(obj.data.shape_keys.key_blocks["Key"].data[0].co, (0, 0, 1))

	def test_other_uv_maps(self):
		obj = patches()
		names = ["UVMap", "Lightmap", "UVMap.001"]
		for i, name in enumerate(names[1:], 1):
			for corner in obj.data.uv_layers.new(name=name).uv:
				corner.vector = (0.1 * i, 0.3)
		obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
		self._run(obj)
		bpy.ops.object.mode_set(mode='OBJECT')
		self.assertEqual([layer.name for layer in obj.data.uv_layers], names)
		for i, name in enumerate(names[1:], 1):
			for corner in obj.data.uv_layers[name].uv:
				self.assertClose(corner.vector, (0.1 * i, 0.3))

	def test_neighbours_with_stacked_uvs(self):
		"""Two faces with the same UVs, one of them mirrored, aren't connected if the UVs of their common edge differ"""
		verts = [(x, y, 0) for y in range(2) for x in range(3)]
		square = [(0, 0), (1, 0), (1, 1), (0, 1)]
		obj = new_mesh_object("mirrored", verts, [(0, 1, 4, 3), (1, 2, 5, 4)], square + square[::-1])
		activate(obj)
		bm = edit_bmesh(obj)
		islands = sub('utilities.utilities_uv').get_islands(bm, bm.loops.layers.uv.active, bm.faces)
		self.assertEqual([len(island) for island in islands], [1, 1])

	def test_loose_and_hidden_parts(self):
		obj = patches(origins=((0, 0), (0.5, 0), (0, 0.5)))
		mesh = obj.data
		mesh.vertices.add(3)
		mesh.edges.add(1)
		mesh.edges[-1].vertices = (len(mesh.vertices) - 3, len(mesh.vertices) - 2)
		mesh.update(calc_edges_loose=True)
		for i in range(8, 12):
			mesh.polygons[i].hide = True
		before = uvs(obj)
		self._run(obj)
		self.assertTrue(same_uvs(uvs(obj)[4:], before[4:]))


class ViewportUnwrap(TestCase):
	def test_live_unwrap(self):
		"""Live Unwrap in the 3D View reacts to the seams that the tools mark"""
		def iron():
			tool().mesh_select_mode = (False, False, True)
			bm = edit_bmesh(obj)
			for f in bm.faces:
				f.select_set(f.index < 4)

		def edge_peel():
			tool().mesh_select_mode = (False, True, False)
			bpy.ops.mesh.select_all(action='DESELECT')
			edit_bmesh(obj).faces[4].edges[0].select_set(True)

		def straight():
			select_uv_edges(obj, [(0, 0), (1, 0)])

		for name, prepare in (
				('unwrap_faces_iron', iron), ('unwrap_edge_peel', edge_peel), ('island_straighten_edge_loops', straight)):
			with self.subTest(name):
				results = []
				for live in (False, True):
					reset()
					obj = patches(origins=((0.1, 0.1), (0.5, 0.5), (0.7, 0.2)), angle=0.3)
					activate(obj)
					prepare()
					bmesh.update_edit_mesh(obj.data)
					tool().use_edge_path_live_unwrap = live
					try:
						self.run_op('uv.textools_' + name)
						self.assertEqual(tool().use_edge_path_live_unwrap, live)
					finally:
						tool().use_edge_path_live_unwrap = False
					results.append(uvs(obj))
				self.assertTrue(same_uvs(*results, 1e-4))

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

	def test_iron_uses_mesh_selection(self):
		"""The same faces are unwrapped in both editors, whatever is selected in the UV Editor"""
		faces = [2, 4, 5, 6, 8, 9]		# On two of the four islands
		results = []
		for area in (view_3d, uv_editor):
			for sync in (False, True):
				for uvs_selected in (False, True):
					with self.subTest(area=area.__name__, sync=sync, uvs_selected=uvs_selected):
						reset()
						tool().use_uv_select_sync = sync
						obj = self._shared_corners()
						activate(obj)
						if uvs_selected:
							with uv_editor():
								bpy.ops.uv.select_all(action='SELECT')
						bm = edit_bmesh(obj)
						for face in bm.faces:
							face.select_set(face.index in faces)
						bmesh.update_edit_mesh(obj.data)
						before = uvs(obj)
						with area():
							self.assertEqual(bpy.ops.uv.textools_unwrap_faces_iron(), {'FINISHED'})
						after = uvs(obj)
						changed = [i for i in range(16) if not same_uvs([after[i]], [before[i]])]
						self.assertEqual(changed, faces)
						results.append(after)
		for result in results[1:]:
			self.assertTrue(same_uvs(result, results[0], 1e-4))

	def _shared_corners(self):
		"""A 4 x 4 grid with a UV island in each corner"""
		verts = [(x + 0.2 * (y % 2), y, 0) for y in range(5) for x in range(5)]
		faces = [(y * 5 + x, y * 5 + x + 1, y * 5 + x + 6, y * 5 + x + 5) for y in range(4) for x in range(4)]
		corners = [
			((x + dx + 2 * (x // 2)) / 6, (y + dy + 2 * (y // 2)) / 6)
			for y in range(4) for x in range(4) for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1))]
		return new_mesh_object("grid", verts, faces, corners)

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
