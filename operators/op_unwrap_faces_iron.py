import bpy
import bmesh

from mathutils import Vector
from ..utilities import utilities_uv
from ..utilities import utilities_ui



class op(bpy.types.Operator):
	bl_idname = "uv.textools_unwrap_faces_iron"
	bl_label = "Iron Faces"
	bl_description = "Unwrap selected faces into a single UV Island"
	bl_options = {'REGISTER', 'UNDO'}

	@classmethod
	def poll(cls, context):
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		if bpy.context.active_object.mode != 'EDIT':
			return False
		return True


	def execute(self, context):
		udim_tile, column, row = utilities_uv.get_UDIM_tile_coords(bpy.context.active_object)
		utilities_uv.multi_object_loop(main, self, context, udim_tile, column, row)
		return {'FINISHED'}



def main(self, context, udim_tile, column, row):
	pre_selection_mode = tuple(bpy.context.scene.tool_settings.mesh_select_mode)
	me = bpy.context.active_object.data
	bm = bmesh.from_edit_mesh(me)

	bpy.ops.mesh.select_mode(use_extend=False, use_expand=False, type='FACE')

	selected_faces = [f for f in bm.faces if f.select]
	edges = {edge for face in selected_faces for edge in face.edges}
	border = {edge for edge in edges if sum(face.select for face in edge.link_faces) == 1}
	if not border:
		bpy.context.scene.tool_settings.mesh_select_mode = pre_selection_mode
		self.report({'INFO'}, "Unwrap not possible; don't select the entire object if it is manifold")
		return

	# Set the seams without Blender's operator, which would start Live Unwrap
	for edge in edges:
		edge.seam = edge in border

	# In the UV Editor, Unwrap would depend on the UV selection. Without an editor, it uses the faces selected in the mesh.
	padding = utilities_ui.get_padding()
	with bpy.context.temp_override(area=None):
		bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=padding)

	# Move to active UDIM Tile TODO unwrap in the active UDIM Tile when implemented in Blender master (watch out for versioning)
	uv_layers = bm.loops.layers.uv.verify()

	if udim_tile != 1001:
		for face in selected_faces:
			for loop in face.loops:
				loop[uv_layers].uv += Vector((column, row))

	bpy.context.scene.tool_settings.mesh_select_mode = pre_selection_mode
