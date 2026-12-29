import bpy
import os

from ..utilities.utilities_bake import file_formats, get_file_name, save_image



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

		self.filepath = os.path.join(os.path.dirname(bpy.data.filepath), get_file_name(image))
		context.window_manager.fileselect_add(self)
		return {'RUNNING_MODAL'}


	def execute(self, context):
		image = bpy.data.images.get(self.name)
		if not image:
			self.report({'ERROR'}, f"Image '{self.name}' not found")
			return {'CANCELLED'}

		extension = os.path.splitext(self.filepath)[1].lower()
		if extension not in file_formats:
			self.report({'ERROR'}, f"Unsupported file extension '{extension}', use one of: {' '.join(file_formats)}")
			return {'CANCELLED'}

		try:
			save_image(image, self.filepath)
		except RuntimeError as error:
			self.report({'ERROR'}, str(error))
			return {'CANCELLED'}

		self.report({'INFO'}, f"Saved {image.filepath}")
		return {'FINISHED'}
