"""UV Layout and selection tools: the UVs before and after each one"""
import math
import random

from props import grids, rectangle
from session import (
	area, clear_scene, edit_bmesh, open_workspace, say, select, select_uvs, shot, tool, tt, update_mesh,
	uv_op, uv_rectangle, view_uv)
import bmesh
import bpy


def steps():
	yield from open_workspace()
	yield from layout_tools()
	yield from selection_tools()


def compare(name, build, prepare, operator, show_stretch=False, **options):
	"""Build an object, prepare its selection, and capture the UVs before and after the operator"""
	clear_scene()
	select(build(), mode='EDIT')
	tool().use_uv_select_sync = False
	tool().uv_select_mode = 'VERTEX'
	bpy.ops.mesh.select_all(action='SELECT')
	edit_bmesh().faces.active = None
	update_mesh()
	editor = area('UV').spaces[0]
	editor.uv_editor.show_stretch = show_stretch
	editor.pivot_point = 'MEDIAN_POINT'
	yield
	view_uv(0.5, 0.5, 520)
	yield

	prepare()
	yield 0.25
	shot(name + '_before', uv_rectangle(-0.06, -0.06, 1.06, 1.06))
	yield
	say(name, uv_op(operator, **options))
	yield 0.25
	shot(name + '_after', uv_rectangle(-0.06, -0.06, 1.06, 1.06))
	yield


# ------------------------------------------------------------------ what is selected

def select_nothing():
	uv_op('uv.select_all', action='DESELECT')


def select_everything():
	select_uvs(edit_bmesh().faces)


def select_all_faces():
	tool().uv_select_mode = 'FACE'
	tt().align_mode = 'SELECTION'
	select_everything()


def select_first_island():
	select_uvs(edit_bmesh().faces[:9])


def select_one_edge():
	tool().uv_select_mode = 'EDGE'
	select_uvs(edges=[edit_bmesh().faces[2].loops[0]])


def select_bottom_edges():
	tool().uv_select_mode = 'EDGE'
	select_uvs(edges=[face.loops[0] for face in edit_bmesh().faces[:8]])


def select_shared_border():
	tool().uv_select_mode = 'EDGE'

	def on_border(vert):
		return abs(vert.co.x - 1) < 0.01

	select_uvs(edges=[
		loop for face in edit_bmesh().faces[:9] for loop in face.loops
		if on_border(loop.vert) and on_border(loop.link_loop_next.vert)])


# ------------------------------------------------------------------ objects

def bent_strip():
	def uv(u, v):
		angle = math.radians(-35 + 70 * u)
		radius = 0.6 + 0.3 * v
		return -0.25 + radius * math.cos(angle) + 0.03 * math.sin(9 * u), 0.5 + radius * math.sin(angle)
	return grids('strip', (8, 2, uv, lambda u, v: (-v * 0.85, 0, u * 2.6)))


def wavy_sheet():
	def uv(u, v):
		return 0.14 + 0.66 * u + 0.05 * math.sin(v * 5), 0.3 + 0.4 * v + 0.1 * math.sin(u * 6.3) * (1 - 0.3 * v)
	return grids('wave', (8, 4, uv, lambda u, v: (u * 2, 0, v)))


def messy_cloth():
	def uv(u, v):
		if not (0 < u < 1 and 0 < v < 1):
			return 0.12 + 0.76 * u, 0.12 + 0.76 * v
		random.seed(int(u * 100) * 1000 + int(v * 100))  # The same offset for all the faces around a vertex
		return 0.12 + 0.76 * u + random.uniform(-0.055, 0.055), 0.12 + 0.76 * v + random.uniform(-0.055, 0.055)
	return grids('cloth', (8, 8, uv))


def blade():
	return grids('blade', (6, 2, rectangle(0.5, 0.5, 0.75, 0.26, 24, taper=0.55), lambda u, v: (u * 3, 0, v * (1 - 0.5 * u))))


def turned_walls():
	return grids(
		'walls',
		(3, 4, rectangle(0.24, 0.7, 0.27, 0.36, 28)),
		(2, 4, rectangle(0.72, 0.7, 0.18, 0.36, -52)),
		(4, 2, rectangle(0.5, 0.25, 0.5, 0.22, 14), lambda u, v: (3 + 2 * u, 0, v)))


def scattered_parts():
	return grids(
		'parts',
		(3, 3, rectangle(0.22, 0.75, 0.13, 0.2, 35)),
		(2, 4, rectangle(0.62, 0.8, 0.08, 0.24, -60)),
		(2, 2, rectangle(0.8, 0.4, 0.14, 0.14, 20)),
		(4, 1, rectangle(0.2, 0.3, 0.24, 0.05, 15)),
		(1, 1, rectangle(0.45, 0.55, 0.07, 0.07, 40)))


def small_group():
	return grids(
		'small',
		(3, 3, rectangle(0.25, 0.62, 0.22, 0.22)),
		(2, 3, rectangle(0.45, 0.62, 0.13, 0.22)),
		(6, 1, rectangle(0.325, 0.44, 0.37, 0.1)))


def bars():
	return grids(
		'bars',
		(2, 3, rectangle(0.2, 0.4, 0.2, 0.4)),
		(2, 2, rectangle(0.5, 0.65, 0.2, 0.2)),
		(2, 4, rectangle(0.8, 0.35, 0.2, 0.55)))


def planks():
	return grids('planks', *[(6, 1, rectangle(0.5, 0.14 + 0.18 * i, 0.55, 0.13)) for i in range(5)])


def two_connected_islands():
	obj = grids(
		'pair',
		(3, 3, rectangle(0.27, 0.5, 0.36, 0.36), lambda u, v: (u, 0, v)),
		(3, 3, rectangle(0.76, 0.45, 0.33, 0.33, 35), lambda u, v: (1 + u, 0, v)))
	bm = bmesh.new()
	bm.from_mesh(obj.data)
	bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
	bm.to_mesh(obj.data)
	bm.free()
	return obj


def box_walls():
	"""The walls of a box, joined at sharp edges"""
	corners = ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))

	def position(u, v):
		wall = min(int(u * 4), 3)
		(x0, y0), (x1, y1) = corners[wall:wall + 2]
		return x0 + (x1 - x0) * (u * 4 - wall), y0 + (y1 - y0) * (u * 4 - wall), v

	obj = grids('walls', (8, 3, rectangle(0.5, 0.5, 0.88, 0.4), position))
	for edge in obj.data.edges:
		a, b = (obj.data.vertices[i].index % 9 for i in edge.vertices)
		edge.use_edge_sharp = a == b and a in (2, 4, 6)
	return obj


def mixed_islands():
	"""Two similar islands and a flipped one, two that overlap, one without any area, and two others"""
	def wedge(center_u, center_v, direction=1):
		return lambda u, v: (center_u + direction * (0.16 * u * (1 - 0.55 * v) - 0.06), center_v + 0.16 * v - 0.08)

	return grids(
		'islands',
		(3, 3, wedge(0.18, 0.8)),
		(3, 3, wedge(0.18, 0.52)),
		(3, 3, wedge(0.18, 0.24, -1)),
		(4, 2, rectangle(0.52, 0.76, 0.24, 0.14)),
		(2, 2, rectangle(0.62, 0.72, 0.16, 0.18)),
		(5, 1, rectangle(0.56, 0.42, 0.34, 0.08)),
		(2, 2, lambda u, v: (0.62, 0.2)),
		(4, 4, rectangle(0.86, 0.2, 0.16, 0.2)),
		gap=1.6)


# ------------------------------------------------------------------ tools

def layout_tools():
	yield from compare('rectify', bent_strip, select_everything, 'uv.textools_rectify')
	yield from compare('straight', wavy_sheet, select_bottom_edges, 'uv.textools_island_straighten_edge_loops')
	yield from compare('relax', messy_cloth, select_everything, 'uv.textools_relax', show_stretch=True, iterations=30)
	yield from compare('align_edge', blade, select_one_edge, 'uv.textools_island_align_edge')
	yield from compare('align_world', turned_walls, select_everything, 'uv.textools_island_align_world')
	yield from compare(
		'sort', scattered_parts, select_everything, 'uv.textools_island_align_sort',
		is_vertical=False, align=True, padding=0.02)
	yield from compare('fill', small_group, select_everything, 'uv.textools_uv_fill')
	yield from compare('crop', small_group, select_everything, 'uv.textools_uv_crop')
	yield from compare('align', bars, select_all_faces, 'uv.textools_align', direction='bottom')
	yield from compare(
		'randomize', planks, select_everything, 'uv.textools_randomize',
		strength=(0.22, 0), rotation=0, rand_seed=5)
	yield from compare('stitch', two_connected_islands, select_shared_border, 'uv.textools_stitch')
	yield from compare('split_sharp', box_walls, select_everything, 'uv.textools_edge_split_bevel', padding=32)


def selection_tools():
	yield from compare('similar', mixed_islands, select_first_island, 'uv.textools_select_islands_identical')
	yield from compare('overlap', mixed_islands, select_nothing, 'uv.textools_select_islands_overlap')
	yield from compare('zero', mixed_islands, select_nothing, 'uv.textools_select_zero')
	yield from compare('flipped', mixed_islands, select_nothing, 'uv.textools_select_islands_flipped')
	yield from compare('bounds', mixed_islands, select_everything, 'uv.textools_select_islands_outline')
