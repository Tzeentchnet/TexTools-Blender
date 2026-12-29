import re
import warnings

from harness import *


class Lifecycle(TestCase):
	def test_operators_registered(self):
		module = load_addon()
		operators = [c for c in module.classes if issubclass(c, bpy.types.Operator)]
		self.assertGreater(len(operators), 55)
		for cls in operators:
			area, name = cls.bl_idname.split('.')
			getattr(getattr(bpy.ops, area), name).get_rna_type()

	def test_disable_and_enable(self):
		module = load_addon()
		menus = (bpy.types.IMAGE_MT_uvs, bpy.types.IMAGE_MT_select, bpy.types.IMAGE_MT_image, bpy.types.VIEW3D_MT_object)

		def entries():
			return [len(menu.draw._draw_funcs) for menu in menus]
		before = entries()
		icons = sub('utilities.utilities_ui')
		for _ in range(2):
			with warnings.catch_warnings():
				warnings.simplefilter('error', ResourceWarning)
				module.unregister()
			self.assertFalse(hasattr(bpy.types.Scene, 'texToolsSettings'))
			self.assertFalse(hasattr(bpy.types.Scene, 'TT_bake_mode'))
			module.register()
			self.assertEqual(entries(), before)
			self.assertIn('op_bake', icons.preview_icons)
		self.assertTrue(bpy.context.scene.TT_bake_mode)

	def test_icons_exist(self):
		icons = sub('utilities.utilities_ui')
		source = open(os.path.join(os.path.dirname(load_addon().__file__), "__init__.py"), encoding="utf8").read()
		source = re.sub(r"(?m)^\s*#.*$", "", source)
		used = set(re.findall(r"icon_get\([\"'](\w+)[\"']\)", source))
		self.assertGreater(len(used), 50)
		self.assertEqual(used - set(icons.preview_icons), set())

	def test_bake_mode_thumbnails(self):
		bake = sub('operators.op_bake')
		items = {i[1] for i in sub('utilities.utilities_ui').generate_bake_mode_previews()}
		self.assertEqual(items - set(bake.modes), set())
		self.assertIn('normal_tangent', items)

	def test_poll_without_area(self):
		"""Polls run without an editor when called from timers and command line scripts."""
		obj = patches()
		activate(obj)
		module = load_addon()
		with bpy.context.temp_override(area=None, region=None):
			for cls in module.classes:
				if issubclass(cls, bpy.types.Operator) and hasattr(cls, 'poll'):
					with self.subTest(cls.bl_idname):
						area, name = cls.bl_idname.split('.')
						getattr(getattr(bpy.ops, area), name).poll()
