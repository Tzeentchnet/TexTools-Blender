import contextlib as _contextlib
import types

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
	'sheen_tint': 'Sheen Tint', 'sss_color': 'Base Color', 'clearcoat_tint': 'Coat Tint',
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

	def half(self, name, side, material=None, end=0.5):
		"""A quad on the left (0) or the right (1) half of the image"""
		left, right = (0, end) if side == 0 else (0.5, 1)
		obj = new_mesh_object(
			name, [(left, 0, 0), (right, 0, 0), (right, 1, 0), (left, 1, 0)], [(0, 1, 2, 3)],
			[(left, 0), (right, 0), (right, 1), (left, 1)])
		if material:
			obj.data.materials.append(material)
		return obj

	def pixels(self, image):
		return sub('utilities.utilities_bake').get_pixels(image).copy()

	def noise(self, name="thing_packed", size=None, color_space='Non-Color', **kwargs):
		"""An image with different values in every pixel and channel"""
		import numpy as np
		size = size or (self.SIZE, self.SIZE)
		image = bpy.data.images.new(name, *size, alpha=True, **kwargs)
		image.alpha_mode = 'CHANNEL_PACKED'
		image.colorspace_settings.name = color_space
		image.pixels.foreach_set(np.random.default_rng(7).random(size[0] * size[1] * 4, dtype=np.float32))
		return image

	def set_uvs(self, obj, side):
		for i, (u, v) in enumerate(((0, 0), (0.5, 0), (0.5, 1), (0, 1))):
			obj.data.uv_layers[0].data[i].uv = u + side / 2, v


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

	def test_roughness_clean(self):
		"""Issue #232: the coat changes the roughness that Cycles bakes."""
		for clean in (False, True):
			for mode, expected in (('roughness', 0.5), ('glossiness', 0.5), ('roughness', 0.3), ('glossiness', 0.7)):
				with self.subTest(clean=clean, mode=mode, expected=expected):
					self.setUp()
					roughness = expected if mode == 'roughness' else 1 - expected
					material = new_material("m", Roughness=roughness, Coat_Weight=0.5)
					prefs().bool_clean_roughness = clean
					try:
						value = self.pixel(self.bake(mode, full_plane(material=material)))
					finally:
						prefs().bool_clean_roughness = False
					if clean:
						self.assertClose(value, (*[expected] * 3, 1), 0.02)
					else:
						self.assertGreater(abs(value[0] - expected), 0.05)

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
				obj = full_plane(material=new_material("m"))
				obj.data.color_attributes.new('user', 'BYTE_COLOR', 'CORNER')
				self.bake(mode, obj)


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

	def test_id_material_from_vertex_colors(self):
		"""Issue #264: in Vertex Colors mode, the Color ID isn't in the material slots."""
		def two_faces(name, z=0):
			obj = new_mesh_object(
				name, [(0, 0, z), (0.5, 0, z), (1, 0, z), (0, 1, z), (0.5, 1, z), (1, 1, z)], [(0, 1, 4, 3), (1, 2, 5, 4)],
				[(0, 0), (0.5, 0), (0.5, 1), (0, 1), (0.5, 0), (1, 0), (1, 1), (0.5, 1)])
			obj.data.materials.append(new_material("m"))
			return obj

		red, green = (1, 0.2, 0, 1), (0, 0.6, 0.1, 1)
		for assign_mode in ('VERTEXCOLORS', 'MATERIALS'):
			for with_high in (False, True):
				with self.subTest(assign_mode=assign_mode, with_high=with_high):
					self.setUp()
					tt().color_assign_mode = assign_mode
					tt().bake_cage_extrusion = 0.2
					objects = [two_faces("thing_low")]
					if with_high:
						objects.append(two_faces("thing_high", 0.1))
					colors = objects[-1].data.color_attributes
					layer = colors.new('TexTools_colorID', 'BYTE_COLOR', 'CORNER')
					colors.new('other', 'BYTE_COLOR', 'CORNER')
					colors.active_color_name = colors.default_color_name = 'other'
					for i, corner in enumerate(layer.data):
						corner.color = red if i < 4 else green
					image = self.bake('id_material', *objects)
					left, right = self.pixel(image, 0.25), self.pixel(image, 0.75)
					if assign_mode == 'VERTEXCOLORS':
						self.assertClose(left, red, 0.02)
						self.assertClose(right, green, 0.02)
					else:
						self.assertClose(left, right, 0.001)
					self.assertEqual([a.name for a in colors], ['TexTools_colorID', 'other'])
					self.assertEqual((colors.active_color_name, colors.default_color_name), ('other', 'other'))
					self.assertClose(colors['TexTools_colorID'].data[7].color, green, 0.01)

	def test_id_material_without_vertex_colors(self):
		"""Objects without a Color ID attribute still use their materials."""
		tt().color_assign_mode = 'VERTEXCOLORS'
		image = self.bake('id_material', full_plane(material=new_material("m")))
		self.assertGreater(max(self.pixel(image)[:3]), 0.5)

	def test_color_attribute(self):
		"""Issue #238: the default attribute is the one that renders show, which may not be the active one."""
		colors = {'first': (1, 0.2, 0, 1), 'second': (0, 0.6, 0.1, 1)}
		for name in colors:
			for domain, data_type in (('CORNER', 'BYTE_COLOR'), ('POINT', 'FLOAT_COLOR')):
				for with_high in (False, True):
					with self.subTest(name=name, domain=domain, with_high=with_high):
						self.setUp()
						tt().bake_cage_extrusion = 0.2
						low = full_plane("thing_low")
						source = full_plane("thing_high", z=0.1) if with_high else low
						attributes = source.data.color_attributes
						for attribute, color in colors.items():
							for item in attributes.new(attribute, data_type, domain).data:
								item.color = color
						attributes.active_color_name = 'first'
						attributes.default_color_name = name
						image = self.bake('color_attribute', *dict.fromkeys((low, source)))
						self.assertClose(self.pixel(image), colors[name], 0.02)
						self.assertEqual((attributes.active_color_name, attributes.default_color_name), ('first', name))
						self.assertFalse(bpy.data.materials)

	def test_color_attribute_needed(self):
		obj = full_plane(material=new_material("m"))
		with self.assertRaisesRegex(RuntimeError, "poll"):
			self.bake('color_attribute', obj)
		self.assertEqual(sub('settings').bake_error, "Color attributes needed")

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

	def test_cage_without_object(self):
		"""Issue #140: the cage of Blender also reaches the detail around the corners of a flat shaded low poly."""
		bake_settings = bpy.context.scene.render.bake
		for use_cage in (False, True):
			with self.subTest(use_cage=use_cage):
				self.setUp()
				tt().bake_cage_extrusion = 0.3
				# Two faces with a corner of 90 degrees, and a small face in front of the corner
				low = new_mesh_object(
					"thing_low", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (1, 0, -1), (1, 1, -1)], [(0, 1, 2, 3), (1, 4, 5, 2)],
					[(0, 0), (0.5, 0), (0.5, 1), (0, 1), (0.5, 0), (1, 0), (1, 1), (0.5, 1)])
				high = new_mesh_object(
					"thing_high", [(1.02, 0, 0.12), (1.12, 0, 0.02), (1.12, 1, 0.02), (1.02, 1, 0.12)], [(0, 1, 2, 3)], [(0, 0)] * 4)
				high.data.materials.append(new_material("m", Base_Color=(0, 1, 0, 1)))
				bake_settings.use_cage = use_cage
				try:
					image = self.bake('base_color', low, high)
				finally:
					bake_settings.use_cage = False
				found = any(self.pixel(image, (x + 0.5) / self.SIZE)[1] > 0.5 for x in range(self.SIZE))
				self.assertEqual(found, use_cage)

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
				self.assertEqual((baked.source, baked.is_float), ('FILE' if extension else 'GENERATED', extension == 'exr'))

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

	def saved(self, path, channels=3, u=0.5):
		"""Color in the middle row of a file"""
		image = bpy.data.images.load(path)
		image.colorspace_settings.name = 'Non-Color'
		try:
			return self.pixel(image, u)[:channels]
		finally:
			bpy.data.images.remove(image)

	def test_autosave(self):
		"""The first bake creates the file, and the next ones update it."""
		import tempfile
		for depth, extension in (('8', 'png'), ('32', 'exr')):
			with self.subTest(extension), tempfile.TemporaryDirectory() as root:
				self.setUp()
				tt().bake_autosave = True
				tt().bake_autosave_path = os.path.join(root, "new folder")
				path = os.path.join(root, "new folder", "plane_base_color." + extension)
				material = new_material("m")
				obj = full_plane(material=material)
				prefs().bake_32bit_float = depth
				try:
					for color in ((1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)):
						principled(material).inputs['Base Color'].default_value = color
						image = self.bake('base_color', obj)
						self.assertEqual((image.name, image.source, image.is_dirty), ("plane_base_color", 'FILE', False))
						self.assertEqual(os.path.normpath(image.filepath_from_user()), os.path.normpath(path))
						self.assertClose(self.pixel(image)[:3], color[:3], 0.02)
						self.assertClose(self.saved(path), color[:3], 0.02)

					# Without the option, the file keeps the last result
					tt().bake_autosave = False
					principled(material).inputs['Base Color'].default_value = (1, 1, 1, 1)
					image = self.bake('base_color', obj)
					self.assertClose(self.pixel(image)[:3], (1, 1, 1), 0.02)
					self.assertClose(self.saved(path), (0, 0, 1), 0.02)
				finally:
					prefs().bake_32bit_float = '8'

	def test_autosave_to_chosen_file(self):
		"""An image that was saved somewhere else stays there."""
		import tempfile
		with tempfile.TemporaryDirectory() as root:
			material = new_material("m", Base_Color=(1, 0, 0, 1))
			obj = full_plane(material=material)
			path = os.path.join(root, "chosen.tga")
			self.run_op('uv.textools_texture_save', name=self.bake('base_color', obj).name, filepath=path)
			tt().bake_autosave = True
			tt().bake_autosave_path = os.path.join(root, "folder")
			principled(material).inputs['Base Color'].default_value = (0, 1, 0, 1)
			self.bake('base_color', obj)
			self.assertClose(self.saved(path), (0, 1, 0), 0.02)
			self.assertEqual(os.listdir(root), ["chosen.tga"])

	def test_8_bit_exr(self):
		"""Blender saves the values of an 8 bit image as if they were sRGB. The image gets the 32 bits of its file."""
		import tempfile
		for color_space in ('Non-Color', 'sRGB'):
			for packed in (False, True):
				with self.subTest(color_space=color_space, packed=packed), tempfile.TemporaryDirectory() as root:
					self.setUp()
					path = os.path.join(root, "chosen.exr")
					material = new_material("m", Base_Color=(0.8, 0.5, 0.05, 1))
					obj = full_plane("thing", material=material)
					image = self.bake('base_color', obj, color_space=color_space)
					self.assertFalse(image.is_float)
					expected = self.pixel(image)
					self.assertClose(expected[1], 0.735 if color_space == 'sRGB' else 0.5, 0.005)
					user = new_material("user").node_tree.nodes.new('ShaderNodeTexImage')
					user.image = image
					if packed:
						image.pack()
					self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
					self.assertClose(self.saved(path), expected[:3], 1e-4)
					self.assertEqual((image.is_float, image.source, image.is_dirty, bool(image.packed_file)), (True, 'FILE', False, packed))
					self.assertEqual((image.name, image.colorspace_settings.name, user.image), ("thing_base_color", color_space, image))
					self.assertEqual([i.name for i in get_images()], ["thing_base_color"])
					opened = bpy.data.images.load(path)
					if color_space == 'sRGB':
						self.assertEqual(opened.colorspace_settings.name, 'sRGB')
					self.assertClose(self.pixel(opened)[:3], self.pixel(image)[:3], 1e-4)
					bpy.data.images.remove(opened)

					# The next bakes go into the same file, in every way to write the pixels
					tt().padding = 0
					for i, (color, side, clear) in enumerate((((1, 0, 0), None, True), ((0, 0.5, 0), 0, True), ((0, 0.5, 1), 1, False), ((0, 0, 0.5), 0, False))):
						tt().bake_autosave = i > 0
						principled(material).inputs['Base Color'].default_value = (*color, 1)
						if side is not None:
							self.set_uvs(obj, side)
						bpy.context.scene.render.bake.use_clear = clear
						try:
							image = self.bake('base_color', obj, color_space=color_space)
						finally:
							bpy.context.scene.render.bake.use_clear = True
						self.assertEqual((image.is_float, os.path.basename(image.filepath), user.image), (True, "chosen.exr", image))
						if i == 0:
							self.assertClose(self.saved(path), expected[:3], 1e-4)
					saved = bpy.data.images.load(path)
					saved.colorspace_settings.name = 'Non-Color'
					half = 0.7354 if color_space == 'sRGB' else 0.5
					self.assertClose(self.pixel(saved, 0.25), (0, 0, half, 1), 1e-3)
					self.assertClose(self.pixel(saved, 0.75), (0, half, 1, 1), 1e-3)
					self.assertEqual(os.listdir(root), ["chosen.exr"])

	def test_8_bit_exr_with_transparency(self):
		"""Depending on the alpha mode, Blender changes the color or the alpha when it loads one of these files."""
		import tempfile, itertools
		for alpha_mode, color_space in itertools.product(('STRAIGHT', 'PREMUL', 'CHANNEL_PACKED', 'NONE'), ('sRGB', 'Non-Color')):
			with self.subTest(alpha_mode=alpha_mode, color_space=color_space), tempfile.TemporaryDirectory() as root:
				reset()
				image = bpy.data.images.new("texture", 4, 4, alpha=True)
				image.alpha_mode = alpha_mode
				image.colorspace_settings.name = color_space
				image.pixels = [0.8, 0.8, 0.8, 0.5] * 16
				# The second time, it's already a 32 bit image
				for name in ("texture.exr", "again.exr", "third.exr"):
					path = os.path.join(root, name)
					self.run_op('uv.textools_texture_save', name="texture", filepath=path)
					saved = bpy.data.images.load(path)
					saved.alpha_mode = 'CHANNEL_PACKED'
					saved.colorspace_settings.name = 'Non-Color'
					self.assertClose(self.pixel(saved), (0.8, 0.8, 0.8, 0.502), 2e-3)
					bpy.data.images.remove(saved)
					self.assertEqual((image.alpha_mode, image.is_float, image.is_dirty), (alpha_mode, True, False))

	def test_material_alpha_stays_in_the_files(self):
		"""Blender drops it when it loads an image without transparency, and that image may be saved again."""
		import tempfile
		bake = bpy.context.scene.render.bake
		for extension, depth in (('png', '8'), ('exr', '8'), ('exr', '32')):
			for color_space in ('sRGB', 'Non-Color'):
				with self.subTest(extension=extension, depth=depth, color_space=color_space), tempfile.TemporaryDirectory() as root:
					self.setUp()
					tt().padding = 0
					material = new_material("m", Base_Color=(0.5, 0.5, 0.5, 1))
					principled(material).inputs['Alpha'].default_value = 0.25
					obj = full_plane("thing", material=material)
					prefs().bake_32bit_float = depth
					try:
						image = self.bake('diffuse', obj, color_space=color_space)
						self.assertEqual(image.alpha_mode, 'NONE')
						paths = [os.path.join(root, f"{i}.{extension}") for i in range(3)]
						contents = []
						for path in paths:
							self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
							contents.append(self.saved(path, 4))
							self.assertEqual((image.alpha_mode, image.is_dirty, bpy.path.abspath(image.filepath)), ('NONE', False, path))
						self.assertClose(contents[0][3], 0.25, 0.005)
						self.assertClose(contents[1], contents[0], 1e-4)
						self.assertClose(contents[2], contents[0], 1e-4)

						# Also in the part of the image that isn't baked again
						self.set_uvs(obj, 1)
						bake.use_clear, tt().bake_autosave = False, True
						image = self.bake('diffuse', obj, color_space=color_space)
						self.assertClose(self.saved(paths[2], 4, 0.25), contents[0], 1e-4)
						self.assertEqual(image.alpha_mode, 'NONE')
					finally:
						bake.use_clear = True
						prefs().bake_32bit_float = '8'

	def test_material_alpha_stays_in_the_tiles(self):
		"""The image is loaded again only if the files of all the tiles are there."""
		import tempfile
		for missing in (False, True):
			with self.subTest(missing=missing), tempfile.TemporaryDirectory() as root:
				self.setUp()
				material = new_material("m", Base_Color=(0.5, 0.5, 0.5, 1))
				principled(material).inputs['Alpha'].default_value = 0.25
				tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
				tiled.tiles.new(1002)
				material.node_tree.nodes.new('ShaderNodeTexImage').image = tiled
				prefs().bake_32bit_float = '32'
				try:
					image = self.bake('diffuse', full_plane("thing", material=material), color_space='sRGB')
				finally:
					prefs().bake_32bit_float = '8'
				self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(root, "a.exr"))
				expected = self.saved(os.path.join(root, "a.1001.exr"), 4)
				self.assertClose(expected[3], 0.25, 0.005)
				if missing:
					os.remove(os.path.join(root, "a.1002.exr"))
				self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(root, "b.exr"))
				self.assertClose(self.saved(os.path.join(root, "b.1001.exr"), 3 if missing else 4), expected[:3 if missing else 4], 1e-4)
				self.assertClose(self.saved(os.path.join(root, "b.1002.exr")), (0, 0, 0), 1e-4)

	def test_autosave_packed_image(self):
		"""Blender loads the copy in its own file, so it must not be older than the external file."""
		import tempfile
		for extension, depth in (('png', '8'), ('tga', '8'), ('exr', '32')):
			for color_space in ('sRGB', 'Non-Color'):
				for tiles in ((), (1001, 1002)):
					with self.subTest(extension=extension, color_space=color_space, tiles=tiles), tempfile.TemporaryDirectory() as root:
						self.setUp()
						material = new_material("m", Base_Color=(0.2, 0.2, 0.2, 1))
						if tiles:
							tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
							tiled.tiles.new(1002)
							material.node_tree.nodes.new('ShaderNodeTexImage').image = tiled
						obj = full_plane("thing", material=material)
						prefs().bake_32bit_float = depth
						try:
							image = self.bake('base_color', obj, color_space=color_space)
							image.pack()
							path = os.path.join(root, "chosen." + extension)
							if tiles:
								# Keep the packed image, because a new bake makes another one
								image.pixels = [0, 0.5, 1, 1] * self.SIZE ** 2
							else:
								self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
								principled(material).inputs['Base Color'].default_value = (0, 0.5, 1, 1)
								tt().bake_autosave = True
								image = self.bake('base_color', obj, color_space=color_space)
								self.assertEqual(bpy.path.abspath(image.filepath), path)
						finally:
							prefs().bake_32bit_float = '8'
						if tiles:
							self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
						names = sorted(os.listdir(root))
						self.assertEqual(names, [f"chosen.{tile}.{extension}" for tile in tiles] or ["chosen." + extension])
						external = []
						for name in names:
							with open(os.path.join(root, name), 'rb') as file:
								external.append(file.read())
						self.assertCountEqual([file.packed_file.data for file in image.packed_files], external)
						self.assertFalse(image.is_dirty)
						# Like opening the Blender file again
						before = self.pixel(image)
						image.colorspace_settings.name = image.colorspace_settings.name
						self.assertClose(self.pixel(image), before, 0.005 if depth == '8' or tiles else 1e-4)

	def test_8_bit_exr_saved_by_blender(self):
		"""Its values are wrong, so they must not come back in place of the ones in the memory."""
		import tempfile
		for color_space in ('Non-Color', 'sRGB'):
			for clear in (True, False):
				with self.subTest(color_space=color_space, clear=clear), tempfile.TemporaryDirectory() as root:
					self.setUp()
					tt().padding = 0
					obj = full_plane("thing", material=new_material("m", Base_Color=(0.5, 0.5, 0.5, 1)))
					image = self.bake('base_color', obj, color_space=color_space)
					image.file_format, image.filepath_raw = 'OPEN_EXR', os.path.join(root, "blender.exr")
					image.save()
					expected = self.pixel(image)
					self.set_uvs(obj, 0)
					bpy.context.scene.render.bake.use_clear = clear
					try:
						image = self.bake('base_color', obj, color_space=color_space)
					finally:
						bpy.context.scene.render.bake.use_clear = True
					self.assertFalse(image.is_float)
					self.assertClose(self.pixel(image, 0.25), expected, 1e-4)
					self.assertClose(self.pixel(image, 0.75), (0, 0, 0, 1) if clear else expected, 1e-4)

	def test_8_bit_exr_problems(self):
		"""When the image can't be saved, it stays as it was."""
		import tempfile
		material = new_material("m", Base_Color=(0, 0.5, 0, 1))
		obj = full_plane("thing", material=material)
		with tempfile.TemporaryDirectory() as root:
			open(os.path.join(root, "a file"), 'w').close()
			image = self.bake('base_color', obj)
			image.pack()
			with self.assertRaises(RuntimeError):
				self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(root, "a file", "x.exr"))
			self.assertEqual((image.is_float, image.filepath, bool(image.packed_file)), (False, "", True))
			self.assertClose(self.pixel(image)[:3], (0, 0.5, 0), 0.005)
			self.assertEqual([i.name for i in get_images()], ["thing_base_color"])

			# Only the pixels of the first tile are available
			tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
			tiled.tiles.new(1002)
			material.node_tree.nodes.new('ShaderNodeTexImage').image = tiled
			image = self.bake('base_color', obj)
			with self.assertRaisesRegex(RuntimeError, "UDIM Tiles with 8 bits, save it as .png"):
				self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(root, "x.exr"))
			self.assertEqual((image.source, image.filepath), ('TILED', ""))
			self.assertEqual(os.listdir(root), ["a file"])
			prefs().bake_32bit_float = '32'
			try:
				image = self.bake('base_color', obj)
			finally:
				prefs().bake_32bit_float = '8'
			self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(root, "x.exr"))
			self.assertClose(self.saved(os.path.join(root, "x.1002.exr")), (0, 0, 0), 0.005)
			self.assertClose(self.saved(os.path.join(root, "x.1001.exr")), (0, 0.5, 0), 0.005)

	def test_autosave_several_sets(self):
		import tempfile
		with tempfile.TemporaryDirectory() as root:
			tt().bake_autosave = True
			tt().bake_autosave_path = root
			self.bake('base_color', full_plane("one", material=new_material("a")), full_plane("two", material=new_material("b")))
			self.assertEqual(sorted(os.listdir(root)), ["one_base_color.png", "two_base_color.png"])

	def test_autosave_problems(self):
		"""When an image can't be saved, the bake is still there."""
		import tempfile
		self.assertFalse(bpy.data.filepath)
		with tempfile.TemporaryDirectory() as root:
			blocked = os.path.join(root, "a file")
			open(blocked, 'w').close()
			for folder in ("//textures/", "", blocked):
				with self.subTest(folder=folder):
					self.setUp()
					tt().bake_autosave = True
					tt().bake_autosave_path = folder
					image = self.bake('base_color', full_plane(material=new_material("m", Base_Color=(0, 1, 0, 1))))
					self.assertEqual((image.source, image.filepath, image.is_dirty), ('GENERATED', "", True))
					self.assertClose(self.pixel(image)[:3], (0, 1, 0), 0.02)
			self.assertEqual(os.listdir(root), ["a file"])

	def test_panel_options(self):
		"""The options that depend on the bake sets, or on another option"""
		class Layout:
			"""Stands in for the layout of Blender, and lists the names of the properties"""
			names = []
			pictures = []

			def template_icon_view(self, _, name, **__):
				self.pictures.append(name)

			def prop(self, data, name, **_):
				data.bl_rna.properties[name]
				self.names.append(name)

			def label(self, text="", **_):
				self.names.append(text)

			def operator(self, name, text="", **__):
				self.names.append(text or name)
				return types.SimpleNamespace()

			def __getattr__(self, _):
				return lambda *_, **__: Layout()

		def draw():
			Layout.names, Layout.pictures = [], []
			with uv_editor():
				sub('ui.panel_baking').UI_PT_Panel_Bake.draw(types.SimpleNamespace(layout=Layout()), bpy.context)
			return Layout.names

		projection = ['use_cage', 'bake_cage_extrusion', 'bake_ray_distance', 'bake_show_cage']
		low, high, cage = (full_plane("thing_" + name) for name in ('low', 'high', 'cage'))
		for objects, expected in (
				((low,), []), ((low, high), projection), ((low, high, cage), projection[1:])):
			with self.subTest(objects=[obj.name for obj in objects]):
				activate(*objects, mode='OBJECT')
				self.assertEqual([name for name in draw() if name in projection], expected)
		for autosave in (False, True):
			tt().bake_autosave = autosave
			names = draw()
			self.assertIn('bake_autosave', names)
			self.assertEqual('bake_autosave_path' in names, autosave)

		# The image that is going to change, and the button to save it
		image = bpy.data.images.new("other_metallic", 4, 4)
		with uv_editor() as space:
			space.image = image
		bpy.context.scene.TT_bake_mode = 'metallic.bip'
		for force, clear, expected in (('None', False, 0), ('Single', True, 0), ('Single', False, 1)):
			with self.subTest(force=force, clear=clear):
				tt().bake_force = force
				bpy.context.scene.render.bake.use_clear = clear
				try:
					names = draw()
				finally:
					bpy.context.scene.render.bake.use_clear = True
				self.assertIn('use_clear', names)
				self.assertEqual([names.count("Into other_metallic"), names.count("other_metallic")], [expected, expected])

		# Several modes in one image
		self.assertIn('bake_pack', names)
		self.assertFalse({'bake_channel', 'uv.textools_bake_pack'} & set(names))
		image.name = "other_packed"
		bpy.data.images.new("thing_packed", 4, 4)
		tt().bake_pack = True
		for channel, force, clear, target in (
				('RGB', 'None', True, "thing_packed"), ('G', 'None', True, "thing_packed"), ('A', 'Single', False, "other_packed")):
			with self.subTest(channel=channel, force=force, clear=clear):
				tt().bake_channel = channel
				tt().bake_force = force
				bpy.context.scene.render.bake.use_clear = clear
				try:
					packed_names = draw()
				finally:
					bpy.context.scene.render.bake.use_clear = True
				self.assertTrue({'bake_pack', 'bake_channel', 'bake_sampling', 'use_clear', 'bake_autosave'} <= set(packed_names))
				# The values of a single channel don't depend on the color space
				self.assertEqual(['bake_color_space' in packed_names, "CS:" in packed_names], [channel == 'RGB'] * 2)
				self.assertEqual([name for name in packed_names if name.startswith("Into")], ["Into " + target])
				self.assertIn('uv.textools_bake_pack', packed_names)
				self.assertEqual([packed_names.count(name) for name in ("thing_packed", "other_packed")], [1, int(target == "other_packed")])

		# A mode for each channel, in place of the one in the picture, and all their options
		tt().bake_channel = 'ALL'
		rows = [f'bake_mode_{channel}' for channel in ('rgb', *'rgba')]
		params = ('bake_samples', 'bake_thickness_distance', 'bake_curvature_size', 'bake_wireframe_size', 'use_pass_direct')
		tt().bake_mode_r, tt().bake_mode_g, tt().bake_mode_a = 'ao', 'thickness', 'wireframe'
		for color, expected_rows, expected in (
				('NONE', rows, ['bake_samples', 'bake_thickness_distance', 'bake_wireframe_size']),
				('curvature', [rows[0], rows[4]], ['bake_curvature_size', 'bake_wireframe_size']),
				('combined', [rows[0], rows[4]], ['bake_samples', 'bake_wireframe_size', 'use_pass_direct'])):
			with self.subTest(color=color):
				tt().bake_mode_rgb = color
				all_names = draw()
				self.assertEqual([name for name in all_names if name in rows], expected_rows)
				self.assertEqual([name for name in all_names if name in params], expected)
				self.assertEqual('bake_color_space' in all_names, color != 'NONE')
				self.assertEqual("Need high and low;" in all_names, False)
				self.assertEqual(Layout.pictures, [])
		activate(low, mode='OBJECT')
		tt().bake_mode_rgb = 'NONE'
		tt().bake_mode_g = 'curvature'
		self.assertIn("Need high and low;", draw())
		activate(low, high, mode='OBJECT')
		tt().bake_pack = False
		self.assertFalse(set(rows) & set(draw()))
		self.assertEqual(Layout.pictures, ['TT_bake_mode'])

		# The options of the images make no difference for vertex colors
		image_options = {'bake_sampling', 'bake_color_space', 'use_clear', 'bake_autosave', 'bake_pack', 'uv.textools_bake_pack'}
		self.assertTrue(image_options < {*names, *packed_names})
		second = full_plane("two_low")
		second.data.color_attributes.new("masks", 'BYTE_COLOR', 'CORNER')
		activate(low, high, second, mode='OBJECT')
		bpy.context.scene.render.bake.target = 'VERTEX_COLORS'
		try:
			names = draw()
			activate(low, mode='OBJECT')
			tt().bake_channel = 'ALL'
			curvature_names = draw()
			tt().bake_mode_rgb = 'normal_tangent'
			self.assertIn("Need high and low;", draw())
		finally:
			bpy.context.scene.render.bake.target = 'IMAGE_TEXTURES'
		self.assertFalse(image_options & set(names))
		# Curvature only needs a high poly for images
		self.assertIn('bake_curvature_size', curvature_names)
		self.assertNotIn("Need high and low;", curvature_names)
		self.assertTrue({'target', 'bake_channel', 'bake_cage_extrusion', "Bake 2x", "Into Color, masks"} <= set(names), names)

	def test_autosave_packed(self):
		"""The pixels packed in the Blender file must not come back in place of the new bake."""
		import tempfile
		with tempfile.TemporaryDirectory() as root:
			tt().bake_autosave = True
			tt().bake_autosave_path = root
			material = new_material("m", Base_Color=(1, 0, 0, 1))
			obj = full_plane(material=material)
			self.bake('base_color', obj).pack()
			principled(material).inputs['Base Color'].default_value = (0, 1, 0, 1)
			image = self.bake('base_color', obj)
			self.assertClose(self.saved(os.path.join(root, "plane_base_color.png")), (0, 1, 0), 0.02)
			image.reload()
			self.assertClose(self.pixel(image)[:3], (0, 1, 0), 0.02)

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

	def test_autosave_udim(self):
		"""Each tile has its own file, and the image keeps its path in the next bakes."""
		import tempfile
		material = new_material("m")
		tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
		tiled.tiles.new(1002)
		material.node_tree.nodes.new('ShaderNodeTexImage').image = tiled
		obj = new_mesh_object(
			"two", [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)], [(0, 1, 4, 3), (1, 2, 5, 4)],
			[(0, 0), (1, 0), (1, 1), (0, 1), (1, 0), (2, 0), (2, 1), (1, 1)])
		obj.data.materials.append(material)
		with tempfile.TemporaryDirectory() as root:
			tt().bake_autosave_path = root
			for autosave, color, saved in (
					(True, (1, 0, 0), (1, 0, 0)), (True, (0, 1, 0), (0, 1, 0)), (False, (0, 0, 1), (0, 1, 0)), (True, (1, 1, 0), (1, 1, 0))):
				with self.subTest(autosave=autosave, color=color):
					tt().bake_autosave = autosave
					principled(material).inputs['Base Color'].default_value = (*color, 1)
					image = self.bake('base_color', obj)
					self.assertEqual((image.name, image.source, image.is_dirty), ("two_base_color", 'TILED', not autosave))
					self.assertEqual(os.path.basename(image.filepath), "two_base_color.<UDIM>.png")
					self.assertClose(self.pixel(image)[:3], color, 0.02)
					files = ["two_base_color.1001.png", "two_base_color.1002.png"]
					self.assertEqual(sorted(os.listdir(root)), files)
					for file in files:
						self.assertClose(self.saved(os.path.join(root, file)), saved, 0.02)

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


class BakeKeep(BakeCase):
	"""Issue #221: with Clear Image turned off, only the pixels of the new bake change."""

	def setUp(self):
		super().setUp()
		tt().padding = 0
		bpy.context.scene.render.bake.use_clear = False
		self.addCleanup(setattr, bpy.context.scene.render.bake, 'use_clear', True)

	def test_other_pixels_are_kept(self):
		"""Each half has to be the same as in a bake of its own, also in modes that process the whole image."""
		half = self.SIZE // 2
		for mode in ('base_color', 'glossiness', 'normal_object', 'curvature', 'ao', 'id_material', 'position'):
			for depth in ('8', '32'):
				for sampling in ('1', '2'):
					with self.subTest(mode=mode, depth=depth, sampling=sampling):
						self.setUp()
						prefs().bake_32bit_float = depth
						tt().bake_sampling = sampling
						tt().bake_cage_extrusion = 2
						material = new_material("m")
						low = self.half("thing_low", 0, material)
						objects = [low]
						if mode == 'curvature':
							objects.append(new_mesh_object(
								"thing_high", [(0, 0, 0), (0.25, 0, 0.3), (0.5, 0, 0), (0, 1, 0), (0.25, 1, 0.3), (0.5, 1, 0)],
								[(0, 1, 4, 3), (1, 2, 5, 4)], [(0, 0)] * 8))
						bake_settings = bpy.context.scene.render.bake
						results = {}
						try:
							for name, clear in (('first', True), ('second', True), ('first again', True), ('kept', False)):
								is_first = 'first' in name
								bsdf = principled(material)
								bsdf.inputs['Base Color'].default_value = (0.7, 0.3, 0.1, 1) if is_first else (0.1, 0.6, 0.9, 1)
								bsdf.inputs['Roughness'].default_value = 0.2 if is_first else 0.7
								self.set_uvs(low, 0 if is_first else 1)
								bake_settings.use_clear = clear
								results[name] = self.pixels(self.bake(mode, *objects))
						finally:
							prefs().bake_32bit_float = '8'
						# Blender 5.3 also bakes the pixel on the left of an island
						left = slice(0, half - 1)
						self.assertTrue((results['kept'][:, left] == results['first'][:, left]).all(), "previous half changed")
						self.assertLess(abs(results['kept'][:, half:] - results['second'][:, half:]).max(), 1e-6, "new half differs")

	def test_clear(self):
		bpy.context.scene.render.bake.use_clear = True
		material = new_material("m", Base_Color=(1, 1, 1, 1))
		obj = self.half("thing", 0, material)
		self.bake('base_color', obj)
		self.set_uvs(obj, 1)
		image = self.bake('base_color', obj)
		self.assertClose(self.pixel(image, 0.25)[:3], (0, 0, 0), 0.02)
		self.assertClose(self.pixel(image, 0.75)[:3], (1, 1, 1), 0.02)

	def test_antialiased_border(self):
		"""Where the new bake covers half a pixel, the other half comes from the previous image, not from the background."""
		for mode, first, second, expected in (
				('base_color', {'Base_Color': (1, 0, 0, 1)}, {'Base_Color': (0, 0, 1, 1)}, (0.5, 0, 0.5)),
				('glossiness', {'Roughness': 0.2}, {'Roughness': 0.6}, (0.6,) * 3)):
			with self.subTest(mode=mode):
				self.setUp()
				tt().bake_sampling = '2'
				self.bake(mode, full_plane("thing", material=new_material("a", **first)))
				bpy.data.objects.remove(bpy.data.objects["thing"])
				image = self.bake(mode, self.half("thing", 0, new_material("b", **second), end=0.5 + 0.5 / self.SIZE))
				self.assertClose(self.pixel(image, 8.5 / 16)[:3], expected, 0.02)
				self.assertClose(self.pixel(image, 8.5 / 16)[3], 1, 0.01)

	def test_antialiased_border_of_curvature(self):
		"""The background of the normal map isn't a part of the result."""
		tt().bake_sampling = '2'
		tt().bake_cage_extrusion = 0.2
		image = bpy.data.images.new("thing_curvature", self.SIZE, self.SIZE)
		image.pixels = [1, 1, 1, 1] * self.SIZE ** 2
		image = self.bake('curvature', self.half("thing_low", 0, end=0.5 + 0.5 / self.SIZE), full_plane("thing_high", z=0.1))
		flat = self.pixel(image, 0.25)[0]
		self.assertClose(flat, 0.5, 0.1)
		self.assertClose(self.pixel(image, 8.5 / 16), (*[(flat + 1) / 2] * 3, 1), 0.02)
		self.assertClose(self.pixel(image, 0.75), (1, 1, 1, 1), 0.001)

	def test_transparent_materials(self):
		"""In some modes the alpha of the bake is the one of the material."""
		prefs().bool_alpha_ignore = False
		try:
			for mode in ('diffuse', 'combined', 'transmission'):
				with self.subTest(mode=mode):
					self.setUp()
					bake_settings = bpy.context.scene.render.bake
					obj = full_plane("thing", material=new_material("m", Base_Color=(0, 1, 0, 1), Alpha=0.5, Transmission_Weight=0.5))
					bake_settings.use_clear = True
					clean = self.pixel(self.bake(mode, obj))[:3]
					image = bpy.data.images["thing_" + mode]
					image.pixels = [1, 1, 1, 1] * self.SIZE ** 2
					bake_settings.use_clear = False
					self.assertClose(self.pixel(self.bake(mode, obj)), (*clean, 1), 0.01)
		finally:
			prefs().bool_alpha_ignore = True

	def test_high_to_low(self):
		"""The pixels where the high poly isn't found don't change either."""
		tt().bake_cage_extrusion = 0.2
		low = full_plane("thing_low", material=new_material("low", Base_Color=(1, 0, 0, 1)))
		self.bake('base_color', low)
		high = self.half("thing_high", 1, new_material("high", Base_Color=(0, 1, 0, 1)))
		image = self.bake('base_color', low, high)
		self.assertClose(self.pixel(image, 0.25), (1, 0, 0, 1), 0.02)
		self.assertClose(self.pixel(image, 0.75), (0, 1, 0, 1), 0.02)

	def test_single_goes_into_the_editor_image(self):
		"""Several objects can share the images of the first one, in every mode."""
		tt().bake_force = 'Single'
		one = self.half("one", 0, new_material("a", Base_Color=(1, 0, 0, 1), Metallic=1))
		two = self.half("two", 1, new_material("b", Base_Color=(0, 1, 0, 1), Metallic=1))

		def bake(mode, obj, expected):
			activate(obj, mode='OBJECT')
			bpy.context.scene.TT_bake_mode = mode + '.bip'
			sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
			self.run_op('uv.textools_bake')
			with uv_editor() as space:
				self.assertEqual(space.image.name, expected)
				return space.image

		bake('metallic', one, "one_metallic")
		bake('base_color', one, "one_base_color")
		image = bake('base_color', two, "one_base_color")
		self.assertClose(self.pixel(image, 0.25)[:3], (1, 0, 0), 0.02)
		self.assertClose(self.pixel(image, 0.75)[:3], (0, 1, 0), 0.02)
		# Choosing another mode is enough to continue with its image
		bpy.context.scene.TT_bake_mode = 'metallic.bip'
		with uv_editor() as space:
			self.assertEqual(space.image.name, "one_metallic")
		image = bake('metallic', two, "one_metallic")
		self.assertClose(self.pixel(image, 0.25)[:3], (1, 1, 1), 0.02)
		self.assertClose(self.pixel(image, 0.75)[:3], (1, 1, 1), 0.02)
		# An image that doesn't exist yet belongs to the same set
		bake('roughness', two, "one_roughness")
		self.assertEqual(sorted(image.name for image in get_images()), ["one_base_color", "one_metallic", "one_roughness"])

		bpy.context.scene.render.bake.use_clear = True
		bake('metallic', two, "two_metallic")

	def test_single_ignores_other_images(self):
		"""Textures that aren't a bake must never be replaced."""
		tt().bake_force = 'Single'
		names = sub('operators.op_bake').get_image_names
		sets = [types.SimpleNamespace(name="two"), types.SimpleNamespace(name="three")]
		for shown, others, expected in (
				(None, (), "two_ao"), ("wood.jpg", (), "two_ao"), ("ao", (), "two_ao"), ("one_ao", (), "one_ao"),
				("one_ao.png", (), "one_ao.png"), ("one.001_ao.png.001", (), "one.001_ao.png.001"),
				("one_metallic.png", (), "one_ao"), ("one_metallic", ("one_ao.png",), "one_ao.png"),
				("one_metallic", ("one_ao_metallic",), "one_ao"), ("x_clearcoat_roughness", (), "x_ao"), ("one_packed", (), "one_ao")):
			with self.subTest(shown=shown, others=others):
				for image in list(bpy.data.images):
					bpy.data.images.remove(image)
				for name in others:
					bpy.data.images.new(name, 4, 4)
				with uv_editor() as space:
					space.image = bpy.data.images.new(shown, 4, 4) if shown else None
					self.assertEqual(names(sets, 'ao'), [expected])
					self.assertEqual(names([], 'ao'), [])
		tt().bake_force = 'None'
		self.assertEqual(names(sets, 'ao'), ["two_ao", "three_ao"])

	def test_format_is_kept(self):
		"""A change of size, depth, or color space would affect the pixels that have to stay the same."""
		image = bpy.data.images.new("thing_base_color", 32, 8, float_buffer=True)
		image.pixels = [0.3, 0.2, 5, 0.4] * 32 * 8
		image = self.bake('base_color', self.half("thing", 0, new_material("m", Base_Color=(0, 1, 0, 1))), color_space='sRGB')
		self.assertEqual((tuple(image.size), image.is_float, image.name), ((32, 8), True, "thing_base_color"))
		self.assertClose(self.pixel(image, 0.25), (0, 1, 0, 1), 0.02)
		self.assertClose(self.pixel(image, 0.75), (0.3, 0.2, 5, 0.4), 0.001)

		image = bpy.data.images.new("other_base_color", 16, 16)
		image.colorspace_settings.name = 'sRGB'
		image.pixels = [0.5, 0.5, 0.5, 1] * 16 * 16
		image = self.bake('base_color', self.half("other", 0, new_material("n", Base_Color=(0.5, 0.5, 0.5, 1))))
		self.assertEqual(image.colorspace_settings.name, 'sRGB')
		self.assertClose(self.pixel(image, 0.25)[:3], (0.735,) * 3, 0.01)
		self.assertClose(self.pixel(image, 0.75)[:3], (0.5,) * 3, 0.01)

	def test_saved_image(self):
		"""Bakes that aren't saved yet are kept too, although Blender 5.0 and 5.1 load the file again."""
		import tempfile
		material = new_material("m", Base_Color=(1, 0, 0, 1))
		obj = full_plane("thing", material=material)
		for extension in ('png', 'exr'):
			with self.subTest(extension), tempfile.TemporaryDirectory() as folder:
				for image in list(bpy.data.images):
					bpy.data.images.remove(image)
				prefs().bake_32bit_float = '32' if extension == 'exr' else '8'
				try:
					for i, uv in enumerate(((0, 0, 1, 1), (0, 0, 0.5, 0.5), (0.5, 0, 1, 0.5), (0, 0.5, 0.5, 1))):
						left, bottom, right, top = uv
						for corner, co in zip(obj.data.uv_layers[0].data, ((left, bottom), (right, bottom), (right, top), (left, top))):
							corner.uv = co
						principled(material).inputs['Base Color'].default_value = (1 - i / 4, i / 4, 0, 1)
						image = self.bake('base_color', obj)
						if i == 0:
							path = os.path.join(folder, "chosen." + extension)
							self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
				finally:
					prefs().bake_32bit_float = '8'
				self.assertEqual((image.source, os.path.basename(image.filepath)), ('FILE', "chosen." + extension))
				for i, position in enumerate(((0.75, 0.75), (0.25, 0.25), (0.75, 0.25), (0.25, 0.75))):
					self.assertClose(self.pixel(image, *position), (1 - i / 4, i / 4, 0, 1), 0.01)

	def test_saved_32_bit_color(self):
		"""Since Blender 5.2 the values of a 32 bit image change when it's loaded from its file, from sRGB to linear."""
		import tempfile
		load = bpy.data.images.load
		prefs().bake_32bit_float = '32'
		self.addCleanup(setattr, prefs(), 'bake_32bit_float', '8')
		for pack in (False, True):
			for clear in (False, True):
				for state in ('new', 'saved', 'loaded', 'painted', 'packed', 'packed and loaded', 'packed after saving'):
					if state == 'packed and loaded' and bpy.app.version < (5, 2):
						continue  # Blender itself makes the image darker
					with self.subTest(pack=pack, clear=clear, state=state), tempfile.TemporaryDirectory() as root:
						self.setUp()
						tt().bake_pack = pack
						name, path = "thing_packed" if pack else "thing_base_color", os.path.join(root, "chosen.exr")
						obj = full_plane("thing", material=new_material("m", Base_Color=(0.5, 0.5, 0.5, 1)))

						def bake():
							activate(obj, mode='OBJECT')
							bpy.context.scene.TT_bake_mode = 'base_color.bip'
							tt().bake_color_space = 'sRGB'
							sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
							self.run_op('uv.textools_bake')
							return self.image(name)
						image = bake()
						if state in {'saved', 'loaded', 'painted', 'packed after saving'}:
							self.run_op('uv.textools_texture_save', name=name, filepath=path)
						if 'packed' in state:
							image.pack()
						if 'loaded' in state:
							image.reload()
						if state == 'packed after saving':
							# The external file isn't the same image any more
							other = self.noise("other", float_buffer=True)
							other.file_format, other.filepath_raw = 'OPEN_EXR', path
							other.save()
							bpy.data.images.remove(other)
						if state == 'painted':
							image.pixels[0] = image.pixels[0]
						self.assertEqual(image.is_dirty, state in {'new', 'painted'})

						bpy.context.scene.render.bake.use_clear = clear
						self.set_uvs(obj, 0)
						image = bake()
						self.assertClose(self.pixel(image, 0.75)[0], 0 if clear else self.pixel(image, 0.25)[0], 1e-4)
						path = os.path.join(root, "result.exr")
						self.run_op('uv.textools_texture_save', name=name, filepath=path)
						saved = load(path)
						saved.colorspace_settings.name = 'Non-Color'
						for u, expected in ((0.25, 0.7354), (0.75, 0 if clear else 0.7354)):
							self.assertClose(self.pixel(saved, u), (expected, expected, expected, 1), 1e-3)

	def test_deleted_file(self):
		"""The image is still in the memory."""
		import tempfile
		for depth, extension in (('8', 'png'), ('32', 'exr')):
			with self.subTest(depth=depth), tempfile.TemporaryDirectory() as root:
				self.setUp()
				prefs().bake_32bit_float = depth
				try:
					obj = full_plane("thing", material=new_material("m", Base_Color=(0, 1, 0, 1)))
					image = self.bake('base_color', obj)
					path = os.path.join(root, "chosen." + extension)
					self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
					os.remove(path)
					principled(obj.data.materials[0]).inputs['Base Color'].default_value = (1, 0, 0, 1)
					self.set_uvs(obj, 0)
					image = self.bake('base_color', obj)
				finally:
					prefs().bake_32bit_float = '8'
				self.assertClose(self.pixel(image, 0.25), (1, 0, 0, 1), 0.003)
				self.assertClose(self.pixel(image, 0.75), (0, 1, 0, 1), 0.003)

	def test_failure(self):
		obj = full_plane("thing", material=new_material("m", Base_Color=(0, 1, 0, 1)))
		self.bake('base_color', obj)
		op_bake = sub('operators.op_bake')
		original = op_bake.cycles_bake

		def fail(*args):
			original(*args)
			raise RuntimeError("Error: fake")
		op_bake.cycles_bake = fail
		principled(obj.data.materials[0]).inputs['Base Color'].default_value = (1, 0, 0, 1)
		try:
			with self.assertRaisesRegex(RuntimeError, "Baking failed"):
				self.bake('base_color', obj)
		finally:
			op_bake.cycles_bake = original
		self.assertEqual([image.name for image in bpy.data.images if image.source == 'GENERATED'], ["thing_base_color"])
		self.assertClose(self.pixel(bpy.data.images["thing_base_color"]), (0, 1, 0, 1), 0.02)

	def test_udim(self):
		"""The tiles can't be kept, so the image has to stay as it was."""
		material = new_material("m", Base_Color=(0, 1, 0, 1))
		tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
		tiled.tiles.new(1002)
		node = material.node_tree.nodes.new('ShaderNodeTexImage')
		node.image = tiled
		obj = full_plane("thing", material=material)
		self.assertEqual(self.bake('base_color', obj).source, 'TILED')
		for image in (tiled, None):
			with self.subTest(tiled_material=bool(image)):
				node.image = image
				principled(material).inputs['Base Color'].default_value = (1, 0, 0, 1)
				with self.assertRaisesRegex(RuntimeError, "turn on Clear Image"):
					self.bake('base_color', obj)
				self.assertClose(self.pixel(bpy.data.images["thing_base_color"]), (0, 1, 0, 1), 0.02)
				self.assertEqual([m.name for m in bpy.data.materials], ["m"])


class BakePack(BakeCase):
	"""Several maps in the channels of a single image."""

	def setUp(self):
		super().setUp()
		tt().padding = 0
		tt().bake_pack = True
		self.addCleanup(setattr, bpy.context.scene.render.bake, 'use_clear', True)
		op_bake = sub('operators.op_bake')
		original = op_bake.bake
		self.warnings = []

		def bake(**kwargs):
			self.warnings = kwargs['warnings']
			original(**kwargs)
		op_bake.bake = bake
		self.addCleanup(setattr, op_bake, 'bake', original)

	def pack(self, channel, mode, *objects, name="thing_packed", clear=True, color_space='Non-Color'):
		tt().bake_channel = channel
		bpy.context.scene.render.bake.use_clear = clear
		activate(*objects, mode='OBJECT')
		bpy.context.scene.TT_bake_mode = mode + '.bip'
		tt().bake_color_space = color_space
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		self.run_op('uv.textools_bake')
		image = self.image(name)
		with uv_editor() as space:
			self.assertEqual(space.image, image)
		return image

	def pack_all(self, modes, *objects, name="thing_packed", clear=True, color_space=None):
		"""Bake a dictionary of channels and modes with one click"""
		tt().bake_channel = 'ALL'
		for channel in ('RGB', *'RGBA'):
			setattr(tt(), f"bake_mode_{channel.lower()}", modes.get(channel, 'NONE'))
		if color_space:
			tt().bake_color_space = color_space
		bpy.context.scene.render.bake.use_clear = clear
		activate(*objects, mode='OBJECT')
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		self.run_op('uv.textools_bake')
		return self.image(name)

	def separate(self, mode, *objects, **kwargs):
		"""The same bake in an image of its own"""
		tt().bake_pack = False
		bpy.context.scene.render.bake.use_clear = True
		try:
			image = self.bake(mode, *objects, **kwargs)
		finally:
			tt().bake_pack = True
		pixels = self.pixels(image)
		bpy.data.images.remove(image)
		return pixels

	def test_channels(self):
		"""The other channels keep their exact values."""
		for depth in ('8', '32'):
			for clear in (True, False):
				for sampling in ('1', '2'):
					for i, channel in enumerate('RGBA'):
						with self.subTest(depth=depth, clear=clear, sampling=sampling, channel=channel):
							self.setUp()
							prefs().bake_32bit_float = depth
							tt().bake_sampling = sampling
							try:
								before = self.pixels(self.noise(float_buffer=depth == '32'))
								image = self.pack(channel, 'metallic', full_plane("thing", material=new_material("m", Metallic=0.75)), clear=clear)
							finally:
								prefs().bake_32bit_float = '8'
							after = self.pixels(image)
							self.assertEqual((image.is_float, image.alpha_mode, len(get_images())), (depth == '32', 'CHANNEL_PACKED', 1))
							self.assertLess(abs(after[..., i] - 0.75).max(), 0.003)
							others = [other for other in range(4) if other != i]
							self.assertTrue((after[..., others] == before[..., others]).all())
							self.assertEqual(self.warnings, [])

	def test_same_as_separate_images(self):
		"""Each channel is the same as an image of its own, whatever the mode and the options are."""
		material = new_material("m", Roughness=0.3, Metallic=0.6)
		for sampling, background in (('1', None), ('2', None), ('2', (0.2, 0.4, 0.9, 1))):
			with self.subTest(sampling=sampling, background=background):
				for image in list(bpy.data.images):
					bpy.data.images.remove(image)
				prefs().bool_bake_back_color = 'CUSTOM' if background else 'DEFAULT'
				if background:
					tt().bake_back_color = background
				tt().bake_sampling = sampling
				tt().bake_cage_extrusion = 1
				tt().padding = 1
				low = self.half("thing_low", 0, end=0.6)
				high = new_mesh_object(
					"thing_high", [(0, 0, 0), (0.3, 0, 0.3), (0.6, 0, 0), (0, 1, 0), (0.3, 1, 0.3), (0.6, 1, 0)],
					[(0, 1, 4, 3), (1, 2, 5, 4)], [(0, 0)] * 8)
				high.data.materials.append(material)
				try:
					expected, maps = {}, (('R', 'curvature'), ('G', 'glossiness'), ('B', 'metallic'), ('A', 'position'))
					for channel, mode in maps:
						expected[channel] = self.separate(mode, low, high)
					for channel, mode in maps:
						image = self.pack(channel, mode, low, high)
				finally:
					prefs().bool_bake_back_color = 'DEFAULT'
				result = self.pixels(image)
				for i, (channel, mode) in enumerate(maps):
					brightness = expected[channel][..., :3] @ (0.2126, 0.7152, 0.0722)
					self.assertGreater(brightness.max(), brightness.min(), mode)
					self.assertLess(abs(result[..., i] - brightness).max(), 0.005, mode)
				bpy.data.objects.remove(low)
				bpy.data.objects.remove(high)

	def test_new_image(self):
		"""Channels without a bake are black, and the alpha is opaque. Only a color needs a color space."""
		for channel, depth, color_space, expected in (
				('R', '8', 'Non-Color', (0.5, 0, 0, 1)), ('A', '32', 'Non-Color', (0, 0, 0, 0.5)), ('RGB', '8', 'sRGB', (0.735, 0.735, 0.735, 1))):
			with self.subTest(channel=channel):
				self.setUp()
				prefs().bake_32bit_float = depth
				try:
					image = self.pack(channel, 'metallic', full_plane("thing", material=new_material("m", Metallic=0.5)), color_space='sRGB')
				finally:
					prefs().bake_32bit_float = '8'
				self.assertClose(self.pixel(image), expected, 0.005)
				self.assertEqual(
					(image.alpha_mode, image.is_float, image.colorspace_settings.name), ('CHANNEL_PACKED', depth == '32', color_space))
				self.assertEqual((tt().bake_color_space, self.warnings), ('sRGB', []))

	def test_brightness_of_a_color(self):
		image = self.pack('B', 'base_color', full_plane("thing", material=new_material("m", Base_Color=(0, 1, 0, 1))))
		self.assertClose(self.pixel(image), (0, 0, 0.7152, 1), 0.003)

	def test_clear(self):
		"""It only decides what happens in the same channel."""
		half = self.SIZE // 2
		for channel, index in (('RGB', [0, 1, 2]), ('G', [1]), ('A', [3])):
			for clear in (True, False):
				with self.subTest(channel=channel, clear=clear):
					self.setUp()
					tt().bake_sampling = '2'
					before = self.pixels(self.noise())
					obj = self.half("thing", 0, new_material("m", Metallic=0.4), end=0.5 + 0.5 / self.SIZE)
					after = self.pixels(self.pack(channel, 'metallic', obj, clear=clear))
					others = [other for other in range(4) if other not in index]
					self.assertTrue((after[..., others] == before[..., others]).all())
					self.assertLess(abs(after[:, :half, index] - 0.4).max(), 0.005)
					# The bake covers half of the next pixel
					rest = before if clear is False else before * 0
					self.assertLess(abs(after[:, half, index] - (0.2 + rest[:, half, index] / 2)).max(), 0.005)
					self.assertTrue((after[:, half + 1:, index] == rest[:, half + 1:, index]).all())

	def test_clear_with_glossiness_and_curvature(self):
		"""The background is a part of the mix with the previous channel in one of them only."""
		tt().bake_sampling = '2'
		tt().bake_cage_extrusion = 0.2
		edge = 0.5 + 0.5 / self.SIZE
		for mode in ('glossiness', 'curvature'):
			with self.subTest(mode=mode):
				image = self.noise()
				image.pixels = [0.1, 1, 0.3, 0.4] * self.SIZE ** 2
				low = self.half("thing_low", 0, end=edge)
				high = full_plane("thing_high", z=0.1, material=new_material("m", Roughness=0.8))
				image = self.pack('G', mode, low, high, clear=False)
				value = self.pixel(image, 0.25)[1]
				self.assertClose(value, 0.2 if mode == 'glossiness' else 0.5, 0.1)
				self.assertClose(self.pixel(image, 8.5 / 16), (0.1, (value + 1) / 2, 0.3, 0.4), 0.02)
				self.assertClose(self.pixel(image, 0.75), (0.1, 1, 0.3, 0.4), 0.003)
				for block in (low, high):
					bpy.data.objects.remove(block)
				bpy.data.images.remove(image)

	def test_custom_background(self):
		"""Its brightness is what has to be replaced where the bake covers a part of the pixel."""
		tt().bake_sampling = '2'
		prefs().bool_bake_back_color = 'CUSTOM'
		tt().bake_back_color = 1, 0, 0, 1
		try:
			self.noise().pixels = [0.1, 1, 0.3, 0.4] * self.SIZE ** 2
			obj = self.half("thing", 0, new_material("m", Metallic=0.2), end=0.5 + 0.5 / self.SIZE)
			image = self.pack('G', 'metallic', obj, clear=False)
			self.assertClose(self.pixel(image, 8.5 / 16), (0.1, 0.6, 0.3, 0.4), 0.005)
			image = self.pack('G', 'metallic', obj)
			self.assertClose(self.pixel(image, 8.5 / 16), (0.1, (0.2 + 0.2126) / 2, 0.3, 0.4), 0.005)
			self.assertClose(self.pixel(image, 0.75), (0.1, 0.2126, 0.3, 0.4), 0.005)
		finally:
			prefs().bool_bake_back_color = 'DEFAULT'

	def test_transparent_materials(self):
		"""In some modes the alpha of the bake is the one of the material, and it isn't the one of the result."""
		prefs().bool_alpha_ignore = False
		try:
			for mode in ('diffuse', 'combined', 'transmission'):
				for clear in (True, False):
					with self.subTest(mode=mode, clear=clear):
						self.setUp()
						obj = full_plane("thing", material=new_material("m", Base_Color=(0.2, 0.9, 0.1, 1), Alpha=0.5, Transmission_Weight=0.5))
						expected = self.separate(mode, obj)[8, 8, :3]
						self.noise().pixels = [0.1, 0.2, 0.3, 0.4] * self.SIZE ** 2
						self.assertClose(self.pixel(self.pack('RGB', mode, obj, clear=clear)), (*expected, 0.4), 0.005)
						self.assertClose(self.pixel(self.pack('A', mode, obj, clear=clear))[3], expected @ (0.2126, 0.7152, 0.0722), 0.005)
		finally:
			prefs().bool_alpha_ignore = True

	def test_color_and_mask(self):
		"""The color space of the color has no effect on the alpha, and the order doesn't matter."""
		obj = full_plane("thing", material=new_material("m", Base_Color=(0.8, 0.5, 0.05, 1), Metallic=0.5))
		expected = (*self.separate('base_color', obj, color_space='sRGB')[8, 8, :3], 0.5)
		self.assertClose(expected[1], 0.735, 0.01)
		for order in ('color first', 'mask first'):
			with self.subTest(order):
				for channel, mode, color_space in sorted(
						(('RGB', 'base_color', 'sRGB'), ('A', 'metallic', 'Non-Color')), reverse=order == 'color first'):
					for sampling in ('2', '1'):
						tt().bake_sampling = sampling
						image = self.pack(channel, mode, obj, color_space=color_space)
						self.assertEqual(self.warnings, [])
				self.assertEqual((image.colorspace_settings.name, tuple(image.size)), ('sRGB', (self.SIZE, self.SIZE)))
				self.assertClose(self.pixel(image), expected, 0.003)
				bpy.data.images.remove(image)

	def test_format_is_kept(self):
		"""The other channels decide the format of the image."""
		obj = self.half("thing", 0, new_material("m", Metallic=0.5))
		for channel, clear, image_format, warning in (
				('R', True, {'size': (32, 8)}, "32 x 8, 8 bit, Non-Color"),
				('A', False, {'float_buffer': True}, "16 x 16, 32 bit, Non-Color"),
				('G', True, {'color_space': 'sRGB'}, "16 x 16, 8 bit, sRGB"),
				('B', False, {'color_space': 'sRGB'}, "16 x 16, 8 bit, sRGB"),
				('A', True, {'color_space': 'sRGB'}, None),
				('A', False, {'color_space': 'sRGB'}, None),
				('RGB', True, {'color_space': 'sRGB'}, None),
				('RGB', True, {'size': (32, 8), 'color_space': 'sRGB'}, "32 x 8, 8 bit"),
				('RGB', False, {'color_space': 'sRGB'}, "16 x 16, 8 bit, sRGB")):
			with self.subTest(channel=channel, clear=clear, image_format=image_format):
				image = self.noise(**image_format)
				size, is_float, color_space = tuple(image.size), image.is_float, image.colorspace_settings.name
				before = self.pixels(image)
				image = self.pack(channel, 'metallic', obj, clear=clear)
				self.assertEqual((tuple(image.size), image.is_float), (size, is_float))
				self.assertEqual(image.colorspace_settings.name, 'Non-Color' if channel == 'RGB' and clear else color_space)
				self.assertEqual(self.warnings, [f"'thing_packed' has other channels, so it keeps its format: {warning}"] if warning else [])
				index = 'RGBA'.find(channel[0])
				# Masks are never converted to the color space
				self.assertClose(self.pixel(image, 0.25)[index], 0.735 if channel == 'RGB' and not clear else 0.5, 0.005)
				others = [i for i, name in enumerate('RGBA') if name not in channel]
				self.assertTrue((self.pixels(image)[..., others] == before[..., others]).all())
				bpy.data.images.remove(image)

	def test_saved_image(self):
		"""The files have all the channels, also where the alpha is 0, and get the next ones."""
		import tempfile
		material = new_material("m")
		obj = full_plane("thing", material=material)
		values = {'A': 0, 'R': 0.8, 'G': 0.4, 'B': 0.2}
		for depth, extension in (('8', 'png'), ('32', 'exr')):
			with self.subTest(extension), tempfile.TemporaryDirectory() as root:
				self.setUp()
				material = new_material("m")
				obj = full_plane("thing", material=material)
				tt().bake_autosave = True
				tt().bake_autosave_path = root
				prefs().bake_32bit_float = depth
				try:
					for channel, value in values.items():
						principled(material).inputs['Metallic'].default_value = value
						image = self.pack(channel, 'metallic', obj)
						self.assertEqual((self.warnings, image.source, image.is_dirty), ([], 'FILE', False))
					# Changes that aren't in the file yet
					tt().bake_autosave = False
					principled(material).inputs['Metallic'].default_value = 1
					image = self.pack('G', 'metallic', obj)
					self.assertClose(self.pixel(image), (0.8, 1, 0.2, 0), 0.003)
					principled(material).inputs['Metallic'].default_value = 0.6
					image = self.pack('B', 'metallic', obj)
				finally:
					prefs().bake_32bit_float = '8'
				self.assertClose(self.pixel(image), (0.8, 1, 0.6, 0), 0.003)
				self.assertEqual(os.listdir(root), ["thing_packed." + extension])
				saved = bpy.data.images.load(os.path.join(root, "thing_packed." + extension))
				saved.colorspace_settings.name = 'Non-Color'
				saved.alpha_mode = 'CHANNEL_PACKED'
				self.assertClose(self.pixel(saved), (0.8, 0.4, 0.2, 0), 0.003)

	def test_formats_without_independent_channels(self):
		"""Without a check, Blender saves wrong colors there."""
		import tempfile
		obj = full_plane("thing", material=new_material("m", Metallic=0.5))
		for depth, extension, channel, problem in (
				('8', 'jpg', 'A', "save it as .png"), ('8', 'jpg', 'R', None), ('8', 'tga', 'A', None), ('8', 'exr', 'A', None), ('32', 'png', 'A', "save it as .exr"),
				('32', 'png', 'R', None), ('32', 'tif', 'A', None), ('32', 'exr', 'A', None)):
			with self.subTest(depth=depth, extension=extension, channel=channel), tempfile.TemporaryDirectory() as root:
				for image in list(bpy.data.images):
					bpy.data.images.remove(image)
				path = os.path.join(root, "chosen." + extension)
				prefs().bake_32bit_float = depth
				try:
					image = self.pack('G', 'metallic', obj)
					self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
					with open(path, 'rb') as file:
						content = file.read()
					# The file that is updated after each bake
					tt().bake_autosave = True
					image = self.pack(channel, 'metallic', obj)
				finally:
					prefs().bake_32bit_float = '8'
					tt().bake_autosave = False
				self.assertClose(self.pixel(image), [0.5 if name in (channel, 'G') else name == 'A' for name in 'RGBA'], 0.003)
				with open(path, 'rb') as file:
					self.assertEqual(file.read() == content, bool(problem))
				self.assertEqual(self.warnings, [f"'thing_packed' has a map in the alpha, {problem}"] if problem else [])
				if problem:
					for other in ('jpg', 'tga', 'png') if depth == '32' else ('jpg',):
						with self.assertRaisesRegex(RuntimeError, problem):
							self.run_op('uv.textools_texture_save', name=image.name, filepath=os.path.join(root, "other." + other))
					self.assertEqual(os.listdir(root), ["chosen." + extension])

	def test_formats_of_other_images(self):
		"""The alpha of a usual image is only its transparency."""
		import tempfile
		image = self.noise("texture", float_buffer=True)
		image.alpha_mode = 'STRAIGHT'
		with tempfile.TemporaryDirectory() as root:
			for extension in ('jpg', 'png'):
				self.run_op('uv.textools_texture_save', name="texture", filepath=os.path.join(root, "texture." + extension))
			self.assertEqual(sorted(os.listdir(root)), ["texture.jpg", "texture.png"])

	def test_single_goes_into_the_editor_image(self):
		"""Objects can be added one by one to the image that is shown, in every mode."""
		tt().bake_force = 'Single'
		one = self.half("one", 0, new_material("a", Metallic=0.2, Roughness=0.4))
		two = self.half("two", 1, new_material("b", Metallic=0.6, Roughness=0.8))
		for obj in (one, two):
			for channel, mode in (('R', 'metallic'), ('B', 'roughness')):
				prefs().bool_clean_roughness = True
				try:
					image = self.pack(channel, mode, obj, name="one_packed", clear=False)
				finally:
					prefs().bool_clean_roughness = False
		self.assertClose(self.pixel(image, 0.25), (0.2, 0, 0.4, 1), 0.003)
		self.assertClose(self.pixel(image, 0.75), (0.6, 0, 0.8, 1), 0.003)
		self.assertEqual(len(get_images()), 1)
		# Without packing, the same set is used for the image of the mode
		tt().bake_pack = False
		self.pack('R', 'metallic', two, name="one_metallic", clear=False)
		tt().bake_pack = True
		self.pack('R', 'metallic', two, name="one_packed", clear=False)
		self.pack('R', 'metallic', two, name="two_packed", clear=True)

	def test_several_sets(self):
		objects = [full_plane(name, material=new_material(name, Metallic=value)) for name, value in (("one", 0.2), ("two", 0.6))]
		self.pack('G', 'metallic', *objects, name="two_packed")
		self.assertClose(self.pixel(self.image("one_packed")), (0, 0.2, 0, 1), 0.003)
		self.assertClose(self.pixel(self.image("two_packed")), (0, 0.6, 0, 1), 0.003)
		self.assertEqual(len(get_images()), 2)

	def test_used_image(self):
		"""The materials can already read the channels that are baked again."""
		material = new_material("m", Metallic=0.5)
		tree = material.node_tree
		node, split = tree.nodes.new('ShaderNodeTexImage'), tree.nodes.new('ShaderNodeSeparateColor')
		node.image = self.noise()
		node.image.pixels = [0.2, 0.4, 0.6, 0.8] * self.SIZE ** 2
		tree.links.new(node.outputs[0], split.inputs[0])
		tree.links.new(split.outputs[1], principled(material).inputs['Metallic'])
		image = self.pack('R', 'metallic', full_plane("thing", material=material))
		self.assertClose(self.pixel(image), (0.4, 0.4, 0.6, 0.8), 0.003)
		self.assertEqual(node.image, image)
		self.assertEqual([warning.split(":")[0] for warning in self.warnings], ["Possible Circular Dependency"])

	def test_every_mode(self):
		modes = sub('operators.op_bake').modes
		for mode in modes:
			with self.subTest(mode=mode):
				self.setUp()
				before = self.pixels(self.noise())
				tt().bake_cage_extrusion = 0.2
				low, high = full_plane("thing_low"), full_plane("thing_high", z=0.1, material=new_material("m"))
				high.data.color_attributes.new("colors", 'BYTE_COLOR', 'CORNER')
				after = self.pixels(self.pack('G', mode, low, high))
				self.assertTrue((after[..., [0, 2, 3]] == before[..., [0, 2, 3]]).all())
				self.assertFalse((after[..., 1] == before[..., 1]).all())

	def test_turned_off(self):
		"""The channel can still be the one of the last bake to vertex colors."""
		tt().bake_pack = False
		tt().bake_channel = 'R'
		image = self.bake('base_color', full_plane("thing", material=new_material("m", Base_Color=(0, 1, 0, 1))))
		self.assertClose(self.pixel(image), (0, 1, 0, 1), 0.003)
		self.assertEqual((image.name, image.alpha_mode), ("thing_base_color", 'NONE'))

	def test_udim(self):
		"""Only the pixels of the first tile are available, so nothing has to change."""
		material = new_material("m", Metallic=0.5)
		tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
		tiled.tiles.new(1002)
		node = material.node_tree.nodes.new('ShaderNodeTexImage')
		node.image = tiled
		obj = full_plane("thing", material=material)
		for clear in (True, False):
			with self.subTest(clear=clear), self.assertRaisesRegex(RuntimeError, "turn off Pack Channels"):
				self.pack('R', 'metallic', obj, clear=clear)
		self.assertEqual([image.name for image in get_images()], ["tiles"])
		node.image = None
		tiled.name = "thing_packed"
		with self.assertRaisesRegex(RuntimeError, "turn off Pack Channels"):
			self.pack('R', 'metallic', obj)
		self.assertEqual((len(get_images()), tiled.name, tiled.source), (1, "thing_packed", 'TILED'))

	def test_failure(self):
		before = self.pixels(self.noise())
		op_bake = sub('operators.op_bake')
		original = op_bake.cycles_bake

		def fail(*args):
			original(*args)
			raise RuntimeError("Error: fake")
		op_bake.cycles_bake = fail
		try:
			for name in ("thing", "other"):
				with self.assertRaisesRegex(RuntimeError, "Baking failed"):
					self.pack('R', 'metallic', full_plane(name, material=new_material(name)))
		finally:
			op_bake.cycles_bake = original
		self.assertEqual([image.name for image in get_images()], ["thing_packed"])
		self.assertTrue((self.pixels(bpy.data.images["thing_packed"]) == before).all())


	def test_all_channels(self):
		"""One click gives the same image as a bake for each channel, whatever the options are."""
		layouts = (
			{'R': 'ao', 'G': 'roughness', 'B': 'metallic'}, {'R': 'curvature', 'G': 'glossiness', 'B': 'cavity', 'A': 'thickness'},
			{'RGB': 'base_color', 'A': 'glossiness'}, {'RGB': 'normal_tangent'}, {'A': 'metallic'})
		options = (('8', '1', True, None), ('8', '2', False, None), ('32', '1', False, None), ('32', '2', True, (0.2, 0.4, 0.9, 1)))
		for layout in layouts:
			for depth, sampling, clear, background in options:
				with self.subTest(layout=layout, depth=depth, sampling=sampling, clear=clear, background=background):
					self.setUp()
					bpy.context.scene.cycles.seed = 0
					tt().bake_sampling = sampling
					tt().bake_cage_extrusion = 0.2
					tt().padding = 1
					low = self.half("thing_low", 0, end=0.6)
					high = full_plane("thing_high", z=0.1, material=new_material("m", Base_Color=(0.8, 0.5, 0.05, 1), Roughness=0.3, Metallic=0.6))
					prefs().bake_32bit_float = depth
					prefs().bool_bake_back_color = 'CUSTOM' if background else 'DEFAULT'
					if background:
						tt().bake_back_color = background
					results = []
					try:
						for at_once in (False, True):
							if not clear:
								self.noise(float_buffer=depth == '32', color_space='sRGB' if 'RGB' in layout else 'Non-Color')
							if at_once:
								image = self.pack_all(layout, low, high, clear=clear, color_space='sRGB')
							else:
								for channel, mode in layout.items():
									image = self.pack(channel, mode, low, high, clear=clear, color_space='sRGB')
							self.assertEqual(self.warnings, [])
							self.assertEqual([i.name for i in get_images()], ["thing_packed"])
							with uv_editor() as space:
								self.assertEqual(space.image, image)
							results.append((
								self.pixels(image), image.alpha_mode, image.is_float, image.colorspace_settings.name, tuple(image.size)))
							bpy.data.images.remove(image)
					finally:
						prefs().bake_32bit_float = '8'
						prefs().bool_bake_back_color = 'DEFAULT'
					(expected, *expected_format), (pixels, *image_format) = results
					self.assertEqual(image_format, expected_format)
					self.assertEqual(image_format[2], 'sRGB' if 'RGB' in layout else 'Non-Color')
					self.assertTrue((pixels == expected).all(), abs(pixels - expected).max())

	def test_all_replaces_the_image(self):
		"""No other channel depends on the size and the format of the previous image, except for the pixels that are kept."""
		for clear in (True, False):
			with self.subTest(clear=clear):
				self.setUp()
				material = new_material("m", Roughness=0.3, Metallic=0.6)
				before = self.pixels(self.noise(size=(8, 8), color_space='sRGB'))
				prefs().bake_32bit_float = '32'
				try:
					image = self.pack_all({'R': 'roughness', 'B': 'metallic'}, self.half("thing", 0, material), clear=clear)
				finally:
					prefs().bake_32bit_float = '8'
				pixels = self.pixels(image)
				if clear:
					self.assertEqual(
						(tuple(image.size), image.is_float, image.colorspace_settings.name, self.warnings), ((16, 16), True, 'Non-Color', []))
					self.assertClose(self.pixel(image, 0.25), (0.3, 0, 0.6, 1), 0.003)
					self.assertClose(self.pixel(image, 0.75), (0, 0, 0, 1), 0.003)
					continue
				self.assertEqual((tuple(image.size), image.is_float, image.colorspace_settings.name), ((8, 8), False, 'sRGB'))
				self.assertEqual(set(self.warnings), {"'thing_packed' isn't cleared, so it keeps its format: 8 x 8, 8 bit, sRGB"})
				self.assertTrue((pixels[..., [1, 3]] == before[..., [1, 3]]).all())
				self.assertTrue((pixels[:, 4:] == before[:, 4:]).all())
				self.assertClose(self.pixel(image, 0.25)[0::2], (0.3, 0.6), 0.003)

	def test_all_with_file(self):
		"""The image is saved once, and keeps its file in the next bakes."""
		import tempfile
		ub = sub('utilities.utilities_bake')
		original = ub.write_image
		written = []

		def write(image):
			written.append(self.pixels(image).copy())
			original(image)
		ub.write_image = write
		self.addCleanup(setattr, ub, 'write_image', original)
		for depth, extension in (('8', 'png'), ('8', 'exr'), ('32', 'exr')):
			for clear in (True, False):
				with self.subTest(depth=depth, extension=extension, clear=clear), tempfile.TemporaryDirectory() as root:
					self.setUp()
					material = new_material("m", Base_Color=(0.8, 0.5, 0.05, 1), Roughness=0.3)
					obj = full_plane("thing", material=material)
					path = os.path.join(root, "chosen." + extension)
					prefs().bake_32bit_float = depth
					try:
						image = self.pack_all({'RGB': 'base_color', 'A': 'roughness'}, obj, color_space='sRGB')
						self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
						tt().bake_autosave = True
						for color, roughness in (((0, 0.5, 1), 0.7), ((0.5, 0, 0.5), 0.2)):
							principled(material).inputs['Base Color'].default_value = (*color, 1)
							principled(material).inputs['Roughness'].default_value = roughness
							written.clear()
							image = self.pack_all({'RGB': 'base_color', 'A': 'roughness'}, obj, clear=clear)
							self.assertEqual((len(written), bpy.path.abspath(image.filepath), self.warnings), (1, path, []))
							saved = bpy.data.images.load(path)
							saved.alpha_mode = 'CHANNEL_PACKED'
							saved.colorspace_settings.name = 'Non-Color'
							encoded = [{0: 0, 0.5: 0.7354, 1: 1}[value] for value in color]
							self.assertClose(self.pixel(saved), (*encoded, roughness), 0.004)
							bpy.data.images.remove(saved)
					finally:
						prefs().bake_32bit_float = '8'

	def test_all_failure(self):
		"""The channels that are already baked don't change the image either."""
		op_bake = sub('operators.op_bake')
		original = op_bake.cycles_bake

		def fail(bake_mode, *args):
			original(bake_mode, *args)
			if bake_mode == 'metallic':
				raise RuntimeError("Error: fake")
		op_bake.cycles_bake = fail
		self.addCleanup(setattr, op_bake, 'cycles_bake', original)
		for clear in (True, False):
			with self.subTest(clear=clear):
				self.setUp()
				before = self.pixels(self.noise())
				for name in ("thing", "other"):
					with self.assertRaisesRegex(RuntimeError, "Baking failed in B: Error: fake"):
						self.pack_all({'R': 'ao', 'G': 'roughness', 'B': 'metallic'}, full_plane(name, material=new_material(name)), clear=clear)
				self.assertEqual([image.name for image in get_images()], ["thing_packed"])
				self.assertTrue((self.pixels(bpy.data.images["thing_packed"]) == before).all())

	def test_all_with_several_sets(self):
		left, right = (
			self.half(name, side, new_material(name, Roughness=roughness, Metallic=metallic))
			for name, side, roughness, metallic in (("one", 0, 0.1, 0.2), ("two", 1, 0.5, 0.6)))
		modes = {'R': 'roughness', 'A': 'metallic'}
		self.pack_all(modes, left, right, name="two_packed")
		self.assertClose(self.pixel(self.image("one_packed"), 0.25), (0.1, 0, 0, 0.2), 0.003)
		self.assertClose(self.pixel(self.image("two_packed"), 0.75), (0.5, 0, 0, 0.6), 0.003)
		tt().bake_force = 'Single'
		image = self.pack_all(modes, left, right, name="one_packed")
		self.assertClose(self.pixel(image, 0.25), (0.1, 0, 0, 0.2), 0.003)
		self.assertClose(self.pixel(image, 0.75), (0.5, 0, 0, 0.6), 0.003)

	def test_all_with_used_image(self):
		"""All the bakes read the previous image, and not the one with the channels that are ready."""
		material = new_material("m")
		tree = material.node_tree
		node, split = tree.nodes.new('ShaderNodeTexImage'), tree.nodes.new('ShaderNodeSeparateColor')
		node.image = self.noise()
		node.image.pixels = [0.2, 0.4, 0.6, 0.8] * self.SIZE ** 2
		tree.links.new(node.outputs[0], split.inputs[0])
		for output, name in enumerate(('Metallic', 'Roughness', 'Sheen Weight')):
			tree.links.new(split.outputs[output], principled(material).inputs[name])
		image = self.pack_all({'R': 'roughness', 'G': 'metallic', 'B': 'metallic', 'A': 'sheen'}, full_plane("thing", material=material))
		self.assertClose(self.pixel(image), (0.4, 0.2, 0.2, 0.6), 0.003)
		self.assertEqual(node.image, image)

	def test_all_requirements(self):
		"""Nothing is baked if one of the modes can't be."""
		for has_material, modes, expected in (
				(True, {}, "Choose a mode for a channel"),
				(False, {'R': 'ao', 'G': 'roughness'}, "G: Materials needed"),
				(False, {'G': 'roughness'}, "Materials needed"),
				(True, {'RGB': 'base_color', 'A': 'color_attribute'}, "A: Color attributes needed")):
			with self.subTest(modes=modes):
				self.setUp()
				obj = full_plane("thing", material=new_material("m") if has_material else None)
				with self.assertRaisesRegex(RuntimeError, "poll"):
					self.pack_all(modes, obj)
				self.assertEqual((sub('settings').bake_error, get_images()), (expected, []))

	def test_all_with_udim(self):
		material = new_material("m", Metallic=0.5)
		tiled = bpy.data.images.new("tiles", 16, 16, tiled=True)
		tiled.tiles.new(1002)
		material.node_tree.nodes.new('ShaderNodeTexImage').image = tiled
		with self.assertRaisesRegex(RuntimeError, "Baking failed in R: UDIM Tiles can't share an image, turn off Pack Channels"):
			self.pack_all({'R': 'metallic', 'G': 'metallic'}, full_plane("thing", material=material))
		self.assertEqual([image.name for image in get_images()], ["tiles"])

	def test_all_modes(self):
		"""The lists have every mode, and keep the numbers that are stored in the scenes."""
		op_bake = sub('operators.op_bake')
		numbers = {item.identifier: item.value for item in bpy.types.Scene.bl_rna.properties['TT_bake_mode'].enum_items}
		self.assertEqual(sorted(mode for modes in op_bake.mode_groups.values() for mode in modes), sorted(op_bake.modes))
		for channel in ('RGB', *'RGBA'):
			items = tt().bl_rna.properties[f"bake_mode_{channel.lower()}"].enum_items
			modes = {item.identifier: item.value for item in items}
			self.assertEqual(len({item.name for item in items}), len(items))
			self.assertEqual(modes.pop('NONE'), 0)
			self.assertEqual(modes, {mode: numbers[mode + '.bip'] + 1 for mode in modes})
			self.assertEqual(set(op_bake.modes) - set(modes), set() if channel == 'RGB' else op_bake.color_only_modes)
		tt().bake_channel = 'ALL'
		self.assertEqual(op_bake.get_passes('uv'), [('R', 'ao'), ('G', 'roughness'), ('B', 'metallic')])
		tt().bake_mode_rgb, tt().bake_mode_a = 'uv', 'dust'
		self.assertEqual(op_bake.get_passes('ao'), [('RGB', 'uv'), ('A', 'dust')])

	def test_color_space_of_the_mode(self):
		"""It follows the mode that gives the color, and stays the same if that doesn't change."""
		tt().bake_pack = False
		bpy.context.scene.TT_bake_mode = 'normal_tangent.bip'
		self.assertEqual(tt().bake_color_space, 'Non-Color')
		tt().bake_mode_rgb = 'base_color'
		for name, value, expected in (
				('bake_pack', True, 'Non-Color'), ('bake_channel', 'ALL', 'sRGB'), ('bake_mode_rgb', 'normal_object', 'Non-Color'),
				('bake_mode_rgb', 'emission', 'sRGB'), ('bake_channel', 'RGB', 'Non-Color'), ('bake_channel', 'ALL', 'sRGB'),
				('bake_mode_rgb', 'NONE', 'Non-Color'), ('bake_mode_rgb', 'diffuse', 'sRGB'), ('bake_pack', False, 'Non-Color')):
			setattr(tt(), name, value)
			self.assertEqual(tt().bake_color_space, expected, (name, value))
		tt().bake_color_space = 'sRGB'
		for name, value in (('bake_channel', 'R'), ('bake_pack', True), ('bake_mode_rgb', 'uv'), ('bake_channel', 'RGB')):
			setattr(tt(), name, value)
			self.assertEqual(tt().bake_color_space, 'sRGB', (name, value))

		# A scene from an older version doesn't have the mode that the color space was chosen for
		tt().property_unset('bake_color_mode')
		tt().bake_channel = 'R'
		self.assertEqual(tt().bake_color_space, 'sRGB')


class PackBaked(BakeCase):
	"""Images that are already baked, in the channels of a single one."""

	def setUp(self):
		super().setUp()
		tt().padding = 0
		tt().bake_pack = True
		tt().bake_channel = 'ALL'
		self.addCleanup(setattr, bpy.context.scene.render.bake, 'use_clear', True)
		op_bake_pack = sub('operators.op_bake_pack')
		original = op_bake_pack.pack
		self.warnings = []

		def pack(sources, warnings):
			self.warnings = warnings
			original(sources, warnings)
		op_bake_pack.pack = pack
		self.addCleanup(setattr, op_bake_pack, 'pack', original)

	def choose(self, modes, *objects, clear=True):
		for channel in ('RGB', *'RGBA'):
			setattr(tt(), f"bake_mode_{channel.lower()}", modes.get(channel, 'NONE'))
		bpy.context.scene.render.bake.use_clear = clear
		activate(*objects, mode='OBJECT')
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()

	def pack(self, modes, *objects, name="thing_packed", clear=True):
		self.choose(modes, *objects, clear=clear)
		self.run_op('uv.textools_bake_pack')
		image = self.image(name)
		with uv_editor() as space:
			self.assertEqual(space.image, image)
		self.assertEqual(image.alpha_mode, 'CHANNEL_PACKED')
		return image

	def map(self, name, color, size=None, float_buffer=False, color_space='Non-Color'):
		"""An image with one color. The values are the ones it holds, so they depend on its color space."""
		image = self.noise(name, size, color_space, float_buffer=float_buffer)
		image.alpha_mode = 'NONE'
		color = color if isinstance(color, tuple) else (color,) * 3
		image.pixels.foreach_set([*color, 1] * (len(image.pixels) // 4))
		return image

	def assertPacked(self, image, expected, delta=0.003):
		self.assertClose(self.pixels(image).reshape(-1, 4).min(axis=0), expected, delta)
		self.assertClose(self.pixels(image).reshape(-1, 4).max(axis=0), expected, delta)

	def test_same_as_baking(self):
		"""The result is the one of a packed bake, whatever the format of the images is and wherever their content comes from."""
		import tempfile
		values = {'Base_Color': (0.8, 0.3, 0.05, 1), 'Metallic': 0.6, 'Sheen_Weight': 0.2, 'Coat_Weight': 0.9}
		masks = {'R': 'metallic', 'G': 'sheen', 'B': 'clearcoat', 'A': 'base_color'}
		for modes in (masks, {'RGB': 'base_color', 'A': 'metallic'}):
			for depth in ('8', '32'):
				for color_space in ('sRGB', 'Non-Color'):
					for state in ('baked', 'saved', 'saved by Blender', 'opened', 'in the Blender file'):
						with self.subTest(modes=modes, depth=depth, color_space=color_space, state=state), tempfile.TemporaryDirectory() as root:
							self.setUp()
							prefs().bake_32bit_float = depth
							obj = self.half("thing", 0, new_material("m", **values))
							tt().bake_color_space = color_space
							try:
								tt().bake_mode_rgb = 'NONE'
								self.choose(modes, obj)
								tt().bake_color_space = color_space
								self.run_op('uv.textools_bake')
								expected = self.image("thing_packed")
								expected_format = expected.is_float, expected.alpha_mode, expected.colorspace_settings.name
								expected_pixels = self.pixels(expected)
								bpy.data.images.remove(expected)
								tt().bake_pack = False
								for mode in modes.values():
									self.bake(mode, obj, color_space=color_space)
							finally:
								prefs().bake_32bit_float = '8'
							tt().bake_pack = True
							tt().bake_color_space = 'Non-Color' if color_space == 'sRGB' else 'sRGB'    # It makes no difference
							for image in list(bpy.data.images):
								if state == 'in the Blender file' and image.name.startswith("thing"):
									image.pack()
								elif state != 'baked' and image.name.startswith("thing"):
									path = os.path.join(root, image.name + ('.exr' if image.is_float else '.png'))
									if state == 'saved':
										self.run_op('uv.textools_texture_save', name=image.name, filepath=path)
									else:
										image.filepath_raw = path
										image.file_format = 'OPEN_EXR' if image.is_float else 'PNG'
										image.save()
									if state == 'opened':
										bpy.data.images.remove(image)
										bpy.data.images.load(path).colorspace_settings.name = color_space
							previous = {image.name: self.pixels(image) for image in get_images()}
							image = self.pack(modes, obj)
							self.assertEqual(self.warnings, [])
							self.assertEqual((image.is_float, image.alpha_mode, image.colorspace_settings.name), expected_format)
							self.assertLess(abs(self.pixels(image) - expected_pixels).max(), 0.005 if depth == '8' else 0.0005)
							self.assertEqual({image.name for image in get_images()}, {*previous, "thing_packed"})
							if depth == '8':
								for name, pixels in previous.items():
									self.assertTrue((self.pixels(self.image(name)) == pixels).all())

	def test_other_channels(self):
		"""The same rules as for a bake"""
		obj = full_plane("thing")
		for channel, modes, clear, expected in (
				('ALL', {'R': 'ao', 'B': 'metallic'}, True, (0.25, 0, 0.75, 1)), ('ALL', {'R': 'ao', 'B': 'metallic'}, False, (0.25, 0.2, 0.75, 0.4)),
				('ALL', {'RGB': 'base_color'}, True, (0.9, 0.5, 0.1, 1)), ('ALL', {'RGB': 'base_color'}, False, (0.9, 0.5, 0.1, 0.4)),
				('ALL', {'A': 'metallic'}, False, (0.1, 0.2, 0.3, 0.75)),
				('G', {}, True, (0.1, 0.75, 0.3, 0.4)), ('G', {}, False, (0.1, 0.75, 0.3, 0.4)), ('A', {}, True, (0.1, 0.2, 0.3, 0.75)),
				('RGB', {}, True, (0.75, 0.75, 0.75, 0.4))):
			with self.subTest(channel=channel, modes=modes, clear=clear):
				for image in list(bpy.data.images):
					bpy.data.images.remove(image)
				self.map("thing_ao", 0.25)
				self.map("thing_metallic", 0.75)
				self.map("thing_base_color", (0.9, 0.5, 0.1))
				self.noise().pixels = [0.1, 0.2, 0.3, 0.4] * self.SIZE ** 2
				bpy.context.scene.TT_bake_mode = 'metallic.bip'
				tt().bake_channel = channel
				self.assertPacked(self.pack(modes, obj, clear=clear), expected)
				self.assertEqual((self.warnings, len(get_images())), ([], 4))

	def test_brightness_of_a_color(self):
		"""It is the one of the linear values."""
		self.map("thing_base_color", (0, 0.5, 0), color_space='sRGB')
		self.assertPacked(self.pack({'G': 'base_color'}, full_plane("thing")), (0, 0.7152 * 0.2140, 0, 1))

	def test_transparency_of_the_images(self):
		"""Only their color counts, as it is in the file, and it replaces the previous one completely."""
		import tempfile
		obj = full_plane("thing")
		for is_float in (False, True):
			for color_space, expected in (('sRGB', 0.2140), ('Non-Color', 0.5)):
				for alpha_mode in ('NONE', 'STRAIGHT', 'PREMUL', 'CHANNEL_PACKED'):
					for clear in (True, False):
						for is_saved in (False, True):
							with self.subTest(
									is_float=is_float, color_space=color_space, alpha_mode=alpha_mode, clear=clear, is_saved=is_saved), \
									tempfile.TemporaryDirectory() as root:
								for image in list(bpy.data.images):
									bpy.data.images.remove(image)
								image = self.map("thing_ao", 0.5, color_space=color_space, float_buffer=is_float)
								image.alpha_mode = alpha_mode
								holds_linear = is_float and bpy.app.version < (5, 2)
								image.pixels.foreach_set([*[0.2140 if holds_linear and color_space == 'sRGB' else 0.5] * 3, 0.5] * self.SIZE ** 2)
								if is_saved:
									image.filepath_raw = os.path.join(root, "thing_ao" + (".exr" if is_float else ".png"))
									image.file_format = 'OPEN_EXR' if is_float else 'PNG'
									image.save()
								self.noise(float_buffer=is_float).pixels = [0.9, 0.9, 0.9, 0.9] * self.SIZE ** 2
								result = self.pixel(self.pack({'R': 'ao'}, obj, clear=clear))
								self.assertClose(result, (expected, 0, 0, 1) if clear else (expected, 0.9, 0.9, 0.9), 0.003)
								self.assertEqual(self.image("thing_ao").alpha_mode, alpha_mode)

	def test_srgb_curve(self):
		"""The same one as in Blender"""
		import numpy as np
		from mathutils import Color
		utilities_color = sub('utilities.utilities_color')
		values = np.array([0, 0.001, 0.003, 0.0032, 0.02, 0.04, 0.041, 0.2, 0.5, 1], dtype=np.float32)
		linear = [Color([value] * 3).from_srgb_to_scene_linear().r for value in values]
		encoded = [Color([value] * 3).from_scene_linear_to_srgb().r for value in values]
		self.assertClose(utilities_color.to_linear(values), linear, 1e-5)
		self.assertClose(utilities_color.to_srgb(values), encoded, 1e-4)
		# 32 bit images can have values out of the range
		self.assertClose(utilities_color.to_linear(np.array([-0.1, 2], dtype=np.float32)), (-0.1 / 12.92, 4.9538), 1e-3)
		self.assertClose(utilities_color.to_srgb(utilities_color.to_linear(np.array([-0.1, 2], dtype=np.float32))), (-0.1, 2), 1e-3)

	def test_color_goes_into_masks(self):
		"""Without Clear Image, the packed image keeps its color space, so the color has to change."""
		for before, after, value, expected in (('sRGB', 'Non-Color', 0.5, 0.2140), ('Non-Color', 'sRGB', 0.2140, 0.5)):
			for is_float in (False, True):
				with self.subTest(before=before, is_float=is_float):
					self.setUp()
					image = self.map("thing_base_color", value, color_space=before, float_buffer=is_float)
					value_is_linear = is_float and bpy.app.version < (5, 2)
					self.noise(color_space=after, float_buffer=is_float)
					image = self.pack({'RGB': 'base_color'}, full_plane("thing"), clear=False)
					self.assertEqual(image.colorspace_settings.name, after)
					self.assertEqual(self.warnings, [
						f"'thing_packed' isn't cleared, so it keeps its format: 16 x 16, {32 if is_float else 8} bit, {after}"])
					self.assertClose(self.pixel(image)[:3], (value if value_is_linear else expected,) * 3, 0.003)

	def test_formats(self):
		"""The best size and depth of all the images, unless the packed image has something to keep"""
		obj = full_plane("thing")
		modes = {'R': 'ao', 'G': 'metallic'}
		scaled = "'thing_ao' has been scaled from 8 x 32 to 16 x 32", "'thing_metallic' has been scaled from 16 x 16 to 16 x 32"
		for clear, previous, size, is_float, warnings in (
				(True, None, (16, 32), True, scaled), (True, {}, (16, 32), True, scaled),
				(False, {'size': (16, 16)}, (16, 16), False, (
					"'thing_packed' isn't cleared, so it keeps its format: 16 x 16, 8 bit, Non-Color",
					"'thing_ao' has been scaled from 8 x 32 to 16 x 16"))):
			with self.subTest(clear=clear, previous=previous):
				for image in list(bpy.data.images):
					bpy.data.images.remove(image)
				tt().size = 64, 64
				self.map("thing_ao", 0.25, size=(8, 32))
				self.map("thing_metallic", 0.75, float_buffer=True)
				if previous is not None:
					self.noise(**previous)
				image = self.pack(modes, obj, clear=clear)
				self.assertEqual((tuple(image.size), image.is_float), (size, is_float))
				self.assertEqual(tuple(dict.fromkeys(self.warnings)), warnings)
				self.assertClose([self.pixels(image)[..., i].mean() for i in (0, 1)], (0.25, 0.75), 0.003)

	def test_scaled_content(self):
		"""The parts of the image stay in their place."""
		for size, other in ((8, 32), (32, 8)):
			with self.subTest(size=size):
				self.setUp()
				obj = full_plane("thing")
				source = self.map("thing_ao", 0, size=(size, size))
				pixels = self.pixels(source)
				pixels[:size // 2, size // 2:, :3] = 0.8
				source.pixels.foreach_set(pixels.ravel())
				self.map("thing_packed", 0, size=(other, other))
				image = self.pack({'R': 'ao'}, obj, clear=False)
				red = self.pixels(image)[..., 0]
				quarter = other // 4
				self.assertClose([red[quarter, 3 * quarter], red[quarter, quarter], red[3 * quarter, 3 * quarter]], (0.8, 0, 0), 0.01)
				self.assertClose(red.mean(), 0.2, 0.01)
				self.assertFalse([image.name for image in bpy.data.images if "scaled" in image.name])

	def test_names(self):
		"""Images opened from a file have another name, but the exact one goes first."""
		for set_name, names, expected in (
				("thing", ["thing_ao.png"], 0), ("thing", ["thing_ao.001"], 0), ("thing", ["thing_ao.png.001"], 0),
				# With Multi, the names of the objects don't change
				("My Thing.001", ["My Thing.001_ao"], 0), ("My Thing.001", ["My_Thing_001_ao.png"], 0),
				("My Thing.001", ["My Thing.001_ao.png"], 0), ("my_thing", ["my thing_ao", "my_thing_ao"], 1),
				("thing", ["thing_ao.png", "thing_ao"], 1), ("thing", ["other_thing_ao", "thing_ao_metallic", "thing_ao.exr"], 2),
				("thing", ["something_ao", "thing_metallic", "thing", "thing_packed"], None)):
			with self.subTest(set_name=set_name, names=names):
				self.setUp()
				for i, name in enumerate(names):
					self.map(name, 0.1 * (i + 1))
				obj = full_plane(set_name)
				tt().bake_force = 'Multi' if set_name == "My Thing.001" else 'None'
				if expected is None:
					self.choose({'R': 'ao'}, obj)
					self.assertRaisesRegex(RuntimeError, "Not baked yet: thing_ao$", bpy.ops.uv.textools_bake_pack)
				else:
					self.assertPacked(self.pack({'R': 'ao'}, obj, name=f"{set_name}_packed"), (0.1 * (expected + 1), 0, 0, 1))
		# Also when another image of the set comes from a file
		self.setUp()
		for i, name in enumerate(("my thing_ao", "my_thing_ao", "my_thing_metallic.png")):
			self.map(name, 0.1 * (i + 1))
		tt().bake_force = 'None'
		self.assertPacked(self.pack({'R': 'ao', 'G': 'metallic'}, full_plane("my_thing"), name="my_thing_packed"), (0.2, 0.3, 0, 1))

	def test_several_sets(self):
		one, two = (self.half(name, side) for side, name in enumerate(("one", "two")))
		for name, value in (("one_ao", 0.2), ("one_metallic", 0.4), ("two_ao", 0.6), ("two_metallic", 0.8)):
			self.map(name, value)
		modes = {'R': 'ao', 'A': 'metallic'}
		self.pack(modes, one, two, name="two_packed")
		self.assertPacked(self.image("one_packed"), (0.2, 0, 0, 0.4))
		self.assertPacked(self.image("two_packed"), (0.6, 0, 0, 0.8))

		# With Single, a bake puts all of them into the images of the first set
		for name in ("one_packed", "two_packed", "two_ao"):
			bpy.data.images.remove(self.image(name))
		tt().bake_force = 'Single'
		self.pack(modes, one, two, name="one_packed")
		self.assertNotIn("two_packed", bpy.data.images)
		tt().bake_force = 'None'
		self.choose(modes, one, two)
		self.assertRaisesRegex(RuntimeError, "Not baked yet: two_ao$", bpy.ops.uv.textools_bake_pack)

	def test_requirements(self):
		obj = full_plane("thing")
		self.map("thing_ao", 0.5)
		self.choose({'R': 'ao', 'G': 'metallic', 'A': 'cavity'}, obj)
		self.assertRaisesRegex(RuntimeError, "Not baked yet: thing_metallic, thing_cavity$", bpy.ops.uv.textools_bake_pack)
		self.choose({}, obj)
		self.assertRaisesRegex(RuntimeError, "Choose a mode for a channel$", bpy.ops.uv.textools_bake_pack)
		self.choose({'R': 'ao'}, obj)
		bpy.context.scene.TT_bake_mode = 'ao.bip'
		self.assertTrue(bpy.ops.uv.textools_bake_pack.poll())
		# There is nothing to set the materials up for
		self.assertFalse(obj.material_slots)
		tt().bake_pack = False
		self.assertFalse(bpy.ops.uv.textools_bake_pack.poll())
		tt().bake_pack = True
		bpy.context.scene.render.bake.target = 'VERTEX_COLORS'
		try:
			self.assertFalse(bpy.ops.uv.textools_bake_pack.poll())
		finally:
			bpy.context.scene.render.bake.target = 'IMAGE_TEXTURES'
		sub('settings').sets = []
		self.assertFalse(bpy.ops.uv.textools_bake_pack.poll())

	def test_failure(self):
		"""Nothing changes, not even the sets that have all their images."""
		import tempfile
		with tempfile.TemporaryDirectory() as root:
			for problem in ('source tiles', 'target tiles', 'no file'):
				with self.subTest(problem=problem):
					self.setUp()
					one, two = (self.half(name, side) for side, name in enumerate(("one", "two")))
					before = self.pixels(self.noise("one_packed"))
					self.map("one_ao", 0.2)
					if problem == 'target tiles':
						self.map("two_ao", 0.2)
						bpy.data.images.new("two_packed", 16, 16, tiled=True)
						message = "'two_packed' has them"
					elif problem == 'source tiles':
						bpy.data.images.new("two_ao", 16, 16, tiled=True)
						message = "'two_ao' has them"
					else:
						path = os.path.join(root, "two_ao.png")
						image = self.map("two_ao", 0.2)
						image.filepath_raw = path
						image.save()
						bpy.data.images.remove(image)
						image = bpy.data.images.load(path)
						os.remove(path)
						image.reload()
						message = "'two_ao.png' has no pixels"
					names = {image.name for image in bpy.data.images}
					self.choose({'R': 'ao'}, one, two)
					with self.assertRaisesRegex(RuntimeError, "Packing failed: .*" + message):
						bpy.ops.uv.textools_bake_pack()
					self.assertTrue((self.pixels(self.image("one_packed")) == before).all())
					self.assertEqual({image.name for image in bpy.data.images}, names)

	def test_autosave_and_users(self):
		"""The file is updated, and the materials that use the packed image get the new one."""
		import tempfile
		for is_float, extension in ((False, "png"), (True, "exr")):
			with self.subTest(extension), tempfile.TemporaryDirectory() as root:
				self.setUp()
				tt().bake_autosave = True
				tt().bake_autosave_path = root
				material = new_material("m")
				node = material.node_tree.nodes.new('ShaderNodeTexImage')
				obj = full_plane("thing", material=material)
				ao, metallic = self.map("thing_ao", 0.2, float_buffer=is_float), self.map("thing_metallic", 0, float_buffer=is_float)
				modes = {'R': 'ao', 'A': 'metallic'}
				node.image = self.pack(modes, obj)
				for value in (0.7, 0.4):
					ao.pixels.foreach_set([value, value, value, 1] * self.SIZE ** 2)
					image = self.pack(modes, obj)
					self.assertEqual((self.warnings, node.image, image.source, image.is_dirty), ([], image, 'FILE', False))
					self.assertPacked(image, (value, 0, 0, 0))
					self.assertEqual(os.listdir(root), ["thing_packed." + extension])
					saved = bpy.data.images.load(os.path.join(root, "thing_packed." + extension), check_existing=False)
					saved.colorspace_settings.name = 'Non-Color'
					saved.alpha_mode = 'CHANNEL_PACKED'
					self.assertPacked(saved, (value, 0, 0, 0))
					bpy.data.images.remove(saved)


class BakeToColors(BakeCase):
	"""Issue #185: bake into a channel of the active color attribute."""

	def setUp(self):
		super().setUp()
		bpy.context.scene.render.bake.target = 'VERTEX_COLORS'
		self.addCleanup(setattr, bpy.context.scene.render.bake, 'target', 'IMAGE_TEXTURES')

	def bake(self, mode, *objects, channel='RGB'):
		tt().bake_channel = channel
		activate(*objects, mode='OBJECT')
		bpy.context.scene.TT_bake_mode = mode + '.bip'
		sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
		self.run_op('uv.textools_bake')
		self.assertFalse(get_images())

	def grid(self, name, left=0.0, right=1.0, z=0.0, material=None, uv=True):
		"""Two quads side by side"""
		middle = (left + right) / 2
		obj = new_mesh_object(
			name, [(x, y, z) for y in (0, 1) for x in (left, middle, right)], [(0, 1, 4, 3), (1, 2, 5, 4)], [(0, 0)] * 8)
		if uv:
			for corner, loop in zip(obj.data.uv_layers[0].data, obj.data.loops):
				corner.uv = obj.data.vertices[loop.vertex_index].co[:2]
		else:
			obj.data.uv_layers.remove(obj.data.uv_layers[0])
		if material:
			obj.data.materials.append(material)
		return obj

	def add(self, obj, name="target", data_type='FLOAT_COLOR', domain='CORNER', color=(0.1, 0.2, 0.3, 0.4)):
		attributes = obj.data.color_attributes
		attribute = attributes.new(name, data_type, domain)
		for item in attribute.data:
			item.color = color
		attributes.active_color_name = name

	def colors(self, obj, name="target"):
		return [tuple(item.color) for item in obj.data.color_attributes[name].data]

	def assertColors(self, colors, expected, delta=0.01):
		for color in colors:
			self.assertClose(color, expected, delta)

	def test_color(self):
		"""The active attribute changes, whatever its kind is, and the alpha doesn't."""
		for data_type in ('BYTE_COLOR', 'FLOAT_COLOR'):
			for domain in ('CORNER', 'POINT'):
				for with_high in (False, True):
					with self.subTest(data_type=data_type, domain=domain, with_high=with_high):
						self.setUp()
						tt().bake_cage_extrusion = 0.2
						material = new_material("m", Base_Color=(0.8, 0.5, 0.05, 1))
						low = self.grid("thing_low", material=None if with_high else material)
						objects = [low] + ([self.grid("thing_high", z=0.1, material=material)] if with_high else [])
						self.add(low, "other")
						self.add(low, "target", data_type, domain)
						other = self.colors(low, "other")
						low.data.color_attributes.default_color_name = "other"
						self.bake('base_color', *objects)
						self.assertColors(self.colors(low), (0.8, 0.5, 0.05, 0.4))
						attributes = low.data.color_attributes
						self.assertEqual(self.colors(low, "other"), other)
						self.assertEqual(sorted(a.name for a in attributes), ["other", "target"])
						self.assertEqual((attributes["target"].data_type, attributes["target"].domain), (data_type, domain))
						self.assertEqual((attributes.active_color_name, attributes.default_color_name), ("target", "other"))
						self.assertEqual([m.name for m in bpy.data.materials], ["m"])

	def test_channels(self):
		"""Several maps can share an attribute. The other channels keep their exact values."""
		for data_type in ('BYTE_COLOR', 'FLOAT_COLOR'):
			for i, channel in enumerate('RGBA'):
				with self.subTest(data_type=data_type, channel=channel):
					self.setUp()
					obj = self.grid("thing", material=new_material("m", Metallic=0.75))
					self.add(obj, data_type=data_type)
					before = self.colors(obj)
					self.bake('metallic', obj, channel=channel)
					after = self.colors(obj)
					for old, new in zip(before, after):
						self.assertClose(new[i], 0.75, 0.01)
						self.assertEqual(new[:i] + new[i + 1:], old[:i] + old[i + 1:])

	def test_channel_of_a_color(self):
		"""A single channel gets the brightness."""
		obj = self.grid("thing", material=new_material("m", Base_Color=(0, 1, 0, 1)))
		self.add(obj)
		self.bake('base_color', obj, channel='B')
		self.assertColors(self.colors(obj), (0.1, 0.2, 0.7152, 0.4))

	def test_new_attribute(self):
		for channel, depth, expected in (
				('RGB', '8', (0.8, 0.5, 0.05, 1)), ('G', '8', (0, 0.5311, 0, 1)), ('A', '32', (0, 0, 0, 0.5311))):
			with self.subTest(channel=channel, depth=depth):
				self.setUp()
				obj = self.grid("thing", material=new_material("m", Base_Color=(0.8, 0.5, 0.05, 1)))
				prefs().bake_32bit_float = depth
				try:
					self.bake('base_color', obj, channel=channel)
				finally:
					prefs().bake_32bit_float = '8'
				attributes = obj.data.color_attributes
				self.assertEqual([a.name for a in attributes], ["Color"])
				self.assertEqual((attributes.active_color_name, attributes.default_color_name), ("Color", "Color"))
				self.assertEqual((attributes[0].data_type, attributes[0].domain), ('FLOAT_COLOR' if depth == '32' else 'BYTE_COLOR', 'CORNER'))
				self.assertColors(self.colors(obj, "Color"), expected)

	def test_nothing_found(self):
		"""Where the high poly is missing, the result is the background, like in an image."""
		material = new_material("m", Base_Color=(0, 1, 0, 1))
		for custom in (False, True):
			with self.subTest(custom=custom):
				self.setUp()
				tt().bake_cage_extrusion = 0.2
				low, high = self.grid("thing_low"), self.grid("thing_high", right=0.4, z=0.1, material=new_material("m", Roughness=0.3))
				self.add(low, domain='POINT')
				prefs().bool_bake_back_color = 'CUSTOM' if custom else 'DEFAULT'
				tt().bake_back_color = 0.6, 0.6, 0.6, 1
				try:
					self.bake('glossiness', low, high)
				finally:
					prefs().bool_bake_back_color = 'DEFAULT'
				for vertex, color in zip(low.data.vertices, self.colors(low)):
					expected = 0.7 if vertex.co.x == 0 else 0.6 if custom else 0
					self.assertClose(color, (*[expected] * 3, 0.4), 0.01)

	def test_average_of_corners(self):
		"""When only some corners of a vertex find the high poly, the other ones don't make its color darker."""
		tt().bake_cage_extrusion = 0.2
		low = new_mesh_object(
			"thing_low", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (1, 0, -1), (1, 1, -1)], [(0, 1, 2, 3), (1, 4, 5, 2)], [(0, 0)] * 8)
		self.add(low, domain='POINT')
		self.bake('base_color', low, self.grid("thing_high", -0.5, 1.05, 0.1, new_material("m", Base_Color=(0, 0.8, 0, 1))))
		colors = self.colors(low)
		self.assertColors(colors[:4], (0, 0.8, 0, 0.4))
		self.assertColors(colors[4:], (0, 0, 0, 0.4))

	def test_floaters(self):
		"""The second bake only adds the floaters, although Blender replaces all the colors."""
		tt().bake_cage_extrusion = 0.2
		low = self.grid("thing_low")
		self.add(low)
		self.bake(
			'base_color', low, self.grid("thing_high", z=0.05, material=new_material("high", Base_Color=(1, 0, 0, 1))),
			self.grid("thing_float", right=0.4, z=0.1, material=new_material("float", Base_Color=(0, 1, 0, 1))))
		for loop, color in zip(low.data.loops, self.colors(low)):
			is_floater = low.data.vertices[loop.vertex_index].co.x == 0
			self.assertClose(color, (0, 1, 0, 0.4) if is_floater else (1, 0, 0, 0.4), 0.01)

	def test_transparent_materials(self):
		"""In these modes the alpha is the one of the material, and doesn't change the color."""
		obj = self.grid("thing", material=new_material("m", Base_Color=(0, 1, 0, 1), Alpha=0.5))
		self.add(obj, "clean")
		activate(obj, mode='OBJECT')
		bake_settings = bpy.context.scene.render.bake
		bpy.context.scene.render.engine = 'CYCLES'
		passes = bake_settings.use_pass_direct, bake_settings.use_pass_indirect
		bake_settings.use_pass_direct = bake_settings.use_pass_indirect = False
		try:
			bpy.ops.object.bake(type='DIFFUSE')
		finally:
			bake_settings.use_pass_direct, bake_settings.use_pass_indirect = passes
		clean = self.colors(obj, "clean")
		self.assertClose(clean[0][3], 0.5, 0.01)
		self.add(obj)
		self.bake('diffuse', obj)
		for color, expected in zip(self.colors(obj), clean):
			self.assertClose(color, (*expected[:3], 0.4), 0.01)

	def test_modes_that_read_colors(self):
		"""Modes that use a color attribute of the same mesh as their source"""
		obj = self.grid("thing", material=new_material("m"))
		self.add(obj, "source", color=(0.9, 0.1, 0.4, 1))
		self.add(obj)
		obj.data.color_attributes.default_color_name = "source"
		self.bake('color_attribute', obj)
		self.assertColors(self.colors(obj), (0.9, 0.1, 0.4, 0.4))

		for polygon in obj.data.polygons:
			polygon.select = polygon.index == 1
		self.bake('selection', obj, channel='G')
		self.assertColors(self.colors(obj)[:4], (0.9, 0, 0.4, 0.4))
		self.assertColors(self.colors(obj)[4:], (0.9, 1, 0.4, 0.4))
		self.assertEqual(sorted(a.name for a in obj.data.color_attributes), ["source", "target"])

		tt().color_assign_mode = 'VERTEXCOLORS'
		self.add(obj, "TexTools_colorID", 'BYTE_COLOR', color=(0, 0.6, 0.1, 1))
		obj.data.color_attributes.active_color_name = "target"
		self.bake('id_material', obj)
		self.assertColors(self.colors(obj), (0, 0.6, 0.1, 0.4))

	def bake_all(self, modes, *objects):
		for channel in ('RGB', *'RGBA'):
			setattr(tt(), f"bake_mode_{channel.lower()}", modes.get(channel, 'NONE'))
		self.bake('uv', *objects, channel='ALL')

	def test_all_channels(self):
		"""One click bakes several modes. The channels without a mode don't change."""
		for modes, expected in (
				({'R': 'roughness', 'B': 'metallic', 'A': 'sheen'}, (0.3, 0.2, 0.6, 0.9)),
				({'RGB': 'base_color', 'A': 'metallic'}, (0.8, 0.5, 0.05, 0.6)), ({'G': 'metallic'}, (0.1, 0.6, 0.3, 0.4))):
			for data_type in ('BYTE_COLOR', 'FLOAT_COLOR'):
				for uses_copy in (False, True):
					with self.subTest(modes=modes, data_type=data_type, uses_copy=uses_copy):
						self.setUp()
						material = new_material("m", Base_Color=(0.8, 0.5, 0.05, 1), Roughness=0.3, Metallic=0.6, Sheen_Weight=0.9)
						obj = self.grid("thing", material=material)
						self.add(obj, data_type=data_type)
						objects = [obj]
						if uses_copy:
							objects.append(bpy.data.objects.new("other", obj.data))
							bpy.context.collection.objects.link(objects[1])
						self.bake_all(modes, *objects)
						self.assertColors(self.colors(obj), expected)
						attributes = obj.data.color_attributes
						self.assertEqual(([a.name for a in attributes], attributes.active_color_name), (["target"], "target"))

	def test_all_channels_in_new_attribute(self):
		"""All the bakes go into the same one, also if its name is taken."""
		for is_taken in (False, True):
			with self.subTest(is_taken=is_taken):
				self.setUp()
				obj = self.grid("thing", material=new_material("m", Roughness=0.3, Metallic=0.6))
				if is_taken:
					obj.data.attributes.new("Color", 'FLOAT', 'POINT')
				self.bake_all({'R': 'roughness', 'G': 'metallic'}, obj)
				name = "Color.001" if is_taken else "Color"
				self.assertEqual([a.name for a in obj.data.color_attributes], [name])
				self.assertColors(self.colors(obj, name), (0.3, 0.6, 0, 1))
				self.assertEqual(obj.data.color_attributes.active_color_name, name)

	def test_all_channels_read_the_previous_colors(self):
		obj = self.grid("thing", material=new_material("m", Metallic=0.6))
		self.add(obj, color=(0.5, 0.5, 0.5, 1))
		self.bake_all({'R': 'metallic', 'G': 'color_attribute'}, obj)
		self.assertColors(self.colors(obj), (0.6, 0.5, 0.5, 1))

	def test_all_channels_failure(self):
		"""Nothing changes, not even the objects and the channels that are ready."""
		op_bake = sub('operators.op_bake')
		original = op_bake.cycles_bake
		self.addCleanup(setattr, op_bake, 'cycles_bake', original)
		for modes, fails_at in (({'R': 'roughness', 'G': 'metallic'}, 4), ({'R': 'roughness', 'G': 'metallic'}, 3), ({'R': 'roughness'}, 2)):
			with self.subTest(modes=modes, fails_at=fails_at):
				self.setUp()
				calls = []

				def fail(*args):
					original(*args)
					calls.append(args)
					if len(calls) == fails_at:
						raise RuntimeError("Error: fake")
				op_bake.cycles_bake = fail
				one, two = (self.grid(name, material=new_material(name)) for name in ("one", "two"))
				self.add(one)
				with self.assertRaisesRegex(RuntimeError, "Baking failed in G: Error" if len(modes) > 1 else "Baking failed: Error"):
					self.bake_all(modes, one, two)
				self.assertColors(self.colors(one), (0.1, 0.2, 0.3, 0.4), 1e-6)
				self.assertEqual([a.name for obj in (one, two) for a in obj.data.color_attributes], ["target"])

	def test_all_channels_requirements(self):
		obj = self.grid("thing", material=new_material("m"))
		with self.assertRaisesRegex(RuntimeError, "poll"):
			self.bake_all({}, obj)
		self.assertEqual(sub('settings').bake_error, "Choose a mode for a channel")
		self.assertFalse(obj.data.color_attributes)

	def test_every_mode(self):
		modes = sub('operators.op_bake').modes
		for mode in modes:
			with self.subTest(mode=mode):
				self.setUp()
				obj = self.grid("thing", material=new_material("m"))
				self.add(obj)
				self.bake(mode, obj)
				attributes = obj.data.color_attributes
				self.assertEqual([a.name for a in attributes], ["target"])
				self.assertEqual((attributes.active_color_name, attributes.default_color_name), ("target", "target"))

	# Flat, with a ridge at x = 3 and a groove at x = 7
	RELIEF = 0, 0, 0, 0.6, 0, 0, 0, -0.6, 0, 0, 0
	FLAT = 0.468

	def strip(self, name, heights=RELIEF, z=0.0, margin=0.0, uv=True, is_split=False, smooth=False):
		"""One quad between each two heights. All of them are at the same place in the UV map."""
		count = len(heights)
		verts = [(x, y, height + z) for y in (-margin, 1 + margin) for x, height in enumerate(heights)]
		faces = [(x, x + 1, count + x + 1, count + x) for x in range(count - 1)]
		if is_split:
			verts = [verts[i] for face in faces for i in face]
			faces = [tuple(range(i, i + 4)) for i in range(0, len(verts), 4)]
		obj = new_mesh_object(name, verts, faces, [(0, 0), (1, 0), (1, 1), (0, 1)] * len(faces))
		if not uv:
			obj.data.uv_layers.remove(obj.data.uv_layers[0])
		obj.data.polygons.foreach_set('use_smooth', [smooth] * len(faces))
		return obj

	def curvature(self, *objects, channel='RGB', name="Color", mode='curvature'):
		"""Bake, and return the value of each corner, in the order of the faces"""
		self.bake(mode, *objects, channel=channel)
		mesh = objects[0].data
		colors = self.colors(objects[0], name)
		if mesh.color_attributes[name].domain == 'POINT':
			colors = [colors[loop.vertex_index] for loop in mesh.loops]
		if channel == 'RGB':
			for color in colors:
				self.assertClose(color[:3], (color[0],) * 3, 1e-6)
		return [color['RGBA'.index(channel) if channel != 'RGB' else 0] for color in colors]

	def assertRelief(self, values, obj, bright=0.75, dark=0.2):
		"""Convex edges are bright, and grooves are dark."""
		found = set()
		for loop, value in zip(obj.data.loops, values):
			x = round(obj.data.vertices[loop.vertex_index].co.x)
			found.add(x)
			if x == 3:
				self.assertGreater(value, bright)
			elif x == 7:
				self.assertLess(value, dark)
			elif x in {0, 5, 10}:
				self.assertClose(value, self.FLAT, 0.01)
		self.assertEqual(found, set(range(len(self.RELIEF))))

	def test_curvature(self):
		"""The neighbors of each vertex are compared, so it doesn't depend on the UVs."""
		for with_high in (False, True):
			for domain in ('CORNER', 'POINT'):
				for uv in (True, False) if bpy.app.version >= (5, 1) else (True,):
					with self.subTest(with_high=with_high, domain=domain, uv=uv):
						self.setUp()
						tt().bake_cage_extrusion = 1
						if with_high:
							objects = [
								self.strip("thing_low", [0] * len(self.RELIEF), uv=uv),
								self.strip("thing_high", margin=0.5, smooth=True)]
						else:
							objects = [self.strip("thing", uv=uv)]
						self.add(objects[0], domain=domain)
						values = self.curvature(*objects, name="target")
						self.assertRelief(values, objects[0])
						self.assertTrue(all(abs(color[3] - 0.4) < 1e-6 for color in self.colors(objects[0])))

	def test_curvature_values(self):
		"""Mean change of the normal along the edges of a vertex, worked out for the ridge and the vertices next to it"""
		height = self.RELIEF[3]
		length = math.hypot(1, height)
		slope = math.atan(height)   # Angle of the faces next to the ridge
		between = math.sin(slope / 2)   # Normal at the foot of the ridge, which is halfway between flat and the slope
		up = (between + (1 - math.cos(slope / 2)) * height) / length   # From the ridge to the foot, along the edge
		# The third edge goes along the ridge, where the normal doesn't change
		expected = {3: (up + up) / 3, 2: (-between + up) / 3, 1: -between / 3, 7: -(up + up) / 3, 5: 0, 0: 0}
		ub = sub('utilities.utilities_bake')
		prefs().bake_32bit_float = '32'
		try:
			obj = self.strip("thing")
			values = self.curvature(obj)
		finally:
			prefs().bake_32bit_float = '8'
		for loop, value in zip(obj.data.loops, values):
			x = round(obj.data.vertices[loop.vertex_index].co.x)
			if x in expected:
				level = ub.increase_contrast(0.5 + expected[x] / 2)
				self.assertClose(value, float(ub.apply_curvature_curve(level)), 0.002, x)

	def test_curvature_of_transformed_objects(self):
		"""It is the same as after applying the transformation of the object."""
		from mathutils import Euler, Matrix
		turn = Matrix.LocRotScale((3, -2, 5), Euler((0.4, 1.1, -0.7)), None)
		parent = Matrix.LocRotScale(None, Euler((0, 0.6, 0)), (1, 1, 2))
		for name, matrix in (
				('turned', turn), ('small', turn @ Matrix.Scale(0.01, 4)), ('mirrored', turn @ Matrix.Diagonal((-1, 1, 1, 1))),
				('stretched', turn @ Matrix.Diagonal((0.5, 1, 2, 1))), ('sheared', parent @ turn)):
			with self.subTest(name=name):
				results = []
				for is_applied in (False, True):
					self.setUp()
					prefs().bake_32bit_float = '32'
					obj = self.strip("thing")
					if is_applied:
						obj.data.transform(matrix)
						if matrix.is_negative:
							obj.data.flip_normals()
					else:
						# Two objects, because one can't be sheared
						empty = bpy.data.objects.new("parent", None)
						bpy.context.scene.collection.objects.link(empty)
						obj.parent = empty
						if name == 'sheared':
							empty.matrix_world, obj.matrix_basis = parent, turn
						else:
							empty.matrix_world = matrix
						bpy.context.view_layer.update()
						self.assertLess(max(abs(a - b) for x, y in zip(obj.matrix_world, matrix) for a, b in zip(x, y)), 1e-5)
					try:
						self.curvature(obj)
					finally:
						prefs().bake_32bit_float = '8'
					by_vertex = {loop.vertex_index: color[0] for loop, color in zip(obj.data.loops, self.colors(obj, "Color"))}
					results.append([by_vertex[i] for i in sorted(by_vertex)])
				self.assertClose(results[0], results[1], 0.005)
				self.assertGreater(max(results[0]) - min(results[0]), 0.5)
				if name in {'turned', 'small', 'mirrored'}:
					self.assertGreater(results[0][3], 0.75)
					self.assertLess(results[0][7], 0.2)

	def test_curvature_of_split_vertices(self):
		"""Imported meshes can have separate vertices for each face."""
		results = []
		for is_split in (False, True):
			self.setUp()
			obj = self.strip("thing", is_split=is_split)
			self.assertEqual(len(obj.data.vertices), 40 if is_split else 22)
			results.append(self.curvature(obj))
			self.assertRelief(results[-1], obj)
		self.assertClose(*results, 0.005)

	def test_curvature_with_modifiers(self):
		"""Blender bakes the normals of the deformed mesh."""
		expected = self.curvature(self.strip("thing"))
		for kind in ('shape key', 'SUBSURF', 'MIRROR', 'MASK'):
			with self.subTest(kind=kind):
				self.setUp()
				obj = self.strip("thing")
				if kind == 'shape key':
					obj.shape_key_add(name="Basis")
					key = obj.shape_key_add(name="Turned")
					for point in key.data:
						x, y, z = point.co
						point.co = z, y, -x
					key.value = 1
				else:
					modifier = obj.modifiers.new("m", kind)
				if kind == 'MASK':
					# Without the vertices at x = 0, the other ones have different numbers
					obj.vertex_groups.new(name="g").add([0, len(self.RELIEF)], 1, 'ADD')
					modifier.vertex_group, modifier.invert_vertex_group = "g", True
				values = self.curvature(obj)
				if kind == 'shape key':
					self.assertClose(values, expected, 0.005)
				elif kind == 'MASK':
					# Before 5.3, Blender also stores values for the removed face, which change its neighbors
					self.assertClose(values[12:], expected[12:], 0.005)
				else:
					self.assertEqual(len(values), len(expected))
					self.assertGreater(max(values), 0.6)
					self.assertLess(min(values), 0.3)

	def test_curvature_where_nothing_is_found(self):
		"""It is flat there, also with a custom background, like in an image."""
		for custom in (False, True):
			with self.subTest(custom=custom):
				self.setUp()
				tt().bake_cage_extrusion = 1
				low = self.strip("thing_low", [0] * len(self.RELIEF))
				prefs().bool_bake_back_color = 'CUSTOM' if custom else 'DEFAULT'
				tt().bake_back_color = 0.9, 0.9, 0.9, 1
				try:
					values = self.curvature(low, self.strip("thing_high", self.RELIEF[:6], margin=0.5, smooth=True))
				finally:
					prefs().bool_bake_back_color = 'DEFAULT'
				for loop, value in zip(low.data.loops, values):
					x = round(low.data.vertices[loop.vertex_index].co.x)
					if x == 3:
						self.assertGreater(value, 0.75)
					elif x > 5:
						self.assertClose(value, self.FLAT, 0.005)

	def test_curvature_strength(self):
		"""High values don't leave the range, not even where the contrast makes them grow."""
		obj = self.strip("thing", [height / 5 for height in self.RELIEF])
		previous = None
		for strength in (1, 4, 64):
			with self.subTest(strength=strength):
				tt().bake_curvature_size = strength
				values = self.curvature(obj)
				self.assertTrue(all(0 <= value <= 1 for value in values))
				by_x = {round(obj.data.vertices[loop.vertex_index].co.x): value for loop, value in zip(obj.data.loops, values)}
				self.assertClose([by_x[0], by_x[5], by_x[10]], [self.FLAT] * 3, 0.01)
				if previous:
					self.assertGreater(by_x[3], previous[3])
					self.assertLess(by_x[7], previous[7])
				previous = by_x
		self.assertGreater(previous[3], 0.99)
		self.assertLess(previous[7], 0.01)

	def test_curvature_ignores_swizzle(self):
		for swizzle in ('Y+', 'Y-'):
			with self.subTest(swizzle=swizzle):
				self.setUp()
				obj = self.strip("thing")
				prefs().swizzle_y_coordinate = swizzle
				try:
					self.assertRelief(self.curvature(obj), obj)
				finally:
					prefs().swizzle_y_coordinate = 'Y+'

	def test_curvature_in_a_channel(self):
		obj = self.strip("thing")
		self.add(obj)
		self.assertRelief(self.curvature(obj, channel='G', name="target"), obj)
		for color in self.colors(obj):
			self.assertClose((color[0], color[2], color[3]), (0.1, 0.3, 0.4), 1e-6)

		self.add(obj, "packed")
		obj.data.materials.append(new_material("m", Metallic=0.75))
		self.bake_all({'R': 'metallic', 'A': 'curvature'}, obj)
		colors = self.colors(obj, "packed")
		self.assertRelief([color[3] for color in colors], obj)
		self.assertColors([color[:3] for color in colors], (0.75, 0.2, 0.3))

	def test_curvature_with_floaters(self):
		"""They replace the values of the first bake where they are, like in the other modes."""
		tt().bake_cage_extrusion = 1
		low = self.strip("thing_low", [0] * len(self.RELIEF))
		high = self.strip("thing_high", [0] * len(self.RELIEF), margin=0.5, smooth=True)
		floater = self.strip("thing_float", self.RELIEF[:6], z=0.1, margin=0.5, smooth=True)
		values = self.curvature(low, high, floater)
		for loop, value in zip(low.data.loops, values):
			x = round(low.data.vertices[loop.vertex_index].co.x)
			if x == 3:
				self.assertGreater(value, 0.75)
			elif x > 6:
				self.assertClose(value, self.FLAT, 0.005)

	def test_curvature_of_loose_geometry(self):
		"""Vertices without faces have no normal, and are flat."""
		for domain in ('CORNER', 'POINT'):
			with self.subTest(domain=domain):
				self.setUp()
				obj = self.strip("thing")
				mesh = obj.data
				count = len(mesh.vertices)
				mesh.vertices.add(3)
				for i in range(3):
					mesh.vertices[count + i].co = 5, 0, 5 + i
				mesh.edges.add(2)
				mesh.edges[-1].vertices = count, count + 1
				mesh.edges[-2].vertices = 5, count
				mesh.update()
				self.add(obj, domain=domain)
				self.assertRelief(self.curvature(obj, name="target"), obj)
				if domain == 'POINT':
					self.assertColors(self.colors(obj)[count:], (*[self.FLAT] * 3, 0.4))

	def test_several_objects(self):
		"""Each object has its own colors, also when all the sets share one image."""
		for force in ('None', 'Single', 'Multi'):
			with self.subTest(force=force):
				self.setUp()
				tt().bake_force = force
				objects = [self.grid(name, material=new_material(name, Metallic=value)) for name, value in (("one", 0.25), ("two", 0.75))]
				copy = bpy.data.objects.new("three", objects[0].data)
				bpy.context.collection.objects.link(copy)
				self.bake('metallic', *objects, copy)
				self.assertColors(self.colors(objects[0], "Color"), (*[0.25] * 3, 1))
				self.assertColors(self.colors(objects[1], "Color"), (*[0.75] * 3, 1))
				self.assertEqual([a.name for a in objects[0].data.color_attributes], ["Color"])

	def test_without_uvs(self):
		"""Vertex colors don't need a UV map, but Blender 5.0 crashes without one."""
		tt().bake_cage_extrusion = 0.2
		low = self.grid("thing_low", uv=False)
		high = self.grid("thing_high", z=0.1, material=new_material("m", Metallic=0.75), uv=False)
		self.assertFalse(low.data.uv_layers)
		if bpy.app.version < (5, 1):
			with self.assertRaisesRegex(RuntimeError, "No UV map"):
				self.bake('metallic', low, high)
			return
		self.bake('metallic', low, high)
		self.assertColors(self.colors(low, "Color"), (*[0.75] * 3, 1))
		bpy.context.scene.render.bake.target = 'IMAGE_TEXTURES'
		with self.assertRaisesRegex(RuntimeError, "No UV map"):
			self.bake('metallic', low, high)

	def test_failure(self):
		op_bake = sub('operators.op_bake')
		original = op_bake.cycles_bake

		def fail(*args):
			original(*args)
			raise RuntimeError("Error: fake")
		for with_attribute in (True, False):
			with self.subTest(with_attribute=with_attribute):
				self.setUp()
				obj = self.grid("thing", material=new_material("m"))
				if with_attribute:
					self.add(obj)
				attributes = obj.data.color_attributes
				before = [a.name for a in attributes], attributes.active_color_name, attributes.default_color_name
				op_bake.cycles_bake = fail
				try:
					for mode in ('metallic', 'id_element'):
						with self.assertRaisesRegex(RuntimeError, "Baking failed"):
							self.bake(mode, obj)
				finally:
					op_bake.cycles_bake = original
				self.assertEqual(([a.name for a in attributes], attributes.active_color_name, attributes.default_color_name), before)
				if with_attribute:
					self.assertColors(self.colors(obj), (0.1, 0.2, 0.3, 0.4))

	def test_undo(self):
		obj = self.grid("thing", material=new_material("m", Metallic=0.75))
		self.add(obj)
		self.addCleanup(bpy.ops.ed.undo_push, message="End of the test")
		with view_3d():
			bpy.ops.ed.undo_push(message="Before")
			self.bake('metallic', obj, channel='R')
			self.assertColors(self.colors(obj), (0.75, 0.2, 0.3, 0.4))
			bpy.ops.ed.undo()
			obj = bpy.data.objects["thing"]
			self.assertColors(self.colors(obj), (0.1, 0.2, 0.3, 0.4))
			bpy.ops.ed.redo()
			self.assertColors(self.colors(bpy.data.objects["thing"]), (0.75, 0.2, 0.3, 0.4))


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
		self.bake('thickness', obj)  # Blender adds a library the first time that a material is loaded from a file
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

	def match_names(self, *objects):
		"""Returns the kind of the message, and the text"""
		reports = []
		activate(*objects, mode='OBJECT')
		operator = types.SimpleNamespace(report=lambda kind, text: reports.append((kind, text)))
		sub('operators.op_bake_organize_names').op.execute(operator, bpy.context)
		(kind, text), = reports
		return *kind, text

	def test_organize_message(self):
		low, near, nearer, far = full_plane("part low"), full_plane("near high"), full_plane("nearer high"), full_plane("far high")
		for obj, x in ((near, 0.1), (nearer, 0.05), (far, 10)):
			obj.location.x = x
		self.assertEqual(self.match_names(low, near, nearer, far),
			('WARNING', "Matched 1 of 3 high poly objects. Not matched: far high, near high"))
		self.assertEqual([obj.name for obj in (low, near, nearer, far)], ["part low", "near high", "part high", "far high"])
		self.assertEqual(set(bpy.context.selected_objects), {low, nearer})
		self.assertEqual(self.match_names(low, nearer), ('INFO', "Matched 1 of 1 high poly objects"))
		self.assertEqual(self.match_names(low, far), ('WARNING', "Matched 0 of 1 high poly objects. Not matched: far high"))

	def test_organize_linked(self):
		"""Blender can't rename the objects of another file."""
		import tempfile
		with tempfile.TemporaryDirectory() as folder:
			path = os.path.join(folder, "scan.blend")
			high = full_plane("scan high")
			bpy.data.libraries.write(path, {high})
			bpy.data.objects.remove(high)
			with bpy.data.libraries.load(path, link=True) as (_, linked):
				linked.objects = ["scan high"]
			high, = linked.objects
			self.addCleanup(bpy.data.libraries.remove, high.library)
			bpy.context.scene.collection.objects.link(high)
			low, other_low, other = full_plane("part low"), full_plane("other low"), full_plane("detail high")
			other_low.location.x = other.location.x = 5
			self.assertEqual(self.match_names(low, high, other_low, other),
				('WARNING', "Matched 1 of 2 high poly objects. Linked objects can't be renamed: scan high"))
			self.assertEqual((high.name, other.name), ("scan high", "other high"))
			self.assertEqual(set(bpy.context.selected_objects), {other_low, other})

	def test_select_set_and_type(self):
		ub = sub('utilities.utilities_bake')
		a, b = full_plane("a_low"), full_plane("b_low")
		activate(a, b, mode='OBJECT')
		sub('settings').sets = ub.get_bake_sets()
		self.run_op('uv.op_select_bake_set', select_set="b")
		self.assertEqual([o.name for o in bpy.context.selected_objects], ["b_low"])
		self.run_op('uv.op_select_bake_type', select_type='low')
		self.assertEqual(len(bpy.context.selected_objects), 2)
