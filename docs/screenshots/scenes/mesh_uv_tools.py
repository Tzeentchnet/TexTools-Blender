"""Mesh UV Tools: a pattern of hexagons, wrapped around a vase"""
import bpy
from mathutils import Vector

import props
from session import (
	clear_scene, open_workspace, say, select, shot_sidebar, shot_view, tt, uv_op, view_3d)

PANELS = ('MeshTexture',)


def steps():
	yield from open_workspace(sidebar=True)
	clear_scene()
	vase = props.vase()
	select(vase)
	view_3d(5, (0, 0, 0.8), 20, 28)
	yield 0.4
	shot_view('mesh_model')
	yield

	# UV Mesh
	say('create', uv_op('uv.textools_meshtex_create'))
	uv_mesh = bpy.data.objects['vase_UV_Mesh']
	yield 0.3
	vase.hide_set(True)
	center = center_of(uv_mesh)
	view_3d(max(uv_mesh.dimensions) * 1.9, center, 0, 62)
	yield 0.4
	shot_view('mesh_uv_mesh')
	yield

	# Pattern, with some relief
	bpy.ops.object.select_all(action='DESELECT')
	say('pattern', uv_op('uv.textools_meshtex_pattern', mode='hexagon', size=14, scale=0.2))
	pattern = bpy.context.object
	yield 0.3
	bpy.ops.object.mode_set(mode='EDIT')
	bpy.ops.mesh.select_all(action='SELECT')
	bpy.ops.mesh.inset(thickness=0.018, depth=0)
	bpy.ops.mesh.inset(thickness=0.02, depth=0.03)
	bpy.ops.object.mode_set(mode='OBJECT')
	bpy.context.view_layer.update()
	offset = center - center_of(pattern)
	pattern.location += Vector((offset.x, offset.y, uv_mesh.location.z + 0.02 - pattern.location.z))
	select(pattern)
	yield 0.5
	shot_view('mesh_pattern')
	yield

	# Trim
	select(pattern, uv_mesh)
	yield 0.2
	say('trim', uv_op('uv.textools_meshtex_trim'))
	yield 0.6
	shot_sidebar('panel_mesh')
	uv_mesh.hide_set(True)
	yield 0.4
	shot_view('mesh_trim')
	yield
	uv_mesh.hide_set(False)
	select(pattern, uv_mesh)
	yield
	say('collapse', uv_op('uv.textools_meshtex_trimcollapse'))
	yield 0.4

	# Wrap
	select(pattern, uv_mesh)
	say('wrap', uv_op('uv.textools_meshtex_wrap'))
	yield 0.3
	uv_mesh.hide_set(True)
	select(pattern)
	view_3d(6.6, (1.15, 0.3, 0.7), 14, 30)
	tt().meshtexture_wrap = 0.6
	yield 0.4
	shot_view('mesh_wrap_half')
	yield
	tt().meshtexture_wrap = 0
	vase.hide_set(False)
	view_3d(5, (0, 0, 0.8), 20, 28)
	yield 0.4
	shot_view('mesh_wrap_full')
	yield


def center_of(obj):
	return sum((obj.matrix_world @ Vector(corner) for corner in obj.bound_box), Vector()) / 8
