from ..settings import prefs

manual_url = "https://github.com/Tzeentchnet/TexTools-Blender/blob/master/docs/manual.md"


def draw_help(layout, section):
	"""Button that opens a section of the manual"""
	if prefs().bool_help:
		layout.operator("wm.url_open", text="", icon='INFO').url = f"{manual_url}#{section}"
