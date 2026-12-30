import bpy

from ..utilities import utilities_bake


class op(bpy.types.Operator):
	bl_idname = "uv.op_select_bake_type"
	bl_label = "Select Bake Type"
	bl_description = "Select bake objects of this type"

	select_type: bpy.props.StringProperty(default='low')

	@classmethod
	def poll(cls, context):
		return True

	def execute(self, context):
		objects = []
		for bset in utilities_bake.validate_sets():
			if self.select_type == 'low':
				objects += bset.objects_low
			elif self.select_type == 'high':
				objects += bset.objects_high
			elif self.select_type == 'cage':
				objects += bset.objects_cage
			elif self.select_type == 'float':
				objects += bset.objects_float
			elif self.select_type == 'issue' and bset.has_issues:
				objects += bset.get_objects()

		if objects and bpy.context.active_object:
			premode = bpy.context.active_object.mode
			bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
			bpy.ops.object.select_all(action='DESELECT')
			for obj in objects:
				obj.select_set(True)
			bpy.ops.object.mode_set(mode=premode)

		return {'FINISHED'}
