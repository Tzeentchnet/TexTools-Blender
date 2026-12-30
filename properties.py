"""The settings of TexTools in each scene"""
import bpy

from bpy.types import PropertyGroup
from bpy.props import (
	StringProperty,
	BoolProperty,
	IntProperty,
	IntVectorProperty,
	FloatProperty,
	FloatVectorProperty,
	EnumProperty,
)

from .settings import tt_settings, prefs
from .utilities import utilities_ui
from .utilities import utilities_color
from .utilities import utilities_meshtex


def on_dropdown_size(self, context):
	# Help: http://elfnor.com/drop-down-and-button-select-menus-for-blender-operator-add-ons.html
	size = int(tt_settings().size_dropdown)
	tt_settings().size = size, size

	if size <= 256:
		tt_settings().padding = 2
	else:
		tt_settings().padding = 4



def on_dropdown_uv_channel(self, context):
	selected_obs = [ob for ob in bpy.context.selected_objects if ob.type == 'MESH']
	if selected_obs:
		for ob in selected_obs:
			if ob.data.uv_layers:
				# Change Mesh UV Channel
				index = int(tt_settings().uv_channel)
				if index < len(ob.data.uv_layers):
					ob.data.uv_layers.active_index = index
					ob.data.uv_layers[0].active_render = True



def on_color_changed(self, context):
	if tt_settings().color_assign_mode == 'MATERIALS':
		utilities_color.refresh_materials()



def on_color_dropdown_template(self, context):
	hex_colors = tt_settings().color_ID_templates.split(',')
	tt_settings().color_ID_count = len(hex_colors)

	for i in range(0, len(hex_colors)):
		color = utilities_color.hex_to_color("#"+hex_colors[i])
		utilities_color.set_color(i, color)



def on_color_count_changed(self, context):
	obj = bpy.context.active_object
	# This adds and removes material slots, so don't touch the objects that aren't using Color IDs
	if obj and tt_settings().color_assign_mode == 'MATERIALS' and utilities_color.is_color_id_object(obj):
		utilities_color.validate_face_colors(obj)



def on_color_mode_change(self, context):
	if tt_settings().color_assign_mode == 'MATERIALS':
		# Refresh color palette of existing colored materials
		utilities_color.refresh_materials()
	if bpy.context.active_object is not None:
		if bpy.context.active_object.mode != 'EDIT' and bpy.context.active_object.mode != 'OBJECT':
			bpy.ops.object.mode_set(mode='OBJECT')
	utilities_color.update_properties_tab()
	utilities_color.update_view_mode()



def get_dropdown_uv_values(self, context):
	options = []
	obj = bpy.context.active_object
	if obj and obj.type == 'MESH' and obj.data.uv_layers:
		step = 0
		for uvLoop in obj.data.uv_layers:
			options.append((str(step), f'UV {step+1}', f"Change active UV Channel of all selected Objects to '{uvLoop.name}' where possible", step))
			step += 1
	return options



def on_slider_meshtexture_wrap(self, context):
	value = tt_settings().meshtexture_wrap
	obj_uv = utilities_meshtex.find_uv_mesh(bpy.context.selected_objects)
	if obj_uv:
		obj_uv.data.shape_keys.key_blocks["uv"].value = value




class TexToolsSettings(PropertyGroup):

	def get_bake_back_color(self):
		return self.get("bake_back_color", prefs().bake_back_color_def)

	def set_bake_back_color(self, value):
		if value is not None:
			self["bake_back_color"] = value

	def get_bake_color_space(self):
		return self.get("bake_color_space", utilities_ui.set_bake_color_space_int(utilities_ui.get_color_mode()))

	def set_bake_color_space(self, value):
		if value is not None:
			self["bake_color_space"] = value


	#Width and Height
	size : IntVectorProperty(
		name = "Size", 
		size=2, 
		description="Texture & UV size in pixels", 
		default = (512,512), 
		subtype = "XYZ"
	)
	size_dropdown : EnumProperty(
		items = utilities_ui.size_textures, 
		name = "Texture Size", 
		update = on_dropdown_size, 
		default = '512'
	)
	uv_channel : EnumProperty(
		items = get_dropdown_uv_values, 
		name = "UV", 
		update = on_dropdown_uv_channel
	)
	UDIMs_source : EnumProperty(items= 
		[('OBJECT', 'From Object', 'Work on the first detected Tiled UDIM Image in the Active Object Materials'), 
		('EDITOR', 'Editor Image', 'Work on the UV Editor Linked Image')], 
		name = "UDIM Tiles Source", 
		default = 'OBJECT'
	)
	padding : IntProperty(
		name = "Padding",
		description = "Padding size in pixels",
		default = 4,
		min = 0,
		max = 256
	)
	bake_samples : IntProperty(
		name = "Samples",
		description = "Samples in Cycles for baking. The higher, the less noise. Use with caution with high values",
		default = 8,
		min = 1,
		max = 4000
	)
	bake_curvature_size : IntProperty(
		name = "Curvature",
		description = "Distance in pixels between the normals that are compared. For vertex colors, how strong the curvature is",
		default = 1,
		min = 1,
		max = 64
	)
	bake_wireframe_size : FloatProperty(
		name = "Thickness",
		description = "Wireframe thickness in pixels",
		default = 1,
		min = 0.1,
		max = 4.0
	)
	bake_bevel_size : FloatProperty(
		name = "Radius",
		description = "Bevel radius",
		default = 0.05,
		min = 0.0,
		max = 16
	)
	bake_bevel_samples : IntProperty(
		name = "Bevel Samples",
		description = "Bevel samples. The higher, the less noise. Use with caution with values higher than 64",
		default = 16,
		min = 1,
		max = 256
	)
	bake_thickness_distance : FloatProperty(
		name = "Distance",
		description = "AO distance",
		default = 1.0,
		min = 0.0,
		max = 16.0
	)
	bake_thickness_contrast : FloatProperty(
		name = "Contrast",
		description = "AO contrast",
		default = 1.0,
		min = 0.0,
		max = 2.0
	)
	bake_thickness_local : BoolProperty(
		name = "Only Local",
		description = "Only detect occlusion from the object itself, and not others",
		default = True
	)
	bake_ray_distance : FloatProperty(
		name = "Ray Distance",
		description = "The maximum ray distance for matching points between the active and selected objects. If zero, there is no limit",
		default = 0.00,
		min = 0.000,
		max = 100.00,
		precision = 3
	)
	bake_cage_extrusion : FloatProperty(
		name = "Cage Extrusion",
		description = "Cage Extrusion, Inflate the cage object by the specified distance for baking",
		default = 0.00,
		min = 0.000,
		max = 100.00,
		precision = 3
	)
	bake_show_cage : BoolProperty(
		name = "Show Cage",
		description = "Show in the 3D View what the bake can find of the high poly. Parts in front of the blue surface stick out of the cage, "
			"and parts behind the red one are farther than Ray Distance. The panel also shows a warning if the cage is too small or too large",
		default = False
	)
	bake_force : EnumProperty(items= 
		[('None', 'Normal', 'Use the default TexTools baking behaviour'), 
		('Single', 'Single', 'Force a single texture bake across all selected Objects'), 
		('Multi', 'Multi', 'Force a texture bake for each selected Mesh Object by disabling automatic pairing by name')], name = "Force", default = 'None'
	)
	bake_sampling : EnumProperty(items= 
		[('1', 'None', 'No Anti Aliasing (Fast)'), 
		('2', '2x', 'Render 2x and downsample'), 
		('4', '4x', 'Render 4x and downsample')], name = "AA", default = '1'
	)
	bake_pack : BoolProperty(
		name="Pack Channels",
		description="Bake into one image that several bake modes share, and choose the channel for each of them",
		default=False,
		update = utilities_ui.on_channel_set
	)
	bake_channel : EnumProperty(items= 
		[('RGB', 'RGB', 'Bake the color, and keep the alpha'), 
		('R', 'R', 'Bake the brightness into the red channel, and keep the other channels'), 
		('G', 'G', 'Bake the brightness into the green channel, and keep the other channels'), 
		('B', 'B', 'Bake the brightness into the blue channel, and keep the other channels'), 
		('A', 'A', 'Bake the brightness into the alpha channel, and keep the color'), 
		('ALL', 'All', 'Bake several modes with one click, one for each channel')], name = "Channel", default = 'RGB', 
		update = utilities_ui.on_channel_set
	)
	bake_mode_rgb : EnumProperty(items=utilities_ui.get_channel_modes('RGB'),
		name="RGB Mode",
		description="Bake mode for the color. Choose None to have a mode for each of R, G, and B",
		default='NONE',
		update = utilities_ui.on_channel_set
	)
	bake_mode_r : EnumProperty(items=utilities_ui.get_channel_modes('R'),
		name="R Mode", description="Bake mode for the red channel", default='ao')
	bake_mode_g : EnumProperty(items=utilities_ui.get_channel_modes('G'),
		name="G Mode", description="Bake mode for the green channel", default='roughness')
	bake_mode_b : EnumProperty(items=utilities_ui.get_channel_modes('B'),
		name="B Mode", description="Bake mode for the blue channel", default='metallic')
	bake_mode_a : EnumProperty(items=utilities_ui.get_channel_modes('A'),
		name="A Mode", description="Bake mode for the alpha channel", default='NONE')
	# Default Color Space have to be Linear as the first bake mode loaded in the UI before refreshing the bake mode is Tangent Normal
	bake_color_space : EnumProperty(items= 
		[('sRGB', 'sRGB', 'Standard RGB output color space for the baked texture'), 
		('Non-Color', 'Linear', 'Linear or Non-Color output color space for the baked texture'),
		('Utility - sRGB - Texture', 'Utility - sRGB - Texture', 'ACES Standard RGB Texture output color space for the baked texture'), 
		('Utility - Linear - sRGB', 'Utility - Linear - sRGB', 'ACES Linear Standard RGB output color space for the baked texture')], 
		name = "CS", 
		default = 'Non-Color', 
		get = get_bake_color_space, 
		set = set_bake_color_space
	)
	bake_color_mode : StringProperty(
		description="Bake mode that the color space was chosen for",
		options={'HIDDEN'}
	)
	bake_back_color : FloatVectorProperty( 
		description = "Baked texture background color", 
		name = "BK", 
		subtype = 'COLOR', 
		size = 4, 
		min = 0, 
		max = 1, 
		default = (0.0, 0.0, 0.0, 1.0), 
		get = get_bake_back_color, 
		set = set_bake_back_color
	)
	bake_autosave : BoolProperty(
		name="Auto Save",
		description="Save the images when a bake finishes. An image that already has a file is saved to it, replacing its content",
		default = False
	)
	bake_autosave_path : StringProperty(
		name="Folder",
		description="Folder for the images that don't have a file yet. Files with the same name are replaced",
		default = "//textures/",
		subtype = 'DIR_PATH',
		options = {'ANIMATABLE', 'PATH_SUPPORTS_BLEND_RELATIVE'}
	)
	bake_freeze_selection : BoolProperty(
		name="Lock",
		description="Lock baking sets, don't change with selection",
		default = False
	)
	align_mode : EnumProperty(items= 
		[('SELECTION', 'Selection', 'Align to the limits of the selection', 'RESTRICT_SELECT_OFF', 0), 
		('CANVAS', 'Canvas', 'Align to the borders of the UV area or the active UDIM tile', 'IMAGE_BACKGROUND', 1), 
		('CURSOR', 'Cursor', 'Align to the 2D cursor', 'PIVOT_CURSOR', 2)], 
		name = "Align To", 
		default = 'SELECTION'
	)
	texel_get_mode : EnumProperty(items= 
		[('IMAGE', 'Image', 'Per object, get the resolution of the first image found in any used material'), 
		('SIZE', 'TexTools Size', 'Use the Size specified under the TexTools tab')] + utilities_ui.size_textures, 
		name = "Texture Size", 
		default = 'IMAGE'
	)
	texel_set_mode : EnumProperty(items= 
		[('ISLAND', 'Islands', 'Scale UV islands to match Texel Density'), 
		('ALL', 'Combined', 'Scale all UVs together to match Texel Density')], 
		name = "Set Mode", 
		default = 'ISLAND'
	)
	texel_density : FloatProperty(
		name = "Texel",
		description = "Texel size or Pixels per unit ratio",
		default = 256,
		min = 0.0
	)
	meshtexture_wrap : FloatProperty(
		name = "Wrap",
		description = "Transition of mesh texture wrap",
		default = 1,
		min = 0,
		max = 1,
		update = on_slider_meshtexture_wrap, 
		subtype  = 'FACTOR'
	)
	vertex_color_threshold : FloatProperty(
		name = "Vertex Color Threshold",
		description = "Color threshold for vertex color selection",
		default = .01,
		min = 0.0,
		max = 0.5,
		precision=3,
		step=1
	)

	def get_color(hex = "808080"):
		return FloatVectorProperty(
			name="Color1", 
			description="Set Color 1 for the Palette", 
			subtype="COLOR", 
			default=utilities_color.hex_to_color(hex), 
			size=3, 
			max=1.0, min=0.0,
			update=on_color_changed
		)

	# 10 Color ID's
	color_ID_color_0 : get_color(hex="#ff0000")
	color_ID_color_1 : get_color(hex="#0000ff")
	color_ID_color_2 : get_color(hex="#00ff00")
	color_ID_color_3 : get_color(hex="#ffff00")
	color_ID_color_4 : get_color(hex="#00ffff")
	color_ID_color_5 : get_color()
	color_ID_color_6 : get_color()
	color_ID_color_7 : get_color()
	color_ID_color_8 : get_color()
	color_ID_color_9 : get_color()
	color_ID_color_10 : get_color()
	color_ID_color_11 : get_color()
	color_ID_color_12 : get_color()
	color_ID_color_13 : get_color()
	color_ID_color_14 : get_color()
	color_ID_color_15 : get_color()
	color_ID_color_16 : get_color()
	color_ID_color_17 : get_color()
	color_ID_color_18 : get_color()
	color_ID_color_19 : get_color()

	color_ID_templates : EnumProperty(items= 
		[	
			('3d3d3d,7f7f7f,b8b8b8,ffffff', '4 Gray', '...'), 
			('003153,345d4b,688a42,9db63a,d1e231', '5 Greens', '...'),
			('ff0000,0000ff,00ff00,ffff00,00ffff', '5 Code', '...'),
			('3a4342,2e302f,242325,d5cc9e,d6412b', '5 Sea Wolf', '...'),
			('7f87a0,2d3449,000000,ffffff,f99c21', '5 Mustang', '...'),
			('143240,209d8c,fed761,ffab56,fb6941', '5 Sunset', '...'), 
			('0087ed,23ca7a,eceb1d,e37a29,da1c2c', '5 Heat', '...'), 
			('9e00af,7026b9,4f44b5,478bf4,39b7d5,229587,47b151,9dcf46,f7f235,f7b824,f95f1e,c5513c,78574a,4d4b4b,9d9d9d', '15 Rainbow', '...')
		], 
		description="Color template",
		name = "Preset", 
		update = on_color_dropdown_template,
		default = 'ff0000,0000ff,00ff00,ffff00,00ffff'
	)

	color_ID_count : IntProperty(
		name = "Count",
		description="Number of color IDs",
		default = 5,
		update = on_color_count_changed,
		min = 2,
		max = 20
	)

	color_assign_mode : EnumProperty(items= 
		[('MATERIALS', 'Materials', 'Assign simple colored materials to objects or selected faces'), 
		('VERTEXCOLORS', 'Vertex Colors', 'Assign colors as Vertex Colors to objects or selected faces')], 
		name = "Assign Mode", 
		default = 'MATERIALS', 
		update = on_color_mode_change
	)
