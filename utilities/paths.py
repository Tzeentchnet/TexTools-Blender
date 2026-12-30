import os

PACKAGE_ROOT = os.path.dirname(os.path.dirname(__file__))
ASSETS_ROOT = os.path.join(PACKAGE_ROOT, "assets")
ICONS_ROOT = os.path.join(ASSETS_ROOT, "icons")
RESOURCES_ROOT = os.path.join(ASSETS_ROOT, "resources")
BAKE_MODE_PREVIEWS_ROOT = os.path.join(RESOURCES_ROOT, "bake_modes")
# Materials and node groups for the bake modes, Checker Map, and Preview Texture.
# Save this file with the oldest version of Blender that TexTools supports.
MATERIALS_FILE = os.path.join(RESOURCES_ROOT, "materials.blend")
