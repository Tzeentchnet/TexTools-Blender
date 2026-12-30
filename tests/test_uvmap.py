from unittest import mock

from harness import *


class UVMaps(TestCase):
	def test_add_remove(self):
		a, b = patches("a"), patches("b")
		activate(a, b, mode='OBJECT')
		self.run_op('uv.textools_uv_channel_add')
		self.assertEqual([len(o.data.uv_layers) for o in (a, b)], [2, 2])
		self.assertEqual(a.data.uv_layers.active_index, 1)
		self.run_op('uv.textools_uv_channel_remove')
		self.assertEqual([len(o.data.uv_layers) for o in (a, b)], [1, 1])

	def test_move(self):
		for mode in ('OBJECT', 'EDIT'):
			with self.subTest(mode=mode):
				reset()
				obj = patches()
				names = ["UVMap", "second", "third"]
				for i, name in enumerate(names[1:], 1):
					layer = obj.data.uv_layers.new(name=name, do_init=False)
					for item in layer.uv:
						item.vector = (i, i)
				obj.data.uv_layers.active_index = 2
				obj.data.uv_layers[1].pin_ensure().data[3].value = True
				obj.data.uv_layers[2].active_render = True
				activate(obj, mode=mode)
				self.run_op('uv.textools_uv_channel_swap', is_down=False)
				self.assertEqual(obj.mode, mode)
				if mode == 'EDIT':
					bpy.ops.object.mode_set(mode='OBJECT')
				layers = obj.data.uv_layers
				self.assertEqual([l.name for l in layers], ["UVMap", "third", "second"])
				self.assertClose(layers["third"].uv[0].vector, (2, 2))
				self.assertClose(layers["second"].uv[0].vector, (1, 1))
				self.assertEqual(layers.active_index, 1)
				self.assertEqual([i for i, p in enumerate(obj.data.attributes[".pn.second"].data) if p.value], [3])
				pins = obj.data.attributes.get(".pn.third")
				self.assertFalse(pins and any(p.value for p in pins.data))
				self.assertEqual([l.name for l in layers if l.active_render], ["third"])
				self.run_op('uv.textools_uv_channel_swap', is_down=True)
				self.run_op('uv.textools_uv_channel_swap', is_down=True)	# Already the last one
				self.assertEqual([l.name for l in obj.data.uv_layers], names)

	def test_size_and_resize(self):
		obj = patches(origins=((0.2, 0.2),))
		material = new_material("m")
		image = bpy.data.images.new("tex", 256, 128)
		node = material.node_tree.nodes.new('ShaderNodeTexImage')
		node.image = image
		obj.data.materials.append(material)
		activate(obj, mode='OBJECT')
		drawn = []	# When it runs from a shortcut, Blender doesn't draw the panel again by itself
		with mock.patch.object(sub('utilities.utilities_ui'), 'redraw', lambda *area_types: drawn.append((area_types, tuple(tt().size)))):
			self.run_op('uv.textools_uv_size_get')
		self.assertEqual(tuple(tt().size), (256, 128))
		self.assertEqual(drawn, [(('IMAGE_EDITOR',), (256, 128))])
		activate(obj)
		select_uv_faces(obj, [0])
		self.run_op('uv.textools_uv_resize', size_x=512, size_y=128, direction='BL')
		self.assertClose(bounds(obj), (0.1, 0.2, 0.2, 0.4))
		self.assertEqual(tuple(tt().size), (512, 128))
		self.assertEqual(selected_uv_faces(obj), {0})

	def test_texture_in_node_group(self):
		"""A texture inside of node groups is found too, but one outside of them goes first."""
		obj = patches()
		obj.data.materials.append(new_material("m"))
		tree = obj.material_slots[0].material.node_tree
		for name in ("outer", "inner"):
			group = bpy.data.node_groups.new(name, 'ShaderNodeTree')
			tree.nodes.new('ShaderNodeGroup').node_tree = group
			tree = group
		tree.nodes.new('ShaderNodeTexImage').image = bpy.data.images.new("inside", 64, 32)
		# This lists the textures of the material, also the ones of the groups
		activate(obj, mode='TEXTURE_PAINT')
		activate(obj, mode='OBJECT')
		tt().size = 128, 128
		self.run_op('uv.textools_uv_size_get')
		self.assertEqual(tuple(tt().size), (64, 32))
		self.run_op('uv.textools_texel_density_get')
		self.assertGreater(tt().texel_density, 0)

		tree = obj.material_slots[0].material.node_tree
		tree.nodes.new('ShaderNodeGroup')  # Without a node tree
		tree.nodes.new('ShaderNodeTexImage').image = bpy.data.images.new("outside", 16, 8)
		self.run_op('uv.textools_uv_size_get')
		self.assertEqual(tuple(tt().size), (16, 8))

	def test_active_tile_of_material(self):
		"""Only the first material counts, but not empty slots."""
		tt().UDIMs_source = 'OBJECT'
		tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
		tiled.tiles.new(1012)
		tiled.tiles.active = tiled.tiles.get(1012)
		materials = {'plain': new_material("plain"), 'tiled': new_material("tiled"), None: None}
		for image in (bpy.data.images.new("image", 16, 16), tiled):
			materials['tiled'].node_tree.nodes.new('ShaderNodeTexImage').image = image
		uv = sub('utilities.utilities_uv')
		for slots, expected in (((), 1001), (('plain',), 1001), (('tiled',), 1012), ((None, 'tiled'), 1012), (('plain', 'tiled'), 1001)):
			with self.subTest(slots=slots):
				obj = patches()
				for slot in slots:
					obj.data.materials.append(materials[slot])
				self.assertEqual(uv.get_UDIM_tile_coords(obj), (expected, 1, 1) if expected == 1012 else (1001, 0, 0))
				self.assertEqual(uv.get_UDIM_tiles([obj]), {1001, 1012} if 'tiled' in slots else set())


class Texel(TestCase):
	def test_get_and_set(self):
		for sync in (False, True):
			for mode in ('OBJECT', 'EDIT'):
				with self.subTest(sync=sync, mode=mode):
					reset()
					tool().use_uv_select_sync = sync
					obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))  # 2x2 units over 0.2x0.2 UV
					activate(obj, mode=mode)
					if mode == 'EDIT':
						select_uv_faces(obj, range(4))
					tt().texel_get_mode = 'SIZE'
					self.run_op('uv.textools_texel_density_get')
					self.assertClose(tt().texel_density, 51.2, 1e-2)
					tt().texel_density = 102.4
					self.run_op('uv.textools_texel_density_set')
					xmin, ymin, xmax, ymax = bounds(obj, range(4))
					self.assertClose((xmax - xmin, ymax - ymin), (0.4, 0.4), 1e-3)
					self.assertClose(((xmax + xmin) / 2, (ymax + ymin) / 2), (0.2, 0.2), 1e-3)
					xmin, ymin, xmax, ymax = bounds(obj, range(4, 8))
					self.assertClose(xmax - xmin, 0.2 if mode == 'EDIT' else 0.4, 1e-3)
					self.assertEqual(obj.mode, mode)
					self.assertEqual(tool().use_uv_select_sync, sync)

	def test_set_on_partially_selected_mesh(self):
		"""In Object Mode the selection made in Edit Mode doesn't matter"""
		obj = patches(origins=((0.1, 0.1), (0.5, 0.5)))
		activate(obj)
		bpy.ops.mesh.select_all(action='DESELECT')
		edit_bmesh(obj).faces[0].select_set(True)
		bmesh.update_edit_mesh(obj.data)
		activate(obj, mode='OBJECT')
		tt().texel_get_mode = 'SIZE'
		tt().texel_density = 102.4
		self.run_op('uv.textools_texel_density_set')
		for faces in (range(4), range(4, 8)):
			xmin, ymin, xmax, ymax = bounds(obj, faces)
			self.assertClose((xmax - xmin, ymax - ymin), (0.4, 0.4), 1e-3)

	def test_checker_materials_read_the_tiling(self):
		"""The checker materials get the scale from an Attribute node that points to the TT_CM_Scale property"""
		material = new_material("probe")
		nodes, links = material.node_tree.nodes, material.node_tree.links
		attribute = nodes.new('ShaderNodeAttribute')
		attribute.attribute_type, attribute.attribute_name = 'OBJECT', 'TT_CM_Scale'
		emission = nodes.new('ShaderNodeEmission')
		links.new(attribute.outputs['Fac'], emission.inputs['Strength'])
		links.new(emission.outputs[0], next(n for n in nodes if n.bl_idname == 'ShaderNodeOutputMaterial').inputs[0])
		image = nodes.new('ShaderNodeTexImage')
		image.image = bpy.data.images.new("target", 8, 8, float_buffer=True)
		image.image.colorspace_settings.name = 'Non-Color'
		nodes.active = image
		obj = patches(origins=((0, 0),), size=1)
		obj.data.materials.append(material)
		activate(obj, mode='OBJECT')
		scene = bpy.context.scene
		scene.render.engine = 'CYCLES'
		scene.cycles.samples = 1
		try:
			for value in (0.25, 0.5):
				obj.TT_CM_Scale = value
				bpy.ops.object.bake(type='EMIT')
				self.assertClose(image.image.pixels[0], value, 1e-2)
		finally:
			scene.render.engine = 'BLENDER_EEVEE'

	def test_checker(self):
		obj = patches()
		activate(obj, mode='OBJECT')
		seen = []
		for i in range(4):
			self.run_op('uv.textools_texel_checker_map')
			modifier = obj.modifiers.get('TT-checker-override')
			seen.append(modifier.node_group.name if modifier else None)
			if i == 0:
				self.assertTrue(sub('operators.op_texel_checker_map').has_tiling(obj), "no Tiling slider")
				obj.TT_CM_Scale = 5
			elif modifier:
				self.assertEqual(obj.TT_CM_Scale, 5, "tiling was reset")
		self.assertEqual(seen[3], None)
		self.assertEqual(len(set(seen)), 4)
		self.run_op('uv.textools_texel_checker_map')
		self.run_op('uv.textools_texel_checker_map_cleanup')
		self.assertFalse(obj.modifiers)
		self.assertFalse(sub('operators.op_texel_checker_map').has_tiling(obj))
		self.assertFalse([g for g in bpy.data.node_groups if 'TT-checker' in g.name])
