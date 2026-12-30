"""What the modules of the add-on share"""
import bpy

# Bake sets of the selected objects, or the locked ones
sets = []
# Why the chosen bake mode can't be baked, for the panel
bake_error = ''


def tt_settings():
	return bpy.context.scene.texToolsSettings


def prefs():
	return bpy.context.preferences.addons[__package__].preferences
