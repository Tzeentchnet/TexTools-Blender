import contextlib as _contextlib

from harness import *


# Mode -> Principled BSDF socket it has to capture
CHANNELS = {
	'metallic': 'Metallic', 'roughness': 'Roughness', 'specular': 'Specular IOR Level', 'anisotropic': 'Anisotropic',
	'anisotropic_rotation': 'Anisotropic Rotation', 'sheen': 'Sheen Weight', 'clearcoat': 'Coat Weight',
	'clearcoat_roughness': 'Coat Roughness', 'sss_strength': 'Subsurface Weight', 'alpha': 'Alpha',
	'emission_strength': 'Emission Strength', 'transmission_roughness': 'Roughness',
}
COLOR_CHANNELS = {
	'base_color': 'Base Color', 'emission': 'Emission Color', 'specular_tint': 'Specular Tint',
	'sheen_tint': 'Sheen Tint', 'sss_color': 'Base Color',
}


def full_plane(name="plane", z=0.0, material=None, uv=True):
	"""A unit quad covering the whole UV tile."""
	obj = new_mesh_object(
		name, [(0, 0, z), (1, 0, z), (1, 1, z), (0, 1, z)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)])
	if material:
		obj.data.materials.append(material)
	return obj


class BakeCase(TestCase):
	SIZE = 16

	def setUp(self):
		super().setUp()
		scene = bpy.context.scene
		scene.render.engine = 'BLENDER_EEVEE'
		scene.cycles.device = 'CPU'
		tt().size = self.SIZE, self.SIZE
		tt().bake_samples = 1

	def bake(self, mode, *objects, color_space='Non-Color', expect='FINISHED', object_mode='OBJECT'):
		activate(*objects, mode=object_mode)
		bpy.context.scene.TT_bake_mode = mode + '.bip'
		tt().bake_color_space = color_space
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		self.run_op('uv.textools_bake', expect=expect)
		return self.image(f"{sub('settings').sets[0].name}_{mode}") if expect == 'FINISHED' else None

	def image(self, name):
		self.assertIn(name, bpy.data.images)
		return bpy.data.images[name]

	def pixel(self, image, u=0.5, v=0.5):
		w, h = image.size
		i = (int(v * h) * w + int(u * w)) * 4
		return image.pixels[i:i + 4]


class BakeChannels(BakeCase):
	def test_value_channels(self):
		for mode, socket in CHANNELS.items():
			for linked in (False, True):
				with self.subTest(mode=mode, linked=linked):
					self.setUp()
					material = new_material("m")
					bsdf = principled(material)
					if linked:
						node = material.node_tree.nodes.new('ShaderNodeValue')
						node.outputs[0].default_value = 0.3
						material.node_tree.links.new(node.outputs[0], bsdf.inputs[socket])
					else:
						bsdf.inputs[socket].default_value = 0.3
					image = self.bake(mode, full_plane(material=material))
					self.assertClose(self.pixel(image)[:3], (0.3,) * 3, 0.02)

	def test_color_channels(self):
		color = (0.8, 0.4, 0.1, 1)
		for mode, socket in COLOR_CHANNELS.items():
			with self.subTest(mode=mode):
				self.setUp()
				material = new_material("m")
				principled(material).inputs[socket].default_value = color
				if mode == 'emission':
					principled(material).inputs['Emission Strength'].default_value = 5
				image = self.bake(mode, full_plane(material=material))
				self.assertClose(self.pixel(image)[:3], color[:3], 0.02)

	def test_emission_of_non_emissive(self):
		"""The default emission is white with a strength of 0."""
		image = self.bake('emission', full_plane(material=new_material("m")))
		self.assertClose(self.pixel(image)[:3], (0, 0, 0))

	def test_channels_are_independent(self):
		"""The other layers of the BSDF used to be mixed with the baked channel."""
		for layer in ({'Coat_Weight': 1}, {'Sheen_Weight': 1}, {'Specular_IOR_Level': 0}, {'Alpha': 0.5}, {'Metallic': 1}):
			for mode, values, expected in (
					('transmission_roughness', {'Roughness': 0.3}, (0.3,) * 3), ('base_color', {'Base_Color': (0.8, 0.4, 0.1, 1)}, (0.8, 0.4, 0.1))):
				with self.subTest(layer=layer, mode=mode):
					self.setUp()
					image = self.bake(mode, full_plane(material=new_material("m", **values, **layer)))
					self.assertClose(self.pixel(image)[:3], expected, 0.02)

	def test_alpha_preference(self):
		prefs().bool_alpha_ignore = False
		try:
			for mode, expected in (('base_color', (0.4, 0.2, 0)), ('alpha', (0.5,) * 3), ('metallic', (1,) * 3)):
				with self.subTest(mode=mode):
					self.setUp()
					image = self.bake(mode, full_plane(material=new_material("m", Base_Color=(0.8, 0.4, 0, 1), Alpha=0.5, Metallic=1)))
					self.assertClose(self.pixel(image)[:3], expected, 0.02)
		finally:
			prefs().bool_alpha_ignore = True

	def test_linked_color_from_mix_node(self):
		"""The Mix node has several outputs with the same name."""
		material = new_material("m")
		tree = material.node_tree
		mix = tree.nodes.new('ShaderNodeMix')
		mix.data_type = 'RGBA'
		mix.inputs[0].default_value = 0.5
		mix.inputs['A_Color' if 'A_Color' in mix.inputs else 6].default_value = (1, 0, 0, 1)
		mix.inputs['B_Color' if 'B_Color' in mix.inputs else 7].default_value = (0, 0, 1, 1)
		output = next(s for s in mix.outputs if s.enabled)
		tree.links.new(output, principled(material).inputs['Base Color'])
		image = self.bake('base_color', full_plane(material=material))
		self.assertClose(self.pixel(image)[:3], (0.5, 0, 0.5), 0.02)

	def test_mixed_bsdfs(self):
		material = new_material("m", Metallic=1)
		tree = material.node_tree
		second = tree.nodes.new('ShaderNodeBsdfPrincipled')
		mix = tree.nodes.new('ShaderNodeMixShader')
		mix.inputs[0].default_value = 0.25
		output = next(n for n in tree.nodes if n.bl_idname == 'ShaderNodeOutputMaterial')
		tree.links.new(principled(material).outputs[0], mix.inputs[1])
		tree.links.new(second.outputs[0], mix.inputs[2])
		tree.links.new(mix.outputs[0], output.inputs[0])
		image = self.bake('metallic', full_plane(material=material))
		self.assertClose(self.pixel(image)[:3], (0.75,) * 3, 0.02)

	def test_transmission_clean(self):
		prefs().bool_clean_transmission = True
		try:
			image = self.bake('transmission', full_plane(material=new_material("m", Transmission_Weight=0.3)))
			self.assertClose(self.pixel(image)[:3], (0.3,) * 3, 0.02)
		finally:
			prefs().bool_clean_transmission = False

	def test_glossiness(self):
		image = self.bake('glossiness', full_plane(material=new_material("m", Roughness=0.3)))
		self.assertClose(self.pixel(image), (0.7, 0.7, 0.7, 1), 0.02)

	def test_every_mode_runs(self):
		modes = sub('operators.op_bake').modes
		available = {i[1] for i in sub('utilities.utilities_ui').generate_bake_mode_previews()}
		for mode in modes:
			if mode not in available:
				continue
			with self.subTest(mode=mode):
				self.setUp()
				self.bake(mode, full_plane(material=new_material("m")))


class BakeResults(BakeCase):
	def test_normal_tangent(self):
		image = self.bake('normal_tangent', full_plane(material=new_material("m")))
		self.assertClose(self.pixel(image), (0.5, 0.5, 1, 1), 0.02)

	def test_uv(self):
		image = self.bake('uv', full_plane(material=new_material("m")))
		self.assertClose(self.pixel(image, 0.8, 0.2)[:2], (0.8, 0.2), 0.05)
		tt().bake_cage_extrusion = 0.2
		image = self.bake('uv', full_plane("thing_low"), full_plane("thing_high", z=0.1))
		self.assertClose(self.pixel(image, 0.8, 0.2)[:2], (0.8, 0.2), 0.05)

	def test_id_material(self):
		"""Issues #252, #253, #257: this used to be black."""
		obj = full_plane()
		bpy.ops.object.select_all(action='DESELECT')
		obj = new_mesh_object(
			"ids", [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)], [(0, 1, 4, 3), (1, 2, 5, 4)],
			[(0, 0), (0.5, 0), (0.5, 1), (0, 1), (0.5, 0), (1, 0), (1, 1), (0.5, 1)])
		for name in ("a", "b"):
			obj.data.materials.append(new_material(name))
		obj.data.polygons[1].material_index = 1
		image = self.bake('id_material', obj)
		left, right = self.pixel(image, 0.25), self.pixel(image, 0.75)
		self.assertGreater(max(left[:3]), 0.5)
		self.assertGreater(max(right[:3]), 0.5)
		self.assertNotEqual([round(c, 1) for c in left], [round(c, 1) for c in right])
		self.assertFalse(obj.data.color_attributes)
		self.assertEqual([m.name for m in obj.data.materials], ["a", "b"])

	def test_id_element_and_selection(self):
		obj = patches(origins=((0, 0), (0.5, 0)), size=0.5, scale=(1, 2))
		obj.data.materials.append(new_material("m"))
		image = self.bake('id_element', obj)
		self.assertNotEqual([round(c, 1) for c in self.pixel(image, 0.25)], [round(c, 1) for c in self.pixel(image, 0.75)])
		activate(obj)
		bpy.ops.mesh.select_all(action='DESELECT')
		bm = edit_bmesh(obj)
		for f in bm.faces[:4]:
			f.select_set(True)
		bmesh.update_edit_mesh(obj.data)
		bpy.ops.object.mode_set(mode='OBJECT')
		image = self.bake('selection', obj)
		self.assertClose(self.pixel(image, 0.25)[:3], (1, 1, 1), 0.02)
		self.assertClose(self.pixel(image, 0.75)[:3], (0, 0, 0), 0.02)

	def ridge(self, axis=0):
		"""A high poly with two slopes, and the flat low poly below it."""
		tt().bake_cage_extrusion = 2
		verts = [(0, 0, 0), (0.5, 0, 0.3), (1, 0, 0), (0, 1, 0), (0.5, 1, 0.3), (1, 1, 0)]
		faces = [(0, 1, 4, 3), (1, 2, 5, 4)]
		if axis:
			verts = [(y, x, z) for x, y, z in verts]
			faces = [face[::-1] for face in faces]
		high = new_mesh_object("ridge_high", verts, faces, [(0, 0)] * 8)
		return full_plane("ridge_low", material=new_material("m")), high

	def test_curvature(self):
		"""Flat areas are mid grey, and the edges between slopes are not (issue #288)."""
		tt().size = 64, 64
		scenes, scene = len(bpy.data.scenes), bpy.context.scene
		for world in (True, False):
			with self.subTest(world=world):
				previous = scene.world
				if not world:
					scene.world = None
				try:
					image = self.bake('curvature', *(self.ridge() if world else bpy.data.objects))
				finally:
					scene.world = previous
				flat, ridge = self.pixel(image, 0.25)[0], self.pixel(image, 0.5)[0]
				self.assertGreater(ridge, flat + 0.05)
				self.assertClose(flat, 0.47, 0.02)
				self.assertClose(flat, self.pixel(image, 0.75)[0], 0.02)
				self.assertEqual(bpy.context.window.scene, scene)
				self.assertEqual(len(bpy.data.scenes), scenes)
				self.assertEqual(tuple(image.size), (64, 64))

	def test_curvature_ignores_swizzle(self):
		"""Convex edges are always bright, in both axes."""
		for swizzle in ('Y+', 'Y-'):
			for axis in (0, 1):
				with self.subTest(swizzle=swizzle, axis=axis):
					self.setUp()
					tt().size = 64, 64
					prefs().swizzle_y_coordinate = swizzle
					try:
						image = self.bake('curvature', *self.ridge(axis))
					finally:
						prefs().swizzle_y_coordinate = 'Y+'
					self.assertGreater(self.pixel(image, *((0.25, 0.5) if axis else (0.5, 0.25)))[0], 0.55)

	def test_high_to_low(self):
		tt().bake_cage_extrusion = 0.2
		low = full_plane("thing_low", material=new_material("low", Base_Color=(1, 0, 0, 1)))
		high = full_plane("thing_high", z=0.1, material=new_material("high", Base_Color=(0, 1, 0, 1)))
		image = self.bake('base_color', low, high)
		self.assertEqual(image.name, "thing_base_color")
		self.assertClose(self.pixel(image)[:3], (0, 1, 0), 0.02)

	def test_cage(self):
		low = full_plane("thing_low", material=new_material("low"))
		high = full_plane("thing_high", z=0.1, material=new_material("high", Base_Color=(0, 1, 0, 1)))
		cage = full_plane("thing_cage", z=0.5)
		image = self.bake('base_color', low, high, cage)
		self.assertClose(self.pixel(image)[:3], (0, 1, 0), 0.02)
		self.assertFalse(cage.hide_render)

	def test_hidden_in_renders(self):
		tt().bake_cage_extrusion = 0.2
		low = full_plane("thing_low", material=new_material("low", Base_Color=(1, 0, 0, 1)))
		high = full_plane("thing_high", z=0.1, material=new_material("high", Base_Color=(0, 1, 0, 1)))
		low.hide_render = high.hide_render = True
		image = self.bake('base_color', low, high)
		self.assertClose(self.pixel(image)[:3], (0, 1, 0), 0.02)
		self.assertTrue(low.hide_render and high.hide_render)

	def test_floaters(self):
		"""Without a high poly, the floaters are baked over the low poly itself."""
		tt().bake_cage_extrusion = 0.2
		low = full_plane("thing_low", material=new_material("low", Base_Color=(1, 0, 0, 1)))
		floater = new_mesh_object(
			"thing_float", [(0, 0, 0.1), (0.5, 0, 0.1), (0.5, 1, 0.1), (0, 1, 0.1)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)])
		floater.data.materials.append(new_material("float", Base_Color=(0, 1, 0, 1)))
		image = self.bake('base_color', low, floater)
		self.assertClose(self.pixel(image, 0.25)[:3], (0, 1, 0), 0.02)
		self.assertClose(self.pixel(image, 0.75)[:3], (1, 0, 0), 0.02)

	def test_padding(self):
		tt().padding = 4
		obj = new_mesh_object("half", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)], [(0, 0), (0.5, 0), (0.5, 1), (0, 1)])
		obj.data.materials.append(new_material("m", Base_Color=(1, 1, 1, 1)))
		image = self.bake('base_color', obj)
		self.assertClose(self.pixel(image, 9.5 / 16)[:3], (1, 1, 1), 0.02)
		self.assertClose(self.pixel(image, 15 / 16)[:3], (0, 0, 0), 0.02)

	def test_antialiasing(self):
		tt().bake_sampling = '2'
		image = self.bake('base_color', full_plane(material=new_material("m", Base_Color=(0, 1, 0, 1))))
		self.assertEqual(tuple(image.size), (self.SIZE, self.SIZE))
		self.assertClose(self.pixel(image)[:3], (0, 1, 0), 0.02)

	def test_rebake_same_image(self):
		material = new_material("m", Base_Color=(0, 1, 0, 1))
		obj = full_plane(material=material)
		self.bake('base_color', obj)
		principled(material).inputs['Base Color'].default_value = (0, 0, 1, 1)
		image = self.bake('base_color', obj)
		self.assertClose(self.pixel(image)[:3], (0, 0, 1), 0.02)
		self.assertEqual([i.name for i in bpy.data.images if 'base_color' in i.name], ["plane_base_color"])

	def textured(self, image, group=False):
		material = new_material("textured")
		tree = material.node_tree
		node = tree.nodes.new('ShaderNodeTexImage')
		node.image = image
		tree.nodes.new('ShaderNodeTexImage')  # Without an image
		tree.links.new(node.outputs[0], principled(material).inputs['Base Color'])
		return material, node

	def test_rebake_over_used_image(self):
		"""The baked image may be used by the baked material."""
		import tempfile
		for extension in (None, 'png', 'exr', 'jpg'):
			with self.subTest(extension), tempfile.TemporaryDirectory() as folder:
				self.setUp()
				image = bpy.data.images.new("plane_base_color", 8, 8)
				image.colorspace_settings.name = 'Non-Color'
				image.pixels = [0, 1, 0, 1] * 64
				if extension:
					path = os.path.join(folder, "out." + extension)
					self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
					image.reload()
				material, node = self.textured(image)
				baked = self.bake('base_color', full_plane(material=material))
				self.assertEqual(tuple(baked.size), (self.SIZE, self.SIZE))
				self.assertClose(self.pixel(baked)[:3], (0, 1, 0), 0.03)
				self.assertEqual([i.name for i in bpy.data.images if 'base_color' in i.name], ["plane_base_color"])
				self.assertEqual(node.image, baked)
				self.assertEqual(baked.source, 'FILE' if extension in ('png', 'jpg') else 'GENERATED')

	def test_rebake_over_saved_image(self):
		"""The size and the background of the new bake replace the ones of the file."""
		import tempfile
		for extension, depth in (('png', '8'), ('jpg', '8'), ('exr', '32')):
			for size in (self.SIZE // 2, self.SIZE):
				with self.subTest(extension=extension, size=size), tempfile.TemporaryDirectory() as folder:
					self.setUp()
					tt().padding = 0
					image = bpy.data.images.new("half_base_color", size, size, float_buffer=depth == '32')
					image.colorspace_settings.name = 'Non-Color'
					image.pixels = [0, 1, 0, 1] * size ** 2
					self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(folder, "out." + extension))
					image.reload()
					obj = new_mesh_object(
						"half", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)], [(0, 0), (0.5, 0), (0.5, 1), (0, 1)])
					obj.data.materials.append(new_material("m", Base_Color=(1, 0, 0, 1)))
					prefs().bake_32bit_float = depth
					try:
						baked = self.bake('base_color', obj)
					finally:
						prefs().bake_32bit_float = '8'
					self.assertEqual(baked, image)
					self.assertEqual(baked.source, 'FILE')
					self.assertEqual(tuple(baked.size), (self.SIZE, self.SIZE))
					self.assertClose(self.pixel(baked, 0.25)[:3], (1, 0, 0), 0.02)
					self.assertClose(self.pixel(baked, 0.75)[:3], (0, 0, 0), 0.02)

	def test_unavailable_color_space(self):
		"""The ACES color spaces only exist in custom configurations."""
		image = self.bake('base_color', full_plane(material=new_material("m")), color_space='Utility - Linear - sRGB')
		self.assertEqual(image.colorspace_settings.name, 'Non-Color')
		self.assertEqual(tt().bake_color_space, 'Non-Color')

	def test_bit_depth_changes(self):
		material = new_material("m")
		obj = full_plane(material=material)
		self.assertFalse(self.bake('id_material', obj).is_float)
		prefs().bake_32bit_float = '32'
		try:
			self.assertTrue(self.bake('id_material', obj).is_float)
		finally:
			prefs().bake_32bit_float = '8'

	def test_failure_keeps_the_previous_image(self):
		obj = full_plane(material=new_material("m", Base_Color=(0, 1, 0, 1)))
		obj.data.color_attributes.new('user', 'BYTE_COLOR', 'CORNER')
		op_bake = sub('operators.op_bake')
		self.bake('base_color', obj)
		original = op_bake.cycles_bake

		def fail(*_):
			raise RuntimeError("Error: fake")
		op_bake.cycles_bake = fail
		materials = sorted(m.name for m in bpy.data.materials)
		try:
			for mode in ('base_color', 'metallic', 'id_element'):
				with self.subTest(mode=mode), self.assertRaisesRegex(RuntimeError, "Baking failed"):
					self.bake(mode, obj)
		finally:
			op_bake.cycles_bake = original
		self.assertEqual([i.name for i in bpy.data.images if i.source == 'GENERATED'], ["plane_base_color"])
		self.assertClose(self.pixel(bpy.data.images["plane_base_color"])[:3], (0, 1, 0), 0.02)
		self.assertEqual(sorted(m.name for m in bpy.data.materials), materials)
		self.assertEqual([a.name for a in obj.data.color_attributes], ['user'])
		self.assertEqual(obj.data.materials[0].name, "m")
		self.assertEqual(bpy.context.scene.render.engine, 'BLENDER_EEVEE')

	def test_udim(self):
		material = new_material("m", Base_Color=(0, 1, 0, 1))
		tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
		tiled.tiles.new(1002)
		node = material.node_tree.nodes.new('ShaderNodeTexImage')
		node.image = tiled
		for sampling in ('1', '2'):
			with self.subTest(sampling=sampling):
				tt().bake_sampling = sampling
				image = self.bake('base_color', full_plane(material=material))
				self.assertEqual(image.source, 'TILED')
				self.assertEqual(sorted(t.number for t in image.tiles), [1001, 1002])
				self.assertEqual([tuple(t.size) for t in image.tiles], [(self.SIZE, self.SIZE)] * 2)
				self.assertClose(self.pixel(image)[:3], (0, 1, 0), 0.02)
				self.assertEqual(image.name, "plane_base_color")

	def test_reload_textures_keeps_bakes(self):
		import tempfile
		material = new_material("m")
		color = principled(material).inputs['Base Color']
		plane = full_plane(material=material)

		with self.subTest("saved, then baked again"), tempfile.TemporaryDirectory() as folder:
			color.default_value = (0, 1, 0, 1)
			image = self.bake('base_color', plane)
			self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(folder, "out.png"))
			color.default_value = (1, 0, 0, 1)
			image = self.bake('base_color', plane)
			self.assertEqual(image.source, 'FILE')
			self.run_op('uv.textools_texture_reload_all')
			self.assertClose(self.pixel(image)[:3], (1, 0, 0), 0.03)

		with self.subTest("baked without a UV Editor"):
			area = area_context('UV')['area']
			area.ui_type = 'IMAGE_EDITOR'
			try:
				with bpy.context.temp_override(**area_context('IMAGE_EDITOR')):
					bpy.context.scene.TT_bake_mode = 'metallic.bip'
					bpy.ops.uv.textools_bake()
					self.assertEqual(self.image("plane_metallic").users, 0)
					bpy.ops.uv.textools_texture_reload_all()
			finally:
				area.ui_type = 'UV'
			self.image("plane_metallic")


class BakeState(BakeCase):
	"""A bake must not change anything but its image."""

	def snapshot(self):
		scene = bpy.context.scene
		bake = scene.render.bake
		return {
			**{p: getattr(bake, p) for p in (
				'target', 'margin', 'normal_r', 'normal_g', 'normal_b', 'use_pass_direct', 'use_pass_indirect', 'use_pass_color')},
			'engine': scene.render.engine, 'samples': scene.cycles.samples, 'device': scene.cycles.device,
			'denoise': scene.cycles.use_denoising,
			'colors': [(a.name, me.color_attributes.active_color_name, me.color_attributes.default_color_name)
				for me in bpy.data.meshes for a in me.color_attributes],
			'libraries': len(bpy.data.libraries), 'worlds': len(bpy.data.worlds), 'scenes': len(bpy.data.scenes),
			'materials': sorted(m.name for m in bpy.data.materials), 'groups': sorted(g.name for g in bpy.data.node_groups),
			'meshes': len(bpy.data.meshes), 'objects': len(bpy.data.objects),
		}

	def test_settings_restored(self):
		bake = bpy.context.scene.render.bake
		bake.margin, bake.normal_g = 11, 'NEG_X'
		obj = full_plane(material=new_material("m"))
		for name in ('first', 'second', *map(str, range(8))):
			obj.data.color_attributes.new(name, 'BYTE_COLOR', 'CORNER')
		obj.data.color_attributes.active_color_name = 'second'
		obj.data.color_attributes.default_color_name = 'first'
		try:
			for mode in ('diffuse', 'normal_tangent', 'normal_object', 'id_material', 'id_element', 'ao', 'curvature', 'cavity', 'thickness'):
				with self.subTest(mode=mode):
					activate(obj, mode='OBJECT')
					before = self.snapshot()
					self.bake(mode, obj)
					self.assertEqual(self.snapshot(), before)
		finally:
			bake.margin, bake.normal_g = 16, 'POS_Y'
			bake.use_pass_direct = bake.use_pass_indirect = True

	def test_combined_after_diffuse(self):
		obj = full_plane(material=new_material("m"))
		self.bake('diffuse', obj)
		self.bake('combined', obj)

	def test_shared_material_not_leaked(self):
		material = new_material("shared")
		a, b = full_plane("a", material=material), full_plane("b", material=material)
		self.bake('base_color', a, b)
		self.assertEqual([m.name for m in bpy.data.materials], ["shared"])
		self.assertEqual([o.data.materials[0].name for o in (a, b)], ["shared", "shared"])

	def test_object_material_slots(self):
		"""Materials can be linked to the object instead of to its mesh."""
		material = new_material("m", Metallic=0.3, Roughness=0.9)
		obj = full_plane(material=None)
		obj.data.materials.append(None)
		obj.material_slots[0].link = 'OBJECT'
		obj.material_slots[0].material = material
		image = self.bake('metallic', obj)
		self.assertClose(self.pixel(image)[:3], (0.3,) * 3, 0.02)
		self.assertEqual(obj.material_slots[0].material, material)
		self.assertIsNone(obj.data.materials[0])
		self.assertClose(principled(material).inputs['Roughness'].default_value, 0.9)
		self.assertEqual({n.bl_idname for n in material.node_tree.nodes}, {'ShaderNodeBsdfPrincipled', 'ShaderNodeOutputMaterial'})

	def test_linked_duplicates(self):
		a = full_plane("a", material=new_material("m", Metallic=0.3))
		b = a.copy()
		b.name = "b"
		bpy.context.scene.collection.objects.link(b)
		for mode in ('metallic', 'id_material', 'normal_tangent'):
			with self.subTest(mode=mode):
				self.bake(mode, a, b)
				self.assertEqual([m.name for m in bpy.data.materials], ["m"])
				self.assertEqual([o.material_slots[0].material.name for o in (a, b)], ["m", "m"])

	def test_without_materials(self):
		obj = full_plane()
		self.bake('normal_tangent', obj)
		self.assertEqual(len(obj.material_slots), 0)
		self.assertFalse(bpy.data.materials)

	def test_node_groups_untouched(self):
		"""The BSDF may live in a node group, which material copies share with the original."""
		group = bpy.data.node_groups.new("shader", 'ShaderNodeTree')
		group.interface.new_socket("Shader", in_out='OUTPUT', socket_type='NodeSocketShader')
		bsdf = group.nodes.new('ShaderNodeBsdfPrincipled')
		bsdf.inputs['Metallic'].default_value = 0.3
		bsdf.inputs['Roughness'].default_value = 0.9
		bsdf.inputs['Alpha'].default_value = 0.8
		out = group.nodes.new('NodeGroupOutput')
		group.links.new(bsdf.outputs[0], out.inputs[0])
		material = bpy.data.materials.new("grouped")
		tree = material.node_tree
		tree.nodes.remove(principled(material))
		node = tree.nodes.new('ShaderNodeGroup')
		node.node_tree = group
		output = next(n for n in tree.nodes if n.bl_idname == 'ShaderNodeOutputMaterial')
		tree.links.new(node.outputs[0], output.inputs[0])
		image = self.bake('metallic', full_plane(material=material))
		self.assertClose(self.pixel(image)[:3], (0.3,) * 3, 0.02)
		self.assertClose(bsdf.inputs['Roughness'].default_value, 0.9)
		self.assertClose(bsdf.inputs['Alpha'].default_value, 0.8)
		self.assertEqual([g.name for g in bpy.data.node_groups], ["shader"])

	def test_failed_checks_cancel(self):
		"""Without UVs nothing is baked, and the render engine is not left changed."""
		obj = full_plane(material=new_material("m"))
		obj.data.uv_layers.remove(obj.data.uv_layers[0])
		with self.assertRaisesRegex(RuntimeError, "No UV map"):
			self.bake('normal_tangent', obj)
		self.assertEqual(bpy.context.scene.render.engine, 'BLENDER_EEVEE')

	def test_deleted_objects(self):
		"""Locked bake sets can outlive their objects."""
		a, b = full_plane("a", material=new_material("m")), full_plane("b", material=new_material("n"))
		activate(a, b, mode='OBJECT')
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		tt().bake_freeze_selection = True
		bpy.data.objects.remove(b)
		activate(a, mode='OBJECT')
		bpy.context.scene.TT_bake_mode = 'base_color.bip'
		self.run_op('uv.textools_bake')
		self.assertIn("a_base_color", bpy.data.images)

	def test_edit_mode(self):
		obj = full_plane(material=new_material("m"))
		self.bake('base_color', obj, object_mode='EDIT')
		self.assertEqual(obj.mode, 'EDIT')


class BakeSets(TestCase):
	def test_organize_and_explode(self):
		settings = sub('settings')
		ub = sub('utilities.utilities_bake')
		objects = []
		for x in (0, 5):
			with view_3d():
				bpy.ops.mesh.primitive_cube_add(location=(x, 0, 0))
				bpy.context.object.name = f"part{x} low"
				objects.append(bpy.context.object)
				bpy.ops.mesh.primitive_cube_add(location=(x + 0.05, 0, 0))
				bpy.context.object.name = f"scan{x} high"
				objects.append(bpy.context.object)
		activate(*objects, mode='OBJECT')
		self.run_op('uv.textools_bake_organize_names')
		self.assertEqual({o.name for o in objects if 'high' in o.name}, {"part0 high", "part5 high"})
		activate(*objects, mode='OBJECT')
		settings.sets = ub.get_bake_sets()
		self.assertEqual([s.name for s in settings.sets], ["part0", "part5"])
		self.run_op('uv.textools_bake_explode')
		self.assertTrue(any(o.animation_data for o in objects))

	def test_organize_needs_both_types(self):
		objects = [full_plane("a low"), full_plane("b low")]
		activate(*objects, mode='OBJECT')
		with self.assertRaisesRegex(RuntimeError, "no high poly"):
			self.run_op('uv.textools_bake_organize_names')

	def test_select_set_and_type(self):
		ub = sub('utilities.utilities_bake')
		a, b = full_plane("a_low"), full_plane("b_low")
		activate(a, b, mode='OBJECT')
		sub('settings').sets = ub.get_bake_sets()
		self.run_op('uv.op_select_bake_set', select_set="b")
		self.assertEqual([o.name for o in bpy.context.selected_objects], ["b_low"])
		self.run_op('uv.op_select_bake_type', select_type='low')
		self.assertEqual(len(bpy.context.selected_objects), 2)
