# TexTools for Blender

TexTools is a free extension with UV and texture tools for Blender 5.0.1 and later. It adds a **TexTools** tab to the sidebar of the UV Editor, and many of its tools to Blender's menus.

![TexTools in the UV Editing workspace of Blender](docs/ui/overview.png)

## Features

- **UV layout:** Align, sort, rectify, straighten, relax, and stitch islands. Unwrap pipes from a single edge, open gaps at sharp edges for clean normal maps, and find islands that overlap or are flipped.
- **Texel density:** Measure the density of an object and apply it to others. Checker maps show the result.
- **Baking:** Bake about 40 kinds of maps, such as normal, AO, and curvature, from high-poly to low-poly objects that are matched by their names. You can also:
  - Pack several maps into the channels of one image with a single click, for example for Unreal Engine or Unity.
  - Bake to vertex colors.
  - Set the cage extrusion automatically, see the cage in the 3D View, and get a warning if the bake would miss some detail.
  - Bake new objects into an existing image, and save the images automatically.
- **Color ID:** Assign ID colors to faces by hand, or from the loose parts, directions, or materials of a mesh. Convert them to a texture or to vertex colors.
- **Mesh UV tools:** Turn the UVs of a model into a flat mesh, and wrap patterns around the model with it. Mark seams around the selected faces, or at the sharp edges, in one click.

This list describes the current code. The [changelog](CHANGELOG.md) shows what isn't in a release yet.

TexTools builds on the classic toolset first created for 3ds Max and later brought to Blender. This version is a fork of [franMarz/TexTools-Blender](https://github.com/franMarz/TexTools-Blender). It is packaged as a Blender 5 extension, repairs the tools that stopped working in Blender 5, and adds new UV tools and baking options.

## Installation

1. Download `textools-<version>.zip` from the [latest release](https://github.com/Tzeentchnet/TexTools-Blender/releases/latest), or [build it](docs/distribution.md#local-build).
2. In Blender 5, open **Edit > Preferences**. If you have the original TexTools add-on, remove it under **Add-ons**.
3. Select **Get Extensions**, click the arrow in the top right corner, and choose **Install from Disk**.
4. Select the zip file.
5. In the UV Editor, press **N** to show the sidebar and click the **TexTools** tab.

To update TexTools, install the new zip in the same way. Your preferences are kept.

TexTools is tested on Windows with Blender 5.0, 5.1, 5.2, and 5.3. It should also work on macOS and Linux, but hasn't been tested there.

## Documentation

- [TexTools Manual](docs/manual.md): illustrated steps for all the tools, and an operator reference.
- [Changelog](CHANGELOG.md): what is new, changed, and fixed in each version.
- [Distribution](docs/distribution.md): how to build, test, and publish the extension.

## Questions And Problems

Ask your questions and report problems on the [issues page](https://github.com/Tzeentchnet/TexTools-Blender/issues). Search it first, because somebody may already have the answer.

If something doesn't work, include:

- The versions of Blender and TexTools. Blender shows its version in the bottom right corner of its window. To see the version of TexTools, open its entry in **Edit > Preferences > Add-ons**.
- The steps that lead to the problem, and what you expected.
- The complete error message, or a screenshot.
- If possible, a small `.blend` file that shows the problem. Everyone can download it, so leave out anything private.

## Development

The root of this repository is also the root of the extension. `blender_manifest.toml` describes the extension, and `__init__.py` registers all its parts.

| Files | Contents |
| --- | --- |
| `operators/` | The tools, with one file for each operator |
| `ui/` | The panels, and the entries in Blender's menus |
| `preferences.py`, `properties.py` | The add-on's preferences, and the settings in each scene |
| `settings.py`, `utilities/` | The state and the functions that the other modules share |
| `assets/` | The icons, the thumbnails of the bake modes, and `materials.blend` with the materials for baking and the checker maps |
| `docs/` | The documentation, its images in `docs/ui/`, the icon and the banner in `docs/images/`, and the [scripts that make them](docs/screenshots/README.md) |
| `tests/` | The automated tests |
| `.github/` | The workflows that run the tests and prepare releases on GitHub |

The last three aren't part of the zip that users install.

To check the extension and run the tests, use these commands in this folder. They need `blender` on `PATH`.

```
blender --command extension validate .
blender --background --factory-startup --python tests/run.py
```

GitHub also runs the tests after each push and for each pull request, with all the supported Blender versions. [Distribution](docs/distribution.md) explains this in more detail.

## Credits

- [renderhjs](https://github.com/renderhjs) for the original TexTools for 3ds Max and Blender.
- [SavMartin](https://github.com/SavMartin) for reviving the Blender version for Blender 2.8.
- [franMarz](https://github.com/franMarz) for maintaining and extending it since then, together with [Oxicid](https://github.com/Oxicid) and [other contributors](https://github.com/franMarz/TexTools-Blender/graphs/contributors).
- [unclepomedev](https://github.com/unclepomedev) for Blender compatibility work used as a reference during the Blender 5 update.

## License

TexTools is free software under the GNU General Public License, version 3 or later. See [LICENSE.txt](LICENSE.txt), which also names the authors of the included code and icons.
