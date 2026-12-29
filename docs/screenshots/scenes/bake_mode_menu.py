"""The menu with the pictures of the bake modes, opened with a click"""
import bpy

import props
from session import area, clear_scene, click, open_workspace, region, select, shot, view_3d

PANELS = ('Bake',)


def steps():
	yield from open_workspace(sidebar=True)
	clear_scene()
	select(props.crate_low(), props.crate_high())
	bpy.context.scene.TT_bake_mode = 'normal_tangent.bip'
	view_3d(3.6, (0, 0, 0), 25, 24)
	yield 1
	r = region(area('UV'), 'UI')
	click(r.x + r.width // 2 - 20, r.y + r.height - 385)
	yield 1.2
	shot('bake_mode_menu')
	yield
