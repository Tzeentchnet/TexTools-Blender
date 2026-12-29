"""The whole window with the TexTools panel, and the tools in the UV menu"""
import bpy

import props
from session import (
	UI_SCALE, area, clear_scene, context, hide_clutter, move_mouse, open_workspace, region, select, set_ui_scale,
	shot, shot_sidebar, tool, tt, view_3d, view_uv_beside_sidebar, widen_uv_editor)

PANELS = ('Units',)


def steps():
	yield from open_workspace(close=(), clean=False, sidebar=True)
	clear_scene()
	crate = props.crate_low('crate')
	select(crate)
	tt().padding = 8
	yield 0.3
	view_3d(3.4, (0, 0, 0), 25, 24)
	yield 0.3
	widen_uv_editor(260)
	yield 0.3
	area('UV').spaces[0].show_gizmo = False
	select(crate, mode='EDIT')
	bpy.ops.mesh.select_all(action='SELECT')
	tool().use_uv_select_sync = False
	yield 0.3
	yield from view_uv_beside_sidebar(160)
	shot('overview')
	shot_sidebar('panel_units')
	yield

	# The menu is long, so it needs a smaller interface to fit in the window
	hide_clutter()
	set_ui_scale(UI_SCALE * 0.72)
	yield 0.5
	r = region(area('UV'))
	move_mouse(r.x + 300, r.y + r.height - 60)
	yield 0.2
	with context('UV'):
		bpy.ops.wm.call_menu('INVOKE_DEFAULT', name='IMAGE_MT_uvs')
	yield 0.6
	shot('menu_uv')
	yield
