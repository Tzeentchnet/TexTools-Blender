"""Edge Peel, Iron Faces, Mark Seams, Smooth by UV Islands, and texel density: the 3D View and the UVs before and after"""
import bpy
import math
from mathutils import Vector

import props
from session import (
	area, clear_scene, edit_bmesh, open_workspace, region, say, select, shot, tool, tt, update_mesh, uv_op,
	view_3d, view_uv, wait_for_materials)


def steps():
	yield from open_workspace()
	yield from edge_peel()
	yield from iron_faces()
	yield from mark_seams()
	yield from smooth_by_uv_islands()
	yield from texel_density()


def shot_both(name):
	for suffix, ui_type in (('_3d', 'VIEW_3D'), ('_uv', 'UV')):
		r = region(area(ui_type))
		shot(name + suffix, (r.x, r.y + 60, r.width, r.height - 120))


def compare(name, operator):
	yield 0.3
	shot_both(name + '_before')
	yield
	say(name, uv_op(operator))
	yield 0.3
	shot_both(name + '_after')
	yield


def edge_peel():
	clear_scene()
	select(props.pipe(), mode='EDIT')
	tool().use_uv_select_sync = False
	view_3d(3.4, (0, 0, 0.5), 25, 18)
	yield
	view_uv(0.5, 0.5, 560)
	bpy.ops.mesh.select_mode(type='EDGE')
	bpy.ops.mesh.select_all(action='DESELECT')

	def runs_along_pipe(edge):
		return len({round(math.atan2(vert.co.z, vert.co.x), 3) for vert in edge.verts}) == 2

	front = [
		edge for edge in edit_bmesh().edges
		if runs_along_pipe(edge) and all(vert.co.y < -0.23 for vert in edge.verts)]
	front[len(front) // 2].select_set(True)
	update_mesh()
	yield from compare('peel', 'uv.textools_unwrap_edge_peel')


def iron_faces():
	clear_scene()
	select(props.stairs(), mode='EDIT')
	tool().use_uv_select_sync = False
	view_3d(3.3, (0.7, 0, 0.45), -48, 32)
	yield
	view_uv(0.5, 0.5, 560)
	bpy.ops.mesh.select_mode(type='FACE')
	bpy.ops.mesh.select_all(action='DESELECT')
	bm = edit_bmesh()
	for face in bm.faces:
		is_side = abs(face.normal.y) > 0.5
		is_step = face.normal.z > -0.5 and face.normal.x < 0.5
		if is_step and not is_side:
			face.select_set(True)
	bm.faces.active = None
	update_mesh()
	uv_op('uv.select_all', action='SELECT')
	yield from compare('iron', 'uv.textools_unwrap_faces_iron')


def mark_seams():
	clear_scene()
	crate = props.crate_low()
	select(crate, mode='EDIT')
	tool().use_uv_select_sync = True
	view_3d(2.6, (0, 0, 0), 25, 26)
	bpy.ops.mesh.select_mode(type='FACE')
	bpy.ops.mesh.select_all(action='SELECT')
	bpy.ops.mesh.mark_seam(clear=True)
	bpy.ops.mesh.select_all(action='DESELECT')
	bm = edit_bmesh()
	for face in bm.faces:
		if face.normal.z > 0.5:
			face.select_set(True)
	bm.faces.active = None
	update_mesh()
	yield from compare('seams_faces', 'uv.textools_mark_seams')
	bpy.ops.mesh.select_all(action='DESELECT')  # The seams don't show under the color of the selection
	yield from compare('seams', 'uv.textools_mark_seams')


def smooth_by_uv_islands():
	clear_scene()
	barrel = props.barrel_low()
	barrel.data.shade_smooth()
	select(barrel, mode='EDIT')
	tool().use_uv_select_sync = True
	view_uv(0.5, 0.5, 560)
	view_3d(2.6, (0, 0, 0), 20, 28)
	yield
	bpy.ops.mesh.select_all(action='DESELECT')
	yield 0.3
	shot_both('smooth_islands')
	yield
	bpy.ops.object.mode_set(mode='OBJECT')
	yield from compare('smooth', 'uv.textools_smoothing_uv_islands')


def texel_density():
	clear_scene()
	crate = props.crate_low('crate')
	barrel = props.barrel_low('barrel', (1.45, 0, 0.1))
	for item in barrel.data.uv_layers[0].uv:
		item.vector = item.vector * 0.33 + Vector((0.02, 0.02))
	select(crate, barrel)
	yield
	view_3d(4.2, (0.6, 0, 0), 25, 22)
	tt().size = (1024, 1024)
	uv_op('uv.textools_texel_checker_map')
	yield from wait_for_materials()
	shot_both('density_before')
	yield
	select(crate)
	tt().texel_get_mode = 'SIZE'
	uv_op('uv.textools_texel_density_get')
	yield
	select(barrel)
	tt().texel_set_mode = 'ALL'
	say('density', uv_op('uv.textools_texel_density_set'), tt().texel_density)
	select(crate, barrel)
	yield from wait_for_materials()
	shot_both('density_after')
	yield
