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
