"""Shared helpers for the TexTools test-suite. Runs inside Blender's Python."""
import contextlib
import importlib
import importlib.util
import math
import os
import sys
import unittest

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.environ.get("TEXTOOLS_TEST_PACKAGE", "textools_under_test")


def load_addon():
	"""Register the add-on: from this repository, or an installed one if TEXTOOLS_TEST_PACKAGE names it."""
	if PACKAGE in sys.modules:
		return sys.modules[PACKAGE]
	if PACKAGE.startswith("bl_ext."):
		import addon_utils
		addon_utils.enable(PACKAGE, default_set=True)
		return sys.modules[PACKAGE]
	spec = importlib.util.spec_from_file_location(
		PACKAGE, os.path.join(ROOT, "__init__.py"), submodule_search_locations=[ROOT])
	module = importlib.util.module_from_spec(spec)
	sys.modules[PACKAGE] = module
	spec.loader.exec_module(module)
	bpy.context.preferences.addons.new().module = PACKAGE
	module.register()
	return module


def sub(name):
	"""Import a submodule of the add-on, e.g. sub('utilities.utilities_uv')."""
	return importlib.import_module(f"{PACKAGE}.{name}")


def prefs():
	return bpy.context.preferences.addons[PACKAGE].preferences


def tt():
	return bpy.context.scene.texToolsSettings


def tool():
	return bpy.context.scene.tool_settings


def area_context(ui_type):
	window = bpy.context.window_manager.windows[0]
	area = next(a for a in window.screen.areas if a.ui_type == ui_type)
	region = next(r for r in area.regions if r.type == 'WINDOW')
	return {'window': window, 'screen': window.screen, 'area': area, 'region': region}


def setup_screen():
	"""The factory 'Layout' screen has no UV editor: turn the timeline into one."""
	screen = bpy.context.window_manager.windows[0].screen
	if not any(a.ui_type == 'UV' for a in screen.areas):
		area = next(a for a in screen.areas if a.type == 'DOPESHEET_EDITOR')
		area.ui_type = 'UV'


@contextlib.contextmanager
def uv_editor():
	with bpy.context.temp_override(**area_context('UV')):
		yield bpy.context.space_data


@contextlib.contextmanager
def view_3d():
	with bpy.context.temp_override(**area_context('VIEW_3D')):
		yield bpy.context.space_data


def reset():
	active = bpy.context.view_layer.objects.active
	if active and active.mode != 'OBJECT':
		bpy.ops.object.mode_set(mode='OBJECT')
	for collection in (
			bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.images,
			bpy.data.node_groups):
		for block in list(collection):
			if block.name not in {'Render Result', 'Viewer Node'}:
				collection.remove(block, do_unlink=True)
	scene = bpy.context.scene
	for prop in scene.texToolsSettings.bl_rna.properties:
		if not prop.is_readonly and prop.identifier not in {'name', 'uv_channel'}:
			scene.texToolsSettings.property_unset(prop.identifier)
	ts = tool()
	ts.use_uv_select_sync = False
	ts.uv_select_mode = 'VERTEX'
	ts.mesh_select_mode = (False, False, True)
	space = area_context('UV')['area'].spaces.active
	space.pivot_point = 'BOUNDING_BOX_CENTER' if bpy.app.version >= (5, 1) else 'CENTER'
	space.cursor_location = (0.0, 0.0)
	space.image = None
	sub('settings').sets = []


def get_images():
	"""All the images, without the ones that Blender makes at the start"""
	return [image for image in bpy.data.images if image.source != 'VIEWER']


class TestCase(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		load_addon()
		setup_screen()

	def setUp(self):
		reset()

	def assertClose(self, a, b, delta=1e-4, msg=None):
		a = tuple(a) if hasattr(a, '__len__') else (a,)
		b = tuple(b) if hasattr(b, '__len__') else (b,)
		self.assertEqual(len(a), len(b), msg)
		for x, y in zip(a, b):
			if abs(x - y) > delta:
				self.fail(f"{tuple(round(i, 5) for i in a)} != {tuple(round(i, 5) for i in b)} (delta {delta}) {msg or ''}")

	def run_op(self, op_name, /, expect='FINISHED', **kwargs):
		"""Run an operator in the UV editor. Errors reported or raised by it fail the test."""
		module, func = op_name.split('.')
		with uv_editor():
			result = getattr(getattr(bpy.ops, module), func)(**kwargs)
		if expect:
			self.assertEqual(result, {expect}, op_name)
		return result


# ------------------------------------------------------------------ fixtures

def new_mesh_object(name, verts, faces, uvs=None):
	"""uvs: one (u, v) per face corner, in face order."""
	mesh = bpy.data.meshes.new(name)
	mesh.from_pydata(verts, [], faces)
	layer = mesh.uv_layers.new(name="UVMap")
	if uvs is not None:
		for loop, uv in zip(layer.uv, uvs):
			loop.vector = uv
	mesh.update()
	obj = bpy.data.objects.new(name, mesh)
	bpy.context.scene.collection.objects.link(obj)
	return obj


def patches(name="patches", origins=((0, 0), (0.5, 0)), size=0.2, cells=2, angle=0.0, scale=(1.0, 1.0)):
	"""One flat cells x cells quad patch per origin. Each one is its own mesh element and its own UV island.
	Faces of patch i are [i*cells*cells, (i+1)*cells*cells)."""
	verts, faces, uvs = [], [], []
	cos, sin = math.cos(angle), math.sin(angle)
	for i, (ox, oy) in enumerate(origins):
		base = len(verts)
		for y in range(cells + 1):
			for x in range(cells + 1):
				verts.append((x + i * (cells + 1), y, 0))
		for y in range(cells):
			for x in range(cells):
				a = base + y * (cells + 1) + x
				face = (a, a + 1, a + cells + 2, a + cells + 1)
				faces.append(face)
				for (cx, cy) in ((x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)):
					u, v = cx / cells * size * scale[0], cy / cells * size * scale[1]
					uvs.append((ox + u * cos - v * sin, oy + u * sin + v * cos))
	return new_mesh_object(name, verts, faces, uvs)


def activate(*objects, mode='EDIT'):
	active = bpy.context.view_layer.objects.active
	if active and active.mode != 'OBJECT':
		bpy.ops.object.mode_set(mode='OBJECT')
	bpy.ops.object.select_all(action='DESELECT')
	for obj in objects:
		obj.select_set(True)
	bpy.context.view_layer.objects.active = objects[0]
	if mode == 'EDIT':
		bpy.ops.object.mode_set(mode='EDIT')
		bpy.ops.mesh.select_all(action='SELECT')
		with uv_editor():
			if not tool().use_uv_select_sync:
				bpy.ops.uv.select_all(action='DESELECT')


def edit_bmesh(obj):
	bm = bmesh.from_edit_mesh(obj.data)
	bm.faces.ensure_lookup_table()
	bm.edges.ensure_lookup_table()
	bm.verts.ensure_lookup_table()
	return bm


def select_uv_faces(obj, indices, mode='FACE'):
	"""Select faces the way a user would: in the UV editor, or in the mesh when sync is enabled."""
	bm = edit_bmesh(obj)
	if tool().use_uv_select_sync:
		tool().mesh_select_mode = (False, False, True)
		bpy.ops.mesh.select_all(action='DESELECT')
		bm = edit_bmesh(obj)
		for i in indices:
			bm.faces[i].select_set(True)
		bm.select_flush_mode()
	else:
		tool().uv_select_mode = mode
		for i in indices:
			bm.faces[i].uv_select_set(True)
	bmesh.update_edit_mesh(obj.data)


def select_uv_edges(obj, loops, mode='EDGE'):
	"""loops: (face index, corner index) pairs."""
	tool().uv_select_mode = mode
	bm = edit_bmesh(obj)
	for f, c in loops:
		bm.faces[f].loops[c].uv_select_edge_set(True)
	bmesh.update_edit_mesh(obj.data)


def selected_uv_faces(obj):
	bm = edit_bmesh(obj)
	if tool().use_uv_select_sync:
		return {f.index for f in bm.faces if f.select}
	return {f.index for f in bm.faces if f.select and f.uv_select and all(l.uv_select_vert for l in f.loops)}


def uvs(obj, faces=None):
	"""List of corner coordinates per face."""
	if obj.mode == 'EDIT':
		bm = edit_bmesh(obj)
		layer = bm.loops.layers.uv.verify()
		data = [[l[layer].uv.copy() for l in f.loops] for f in bm.faces]
	else:
		layer = obj.data.uv_layers.active.uv
		data = [[layer[i].vector.copy() for i in p.loop_indices] for p in obj.data.polygons]
	return data if faces is None else [data[i] for i in faces]


def bounds(obj, faces=None):
	points = [uv for corners in uvs(obj, faces) for uv in corners]
	xs, ys = [p.x for p in points], [p.y for p in points]
	return min(xs), min(ys), max(xs), max(ys)


def same_uvs(a, b, delta=1e-5):
	return all((p - q).length <= delta for ca, cb in zip(a, b) for p, q in zip(ca, cb))


def principled(material):
	return next(n for n in material.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')


def new_material(name, **inputs):
	"""new_material('m', Metallic=0.3) with '_' standing for a space in socket names."""
	material = bpy.data.materials.new(name)
	if not material.node_tree:
		material.use_nodes = True
	bsdf = principled(material)
	for key, value in inputs.items():
		bsdf.inputs[key.replace('_', ' ')].default_value = value
	return material


__all__ = [n for n in dir() if not n.startswith('_')]
