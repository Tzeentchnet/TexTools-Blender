"""Baking a crate and a barrel: the setup, the result, Explode, and Preview Texture"""
import bpy

import props
from session import (
	area, clear_scene, open_workspace, say, select, shot, shot_sidebar, shot_view, tt, uv_op, view_3d,
	view_uv_beside_sidebar, widen_uv_editor)

PANELS = ('Bake',)


def steps():
	yield from open_workspace(close=('PROPERTIES',), sidebar=True)
	widen_uv_editor(300)
	yield 0.4

	clear_scene()
	scene = bpy.context.scene
	scene.cycles.device = 'CPU'
	place = (1.35, 0, 0.1)
	low, high = props.crate_low(), props.crate_high()
	barrel_low, barrel_high = props.barrel_low(location=place), props.barrel_high(location=place)
	objects = (low, high, barrel_low, barrel_high)
	editor = area('UV').spaces[0]

	# Setup and result
	tt().size = (1024, 1024)
	tt().padding = 8
	tt().bake_sampling = '1'
	tt().bake_samples = 16
	tt().bake_ray_distance = 0.1
	scene.TT_bake_mode = 'normal_tangent.bip'
	select(*objects)
	view_3d(4.6, (0.6, 0, 0), 25, 24)
	yield 0.8
	say('extrusion', uv_op('uv.textools_bake_cage_extrusion'), tt().bake_cage_extrusion)
	yield 0.3
	yield from view_uv_beside_sidebar(80)
	shot('bake_setup')
	yield
	say('bake', uv_op('uv.textools_bake'))
	yield 1
	editor.image = bpy.data.images['crate_normal_tangent']
	yield 0.3
	yield from view_uv_beside_sidebar(80)
	shot('bake_result')
	shot_sidebar('panel_bake')
	yield
	for mode in ('ao', 'curvature'):
		scene.TT_bake_mode = mode + '.bip'
		select(*objects)
		yield 0.3
		say(mode, uv_op('uv.textools_bake'))
		yield 0.4

	# Explode
	select(*objects)
	yield 0.2
	shot_view('explode_before')
	yield
	say('explode', uv_op('uv.textools_bake_explode'))
	scene.frame_set(scene.frame_end)
	view_3d(5.2, (0.9, 0, 0), 25, 24)
	yield 0.5
	shot_view('explode_after')
	yield

	# Preview Texture on the crate
	scene.frame_set(0)
	for obj in objects:
		obj.animation_data_clear()
		obj.hide_set(obj != low)
	select(low)
	view_3d(3.0, (0, 0, 0), 25, 24)
	yield 0.5
	shot_view('preview_none')
	yield
	for mode in ('normal_tangent', 'ao', 'curvature'):
		editor.image = bpy.data.images['crate_' + mode]
		yield 0.2
		say('preview', mode, uv_op('uv.textools_texture_preview'))
		yield 1.5
		shot_view('preview_' + mode)
		yield
