import bpy

from ..utilities import utilities_bake


class op(bpy.types.Operator):
	bl_idname = "uv.op_select_bake_set"
	bl_label = "Select Bake Set"
	bl_description = "Select this bake set in scene"

	select_set : bpy.props.StringProperty(default="")

	@classmethod
	def poll(cls, context):
		return True

	def execute(self, context):
		if self.select_set != "" and bpy.context.active_object:
			premode = bpy.context.active_object.mode
			for bset in utilities_bake.validate_sets():
				if bset.name == self.select_set:
					bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
					bpy.ops.object.select_all(action='DESELECT')
					for obj in bset.get_objects():
						obj.select_set(True)
					# Set active object to low poly to better visualize high and low wireframe color
					if bset.objects_low:
						bpy.context.view_layer.objects.active = bset.objects_low[0]
					break
			bpy.ops.object.mode_set(mode=premode)

		return {'FINISHED'}
