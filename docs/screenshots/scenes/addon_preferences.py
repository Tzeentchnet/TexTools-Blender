"""The preferences of the add-on. Blender only lists installed ones, so make.py installs the packaged extension first."""
import bpy

from session import click, region, shot, window

INSTALLED = True


def steps():
	largest = max(window().screen.areas, key=lambda a: a.width * a.height)
	with bpy.context.temp_override(window=window(), area=largest, region=region(largest)):
		bpy.ops.screen.screen_full_area(use_hide_panels=False)
	yield 0.4
	window().screen.show_statusbar = False  # The last options need its space
	window().screen.areas[0].type = 'PREFERENCES'
	bpy.context.preferences.active_section = 'ADDONS'
	bpy.context.window_manager.addon_search = 'textools'
	yield 0.8
	click(272, window().height - 152)  # The arrow that opens the entry of the add-on
	yield 0.8
	shot('addon_preferences')
	yield
