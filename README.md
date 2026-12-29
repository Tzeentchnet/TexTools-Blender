# TexTools for Blender #

TexTools is a free Blender extension with a set of professional UV and texture tools for Blender 5 and later. It includes UV layout tools (Align, Rectify, Sort, Randomize), texture baking modes, texel density tools, smart UV selection operators, Color ID tools, and UV-related mesh creation utilities.

![TexTools in the UV Editing workspace of Blender](docs/ui/overview.png)

TexTools builds on the classic toolset first created for 3ds Max and later brought to Blender. This version continues that classic workflow as a Blender 5 extension with an updated package layout and compatibility fixes.

## Installation ##

1. Download the TexTools extension zip for this project, or [build it](docs/distribution.md#local-build).
2. In Blender 5, open **Edit > Preferences**. If you have an older TexTools add-on, remove it under **Add-ons**.
3. Select **Get Extensions**, click the arrow in the top right corner, and choose **Install from Disk**.
4. Select the zip file.
5. In the UV Editor, press **N** to show the sidebar and click the **TexTools** tab.

## Documentation ##

- [TexTools Manual](docs/manual.md): illustrated steps for all the tools, and an operator reference.
- [Distribution](docs/distribution.md): how to build, test, and publish the extension.

## Extension Layout ##

This repository root is the Blender extension root. The extension manifest and registration entry point stay at the top level as `blender_manifest.toml` and `__init__.py`.

- `operators/` contains TexTools operator modules.
- `utilities/` contains shared utility modules and path helpers.
- `assets/` contains icons, thumbnails, and bundled `.blend` resources.
- `vendor/` contains bundled Python dependencies used by the extension.
- `docs/` contains the documentation, `docs/ui/` its images, and [`docs/screenshots/`](docs/screenshots/README.md) the scripts that make them. They aren't included in the extension package.
- `tests/` contains the automated tests, which aren't included in the extension package either.

When Blender 5 is available on PATH, validate the extension from this directory with `blender --command extension validate .`, and run the tests with `blender --background --factory-startup --python tests/run.py`.

## Credits ##

- @renderjs for the classic TexTools foundation.
- @SavMartin for reviving the Blender version for Blender 2.8.
- unclepomedev for Blender compatibility work used as a reference during the Blender 5 update.
