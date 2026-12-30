# TexTools for Blender #

TexTools is a free extension with UV and texture tools for Blender 5.0.1 and later. It adds a **TexTools** tab to the sidebar of the UV Editor.

![TexTools in the UV Editing workspace of Blender](docs/ui/overview.png)

## Features ##

- **UV layout:** Align, rectify, straighten, stitch, sort, and randomize islands. Unwrap pipes from a single edge, and find islands that overlap or are flipped.
- **Texel density:** Measure the density of an object and apply it to others. Checker maps show the result.
- **Baking:** Bake about 40 kinds of maps, such as normal, AO, and curvature, from high-poly to low-poly objects that are matched by their names. You can also:
  - Pack several maps into the channels of one image with a single click, for example for Unreal Engine or Unity.
  - Bake to vertex colors.
  - Set the cage extrusion automatically, see the cage in the 3D View, and get a warning if the bake would miss some detail.
  - Bake new objects into an existing image, and save the images automatically.
- **Color ID:** Assign ID colors to faces by hand, or from the loose parts, directions, or materials of a mesh. Convert them to a texture or to vertex colors.
- **Mesh UV tools:** Turn the UVs of a model into a flat mesh, and wrap patterns around the model with it. Mark seams in one click.

TexTools builds on the classic toolset first created for 3ds Max and later brought to Blender. This version is a fork of [franMarz/TexTools-Blender](https://github.com/franMarz/TexTools-Blender). It is packaged as a Blender 5 extension, repairs the tools that stopped working in Blender 5, and adds new baking options.

## Installation ##

1. Download `textools-<version>.zip` from the [latest release](https://github.com/Tzeentchnet/TexTools-Blender/releases/latest), or [build it](docs/distribution.md#local-build).
2. In Blender 5, open **Edit > Preferences**. If you have an older TexTools add-on, remove it under **Add-ons**.
3. Select **Get Extensions**, click the arrow in the top right corner, and choose **Install from Disk**.
4. Select the zip file.
5. In the UV Editor, press **N** to show the sidebar and click the **TexTools** tab.

TexTools is tested with Blender 5.0, 5.1, 5.2, and 5.3.

## Documentation ##

- [TexTools Manual](docs/manual.md): illustrated steps for all the tools, and an operator reference.
- [Changelog](CHANGELOG.md): what is new, changed, and fixed in each version.
- [Distribution](docs/distribution.md): how to build, test, and publish the extension.

## Extension Layout ##

This repository root is the Blender extension root. The extension manifest and registration entry point stay at the top level as `blender_manifest.toml` and `__init__.py`.

- `operators/` contains TexTools operator modules.
- `ui/` contains the panels, and what TexTools adds to the menus of Blender. `preferences.py` has the add-on's preferences, and `properties.py` the settings in each scene.
- `utilities/` contains shared utility modules and path helpers, and `settings.py` the state that the modules share.
- `assets/` contains icons, thumbnails, and bundled `.blend` resources.
- `docs/` contains the documentation, `docs/ui/` its images, and [`docs/screenshots/`](docs/screenshots/README.md) the scripts that make them. They aren't included in the extension package.
- `tests/` contains the automated tests, which aren't included in the extension package either.

When Blender 5 is available on PATH, validate the extension from this directory with `blender --command extension validate .`, and run the tests with `blender --background --factory-startup --python tests/run.py`.

## Credits ##

- [renderhjs](https://github.com/renderhjs) for the original TexTools for 3ds Max and Blender.
- [SavMartin](https://github.com/SavMartin) for reviving the Blender version for Blender 2.8.
- [franMarz](https://github.com/franMarz) for maintaining and extending it since then, together with [Oxicid](https://github.com/Oxicid) and [other contributors](https://github.com/franMarz/TexTools-Blender/graphs/contributors).
- [unclepomedev](https://github.com/unclepomedev) for Blender compatibility work used as a reference during the Blender 5 update.

## License ##

TexTools is free software under the GNU General Public License, version 3 or later. See [LICENSE.txt](LICENSE.txt), which also names the authors of the included code and icons.
