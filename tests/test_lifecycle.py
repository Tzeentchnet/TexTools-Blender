import ast
import functools
import re
import tomllib
import types
import warnings

from harness import *

# Number of each bake mode in saved files
NUMBERS = {
	'alpha': 0, 'anisotropic': 1, 'anisotropic_rotation': 2, 'ao': 3, 'base_color': 4, 'bevel_mask': 5,
	'cavity': 6, 'clearcoat': 7, 'clearcoat_roughness': 8, 'combined': 9, 'curvature': 10, 'diffuse': 11,
	'dust': 13, 'emission': 14, 'emission_strength': 15, 'environment': 16, 'glossiness': 17, 'id_element': 18,
	'id_material': 19, 'metallic': 20, 'normal_object': 21, 'normal_object_bevel': 22, 'normal_tangent': 23,
	'normal_tangent_bevel': 24, 'paint_base': 25, 'position': 26, 'roughness': 27, 'selection': 28,
	'shadow': 29, 'sheen': 30, 'sheen_tint': 31, 'specular': 32, 'specular_tint': 33, 'sss_color': 34,
	'sss_strength': 35, 'thickness': 36, 'transmission': 37, 'transmission_roughness': 38, 'uv': 39,
	'wireframe': 40, 'clearcoat_tint': 41, 'color_attribute': 42,
}


def read_sources():
	"""The code of the add-on, without comment lines"""
	root = os.path.dirname(load_addon().__file__)
	sources = []
	for folder in ('', 'operators', 'ui', 'utilities'):
		for name in os.listdir(os.path.join(root, folder)):
			if name.endswith('.py'):
				with open(os.path.join(root, folder, name), encoding='utf-8') as file:
					sources.append(re.sub(r"(?m)^\s*#.*$", "", file.read()))
	return sources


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
			handlers = [getattr(bpy.app.handlers, name) for name in ('depsgraph_update_post', 'load_pre', 'undo_post', 'redo_post')]
			return [len(menu.draw._draw_funcs) for menu in menus], [len(functions) for functions in handlers]
		before = entries()
		self.assertTrue(sub('utilities.utilities_cage').handler)
		icons = sub('utilities.utilities_ui')
		for _ in range(2):
			with warnings.catch_warnings():
				warnings.simplefilter('error', ResourceWarning)
				module.unregister()
			self.assertIsNone(sub('utilities.utilities_cage').handler)
			self.assertEqual(entries(), tuple([number - 1 for number in numbers] for numbers in before))
			self.assertFalse(hasattr(bpy.types.Scene, 'texToolsSettings'))
			self.assertFalse(hasattr(bpy.types.Scene, 'TT_bake_mode'))
			module.register()
			self.assertEqual(entries(), before)
			self.assertIn('op_bake', icons.preview_icons)
		self.assertTrue(bpy.context.scene.TT_bake_mode)

	def test_help_buttons(self):
		"""They open the section of the manual about their panel."""
		with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'manual.md'), encoding='utf-8') as file:
			titles = re.findall(r'^## (.+)$', file.read(), re.MULTILINE)
		buttons, labels = [], []

		class Layout:
			def row(self, **_):
				return self

			def operator(self, _, **__):
				buttons.append(types.SimpleNamespace())
				return buttons[-1]

			def label(self, text):
				labels.append(text)
		panels = [
			sub('ui.panel_uv_layout').UI_PT_Panel_Layout, sub('ui.panel_baking').UI_PT_Panel_Bake,
			sub('ui.panel_color_id').UI_PT_Panel_Colors, sub('ui.panel_mesh_uv_tools').UI_PT_Panel_MeshTexture]
		try:
			for visible in (True, False):
				prefs().bool_help = visible
				buttons.clear()
				labels.clear()
				for panel in panels:
					panel.draw_header(types.SimpleNamespace(layout=Layout()), bpy.context)
				self.assertEqual(labels, ["UV Layout", "Baking", "Color ID", "Mesh UV Tools"])
				self.assertLessEqual(set(labels), set(titles))
				self.assertEqual([button.url for button in buttons], [
					"https://github.com/Tzeentchnet/TexTools-Blender/blob/master/docs/manual.md#" + label.lower().replace(' ', '-')
					for label in labels if visible])
		finally:
			prefs().bool_help = True

	def test_links(self):
		"""The manifest leads to the same pages as the preferences."""
		with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'blender_manifest.toml'), 'rb') as file:
			manifest = tomllib.load(file)
		common = sub('ui.common')
		self.assertEqual((manifest['website'], manifest['support']), (common.repository_url, common.issues_url))

	def test_names(self):
		"""A tool has the name of its button, with more words if the panel or the menu explains the button. The manual lists both."""
		calls = [
			node for source in read_sources() for node in ast.walk(ast.parse(source))
			if isinstance(node, ast.Call) and getattr(node.func, 'attr', '') == 'operator']
		buttons = 0
		for call in calls:
			tool = re.fullmatch(r'(op_\w+)\.op\.bl_idname', ast.unparse(call.args[0]))
			text = next((keyword.value for keyword in call.keywords if keyword.arg == 'text'), None)
			if tool and isinstance(text, (ast.Constant, ast.JoinedStr)):
				text = ''.join(part.value for part in ast.walk(text) if isinstance(part, ast.Constant))
				words = [word for word in re.findall(r'[A-Za-z]{2,}', text) if word not in ('CW', 'CCW')]
				name = sub('operators.' + tool[1]).op.bl_label
				with self.subTest(button=text, name=name):
					self.assertLessEqual(set(words), set(name.split()))
				buttons += bool(words)
		self.assertGreater(buttons, 60)

		names = {}
		for category in ('uv', 'ui'):
			for name in dir(getattr(bpy.ops, category)):
				if name.startswith(('textools_', 'op_')):
					names[f"{category}.{name}"] = getattr(getattr(bpy.ops, category), name).get_rna_type().name
		self.assertEqual(len(set(names.values())), len(names), "Two tools have the same name")
		with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'manual.md'), encoding='utf-8') as file:
			rows = re.findall(r'^\| (?:[^|]*<br>\*)?([^|]*?)\*? \| `(u[vi]\.\w+)` \|', file.read(), re.MULTILINE)
		self.assertEqual({identifier: name for name, identifier in rows}, names)

	def test_layout_groups(self):
		"""The groups of the UV Layout panel have the tools that the manual lists for them, and a closed group has no buttons."""
		UI_PT_Panel_Layout = sub('ui.panel_uv_layout').UI_PT_Panel_Layout
		with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'manual.md'), encoding='utf-8') as file:
			section = file.read().split('\n## UV Layout\n')[1].split('\n### ')[0]
		listed, group = {}, None
		for name, tools in re.findall(r'^\| (?:\*\*(.+?)\*\* )?\| (.+?) \|', section, re.MULTILINE):
			group = name or group
			listed.setdefault(group, set()).update(tools.split(', '))

		class Layout:
			"""Records the texts in each group"""
			def __init__(self, closed=()):
				self.groups, self.closed, self.identifiers = {}, closed, []

			def panel(self, identifier, **_):
				self.identifiers.append(identifier)
				return types.SimpleNamespace(label=self.open_group), None if len(self.identifiers) in self.closed else self

			def open_group(self, text):
				self.groups[text] = []

			def column(self, **_):
				return self

			row = split = column

			def operator(self, name, text, **_):
				if name != 'uv.textools_align' and text:
					list(self.groups.values())[-1].append(text)
				self.calls = getattr(self, 'calls', []) + [(name, types.SimpleNamespace())]
				return self.calls[-1][1]

			def label(self, text, **_):
				if text:
					list(self.groups.values())[-1].append(text)

			def prop(self, *_, **__):
				pass

			separator = prop

		def draw(**options):
			layout = Layout(**options)
			panel = types.SimpleNamespace(layout=layout, **{
				name: functools.partial(method, None) for name, method in vars(UI_PT_Panel_Layout).items()
				if name.startswith('draw_') and name != 'draw_header'})
			UI_PT_Panel_Layout.draw(panel, bpy.context)
			return layout

		layout = draw()
		self.assertEqual(list(layout.groups), list(listed))
		listed['Align'].remove("Align arrows")
		self.assertEqual({name: set(tools) for name, tools in layout.groups.items()}, listed)
		self.assertEqual(len(set(layout.identifiers)), 6, "Two groups would open and close together")
		directions = [button.direction for name, button in layout.calls if name == 'uv.textools_align']
		self.assertEqual(len(set(directions)), 11)
		moves = {(button.type, button.axis, button.distance) for name, button in layout.calls if name == 'uv.move_on_axis'}
		self.assertEqual(moves, {('UDIM', axis, distance) for axis in 'XY' for distance in (-1, 1)})

		closed = draw(closed=(2, 5)).groups
		self.assertEqual([name for name, tools in closed.items() if not tools], ["Arrange", "Texel Density"])

	def test_icons_exist(self):
		icons = sub('utilities.utilities_ui')
		used = set(re.findall(r"icon_get\([\"'](\w+)[\"']\)", "\n".join(read_sources())))
		self.assertGreater(len(used), 50)
		self.assertEqual(used - set(icons.preview_icons), set())
		for name, preview in icons.preview_icons.items():
			self.assertEqual(tuple(preview.image_size), (32, 32), name)
			self.assertTrue(any(preview.image_pixels), name)

	def test_no_unused_files(self):
		names = set(re.findall(r"[\"']([\w.]+)[\"']", "\n".join(read_sources())))
		icons = sub('utilities.utilities_ui')
		corners = {f'op_extend_canvas_{corner}_active' for corner in ('TL', 'TR', 'BL', 'BR')}
		self.assertEqual(set(icons.preview_icons) - names - corners, set())
		self.assertEqual(set(icons.thumbnail_previews), set(sub('operators.op_bake').modes))
		resources = sub('utilities.paths').RESOURCES_ROOT
		self.assertEqual({name for name in os.listdir(resources) if '.' in name} - names, set())

	def test_material_file(self):
		"""The oldest version that is supported has to be able to read it."""
		with bpy.data.libraries.load(sub('utilities.paths').MATERIALS_FILE) as (content, _):
			pass
		self.assertEqual(content.version[:2], (5, 0))
		used = {mode.material for mode in sub('operators.op_bake').modes.values() if mode.material}
		self.assertEqual({name for name in content.materials if name.startswith('bake_')}, used)

	def test_bake_modes(self):
		modes = sub('operators.op_bake').modes
		thumbnails = sub('utilities.utilities_ui').thumbnail_previews
		items = {i.name: i for i in bpy.types.Scene.bl_rna.properties['TT_bake_mode'].enum_items}
		self.assertEqual(set(items), set(modes))
		for mode, item in items.items():
			self.assertEqual(item.identifier, mode + '.bip')
			self.assertEqual(item.icon, 'NONE')
			self.assertEqual(tuple(thumbnails[mode].image_size), (128, 128), mode)
			self.assertTrue(any(thumbnails[mode].image_pixels), mode)
		# Blender files store these numbers
		self.assertEqual({mode: items[mode].value for mode in NUMBERS}, NUMBERS)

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
