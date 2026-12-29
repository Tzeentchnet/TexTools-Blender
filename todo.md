# To Do

Proposed future work for TexTools. The sections run from most to least urgent, and so do the items in the first three. Nothing here is decided or scheduled.

The list comes from an audit of the add-on in December 2026 and from the open issues of the [upstream repository](https://github.com/franMarz/TexTools-Blender/issues). Numbers such as [#237](https://github.com/franMarz/TexTools-Blender/issues/237) link to those issues.

## Before The Next Release

- [ ] **Choose a new version number.** The tag `v1.6.2` already exists, and [blender_manifest.toml](blender_manifest.toml) still says 1.6.2.
- [ ] **Test Blender 5.0 and 5.1, or stop supporting them.** The manifest allows 5.0 and later, but the tests have only run on 5.2 and 5.3. If nobody can test the older versions, raise `blender_version_min` to 5.2.0.
- [ ] **Test by hand what the automated tests can't.** This means baking on the GPU, and selecting UVs with the mouse before using a tool.
- [ ] **Decide where users report problems.** The website in the manifest and the "GIT Code" button in the preferences lead to the upstream repository, and issues are turned off in this one.

## Bugs

All of these were reproduced on Blender 5.2 and 5.3, except the timings, which are from 5.3.

- [ ] **Reload Textures deletes unsaved bakes.** It removes every image that nothing uses, including baked images that were never saved. Keep images with unsaved changes, or ask first. See [op_texture_reload_all.py](operators/op_texture_reload_all.py).
- [ ] **Iron Faces moves islands that aren't selected** when Live Unwrap is on in the 3D View. Turn Live Unwrap off while the tool runs. Check Edge Peel too, because it also marks seams. See [op_unwrap_faces_iron.py](operators/op_unwrap_faces_iron.py) and [#239](https://github.com/franMarz/TexTools-Blender/issues/239).
- [ ] **Relax leaves Edit Mode and deselects everything** if the active object isn't selected. See [op_relax.py](operators/op_relax.py) and [#237](https://github.com/franMarz/TexTools-Blender/issues/237).
- [ ] **Overlap leaves only one island unselected in total.** With several stacks, it should leave one in each, so that you can move all the duplicates away at once. See [op_select_islands_overlap.py](operators/op_select_islands_overlap.py).
- [ ] **Stitch, Rectify, and Relax are slow with many islands.** Blender doesn't respond while they run. The times below are with everything selected.

  | Tool | Faces | Islands | Time |
  | --- | --- | --- | --- |
  | Stitch | 10,000 | 25 | 1.8 s |
  | Stitch | 10,000 | 100 | 23 s |
  | Rectify | 90,000 | 100 | 4.7 s |
  | Rectify | 90,000 | 900 | 24 s |
  | Relax | 90,000 | 100 | 3.8 s |
  | Relax | 90,000 | 2,500 | 40 s |

- [ ] **Randomize can move islands out of the image** with Round Mode set to Steps, even if Within Image Bounds is on. It happened with steps of 0.5 and 0.7, but not with 0.1 or 0.3. See [op_randomize.py](operators/op_randomize.py).

## Baking

- [ ] **Save bakes automatically.** Add an option that writes each image to a folder when its bake finishes. A new bake also doesn't update a file that was saved earlier. [op_bake.py](operators/op_bake.py) already marks the place for this.
- [ ] **Save UDIM images from the image list.** For now, they have to be saved from Blender's Image menu.
- [ ] **Bake the plain Roughness value.** Roughness and Glossiness are affected by other inputs, such as the coat. Only Transm Rough gives the plain value, and its name doesn't suggest that. Upstream proposes a preference for this ([#232](https://github.com/franMarz/TexTools-Blender/issues/232)).
- [ ] **Support all UDIM tiles in Curvature.** Only the first tile works now.
- [ ] **Use the vertex colors in Material ID** when Color ID is in Vertex Colors mode. It always uses the material slots now ([#264](https://github.com/franMarz/TexTools-Blender/issues/264)).
- [ ] **Add Coat Tint and Color Attribute modes** ([#238](https://github.com/franMarz/TexTools-Blender/issues/238)). At the same time, consider removing SSS Color, which gives the same result as Base Color.
- [ ] **Show the cage in the 3D View**, so that Cage Extrusion and Ray Distance need less trial and error ([#247](https://github.com/franMarz/TexTools-Blender/issues/247)).
- [ ] **Offer Blender's Cage option without a cage object** ([#140](https://github.com/franMarz/TexTools-Blender/issues/140)).
- [ ] **Bake into an existing image without clearing it.** Upstream suggests offering this only with Force set to Single ([#221](https://github.com/franMarz/TexTools-Blender/issues/221)).
- [ ] **Pack several bakes into one image**, such as AO, Roughness, and Metallic for game engines. A fork by Patituerto has a version of this.
- [ ] **Bake to vertex colors**, with a choice of channel ([#185](https://github.com/franMarz/TexTools-Blender/issues/185)).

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
- [ ] **Publish on [extensions.blender.org](https://extensions.blender.org/)** ([#219](https://github.com/franMarz/TexTools-Blender/issues/219)). Agree on this with upstream first, because both projects use the ID `textools`. Also find out the license of the bundled `t3dn_bip` library, which has no license notice in [vendor/](vendor/).

## Code Cleanup

- [ ] **Remove the checks for old Blender versions.** 23 conditions test for versions before 5.0, which the manifest no longer allows. The "Unlock Bevel Shader" section of the preferences is just as outdated.
- [ ] **Leave unused files out of the package.** Nothing loads `compositing.blend` or the PNG files in `assets/icons` and `assets/resources/bake_modes`, about 1.2 MB in total. The add-on uses the BIP versions of the images, so keep the PNG files in the repository as their source.
- [ ] **Prepare for Blender 6.** The `use_nodes` property of materials is deprecated, and is expected to be removed. The add-on uses it in five places.
- [ ] **Combine the material files.** `materials.blend`, `materials_2.80.blend`, and `materials_3.0.blend` are all in use, but their names refer to versions that no longer matter.
- [ ] **Split up [\_\_init\_\_.py](__init__.py).** Preferences, settings, panels, and menus share one file of 1,800 lines.
- [ ] **Remove the leftover debug output.** About 25 `print` calls write to the console, mostly in Split Bevel and Organize.
