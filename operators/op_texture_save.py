import bpy
import os


file_formats = {
	'.png': 'PNG',
	'.tga': 'TARGA',
	'.jpg': 'JPEG',
	'.jpeg': 'JPEG',
	'.tif': 'TIFF',
	'.tiff': 'TIFF',
	'.exr': 'OPEN_EXR'
}



class op(bpy.types.Operator):
	bl_idname = "uv.textools_texture_save"
	bl_label = "Save Texture"
	bl_description = "Choose a file path for saving the selected texture"

	name : bpy.props.StringProperty(name="image name", default="", options={'HIDDEN'})
	filepath : bpy.props.StringProperty(name="File Path", description="Texture filepath", maxlen=1024, subtype='FILE_PATH')
	check_existing : bpy.props.BoolProperty(default=True, options={'HIDDEN'})
	filter_image : bpy.props.BoolProperty(default=True, options={'HIDDEN'})
	filter_folder : bpy.props.BoolProperty(default=True, options={'HIDDEN'})


	def invoke(self, context, event):
		image = bpy.data.images.get(self.name)
		if not image:
			return {'CANCELLED'}

		name = bpy.path.clean_name(image.name) + ('.exr' if image.is_float else '.png')
		self.filepath = os.path.join(os.path.dirname(bpy.data.filepath), name)
		context.window_manager.fileselect_add(self)
		return {'RUNNING_MODAL'}


	def execute(self, context):
		image = bpy.data.images.get(self.name)
		if not image:
			self.report({'ERROR'}, f"Image '{self.name}' not found")
			return {'CANCELLED'}
		if image.source == 'TILED':
			self.report({'ERROR'}, "UDIM Tiles have to be saved from the Image menu of the editor")
			return {'CANCELLED'}

		extension = os.path.splitext(self.filepath)[1].lower()
		if extension not in file_formats:
			self.report({'ERROR'}, f"Unsupported file extension '{extension}', use one of: {' '.join(file_formats)}")
			return {'CANCELLED'}

		pre_format, pre_path = image.file_format, image.filepath_raw
		image.file_format = file_formats[extension]
		image.filepath_raw = self.filepath
		try:
			image.save()
		except RuntimeError as error:
			image.file_format = pre_format
			image.filepath_raw = pre_path
			self.report({'ERROR'}, str(error))
			return {'CANCELLED'}

		self.report({'INFO'}, f"Saved {self.filepath}")
		return {'FINISHED'}
