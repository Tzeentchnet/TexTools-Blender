from harness import *


class ColorID(TestCase):
	def colors(self, obj):
		if obj.mode != 'OBJECT':
			bpy.ops.object.mode_set(mode='OBJECT')
		layer = obj.data.color_attributes['TexTools_colorID']
		return [tuple(round(c, 2) for c in layer.data[p.loop_start].color) for p in obj.data.polygons]

	def test_assign_materials(self):
		obj = patches()
		activate(obj)
		bpy.ops.mesh.select_all(action='DESELECT')
		bm = edit_bmesh(obj)
		bm.faces[3].select_set(True)
		bmesh.update_edit_mesh(obj.data)
		self.run_op('uv.textools_color_assign', index=1)
		self.assertEqual(obj.mode, 'EDIT')
		bpy.ops.object.mode_set(mode='OBJECT')
		self.assertEqual([p.material_index for p in obj.data.polygons], [0, 0, 0, 1, 0, 0, 0, 0])
		self.assertEqual(obj.material_slots[1].name, 'TT_color_01')
		self.assertClose(principled(obj.material_slots[1].material).inputs['Base Color'].default_value, (0, 0, 1, 1))

	def test_assign_and_select_vertex_colors(self):
		for gamma in (False, True):
			with self.subTest(gamma=gamma):
				reset()
				prefs().bool_color_id_vertex_color_gamma = gamma
				tt().color_assign_mode = 'VERTEXCOLORS'
				tt().color_ID_color_2 = (0.2, 0.5, 0.1)
				obj = patches()
				activate(obj)
				bpy.ops.mesh.select_all(action='DESELECT')
				bm = edit_bmesh(obj)
				bm.faces[2].select_set(True)
				bmesh.update_edit_mesh(obj.data)
				self.run_op('uv.textools_color_assign', index=2)
				colors = self.colors(obj)
				if not gamma:
					self.assertClose(colors[2], (0.2, 0.5, 0.1, 1), 0.02)
				self.assertNotEqual(colors[2], colors[3])
				self.run_op('uv.textools_color_select_vertex', index=2)
				self.assertEqual([f.index for f in edit_bmesh(obj).faces if f.select], [2])
		prefs().bool_color_id_vertex_color_gamma = False

	def test_vertex_colors_and_other_attributes(self):
		"""The colors become the active ones, and the other attributes of the mesh stay as they are."""
		tt().color_assign_mode = 'VERTEXCOLORS'
		tt().color_ID_color_0 = (1, 0, 0)
		obj = patches()
		attributes, colors = obj.data.attributes, obj.data.color_attributes
		attributes.new("mine", 'FLOAT', 'POINT')
		layer = colors.new(name="painted", type='BYTE_COLOR', domain='CORNER')
		layer.data.foreach_set('color', (1, 0, 0, 1) * 4 + (0, 0, 1, 1) * (len(layer.data) - 4))
		attributes.active = attributes["mine"]
		activate(obj)
		self.run_op('uv.textools_color_assign', index=1)
		self.assertEqual((attributes.active.name, colors.active_color.name), ("mine", "TexTools_colorID"))
		self.assertEqual(colors[colors.render_color_index].name, "TexTools_colorID")

		# Without them, the ones that are left count, although Blender 5.3 doesn't activate them
		self.run_op('uv.textools_color_clear')
		self.assertEqual([color.name for color in colors], ["painted"])
		self.run_op('uv.textools_color_select_vertex', index=0)
		self.assertEqual([face.index for face in edit_bmesh(obj).faces if face.select], [0])

	def test_select_material_and_clear(self):
		obj = patches()
		activate(obj)
		self.run_op('uv.textools_color_assign', index=0)
		bpy.ops.mesh.select_all(action='DESELECT')
		bm = edit_bmesh(obj)
		bm.faces[5].select_set(True)
		bmesh.update_edit_mesh(obj.data)
		self.run_op('uv.textools_color_assign', index=2)
		self.run_op('uv.textools_color_select', index=2)
		self.assertEqual([f.index for f in edit_bmesh(obj).faces if f.select], [5])
		self.run_op('uv.textools_color_clear')
		self.assertEqual(len(obj.material_slots), 0)
		self.assertFalse([m for m in bpy.data.materials if m.name.startswith('TT_color')])

	def test_elements_directions_materials(self):
		obj = patches()
		activate(obj)
		self.run_op('uv.textools_color_from_elements')
		self.assertEqual(obj.mode, 'EDIT')
		bpy.ops.object.mode_set(mode='OBJECT')
		slots = [p.material_index for p in obj.data.polygons]
		self.assertEqual(len(set(slots[:4])), 1)
		self.assertNotEqual(slots[0], slots[4])

		reset()
		with view_3d():
			bpy.ops.mesh.primitive_cube_add()
		obj = bpy.context.object
		self.run_op('uv.textools_color_from_directions', directions='6')
		self.assertEqual(len({p.material_index for p in obj.data.polygons}), 6)

		reset()
		obj = patches()
		for name in ("a", "b"):
			obj.data.materials.append(new_material(name))
		for p in obj.data.polygons[4:]:
			p.material_index = 1
		activate(obj, mode='OBJECT')
		self.run_op('uv.textools_color_from_materials')
		self.assertEqual([p.material_index for p in obj.data.polygons], [0] * 4 + [1] * 4)
		self.assertEqual(obj.material_slots[0].name, 'TT_color_00')

	def test_from_keeps_mode_and_selection(self):
		"""Undo in Edit Mode also brings back the materials, but only a Blender with a window has an undo history."""
		def get_selection():
			bm = edit_bmesh(obj)
			return [[e.index for e in elements if e.select] for elements in (bm.verts, bm.edges, bm.faces)], [e.index for e in bm.select_history]

		for name, options in (('elements', {}), ('directions', {'directions': '6'}), ('materials', {})):
			for assign_mode in ('MATERIALS', 'VERTEXCOLORS'):
				for select_mode, picked in (('VERT', [1, 0]), ('EDGE', [2]), ('FACE', [5, 3]), ('FACE', [])):
					with self.subTest(name=name, assign_mode=assign_mode, select_mode=select_mode, picked=picked):
						reset()
						tt().color_assign_mode = assign_mode
						obj = patches()
						obj.data.materials.append(new_material("own"))
						activate(obj)
						bpy.ops.mesh.select_all(action='DESELECT')
						bpy.ops.mesh.select_mode(type=select_mode)
						bm = edit_bmesh(obj)
						elements = {'VERT': bm.verts, 'EDGE': bm.edges, 'FACE': bm.faces}[select_mode]
						for index in picked:
							elements[index].select_set(True)
							bm.select_history.add(elements[index])
						bm.select_flush_mode()
						bmesh.update_edit_mesh(obj.data)
						selection, select_modes = get_selection(), tuple(tool().mesh_select_mode)
						for mode in ('EDIT', 'OBJECT'):
							bpy.ops.object.mode_set(mode=mode)
							self.run_op('uv.textools_color_from_' + name, **options)
							self.assertEqual((obj.mode, tuple(tool().mesh_select_mode)), (mode, select_modes))
							bpy.ops.object.mode_set(mode='EDIT')
							self.assertEqual(get_selection()[0], selection[0])
							if mode == 'EDIT':
								self.assertEqual(get_selection(), selection)

	def test_elements_of_hidden_faces(self):
		"""They don't count as elements of their own."""
		obj = patches()
		activate(obj)
		for face in edit_bmesh(obj).faces[4:]:
			face.hide_set(True)
		bmesh.update_edit_mesh(obj.data)
		self.run_op('uv.textools_color_from_elements')
		self.assertEqual(tt().color_ID_count, 2)
		self.assertEqual([f.hide for f in edit_bmesh(obj).faces], [False] * 4 + [True] * 4)

	def test_elements_after_more_colors(self):
		"""With fewer colors than before, material slots are removed in between."""
		obj = patches()
		activate(obj, mode='OBJECT')
		self.run_op('uv.textools_color_from_directions', directions='6')
		self.assertEqual(len(obj.material_slots), 6)
		self.run_op('uv.textools_color_from_elements')
		self.assertEqual(len(obj.material_slots), 2)
		self.assertEqual([p.material_index for p in obj.data.polygons], [0] * 4 + [1] * 4)

	def test_convert(self):
		obj = patches()
		activate(obj)
		self.run_op('uv.textools_color_from_elements')
		bpy.ops.object.mode_set(mode='OBJECT')
		expected = [tuple(getattr(tt(), f"color_ID_color_{p.material_index}")) for p in obj.data.polygons]
		self.run_op('uv.textools_color_convert_to_vertex_colors')
		colors = self.colors(obj)
		self.assertNotEqual(colors[0], colors[4])
		self.assertClose(colors[0][:3], expected[0], 0.02)
		self.run_op('uv.textools_color_convert_to_texture')
		self.assertEqual(len(obj.material_slots), 1)
		image = bpy.data.images['TT_atlas_patches']
		corners = uvs(obj)
		pixels = image.pixels[:]
		size = image.size[0]

		def sample(uv):
			i = (int(uv.y * size) * size + int(uv.x * size)) * 4
			return pixels[i:i + 3]
		self.assertClose(sample(corners[0][0]), [c ** (1 / 2.2) for c in expected[0]], 0.02)
		self.assertClose(sample(corners[4][0]), [c ** (1 / 2.2) for c in expected[4]], 0.02)

	def test_palette_leaves_other_objects_alone(self):
		obj = patches()
		names = [f"user{i}" for i in range(6)]
		for name in names:
			obj.data.materials.append(new_material(name))
		for i, polygon in enumerate(obj.data.polygons):
			polygon.material_index = i % 6
		for mode in ('OBJECT', 'EDIT'):
			with self.subTest(mode=mode):
				activate(obj, mode=mode)
				tt().color_ID_templates = '3d3d3d,7f7f7f,b8b8b8,ffffff'
				tt().color_ID_count = 3
				tt().color_ID_color_0 = (1, 1, 1)
				tt().color_assign_mode = 'VERTEXCOLORS'
				tt().color_assign_mode = 'MATERIALS'
				bpy.ops.object.mode_set(mode='OBJECT')
				self.assertEqual([m.name for m in obj.data.materials], names)
				self.assertEqual([p.material_index for p in obj.data.polygons], [i % 6 for i in range(8)])
				self.assertEqual(sorted(m.name for m in bpy.data.materials), names)
		curve = bpy.data.objects.new("curve", bpy.data.curves.new("curve", 'CURVE'))
		bpy.context.scene.collection.objects.link(curve)
		activate(curve, mode='OBJECT')
		tt().color_ID_count = 7

	def test_template_updates_every_color(self):
		obj = patches()
		activate(obj)
		self.run_op('uv.textools_color_assign', index=0)
		self.run_op('uv.textools_color_assign', index=1)
		tt().color_ID_templates = '3d3d3d,7f7f7f,b8b8b8,ffffff'
		for i, value in enumerate((0x3d, 0x7f)):
			color = principled(bpy.data.materials[f'TT_color_{i:02d}']).inputs['Base Color'].default_value
			self.assertClose(color[0], (value / 255) ** 2.2, 1e-3)

	def test_hex_round_trip(self):
		color = sub('utilities.utilities_color')
		for value in ("#000000", "#FFFFFF", "#003153", "#9DB63A", "#010203", "#FAFBFC"):
			self.assertEqual(color.color_to_hex(color.hex_to_color(value)), value)

	def test_many_elements(self):
		"""More elements than the 20 available IDs wrap around."""
		obj = patches(origins=[(i / 30, 0) for i in range(23)], size=0.02, cells=1)
		activate(obj)
		self.run_op('uv.textools_color_from_elements')
		self.assertEqual(tt().color_ID_count, 20)
		bpy.ops.object.mode_set(mode='OBJECT')
		self.assertEqual(max(p.material_index for p in obj.data.polygons), 19)


class Textures(TestCase):
	def test_reload_keeps_used_data(self):
		material = new_material("used")
		obj = patches()
		obj.data.materials.append(material)
		for i in range(6):
			bpy.data.materials.new(f"unused{i}")
			bpy.data.images.new(f"unused{i}", 4, 4)
		activate(obj, mode='OBJECT')
		self.run_op('uv.textools_texture_reload_all')
		self.assertEqual([m.name for m in bpy.data.materials], ["used"])
		self.assertFalse([i for i in bpy.data.images if i.name.startswith("unused")])

	def test_reload_keeps_unsaved_images(self):
		import tempfile
		with tempfile.TemporaryDirectory() as folder:
			images = {}
			for name in ("clean", "edited"):
				image = bpy.data.images.new(name, 4, 4)
				image.pixels = [0.2, 0.2, 0.2, 1] * 16
				self.run_op('uv.textools_texture_save', name=name, filepath=os.path.join(folder, name + ".png"))
				image.use_fake_user = True
				images[name] = image
			unused = bpy.data.images.new("never saved", 4, 4)
			unused.pixels = [0.6, 0.6, 0.6, 1] * 16

			# Another program changes both files, and one of the images also changes in Blender
			for name in images:
				other = bpy.data.images.new("other", 4, 4)
				other.pixels = [0.8, 0.8, 0.8, 1] * 16
				other.save(filepath=os.path.join(folder, name + ".png"))
				bpy.data.images.remove(other)
			images["edited"].pixels = [0.4, 0.4, 0.4, 1] * 16

			self.run_op('uv.textools_texture_reload_all')
			self.assertClose(images["clean"].pixels[:3], (0.8, 0.8, 0.8), 0.01, "not reloaded")
			self.assertClose(images["edited"].pixels[:3], (0.4, 0.4, 0.4), 0.01, "changes lost")
			self.assertIn("never saved", bpy.data.images)

			# Once it is saved, it is an unused image like any other
			unused.save(filepath=os.path.join(folder, "unused.png"))
			self.run_op('uv.textools_texture_reload_all')
			self.assertNotIn("never saved", bpy.data.images)

	def test_save(self):
		import tempfile
		for extension, is_float in (('png', False), ('exr', True), ('tga', False)):
			with self.subTest(extension), tempfile.TemporaryDirectory() as folder:
				image = bpy.data.images.new("baked_" + extension, 4, 4, float_buffer=is_float)
				image.pixels = [0.25, 0.5, 0.75, 1] * 16
				path = os.path.join(folder, "out." + extension)
				self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
				self.assertEqual(os.path.normpath(bpy.path.abspath(image.filepath)), os.path.normpath(path))
				saved = bpy.data.images.load(path)
				saved.colorspace_settings.name = image.colorspace_settings.name
				self.assertClose(saved.pixels[:4], (0.25, 0.5, 0.75, 1), 0.01)
				bpy.data.images.remove(saved)
		with self.assertRaisesRegex(RuntimeError, "Unsupported file extension"):
			self.run_op('uv.textools_texture_save', name=image.name, filepath="out.xyz")

	def test_save_tiles(self):
		"""The marker for the number of the tile is added to the name when it's missing."""
		import tempfile
		for name, expected in (
				("out.png", "out"), ("out.<UDIM>.exr", "out"), ("out.1002.png", "out"), ("size_1024.png", "size_1024")):
			with self.subTest(name), tempfile.TemporaryDirectory() as folder:
				image = bpy.data.images.new("tiled", 4, 4, tiled=True, float_buffer=True)
				with bpy.context.temp_override(edit_image=image):
					bpy.ops.image.tile_add(number=1002, count=1, width=4, height=4, float=True, color=(0, 1, 0, 1))
				self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(folder, name))
				extension = os.path.splitext(name)[1]
				self.assertEqual(sorted(os.listdir(folder)), [f"{expected}.1001{extension}", f"{expected}.1002{extension}"])
				self.assertEqual((image.source, os.path.basename(image.filepath)), ('TILED', f"{expected}.<UDIM>{extension}"))
				bpy.data.images.remove(image)

	def test_open(self):
		import tempfile
		from unittest import mock
		module = sub('operators.op_texture_open')
		with tempfile.TemporaryDirectory() as folder:
			for tiled, expected in ((False, "out.png"), (True, "out.1001.png")):
				with self.subTest(tiled=tiled):
					image = bpy.data.images.new("image", 4, 4, tiled=tiled)
					self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(folder, "out.png"))
					opened = []
					with mock.patch.object(module.os, 'startfile', opened.append, create=True), \
							mock.patch.object(module.subprocess, 'call', lambda command: opened.append(command[1])):
						self.run_op('uv.textools_texture_open', name=image.name)
					self.assertEqual([os.path.normpath(path) for path in opened], [os.path.normpath(os.path.join(folder, expected))])
					bpy.data.images.remove(image)

	def test_select_and_remove(self):
		bpy.data.images.new("thing_metallic", 4, 4)
		bpy.data.images.new("not a bake", 4, 4)
		self.run_op('uv.textools_texture_select', name="thing_metallic")
		self.assertEqual(bpy.context.scene.TT_bake_mode, 'metallic.bip')
		with uv_editor() as space:
			self.assertEqual(space.image.name, "thing_metallic")
		# Several modes share this image, so none of the names in it counts
		bpy.data.images.new("chaos_packed.png", 4, 4)
		self.run_op('uv.textools_texture_select', name="chaos_packed.png")
		self.assertEqual(bpy.context.scene.TT_bake_mode, 'metallic.bip')
		with uv_editor() as space:
			self.assertEqual(space.image.name, "chaos_packed.png")
		self.run_op('uv.textools_texture_select', name="not a bake")
		with uv_editor() as space:
			self.assertEqual(space.image.name, "not a bake")
		self.run_op('uv.textools_texture_remove', name="thing_metallic")
		self.assertNotIn("thing_metallic", bpy.data.images)

	def test_preview(self):
		obj = patches()
		activate(obj, mode='OBJECT')
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		with uv_editor() as space:
			space.image = bpy.data.images.new("preview", 4, 4)
			bpy.ops.uv.textools_texture_preview()
			bpy.ops.uv.textools_texture_preview()
		self.assertEqual(len(obj.modifiers), 1)
		graph = bpy.context.evaluated_depsgraph_get()
		evaluated = obj.evaluated_get(graph)
		self.assertIn('TT_material_override-patches', [m.name for m in evaluated.data.materials if m])
		self.run_op('uv.textools_texture_preview_cleanup')
		self.assertFalse(obj.modifiers)
