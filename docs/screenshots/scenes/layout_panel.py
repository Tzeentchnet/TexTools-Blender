"""The UV Layout panel with all its buttons available, and the dialogs of Resize and Randomize"""
import bpy

import props
from session import (
	area, clear_scene, move_mouse, open_workspace, press, region, select, shot, shot_sidebar, tool, tt, uv_op,
	view_3d)

PANELS = ('Layout',)


def steps():
	yield from open_workspace(clean=False, sidebar=True)
	clear_scene()
	crate = props.crate_low('crate')
	tt().padding = 8
	view_3d(3.4, (0, 0, 0), 25, 24)
	select(crate, mode='EDIT')
	tool().use_uv_select_sync = False
	tool().uv_select_mode = 'EDGE'
	bpy.ops.mesh.select_mode(type='EDGE')
	bpy.ops.mesh.select_all(action='SELECT')
	yield 0.5
	uv_op('uv.textools_texel_density_get')
	yield 0.3
	shot_sidebar('panel_layout')
	yield

	# Dialogs open below the mouse
	r = region(area('UV'))
	x, y = r.x + 250, r.y + r.height - 300
	move_mouse(x, y)
	yield 0.2
	uv_op('uv.textools_uv_resize', 'INVOKE_DEFAULT')
	yield 0.6
	shot('dialog_resize')
	yield
	press('ESC', x, y)
	yield 0.4
	uv_op('uv.textools_randomize', 'INVOKE_DEFAULT')
	yield 0.6
	shot('dialog_randomize')
	yield
