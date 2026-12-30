import bpy
import bmesh

from ..utilities import utilities_color
from ..utilities import utilities_uv



class op(bpy.types.Operator):
	bl_idname = "uv.textools_color_from_elements"
	bl_label = "Color ID from Mesh Elements"
	bl_description = "Assign a color ID to each mesh element"
	bl_options = {'REGISTER', 'UNDO'}
	
	@classmethod
	def poll(cls, context):
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object not in bpy.context.selected_objects:
			return False
		if len(bpy.context.selected_objects) != 1:
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		return True


	def execute(self, context):
		obj = bpy.context.active_object
		with utilities_uv.mesh_selection('FACE', obj):
			color_elements(obj)
		utilities_color.validate_face_colors(obj)
		return {'FINISHED'}



def color_elements(obj):
	# Collect groups
	bm = bmesh.from_edit_mesh(obj.data)

	# An ordered set, for the colors to be always assigned the same way. Hidden faces can't be selected
	faces_indices_processed = dict.fromkeys(face for face in bm.faces if not face.hide)
	groups = []
	
	while faces_indices_processed:
		# Select face & extend
		bpy.ops.mesh.select_all(action='DESELECT')
		face = next(iter(faces_indices_processed))
		face.select = True
		bpy.ops.mesh.select_linked(delimit={'NORMAL'})

		faces = {f for f in faces_indices_processed if f.select}
		faces.add(face)
		for f in faces:
			del faces_indices_processed[f]
		groups.append([face.index for face in faces])


	# Assign color count (caps automatically e.g. max 20)
	bpy.context.scene.texToolsSettings.color_ID_count = len(groups)
	gamma = 2.2

	for i in range(bpy.context.scene.texToolsSettings.color_ID_count):
		color = utilities_color.get_color_id(i, bpy.context.scene.texToolsSettings.color_ID_count)
		# Fix Gamma
		color[0] = pow(color[0] , gamma)
		color[1] = pow(color[1] , gamma)
		color[2] = pow(color[2], gamma)
		utilities_color.set_color(i, color)

	# Assign Groups to colors. The mesh is another one if the new number of colors has removed material slots
	bm = bmesh.from_edit_mesh(obj.data)
	bm.faces.ensure_lookup_table()
	index_color = 0
	for group in groups:
		bpy.ops.mesh.select_all(action='DESELECT')
		for index in group:
			bm.faces[index].select = True

		for i in range(index_color+1):
			if index_color >= len(obj.material_slots):
				bpy.ops.object.material_slot_add()

		utilities_color.assign_slot(obj, index_color)

		# Assign to selection
		obj.active_material_index = index_color
		bpy.ops.object.material_slot_assign()

		index_color = (index_color+1) % bpy.context.scene.texToolsSettings.color_ID_count
