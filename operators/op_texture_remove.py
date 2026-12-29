import bpy



class op(bpy.types.Operator):
	bl_idname = "uv.textools_texture_remove"
	bl_label = "Remove Texture"
	bl_description = "Remove and unlink the named texture image from the blend file"
	bl_options = {'UNDO'}

	name : bpy.props.StringProperty(name="Image name", default="")


	def execute(self, context):
		if self.name in bpy.data.images:
			#bpy.data.batch_remove([bpy.data.images[self.name]])
			bpy.data.images.remove(bpy.data.images[self.name], do_unlink=True)
		return {'FINISHED'}
