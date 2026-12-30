"""Show Cage with a cage that is too small, with the right one, and with a limit for the rays. Then the options of Pack Channels."""
import bpy

import props
from session import area, clear_scene, open_workspace, say, select, shot_sidebar, shot_view, tt, uv_op, view_3d

PANELS = ('Bake',)


def steps():
	yield from open_workspace(sidebar=True)
	clear_scene()
	low, high = props.crate_low(), props.crate_high()
	select(low, high)
	area('VIEW_3D').spaces[0].overlay.show_outline_selected = False
	view_3d(3.0, (0, 0, 0), 25, 24)
	bpy.context.scene.render.bake.use_cage = True
	bpy.context.scene.TT_bake_mode = 'normal_tangent.bip'
	tt().bake_cage_extrusion = 0.01
	tt().bake_show_cage = True
	yield 1.5  # The warning appears a moment later
	shot_sidebar('panel_cage')
	shot_view('cage_small')
	yield
	say('extrusion', uv_op('uv.textools_bake_cage_extrusion'), tt().bake_cage_extrusion)
	yield 0.8
	shot_view('cage_auto')
	yield

	# The low poly hides what the rays don't get to
	tt().bake_freeze_selection = True
	low.hide_set(True)
	tt().bake_ray_distance = tt().bake_cage_extrusion + 0.01
	yield 0.8
	shot_view('cage_distance')
	yield

	tt().bake_show_cage = False
	tt().bake_freeze_selection = False
	low.hide_set(False)
	high.data.materials.append(bpy.data.materials.new('crate'))  # Roughness needs one
	select(low, high)
	tt().bake_pack = True
	tt().bake_channel = 'ALL'
	yield 0.8
	shot_sidebar('panel_pack')
	yield
