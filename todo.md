# To Do

Proposed future work for TexTools. The sections run from most to least urgent, and so do the items in the first two. Nothing here is decided or scheduled.

The list comes from an audit of the add-on in December 2026 and from the open issues of the [upstream repository](https://github.com/franMarz/TexTools-Blender/issues). Numbers such as [#237](https://github.com/franMarz/TexTools-Blender/issues/237) link to those issues.

## Before The Next Release

- [ ] **Test by hand what the automated tests can't.** This means baking on the GPU, and selecting UVs with the mouse before using a tool.
- [ ] **Decide where users report problems.** The website in the manifest and the "GIT Code" button in the preferences lead to the upstream repository, and issues are turned off in this one.

## Baking

- [ ] **Support all UDIM tiles in Curvature.** Only the first tile works now. Python can only read the pixels of the first tile, so the other ones need another way, such as a separate image for each tile.
- [ ] **Consider removing SSS Color.** It gives the same result as Base Color.
- [ ] **Show the cage in the 3D View**, so that Cage Extrusion and Ray Distance need less trial and error ([#247](https://github.com/franMarz/TexTools-Blender/issues/247)). Blender has no display for it.
- [ ] **Keep UDIM images when Clear Image is off.** It only works with normal images now. Blender can bake into the existing tiles, but there is no way to copy a tiled image first, so a failed bake would damage it. Before Blender 5.2, the changes that aren't saved yet would also be lost. Pack Channels has the same limit.
- [ ] **Save 8 bit images correctly as `.exr`.** Blender converts them as if they were sRGB, so masks and normal maps get darker. For example, 0.5 becomes 0.22. Images with 32 bits are fine.
- [ ] **Bake a whole packed image with one click.** With Pack Channels, each channel needs its own bake now. A fork by Patituerto has a button that bakes AO, Roughness, and Metallic, and another one that packs images that are already baked.
- [ ] **Bake Curvature to vertex colors.** It is the only mode that needs an image, because it compares the pixels of a normal map. Upstream asks for it to pack masks ([#185](https://github.com/franMarz/TexTools-Blender/issues/185)). One way is to bake the image first, and then read it at the UVs of each corner.

## Interface And Documentation

- [ ] **Open the new manual from the help buttons.** The buttons in the panel headers still open the old help at renderhjs.net. The links are in [\_\_init\_\_.py](__init__.py).
- [ ] **Use the same name for a button and its tool.** For example, the Zero button is called "Select Degenerate" in search and in the operator panel, and Mirror is called "Symmetry". The [operator reference](docs/manual.md#operator-reference) lists both names.
- [ ] **Stay in Edit Mode after Convert > From.** Mesh Elements and Directions switch to Object Mode ([#241](https://github.com/franMarz/TexTools-Blender/issues/241)).
- [ ] **Finish or remove Split Bevel.** Its button only appears in Blender's debug mode, and it has no tests.
- [ ] **Improve Rectify on uneven islands.** Users report stretched results. One suggestion is to straighten a single face and let Blender's Follow Active Quads do the rest ([#251](https://github.com/franMarz/TexTools-Blender/issues/251)).
- [ ] **Regroup the UV Layout panel**, and add a Move mode to the align buttons ([#240](https://github.com/franMarz/TexTools-Blender/issues/240), [#242](https://github.com/franMarz/TexTools-Blender/issues/242)).
- [ ] **Mark seams in one click** from sharp edges, or around the selected faces ([#142](https://github.com/franMarz/TexTools-Blender/issues/142), [#143](https://github.com/franMarz/TexTools-Blender/issues/143)).

## Tests And Releases

- [ ] **Run the tests on GitHub** for each push, on every supported Blender version.
- [ ] **Build releases on GitHub.** The [distribution guide](docs/distribution.md#proposed-github-actions-workflow) has an outline, which still needs a step that installs Blender.
- [ ] **Add the missing tests.** Color ID import and export, opening an image from the list, and Split Bevel have none.
- [ ] **Keep a changelog**, so that users can see what changed in each version.
- [ ] **Offer the Blender 5 fixes to upstream.** Several open issues there should be solved by the current code, such as [#254](https://github.com/franMarz/TexTools-Blender/issues/254), [#274](https://github.com/franMarz/TexTools-Blender/issues/274), [#288](https://github.com/franMarz/TexTools-Blender/issues/288), [#289](https://github.com/franMarz/TexTools-Blender/issues/289), [#292](https://github.com/franMarz/TexTools-Blender/issues/292), and [#293](https://github.com/franMarz/TexTools-Blender/issues/293).
- [ ] **Publish on [extensions.blender.org](https://extensions.blender.org/)** ([#219](https://github.com/franMarz/TexTools-Blender/issues/219)). Agree on this with upstream first, because both projects use the ID `textools`.

## Code Cleanup

- [ ] **Remove the checks for old Blender versions.** 21 conditions test for versions before 5.0, which the manifest no longer allows. The "Unlock Bevel Shader" section of the preferences is just as outdated.
- [ ] **Remove the unused files.** Nothing loads `compositing.blend`, or `ao_legacy.png` and `smoothness.png` in `assets/resources/bake_modes`. They take up 0.6 MB.
- [ ] **Prepare for Blender 6.** The `use_nodes` property of materials is deprecated, and is expected to be removed. The add-on uses it in five places.
- [ ] **Combine the material files.** `materials.blend`, `materials_2.80.blend`, and `materials_3.0.blend` are all in use, but their names refer to versions that no longer matter.
- [ ] **Split up [\_\_init\_\_.py](__init__.py).** Preferences, settings, panels, and menus share one file of 1,700 lines.
- [ ] **Remove the leftover debug output.** About 25 `print` calls write to the console, mostly in Split Bevel and Organize.
