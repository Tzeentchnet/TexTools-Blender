from bpy.types import AddonPreferences
from bpy.props import (
	BoolProperty,
	EnumProperty,
	FloatProperty,
	FloatVectorProperty,
)

from .settings import tt_settings
from .utilities import utilities_ui


def on_bake_def_back_color_set(self, context):
	if self.bool_bake_back_color:
		tt_settings().bake_back_color = self.bake_back_color_def


def on_bake_color_space_set(self, context):
	utilities_ui.reset_color_space()


class Panel_Preferences(AddonPreferences):
	bl_idname = __package__

	# Addon Preferences https://docs.blender.org/api/blender_python_api_2_67_release/bpy.types.AddonPreferences.html
	swizzle_y_coordinate: EnumProperty(items=
		(
			('Y+', 'Y+ OpenGL', 'Used in Blender, Maya, Modo, Toolbag, Unity'), 
			('Y-', 'Y- Direct X', 'Used in 3ds Max, CryENGINE, Source, Unreal Engine')
		),
		description="Color template",
		name="Swizzle Coordinates",
		default='Y+'
	)
	bake_device: EnumProperty(items=
		[	
			('DEFAULT', 'Default', 'Use the device specified in the Render Properties panel'), 
			('CPU', 'CPU', 'Always use the CPU when baking with Cycles'), 
			('GPU', 'GPU', 'Always use the GPU when baking with Cycles')
		], 
		description="Temporary device override only for baking", 
		name="Baking Device",
		default='DEFAULT'
	)
	bake_32bit_float: EnumProperty(items=
		(
			('8', '8 Bit', ''), 
			('32', '32 Bit', '')
		),
		description="", 
		name="Image depth",
		default='8'
	)
	bake_back_color_def: FloatVectorProperty(
		name="Global custom baking background color", 
		subtype='COLOR', 
		size=4, 
		min=0, max=1, 
		default=(0.0, 0.0, 0.0, 1.0), 
		update = on_bake_def_back_color_set
	)
	bool_bake_back_color: EnumProperty(items=
		[	
			('DEFAULT', 'Default', 'Use default TexTools background colors for baked textures'), 
			('CUSTOM', 'Custom', 'Set a global custom RGBA color for the background. Note that a transparent background can be specified')
		], 
		description="Mode for baked textures background color and alpha", 
		name="Bake background",
		default='DEFAULT',
		update=on_bake_def_back_color_set
	)
	bake_color_space_def: EnumProperty(items=
		[	
			('STANDARD', 'Standard', 'Set sRGB as Color Space for all baked textures except for Normal maps'), 
			('PBR', 'PBR typical', 'Set Linear as Color Space for all baked maps except for Diffuse/Base Color, SSS/Emission color, colored Transmission, Environment, Combined or any custom Mode'),
			('ASTANDARD', 'ACES standard', 'Set ACES sRGB Texture as Color Space for all baked textures except for Normal maps'), 
			('APBR', 'ACES PBR typical', 'Set ACES Linear sRGB as Color Space for all baked maps except for Diffuse/Base Color, SSS/Emission color, colored Transmission, Environment, Combined or any custom Mode')
		], 
		description="Automatically set the Color Space of the baked images. Can be changed in the Baking panel", 
		name="Bake Color Space",
		default='STANDARD',
		update=on_bake_color_space_set
	)
	bool_alpha_ignore: BoolProperty(
		name="Ignore Alpha when baking other modes", 
		default=True
	)
	bool_emission_ignore: BoolProperty(
		name="Ignore Emission Strength when baking Emission", 
		default=True
	)
	bool_clean_transmission: BoolProperty(
		name="Ignore other channels when baking Transmission", 
		default=False
	)
	bool_clean_roughness: BoolProperty(
		name="Ignore other channels when baking Roughness and Glossiness", 
		default=False
	)
	bool_color_id_vertex_color_gamma: BoolProperty(
		name="Apply gamma to ID Colors in Vertex Color mode for visual consistency", 
		default=False
	)
	bool_modifier_auto_high: BoolProperty(
		name="Detect Objects with Subdiv or Bevel Mods as a Highpoly pair for baking", 
		default=True
	)
	bake_mode_panel_scale: FloatProperty(
		name="Bake Mode Panel Scale", 
		description="Scale of the bake mode selector panel icons", 
		default=3.6, 
		min=2, 
		max=10
	)
	texel_density_scale: FloatProperty(
		name="Texel Density Unit Scale", 
		description="Multiplier for scaling the System Units when working with Texel Density values", 
		default=1, 
		min=0.00000000001
	)
	bool_help: BoolProperty(
		name="Show help buttons on panels", 
		default=True
	)


	def draw(self, context):
		layout = self.layout

		box = layout.box()
		col = box.column(align=True)
		col.prop(self, "bake_device", icon='PREFERENCES')
		if self.bake_device == 'DEFAULT':
			col.label(text="Use the device specified in the Render Properties panel.")
		elif self.bake_device == 'CPU':
			col.label(text="Always use the CPU when baking in TexTools with Cycles.")
		elif self.bake_device == 'GPU':
			col.label(text="Always use the GPU when baking in TexTools with Cycles.")

		box.separator()
		col = box.column(align=True)
		col.prop(self, "swizzle_y_coordinate", icon='ORIENTATION_GLOBAL')
		if self.swizzle_y_coordinate == 'Y+':
			col.label(text="Y+ used in: Blender, Maya, Modo, Toolbag, Unity")
		elif self.swizzle_y_coordinate == 'Y-':
			col.label(text="Y- used in: 3ds Max, CryENGINE, Source, Unreal Engine")

		box.separator()
		col = box.column(align=True)
		col.prop(self, "bake_32bit_float", icon='IMAGE_RGB')
		if self.bake_32bit_float == '8':
			col.label(text="8 Bit images are used. Banding may appear in normal maps.")
		elif self.bake_32bit_float == '32':
			col.label(text="32 Bit images are used. Images may require dithering to 8 bit.")

		box.separator()
		col = box.column(align=True)
		col.prop(self, "bake_color_space_def", icon='IMAGE_ZDEPTH')
		if self.bake_color_space_def == 'STANDARD':
			col.label(text="Set sRGB as Color Space for all baked textures except for Normal maps.")
		elif self.bake_color_space_def == 'PBR':
			col.label(text="Set Linear as Color Space for all baked maps except for Diffuse/Base Color, SSS/Emission color, colored Transmission, Environment, Combined or any custom Mode.")
		elif self.bake_color_space_def == 'ASTANDARD':
			col.label(text="Set ACES sRGB Texture as Color Space for all baked textures except for Normal maps.")
		elif self.bake_color_space_def == 'APBR':
			col.label(text="Set ACES Linear sRGB as Color Space for all baked maps except for Diffuse/Base Color, SSS/Emission color, colored Transmission, Environment, Combined or any custom Mode.")
	
		box.separator()
		col = box.column(align=True)
		col.prop(self, "bool_bake_back_color", icon='IMAGE_RGB_ALPHA')
		if self.bool_bake_back_color == 'CUSTOM':
			col.prop(self, "bake_back_color_def", text ="")

		box.separator()
		col = box.column(align=True)
		col.prop(self, "bool_modifier_auto_high", icon='MESH_MONKEY')

		box.separator()
		col = box.column(align=True)
		col.prop(self, "bool_alpha_ignore", icon='ANIM')
		col.prop(self, "bool_clean_transmission", icon='ANIM')
		col.prop(self, "bool_clean_roughness", icon='ANIM')
		col.prop(self, "bool_emission_ignore", icon='ANIM')
		col.prop(self, "bake_mode_panel_scale")

		box.separator()
		col = box.column(align=True)
		col.prop(self, "texel_density_scale")

		box.separator()
		col = box.column(align=True)
		col.prop(self, "bool_color_id_vertex_color_gamma", icon='INDIRECT_ONLY_ON')

		box.separator()
		col = box.column(align=True)
		col.prop(self, "bool_help", icon='INFO')


		box = layout.box()

		box.label(text="Additional Links")
		col = box.column(align=True)
		col.operator("wm.url_open", text="Donate", icon='HELP').url = "https://www.paypal.com/cgi-bin/webscr?cmd=_s-xclick&hosted_button_id=ZC9X4LE7CPQN6"
		col.operator("wm.url_open", text="GIT Code", icon='WORDWRAP_ON').url = "https://github.com/SavMartin/TexTools-Blender"
		
		col.label(text="Discussions")
		row = col.row(align=True)
		row.operator("wm.url_open", text="BlenderArtists", icon='BLENDER').url = "https://blenderartists.org/forum/showthread.php?443182-TexTools-for-Blender"
		row.operator("wm.url_open", text="Polycount").url = "http://polycount.com/discussion/197226/textools-for-blender"
		row.operator("wm.url_open", text="Twitter").url = "https://twitter.com/search?q=%23textools"
		
