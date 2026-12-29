"""The preferences window with the menu that installs an extension from a file"""
import bpy

from session import click, shot


def steps():
	bpy.ops.screen.userpref_show('INVOKE_DEFAULT', section='EXTENSIONS')
	yield 0.8
	preferences = bpy.context.window_manager.windows[-1]
	click(preferences.width - 24, preferences.height - 24, preferences)
	yield 0.5
	shot('install_menu', win=preferences)
	yield
