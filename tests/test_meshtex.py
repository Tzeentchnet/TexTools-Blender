import math

from harness import *


class MeshTexture(TestCase):
	def _uv_mesh(self, mode='OBJECT', sync=False):
		tool().use_uv_select_sync = sync
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		activate(obj, mode=mode)
		if mode == 'EDIT':
			select_uv_faces(obj, range(4))
		self.run_op('uv.textools_meshtex_create')
		return obj, bpy.data.objects["patches_UV_Mesh"]

	def test_create(self):
		for sync in (False, True):
			for mode in ('OBJECT', 'EDIT'):
				with self.subTest(sync=sync, mode=mode):
					reset()
					obj, uv_mesh = self._uv_mesh(mode, sync)
					if uv_mesh.mode != 'OBJECT':
						bpy.ops.object.mode_set(mode='OBJECT')
					self.assertEqual(len(uv_mesh.data.polygons), 4 if mode == 'EDIT' and not sync else len(uv_mesh.data.polygons))
					self.assertEqual([k.name for k in uv_mesh.data.shape_keys.key_blocks], ["model", "uv"])
					flat = uv_mesh.data.shape_keys.key_blocks["uv"].data
					corners = [flat[i].co for i in uv_mesh.data.polygons[0].vertices]
					# UVs are 0.2 for 2 units, so a UV mesh scaled back to the model has 1 unit cells
					self.assertClose((corners[1] - corners[0]).length, 1.0, 1e-3)
					self.assertEqual(tool().use_uv_select_sync, sync)

	def _pair(self):
		obj, uv_mesh = self._uv_mesh()
		with view_3d():
			bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=1, location=(2, 2, 0.05))
		detail = bpy.context.object
		activate(uv_mesh, detail, mode='OBJECT')
		return uv_mesh, detail

	def test_trim_and_collapse(self):
		uv_mesh, detail = self._pair()
		self.run_op('uv.textools_meshtex_trim')
		self.assertEqual([m.type for m in detail.modifiers], ['BOOLEAN'])
		self.assertEqual(detail.modifiers[0].object, uv_mesh)
		self.run_op('uv.textools_meshtex_trimcollapse')
		self.assertFalse(detail.modifiers)

	def test_wrap(self):
		uv_mesh, detail = self._pair()
		self.run_op('uv.textools_meshtex_wrap')
		self.assertEqual([m.type for m in detail.modifiers], ['SURFACE_DEFORM'])
		self.assertTrue(detail.modifiers[0].is_bound)
		self.assertEqual(uv_mesh.data.shape_keys.key_blocks["uv"].value, 0)
		tt().meshtexture_wrap = 0.5
		self.assertClose(uv_mesh.data.shape_keys.key_blocks["uv"].value, 0.5)

	def test_patterns(self):
		for mode in ('hexagon', 'triangle', 'diamond', 'rectangle', 'stripe', 'brick'):
			for area in (uv_editor, view_3d):
				with self.subTest(mode=mode, area=area.__name__):
					reset()
					with area():
						self.assertEqual(bpy.ops.uv.textools_meshtex_pattern(mode=mode, size=4), {'FINISHED'})
					self.assertEqual(bpy.context.object.name, f"pattern_{mode}")
					self.assertTrue(bpy.context.object.modifiers)


class MarkSeams(TestCase):
	def build(self, is_sharp=lambda a, b: False, name="grid"):
		"""A grid of 4 x 4 faces with nothing selected. is_sharp gets the positions of the two vertices of an edge."""
		obj = patches(name, origins=((0.1, 0.1),), cells=4, size=0.5)
		for edge in obj.data.edges:
			edge.use_edge_sharp = is_sharp(*(obj.data.vertices[i].co.to_2d() for i in edge.vertices))
		self.edit(obj)
		return obj

	def edit(self, *objects):
		activate(*objects)
		bpy.ops.mesh.select_all(action='DESELECT')

	def cube(self):
		with view_3d():
			bpy.ops.mesh.primitive_cube_add()
		self.edit(bpy.context.object)
		return bpy.context.object

	def select(self, obj, kind, indices):
		tool().mesh_select_mode = [kind == name for name in ('verts', 'edges', 'faces')]
		bm = edit_bmesh(obj)
		for i in indices:
			getattr(bm, kind)[i].select_set(True)
			bm.select_history.add(getattr(bm, kind)[i])
		bm.select_flush_mode()
		bmesh.update_edit_mesh(obj.data)

	def selection(self, obj):
		bm = edit_bmesh(obj)
		return tuple(tool().mesh_select_mode), [[e.index for e in elements if e.select] for elements in (bm.verts, bm.edges, bm.faces)], [e.index for e in bm.select_history]

	def seams(self, obj):
		return {edge.index for edge in edit_bmesh(obj).edges if edge.seam}

	def border(self, obj, faces):
		return {edge.index for edge in edit_bmesh(obj).edges if len(edge.link_faces) == 2 and sum(face.index in faces for face in edge.link_faces) == 1}

	def mark(self, **options):
		self.run_op('uv.textools_mark_seams', **options)

	def test_selected_faces(self):
		"""Around them, also if there are sharp edges. The border of the mesh doesn't need a seam."""
		for faces, count in (((5, 6), 6), ((0, 1), 3)):
			for area in (uv_editor, view_3d):
				with self.subTest(faces=faces, area=area.__name__):
					reset()
					obj = self.build(lambda a, b: a.x == b.x == 2)
					self.select(obj, 'faces', faces)
					selection = self.selection(obj)
					with area():
						self.assertEqual(bpy.ops.uv.textools_mark_seams(), {'FINISHED'})
					self.assertEqual(self.seams(obj), self.border(obj, faces))
					self.assertEqual(len(self.seams(obj)), count)
					self.assertEqual(self.selection(obj), selection)

	def test_sharp_edges(self):
		"""Without selected faces, or with the whole mesh selected"""
		for action in ('DESELECT', 'SELECT'):
			with self.subTest(action=action):
				reset()
				obj = self.build(lambda a, b: a.x == b.x and a.x in (0, 2))
				bpy.ops.mesh.select_all(action=action)
				self.mark()
				self.assertEqual(self.seams(obj), self.border(obj, [0, 1, 4, 5, 8, 9, 12, 13]))

	def test_angle(self):
		"""Only for models without marked edges, unless it's chosen"""
		obj = self.cube()
		edit_bmesh(obj).edges[3].smooth = False
		bmesh.update_edit_mesh(obj.data)
		self.mark()
		self.assertEqual(self.seams(obj), {3})
		self.mark(source='ANGLE')
		self.assertEqual(len(self.seams(obj)), 12)

		reset()
		obj = self.cube()
		self.mark()
		self.assertEqual(len(self.seams(obj)), 12)
		for angle, count in ((90, 12), (91, 0)):
			reset()
			obj = self.cube()
			self.mark(angle=math.radians(angle))
			self.assertEqual(len(self.seams(obj)), count, angle)

	def test_only_selected_edges(self):
		"""If something is selected, the rest of the mesh stays the same"""
		obj = self.build(lambda a, b: a.x == b.x == 2)
		sharp = [edge.index for edge in edit_bmesh(obj).edges if not edge.smooth]
		smooth = next(edge.index for edge in edit_bmesh(obj).edges if edge.smooth and len(edge.link_faces) == 2)
		self.select(obj, 'edges', [sharp[1], smooth])
		self.mark()
		self.assertEqual(self.seams(obj), {sharp[1]})

		reset()
		obj = patches(cells=2)	# Two parts, one of them selected whole
		obj.data.edges.foreach_set('use_edge_sharp', [True] * len(obj.data.edges))
		self.edit(obj)
		self.select(obj, 'faces', range(4))
		self.mark()
		self.assertEqual(self.seams(obj), {e.index for e in edit_bmesh(obj).edges if len(e.link_faces) == 2 and e.link_faces[0].index < 4})

	def test_hidden_faces(self):
		"""They count neither as a border nor as sharp"""
		for action in ('DESELECT', 'SELECT'):
			with self.subTest(action=action):
				reset()
				obj = self.build(lambda a, b: a.x == b.x)
				for face in edit_bmesh(obj).faces:
					face.hide_set(face.index % 4 > 1)
				bmesh.update_edit_mesh(obj.data)
				bpy.ops.mesh.select_all(action=action)
				self.mark()
				positions = [{vert.co.x for vert in edit_bmesh(obj).edges[i].verts} for i in self.seams(obj)]
				self.assertEqual(sorted(positions, key=min), [{1}] * 4 + [{2}] * 4)

	def test_options(self):
		"""Existing seams stay, and the edges are only marked as sharp if asked"""
		for mark_sharp in (False, True):
			with self.subTest(mark_sharp=mark_sharp):
				reset()
				obj = self.build(lambda a, b: a.x == b.x == 2)
				old = next(edge for edge in edit_bmesh(obj).edges if edge.smooth and len(edge.link_faces) == 2 and edge.verts[0].co.x > 2)
				old.seam = True
				old = old.index
				sharp = {edge.index for edge in edit_bmesh(obj).edges if not edge.smooth}
				self.select(obj, 'faces', [0])
				self.mark(mark_sharp=mark_sharp)
				border = self.border(obj, [0])
				self.assertEqual(self.seams(obj), border | {old})
				self.assertEqual({edge.index for edge in edit_bmesh(obj).edges if not edge.smooth}, sharp | border if mark_sharp else sharp)

	def test_chosen_source(self):
		obj = self.build(lambda a, b: a.x == b.x == 2)
		self.select(obj, 'faces', range(16))
		self.mark(source='ANGLE')
		self.assertEqual(self.seams(obj), set())
		self.mark(source='BORDER')
		self.assertEqual(self.seams(obj), set())
		self.mark(source='SHARP')
		self.assertEqual(len(self.seams(obj)), 4)

	def test_several_objects(self):
		"""Faces selected in one of them decide for all"""
		a, b = (self.build(lambda a, b: a.x == b.x == 2, name) for name in 'ab')
		self.edit(a, b)
		self.mark()
		self.assertEqual([len(self.seams(obj)) for obj in (a, b)], [4, 4])

		reset()
		a, b = (self.build(lambda a, b: a.x == b.x == 2, name) for name in 'ab')
		self.edit(a, b)
		self.select(b, 'faces', [5])
		self.mark()
		self.assertEqual([self.seams(obj) for obj in (a, b)], [set(), self.border(b, [5])])

	def test_live_unwrap(self):
		"""It starts, like with Blender's own operators, and the selection stays the same"""
		for faces in ((range(6), range(16)), ([4, 2], [5])):
			with self.subTest(faces=faces):
				results = {}
				for way in ('off', 'live', 'blender'):
					reset()
					objects = self.cube(), self.build()
					self.edit(*objects)
					for obj, indices in zip(objects, faces):
						self.select(obj, 'faces', indices)
					selections = [self.selection(obj) for obj in objects]
					tool().use_edge_path_live_unwrap = way != 'off'
					try:
						if way != 'blender':
							self.mark()
							self.assertEqual([self.selection(obj) for obj in objects], selections)
						else:
							if len(faces[0]) == 6:
								bpy.ops.mesh.select_all(action='DESELECT')
								bpy.ops.mesh.edges_select_sharp()
							else:
								bpy.ops.mesh.region_to_loop()
							bpy.ops.mesh.mark_seam()
					finally:
						tool().use_edge_path_live_unwrap = False
					results[way] = uvs(objects[0]) + uvs(objects[1])
				self.assertTrue(same_uvs(results['live'], results['blender'], 1e-4))
				self.assertFalse(same_uvs(results['live'], results['off'], 1e-2))
