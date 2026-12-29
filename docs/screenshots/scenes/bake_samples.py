"""The crate baked with several modes and cage settings. Needs no window, so make.py runs it in the background."""
import bpy
import os

import props
import session
from session import clear_scene, say, select, sub, tt

MODES = (
	'normal_tangent', 'normal_object', 'normal_tangent_bevel', 'ao', 'curvature', 'cavity', 'dust', 'bevel_mask',
	'thickness', 'id_element', 'position', 'paint_base')


def steps():
	clear_scene()
	bpy.context.scene.cycles.device = 'CPU'
	low, high = props.crate_low(), props.crate_high()
	tt().size = (512, 512)
	tt().padding = 6
	tt().bake_samples = 24
	tt().bake_thickness_distance = 0.3
	tt().bake_bevel_size = 0.02

	bake(low, high, 'normal_tangent', 'cage_none', cage_extrusion=0, ray_distance=0)
	yield
	for mode in MODES:
		bake(low, high, mode, 'mode_' + mode, cage_extrusion=0.03, ray_distance=0.1)
		yield


def bake(low, high, mode, name, cage_extrusion, ray_distance):
	tt().bake_cage_extrusion = cage_extrusion
	tt().bake_ray_distance = ray_distance
	select(low, high)
	bpy.context.scene.TT_bake_mode = mode + '.bip'
	# The Baking panel finds the sets when it is drawn, which never happens in the background
	sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
	say(name, bpy.ops.uv.textools_bake())
	image = bpy.data.images['crate_' + mode]
	image.filepath_raw = os.path.join(session.raw_folder, name + '.png')
	image.file_format = 'PNG'
	image.save()
