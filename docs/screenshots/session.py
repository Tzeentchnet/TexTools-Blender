"""Plays a scene in a Blender window and captures it. This part runs inside Blender, started by make.py:

	blender ... --python session.py -- <scene> <folder for the captures> [<width> <height> of the window]

A scene is a file in scenes/ with a generator called steps(). Blender only redraws between its yields, so
yield after each change that a capture has to show. Yield a number to wait for that many seconds.
"""
import bmesh
import bpy
import importlib
import importlib.util
import json
import math
import os
import sys
import traceback
from mathutils import Euler

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PACKAGE = "textools"
INSTALLED_PACKAGE = "bl_ext.user_default.textools"

UI_SCALE = 1.5  # compose.py crops and numbers the panels at this scale
STEP = 0.12     # Default seconds between two steps
LIMIT = 75      # Seconds until a scene that hangs is stopped

captures = {}   # Name of the capture: part of the window to keep, as left, top, right, bottom
raw_folder = ""


def say(*args):
	print("SHOT", *args, flush=True)


# ------------------------------------------------------------------ add-on

def load_addon(open_panels=()):
	"""Register the add-on from this repository, with only these panels open: Units, Layout, Bake, Colors, MeshTexture"""
	spec = importlib.util.spec_from_file_location(
		PACKAGE, os.path.join(REPO, "__init__.py"), submodule_search_locations=[REPO])
	module = importlib.util.module_from_spec(spec)
	sys.modules[PACKAGE] = module
	spec.loader.exec_module(module)
	for cls in module.classes:
		if cls.__name__.startswith('UI_PT_Panel_'):
			cls.bl_options = set() if cls.__name__.removeprefix('UI_PT_Panel_') in open_panels else {'DEFAULT_CLOSED'}
	bpy.context.preferences.addons.new().module = PACKAGE
	module.register()


def sub(name):
	"""Import a submodule of the add-on, e.g. sub('utilities.utilities_bake')"""
	return importlib.import_module(f"{PACKAGE}.{name}")


def tt():
	return bpy.context.scene.texToolsSettings


def tool():
	return bpy.context.scene.tool_settings


# ------------------------------------------------------------------ window

def window():
	return bpy.context.window_manager.windows[0]


def area(ui_type):
	return next(a for a in window().screen.areas if a.ui_type == ui_type)


def region(of_area, region_type='WINDOW'):
	return next(r for r in of_area.regions if r.type == region_type)


def context(ui_type):
	a = area(ui_type)
	return bpy.context.temp_override(window=window(), area=a, region=region(a))


def uv_op(name, *args, **kwargs):
	"""Run an operator in the UV Editor, e.g. uv_op('uv.textools_relax', iterations=3)"""
	module, function = name.split('.')
	with context('UV'):
		return getattr(getattr(bpy.ops, module), function)(*args, **kwargs)


def set_ui_scale(scale):
	"""Use the same interface size on every screen, whatever its DPI"""
	preferences = bpy.context.preferences
	preferences.view.ui_scale = scale * preferences.view.ui_scale / preferences.system.ui_scale


def setup_preferences():
	preferences = bpy.context.preferences
	preferences.use_preferences_save = False
	preferences.view.show_splash = False
	preferences.view.smooth_view = 0
	preferences.view.show_statusbar_stats = False


def open_workspace(close=('PROPERTIES', 'OUTLINER'), clean=True, sidebar=False):
	"""Show the UV Editing workspace. clean hides toolbars and overlays, sidebar shows the TexTools tab."""
	window().workspace = bpy.data.workspaces['UV Editing']
	yield 0.4
	for ui_type in close:
		with context(ui_type):
			bpy.ops.screen.area_close()
	yield 0.3
	if clean:
		hide_clutter()
	area('UV').spaces[0].show_region_ui = sidebar
	yield 0.3
	if sidebar:
		region(area('UV'), 'UI').active_panel_category = 'TexTools'
		yield 0.3


def hide_clutter():
	for ui_type in ('UV', 'VIEW_3D'):
		space = area(ui_type).spaces[0]
		space.show_region_toolbar = False
		space.show_region_ui = False
		space.show_gizmo = False
		if hasattr(space, 'show_region_tool_header'):
			space.show_region_tool_header = False
	view = area('VIEW_3D').spaces[0]
	view.shading.show_cavity = True
	for name in ('text', 'cursor', 'floor', 'axis_x', 'axis_y', 'object_origins', 'relationship_lines', 'stats'):
		setattr(view.overlay, 'show_' + name, False)


def wait_for_materials():
	"""Wait until Blender has compiled the materials. Before that, the Material Preview doesn't show the objects."""
	quiet = 0
	while quiet < 4:
		yield 0.25
		quiet = 0 if bpy.app.is_job_running('SHADER_COMPILATION') else quiet + 1


def widen_uv_editor(pixels):
	"""Drag the border between the UV Editor and the 3D View"""
	left, right = area('UV'), area('VIEW_3D')
	x = (left.x + left.width + right.x) // 2
	y = left.y + left.height // 2
	with bpy.context.temp_override(window=window(), screen=window().screen):
		bpy.ops.screen.area_move(x=x, y=y, delta=pixels)


# ------------------------------------------------------------------ mouse and keyboard
# Positions count from the bottom left of the window

def move_mouse(x, y, win=None):
	(win or window()).event_simulate('MOUSEMOVE', 'NOTHING', x=x, y=y)


def press(key, x, y, win=None):
	(win or window()).event_simulate(key, 'PRESS', x=x, y=y)
	(win or window()).event_simulate(key, 'RELEASE', x=x, y=y)


def click(x, y, win=None):
	move_mouse(x, y, win)
	press('LEFTMOUSE', x, y, win)


# ------------------------------------------------------------------ captures

def shot(name, what=None, win=None):
	"""Capture a window. what is the part to keep: nothing for all of it, a rectangle, or an editor and one of its regions"""
	win = win or window()
	with bpy.context.temp_override(window=win):
		bpy.ops.screen.screenshot(filepath=os.path.join(raw_folder, name + ".png"))
	if what is None:
		x, y, width, height = 0, 0, win.width, win.height
	elif isinstance(what[0], str):
		r = region(area(what[0]), what[1])
		x, y, width, height = r.x, r.y, r.width, r.height
	else:
		x, y, width, height = what
	captures[name] = [x, win.height - y - height, x + width, win.height - y]


def shot_view(name):
	shot(name, ('VIEW_3D', 'WINDOW'))


def shot_sidebar(name):
	shot(name, ('UV', 'UI'))


# ------------------------------------------------------------------ views

def look(azimuth, elevation):
	return Euler((math.radians(90 - elevation), 0, math.radians(azimuth))).to_quaternion()


def view_3d(distance, location, azimuth, elevation):
	view = area('VIEW_3D').spaces[0].region_3d
	view.view_perspective = 'PERSP'
	view.view_distance = distance
	view.view_location = location
	view.view_rotation = look(azimuth, elevation)


def view_uv(u, v, unit):
	"""Center the UV Editor on a UV position, with a UV unit of that many pixels"""
	editor = area('UV')
	r = region(editor)
	image = editor.spaces[0].image
	size = image.size[0] if image and image.size[0] else 256
	with context('UV'):
		bpy.ops.image.view_zoom_ratio(ratio=unit / size)
		x, y = r.view2d.view_to_region(u, v, clip=False)
		bpy.ops.image.view_pan(offset=((x - r.width / 2) * size / unit, (y - r.height / 2) * size / unit))


def view_uv_beside_sidebar(margin):
	"""Fit the UV square into the part of the UV Editor that the sidebar leaves free"""
	editor = area('UV')
	free = region(editor, 'UI').x - editor.x
	unit = free - margin
	for _ in range(2):  # The first zoom can still be limited by the previous view
		view_uv(0.5 + (editor.width - free) / 2 / unit, 0.5, unit)
		yield 0.3


def uv_rectangle(left, bottom, right, top):
	"""The part of the window that shows these UVs"""
	r = region(area('UV'))
	x0, y0 = r.view2d.view_to_region(left, bottom, clip=False)
	x1, y1 = r.view2d.view_to_region(right, top, clip=False)
	return r.x + x0, r.y + y0, x1 - x0, y1 - y0


# ------------------------------------------------------------------ objects and selection

def clear_scene():
	if bpy.context.object and bpy.context.object.mode != 'OBJECT':
		bpy.ops.object.mode_set(mode='OBJECT')
	for collection in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images):
		for block in list(collection):
			collection.remove(block)


def select(*objects, mode='OBJECT'):
	"""Select these objects. The first one becomes active."""
	if bpy.context.object and bpy.context.object.mode != 'OBJECT':
		bpy.ops.object.mode_set(mode='OBJECT')
	for obj in bpy.context.view_layer.objects:
		obj.select_set(obj in objects)
	bpy.context.view_layer.objects.active = objects[0]
	if mode != 'OBJECT':
		bpy.ops.object.mode_set(mode=mode)


def edit_bmesh():
	bm = bmesh.from_edit_mesh(bpy.context.object.data)
	for elements in (bm.verts, bm.edges, bm.faces):
		elements.ensure_lookup_table()
	return bm


def update_mesh():
	bmesh.update_edit_mesh(bpy.context.object.data)


def select_uvs(faces=(), edges=()):
	"""Select only these UVs, with UV Sync Selection off. An edge is given by one of its loops."""
	uv_op('uv.select_all', action='DESELECT')
	for face in faces:
		face.uv_select_set(True)
	for loop in edges:
		loop.uv_select_edge_set(True)
	update_mesh()


# ------------------------------------------------------------------ playing a scene

def finish(name, code):
	with open(os.path.join(raw_folder, name + ".json"), 'w') as file:
		json.dump(captures, file)
	say("finished" if code == 0 else "failed")
	sys.stderr.flush()
	os._exit(code)


def play(name, steps, size):
	def tick():
		try:
			if size and size != [window().width, window().height]:
				raise RuntimeError(f"The window is {window().width} x {window().height} instead of {size[0]} x {size[1]}, is the screen too small?")
			return next(steps) or STEP
		except StopIteration:
			finish(name, 0)
		except BaseException:
			traceback.print_exc()
			finish(name, 1)

	if bpy.app.background:
		while True:
			tick()

	def stop():
		say("no result after", LIMIT, "seconds")
		finish(name, 1)

	bpy.app.timers.register(tick, first_interval=1.2)
	bpy.app.timers.register(stop, first_interval=LIMIT)


def main():
	global raw_folder
	name, raw_folder, *size = sys.argv[sys.argv.index("--") + 1:]
	try:
		scene = importlib.import_module("scenes." + name)
		if getattr(scene, 'INSTALLED', False):
			bpy.ops.preferences.addon_enable(module=INSTALLED_PACKAGE)
		else:
			load_addon(getattr(scene, 'PANELS', ()))
		setup_preferences()
		if not bpy.app.background:
			set_ui_scale(UI_SCALE)
	except BaseException:
		traceback.print_exc()
		finish(name, 1)
	play(name, scene.steps(), [int(value) for value in size])


if __name__ == "__main__":
	sys.dont_write_bytecode = True
	sys.path.insert(0, HERE)
	sys.modules["session"] = sys.modules[__name__]  # The scenes import this module by its name
	main()
