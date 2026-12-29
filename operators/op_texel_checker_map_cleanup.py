import bpy

from ..utilities import utilities_texel



class op(bpy.types.Operator):
	bl_idname = "uv.textools_texel_checker_map_cleanup"
	bl_label = "Checker Map Cleanup"
	bl_description = "Remove and unlink checker map data from the selected Objects; + Alt , it's applied to all Objects in the Blendfile"
	bl_options = {'REGISTER', 'UNDO'}

	bool_all: bpy.props.BoolProperty(name="On all Objects", default=False)

	def invoke(self, context, event):
		self.bool_all = event.alt
		self.execute(context)
		return {'FINISHED'}


	def execute(self, context):
		objects = bpy.data.objects if self.bool_all else bpy.context.selected_objects
		group = [ob for ob in objects if ob.type == 'MESH']

		for obj in group:
			if obj.modifiers:
				for m in list(obj.modifiers):
					if m.name == 'TT-checker-override':
						obj.modifiers.remove(m)
			obj.property_unset('TT_CM_Scale')

		for nodegroup in list(bpy.data.node_groups):
			if nodegroup and 'TT-checker-override' in nodegroup.name:
				if not nodegroup.users:
					bpy.data.node_groups.remove(nodegroup, do_unlink=True)

		utilities_texel.checker_images_cleanup()
		return {'FINISHED'}
