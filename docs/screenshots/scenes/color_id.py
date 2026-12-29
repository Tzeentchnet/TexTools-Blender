"""Color ID: assigning colors to the parts of a chest, creating them, and converting them to a texture"""
import bpy
from mathutils import Vector

import props
from session import (
	area, clear_scene, edit_bmesh, open_workspace, say, select, shot, shot_sidebar, shot_view, tool, tt,
	update_mesh, uv_op, uv_rectangle, view_3d, view_uv, wait_for_materials)

PANELS = ('Colors',)
LID, POSTS, LID_PANEL, BODY, METAL = range(5)  # The index of the color for each kind of part


def steps():
	yield from open_workspace(sidebar=True)
	clear_scene()
	chest = props.chest()
	select(chest)
	view_3d(3.2, (0, 0, 0.05), 28, 24)
	area('VIEW_3D').spaces[0].shading.type = 'MATERIAL'
	yield from wait_for_materials()
	tt().color_ID_templates = '143240,209d8c,fed761,ffab56,fb6941'
	yield 0.2
	shot_sidebar('panel_colors')
	yield

	# Assign
	select(chest, mode='EDIT')
	bpy.ops.mesh.select_mode(type='FACE')
	faces_by_color = find_parts()
	for color in (POSTS, LID, LID_PANEL, BODY, METAL):
		select_faces(faces_by_color[color])
		yield 0.5
		if color == POSTS:
			shot_view('color_select')
			yield
		uv_op('uv.textools_color_assign', index=color)
		yield 0.2
		if color == POSTS:
			yield from wait_for_materials()
			shot_view('color_assign')
			yield
	bpy.ops.object.mode_set(mode='OBJECT')
	yield from wait_for_materials()
	shot_view('color_all')
	yield

	# Create and convert
	clean_chest = props.chest('crate2')
	bpy.data.objects.remove(chest)
	select(clean_chest)
	yield 0.5
	say('elements', uv_op('uv.textools_color_from_elements'))
	yield from wait_for_materials()
	shot_view('color_elements')
	yield
	uv_op('uv.textools_color_clear')
	say('directions', uv_op('uv.textools_color_from_directions', directions='6'))
	yield from wait_for_materials()
	shot_view('color_directions')
	yield
	say('atlas', uv_op('uv.textools_color_convert_to_texture'))
	area('UV').spaces[0].show_region_ui = False
	tool().use_uv_select_sync = False
	yield 1.2
	view_uv(0.5, 0.5, 480)
	yield 0.3
	shot('color_atlas', uv_rectangle(-0.05, -0.05, 1.05, 1.05))
	yield


def find_parts():
	"""The faces of the loose parts of the chest, sorted by the color that they get"""
	result = {color: [] for color in (METAL, POSTS, LID_PANEL, LID, BODY)}
	left = set(edit_bmesh().faces)
	while left:
		part = [left.pop()]
		for face in part:
			for edge in face.edges:
				for neighbor in edge.link_faces:
					if neighbor in left:
						left.remove(neighbor)
						part.append(neighbor)
		corners = [vert.co for face in part for vert in face.verts]
		low = Vector([min(axis) for axis in zip(*corners)])
		high = Vector([max(axis) for axis in zip(*corners)])
		center, size = (low + high) / 2, high - low
		if size.x > 1.5:
			color = LID
		elif size.x > 1.3:
			color = BODY
		elif abs(center.x) > 0.6 and abs(center.y) > 0.3:
			color = POSTS
		elif center.z > 0.5:
			color = LID_PANEL
		else:
			color = METAL
		result[color] += [face.index for face in part]
	return result


def select_faces(indices):
	bpy.ops.mesh.select_all(action='DESELECT')
	bm = edit_bmesh()
	for index in indices:
		bm.faces[index].select_set(True)
	bm.faces.active = None
	update_mesh()
