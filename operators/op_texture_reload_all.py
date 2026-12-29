import bpy



class op(bpy.types.Operator):
	bl_idname = "uv.textools_texture_reload_all"
	bl_label = "Reload Textures and remove unused Textures"
	bl_description = "Reload file textures and remove unused image and material data. Images with unsaved changes, such as new bakes, are kept as they are"
	bl_options = {'UNDO'}

	@classmethod
	def poll(cls, context):
		return True


	def execute(self, context):
		main(context)
		return {'FINISHED'}



def main(context):
	count_clear_mat = 0
	count_clear_img = 0
	count_reload = 0
	count_unsaved = 0

	for material in list(bpy.data.materials):
		if not material.users:
			count_clear_mat += 1
			bpy.data.materials.remove(material, do_unlink=True)

	# Clean up unused images and reload all File images
	for image in list(bpy.data.images):
		if image.users and image.source != 'FILE':
			continue
		if image.is_dirty:
			# Removing or reloading it would lose a bake that isn't saved yet
			count_unsaved += 1
		elif not image.users:
			count_clear_img += 1
			bpy.data.images.remove(image, do_unlink=True)
		else:
			count_reload += 1
			image.reload()

	# Refresh vieport texture
	for window in bpy.context.window_manager.windows:
		screen = window.screen
		for area in screen.areas:
			area.tag_redraw()

	# Show popup on cleared & reloaded items
	message = ""
	if count_reload > 0:
		message += "{}x reloaded. ".format(count_reload)
	if count_clear_mat > 0:
		message += "{}x mat cleared. ".format(count_clear_mat)
	if count_clear_img > 0:
		message += "{}x img cleared. ".format(count_clear_img)
	if count_unsaved > 0:
		message += "{}x unsaved kept.".format(count_unsaved)

	if len(message) > 0:
		bpy.ops.ui.textools_popup('INVOKE_DEFAULT', message=message)
