import bpy
import re

bversion_string = bpy.app.version_string
bversion_reg = re.match(r"^(\d\.\d?\d)", bversion_string)
bversion = float(bversion_reg.group(0))

selection_uv_mode = ''
selection_uv_verts = set()
selection_uv_edges = set()
selection_uv_faces = set()
selection_uv_pivot = ''
selection_uv_pivot_pos = (0,0)

use_uv_sync = False
selection_mode = [False, False, True]
selection_vert_indexies = set()
selection_edge_indexies = set()
selection_face_indexies = set()
seam_edges = set()

bake_error = ''
bake_settings = []
sets = []


def tt_settings():
	return bpy.context.scene.texToolsSettings


def addon_package():
	return __package__


def prefs():
	return bpy.context.preferences.addons[addon_package()].preferences