"""The maps of the crate for the banner, baked with the add-on, and its UVs. Needs no window, so artwork.py runs it in the background."""
import bmesh
import bpy
import json
import os
import shutil

import props
import session
from session import clear_scene, say, select, sub, tt

MODES = ('normal_tangent', 'ao', 'curvature', 'id_material')
PARTS = {  # Color ID of each part of the crate, in sRGB
	'frame': (255, 229, 89),
	'panel': (255, 89, 226),
	'rib': (89, 255, 150),
	'screw': (89, 149, 255),
}


def steps():
	clear_scene()
	bpy.context.scene.cycles.device = 'CPU'
	low, high = props.crate_low('crate_low'), props.crate_high('crate_high')
	tt().color_assign_mode = 'VERTEXCOLORS'
	assign_colors(high)
	tt().size = (2048, 2048)
	tt().padding = 16
	tt().bake_samples = 48
	tt().bake_cage_extrusion = 0.03
	tt().bake_ray_distance = 0.1
	for mode in MODES:
		bake(low, high, mode)
		yield

	uvs = low.data.uv_layers.active.uv
	faces = [[tuple(uvs[i].vector) for i in face.loop_indices] for face in low.data.polygons]
	with open(path('crate_uvs.json'), 'w') as file:
		json.dump(faces, file)
	# The font of Blender's interface, for the text of the banner
	shutil.copy(os.path.join(bpy.utils.system_resource('DATAFILES', path='fonts'), 'Inter.woff2'), path('Inter.woff2'))


def path(name):
	return os.path.join(session.raw_folder, name)


def bake(low, high, mode):
	select(low, high)
	bpy.context.scene.TT_bake_mode = mode + '.bip'
	# The Baking panel finds the sets when it is drawn, which never happens in the background
	sub('settings').sets = sub('utilities.utilities_bake').get_bake_sets()
	say(mode, bpy.ops.uv.textools_bake())
	image = bpy.data.images['crate_' + mode]
	image.filepath_raw = path(f'crate_{mode}.png')
	image.file_format = 'PNG'
	image.save()


# ------------------------------------------------------------------ Color ID

def assign_colors(obj):
	"""Give each part of the crate its Color ID, in the same layer as the Color ID tools"""
	layer = obj.data.color_attributes.new(sub('utilities.utilities_color').color_id_layer_name, 'BYTE_COLOR', 'CORNER')
	for face, part in zip(obj.data.polygons, find_parts(obj)):
		for i in face.loop_indices:
			layer.data[i].color_srgb = (*(value / 255 for value in PARTS[part]), 1)


def find_parts(obj):
	"""The name of the part that each face belongs to. Ribs and screws are loose, with 8 and 28 vertices."""
	bm = bmesh.new()
	bm.from_mesh(obj.data)
	parts = {}
	for face in bm.faces:
		if face not in parts:
			island = loose_part(face)
			vertices = len({vert for f in island for vert in f.verts})
			name = {8: 'rib', 28: 'screw'}.get(vertices)
			parts.update({f: name or ('panel' if is_panel(f) else 'frame') for f in island})
	result = [parts[face] for face in bm.faces]
	bm.free()
	return result


def loose_part(face):
	found, new = {face}, [face]
	while new:
		neighbors = {f for edge in new.pop().edges for f in edge.link_faces} - found
		found |= neighbors
		new.extend(neighbors)
	return found


def is_panel(face):
	"""The flat faces of the sides, apart from the edge of the crate"""
	axis = max(range(3), key=lambda i: abs(face.normal[i]))
	center = face.calc_center_median()
	return abs(face.normal[axis]) > 0.98 and all(
		abs(center[i]) < props.CRATE_SIZE[i] / 2 - 0.17 for i in range(3) if i != axis)
